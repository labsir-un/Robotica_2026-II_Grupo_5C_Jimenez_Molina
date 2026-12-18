"""Supervisor de una sesión SSH de la HMI. Solo para la Raspberry Pi."""
import json
import math
import os
import secrets
import selectors
import signal
import subprocess
import sys
import time
from pathlib import Path

LATIDO = 2.0
ARTICULACIONES = {"waist", "shoulder", "elbow", "wrist", "gripper"}


def emitir(codigo, detalle=""):
    print("HMI1", codigo, detalle, flush=True)


def validar(grafo, activo=False):
    """Devuelve el motivo de bloqueo. No crea clientes de movimiento."""
    if not grafo["articulaciones"]:
        return "Falta una lectura reciente de las cinco articulaciones."
    if not grafo["vision"]:
        return "No hay datos de visión recientes."
    if not grafo["controlador"]:
        return "Revisa pincher_controller y pincher_lab5_bridge."
    if not grafo["camara"]:
        return "Revisa usb_cam y evaluador_recetas."
    permitidos = ["rutina_vision"] if activo else []
    for publicadores in grafo["ordenes"]:
        if publicadores and publicadores != permitidos:
            return "Otro proceso publica órdenes del brazo. Revisa la celda."
    if grafo["rutinas"] > int(activo) or grafo["camaras_rutina"] > int(activo):
        return "Ya hay una rutina de visión ejecutándose."
    if not activo and not grafo["lectura_valida"]:
        return "El evaluador no informa una lectura válida."
    return ""


class Vigilancia:
    def __init__(self):
        import rclpy
        from sensor_msgs.msg import JointState
        from std_msgs.msg import String
        from proceso import Pieza
        rclpy.init(args=[])
        self.ros = rclpy
        self.nodo = rclpy.create_node("supervisor_hmi_pincher")
        self.art = self.vis = -math.inf
        self.valida = False

        def articulaciones(m):
            posiciones = dict(zip(m.name, m.position))
            if all(math.isfinite(posiciones.get(k, math.nan)) for k in ARTICULACIONES):
                self.art = time.monotonic()

        def vision(m):
            self.valida = False
            self.vis = -math.inf
            try:
                piezas = json.loads(m.data)
                if not isinstance(piezas, list):
                    return
                for p in piezas:
                    Pieza.desde_ros(p)
                self.vis = time.monotonic()
                self.valida = len(piezas) <= 1
            except (ValueError, KeyError, TypeError):
                return

        self.nodo.create_subscription(JointState, "/joint_states", articulaciones, 1)
        self.nodo.create_subscription(String, "/estado_piezas", vision, 1)

    def sondear(self):
        self.ros.spin_once(self.nodo, timeout_sec=0.02)

    def grafo(self):
        n = self.nodo
        ahora = time.monotonic()

        def pubs(topic):
            return [i.node_name for i in n.get_publishers_info_by_topic(topic)]

        receptores = [i.node_name for i in n.get_subscriptions_info_by_topic("/pincher/command")]
        nombres = n.get_node_names()
        return dict(
            articulaciones=ahora-self.art < 0.6, vision=ahora-self.vis < 2.0,
            lectura_valida=self.valida,
            controlador=(receptores == ["pincher_controller"]
                         and pubs("/joint_states") == ["pincher_lab5_bridge"]
                         and pubs("/pincher/joint_states_raw") == ["pincher_controller"]),
            camara=(pubs("/estado_piezas") == ["evaluador_recetas"]
                    and pubs("/image_raw") == ["usb_cam"]),
            ordenes=[pubs(t) for t in ("/pincher/command", "/pincher/profile_velocity")],
            rutinas=nombres.count("rutina_vision"),
            camaras_rutina=nombres.count("rutina_vision_camara"))

    def cerrar(self):
        self.nodo.destroy_node()
        self.ros.try_shutdown()


class Sesion:
    """La Pi emite retos de un solo uso. El PC nunca reintenta el arranque."""
    def __init__(self):
        self.reto = None
        self.vence = 0
        self.activa = False

    def retar(self, ahora):
        self.reto = secrets.token_hex(12)
        self.vence = ahora + LATIDO
        return self.reto

    def aceptar(self, linea, ahora):
        if linea == "STOP":
            return "fin"
        if not self.reto or ahora >= self.vence:
            return "fin"
        orden, _, reto = linea.partition(" ")
        if reto != self.reto or orden not in ("OK", "START"):
            return "fin"
        self.reto = None
        if orden == "START":
            if self.activa:
                return "fin"
            self.activa = True
            return "inicio"
        return "seguir"


def ejecutar_rutina(pid_supervisor):
    # Este proceso es exclusivamente el hijo de la sesión. No invocar a mano.
    import ctypes
    if ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        raise RuntimeError("No se pudo enlazar el proceso con el supervisor.")
    if os.getppid() != pid_supervisor:
        return
    def salir(*_):
        # La rama de KeyboardInterrupt del programa puede terminar con otro HOME.
        # SystemExit permite ejecutar finally sin continuar con la secuencia.
        raise SystemExit(0)
    signal.signal(signal.SIGUSR1, salir)
    from pincher_vision.rutina_vision import main
    sys.argv = ["rutina_vision", "--auto"]
    main()


def detener_hijo(hijo):
    if hijo is not None and hijo.poll() is None:
        hijo.send_signal(signal.SIGUSR1)
        try:
            hijo.wait(timeout=1)
        except subprocess.TimeoutExpired:
            hijo.kill()
            hijo.wait(timeout=2)


def lanzar():
    carpeta = Path(__file__).resolve().parent
    programa = f"from ciclo_pi import ejecutar_rutina; ejecutar_rutina({os.getpid()})"
    with (carpeta / "ciclo.log").open("a", encoding="utf8") as log:
        return subprocess.Popen([sys.executable, "-u", "-c", programa], cwd=carpeta,
                                stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True)


def supervisar(v):
    sesion = Sesion()
    hijo = None
    lector = selectors.DefaultSelector()
    lector.register(sys.stdin, selectors.EVENT_READ)
    inicio = siguiente = time.monotonic()
    revision = inicio + 2
    informado = False
    pendiente = b""
    ejecutando = False
    try:
        while True:
            v.sondear()
            ahora = time.monotonic()
            if hijo is not None and hijo.poll() is not None:
                return "La rutina terminó. Revisa el registro en la Pi."
            if ahora >= revision:
                g = v.grafo()
                error = validar(g, hijo is not None)
                if error:
                    return error
                if not informado:
                    emitir("LISTO")
                    informado = True
                if hijo is not None:
                    if g["rutinas"] and g["camaras_rutina"] and all(g["ordenes"]):
                        ejecutando = True
                        emitir("ACTIVO")
                    elif ejecutando or ahora-inicio > 10:
                        return "Faltan nodos o publicadores de la rutina."
                revision = ahora + 0.25
            if sesion.reto and ahora >= sesion.vence:
                return "Se perdió el enlace de control."
            if hijo is None and ahora-inicio > 35:
                return "Confirmación vencida."
            if sesion.reto is None and ahora >= siguiente:
                emitir("PING", sesion.retar(ahora))
                siguiente = ahora + 0.35
            if not lector.select(timeout=0.01):
                continue
            datos = os.read(sys.stdin.fileno(), 256)
            if not datos:
                return "Se cerró la conexión de control."
            pendiente += datos
            if b"STOP" in pendiente:
                return "Solicitud de fin recibida."
            if len(pendiente) > 64 or pendiente.count(b"\n") > 1:
                return "Solicitud inválida."
            if b"\n" not in pendiente:
                continue
            linea, pendiente = pendiente.split(b"\n", 1)
            accion = sesion.aceptar(linea.decode("ascii").strip(), time.monotonic())
            if accion == "fin":
                return "Fin de sesión."
            if accion == "inicio":
                if not informado or hijo is not None or pendiente:
                    return "Inicio no autorizado."
                error = validar(v.grafo())
                if error:
                    return error
                hijo = lanzar()
                inicio = time.monotonic()
                emitir("INICIANDO")
    finally:
        detener_hijo(hijo)
        lector.close()


def main():
    import fcntl
    with (Path.home() / "hmi_pincher" / "ciclo.lock").open("a") as candado:
        try:
            fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            emitir("FIN", "Ya hay una sesión de control abierta.")
            return
        v = Vigilancia()
        try:
            motivo = supervisar(v)
            emitir("FIN", motivo)
        finally:
            v.cerrar()


if __name__ == "__main__":
    main()
