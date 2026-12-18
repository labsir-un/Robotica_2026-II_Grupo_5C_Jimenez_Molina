"""Cliente de solo lectura común para las interfaces Qt y Pygame."""
from http.client import HTTPException
import json
import math
import threading
import time
from urllib.request import build_opener, ProxyHandler

from proceso import desconectado, VIGENCIA, RECETAS, LECTURAS, entrega_valida
from datetime import datetime

AVISOS = {
    "DEP-01": ("Reporte de depósito inválido", "Revisar el destino y el conteo de la rutina.",
               "Verificar /rutina/pieza_entregada y los nombres de las cajas en rutina.yaml."),
    "DEP-02": ("Observador sin depósitos", "Actualizar proceso.py y puente_ros.py en la Raspberry.",
               "El observador anterior solo informa inspecciones. Sustituir ambos archivos y reiniciar el observador."),
    "ABB-01": ("Recepción sin confirmar", "El ABB superó el plazo de prueba de 4 s.",
               "Verificar la respuesta del controlador para este ciclo. No repetir el depósito basándose en el tiempo transcurrido."),
    "VIS-01": ("Visión sin datos vigentes", "No hay lecturas recientes del evaluador.",
               "Revisar la cámara y la publicación de /estado_piezas. No se ha inferido que el disco esté vacío."),
    "VIS-02": ("Varias piezas detectadas", "Registro en espera de una sola pieza.",
               "Verificar la escena en Visión. Esperar una pieza aislada y lecturas estables."),
    "VIS-03": ("Lectura inválida", "Formato o resultado de inspección incompatible.",
               "Comprobar el JSON de /estado_piezas, los tubos requeridos y la clasificación recibida."),
    "VIS-04": ("Cambio de lectura", "La pieza registrada sigue en el disco.",
               "Comparar la lectura con la pieza registrada. No se cuenta otra pieza hasta verificar el disco libre."),
    "RED-01": ("Sin conexión con la Raspberry", "Los valores actuales no están disponibles.",
               "Comprobar el túnel SSH al puerto 8765 y el observador puente_ros.py en la Raspberry."),
}


def estado_valido(d):
    """Aceptar exclusivamente el contrato de lectura del observador de la Pi."""
    if not isinstance(d, dict):
        return False
    claves = desconectado().keys()
    if d.keys() != claves and d.keys() != claves - {"entrega", "entrega_invalida"}:
        return False
    if type(d.get("entrega_invalida", False)) is not bool:
        return False
    e = d.get("entrega")
    if e is not None:
        if d["entrega_invalida"] or not entrega_valida(e):
            return False
        try:
            datetime.fromisoformat(e.get("hora"))
        except (ValueError, TypeError):
            return False
    if (d["real"] is not True or d["recibidas"] is not None or d["espera"] is not None
            or d["confirmado"] is not False or d["fase"] not in (0, 1)
            or d["aviso"] not in ("", "VIS-01", "VIS-02", "VIS-03", "VIS-04")
            or d["presencia"] not in ("desconocida", "presente", "libre", "verificando")):
        return False
    c = d["cuentas"]
    if (not isinstance(c, list) or len(c) != 3
            or any(type(n) is not int or n < 0 for n in c)
            or type(d["ciclo"]) is not int or d["ciclo"] < 1
            or d["ciclo"] != sum(c) + 1 - d["fase"]
            or type(d["lecturas"]) is not int or not 0 <= d["lecturas"] <= LECTURAS):
        return False
    edad = d["edad"]
    if edad is None:
        if d["aviso"] != "VIS-01":
            return False
    elif type(edad) not in (int, float) or not 0 <= edad < math.inf:
        return False
    p = d["pieza"]
    if p is None:
        return not d["fase"] or bool(d["aviso"])
    return (d["fase"] == 1 and not d["aviso"] and isinstance(p, dict)
            and p.keys() == {"pieza", "tubos", "danado"}
            and isinstance(p["pieza"], str) and p["pieza"] in RECETAS
            and type(p["danado"]) is bool and type(p["tubos"]) is int
            and 0 <= p["tubos"] <= RECETAS[p["pieza"]][1])


class Cliente:
    """Mantiene el acceso a la red fuera del hilo de dibujo."""
    def __init__(self):
        self.datos = self.foto = (0, None)
        self.viendo = False
        self.fin = threading.Event()
        for imagen in (False, True):
            threading.Thread(target=self.consultar, args=(imagen,), daemon=True).start()

    def consultar(self, imagen):
        ruta = "8080/snapshot?topic=/image_recetas" if imagen else "8765/estado"
        cliente = build_opener(ProxyHandler({}))
        while not self.fin.is_set():
            if imagen and not self.viendo:
                self.fin.wait(0.2)
                continue
            inicio = time.monotonic()
            try:
                with cliente.open("http://127.0.0.1:" + ruta, timeout=1.2) as respuesta:
                    raw = respuesta.read(4000000 if imagen else 32768)
                if imagen:
                    self.foto = (inicio, raw)
                else:
                    estado = json.loads(raw)
                    if not estado_valido(estado):
                        raise ValueError()
                    self.datos = (inicio, estado)
            except (OSError, ValueError, EOFError, HTTPException, AttributeError):
                if imagen:
                    self.foto = (0, None)
                else:
                    self.datos = (0, None)
            self.fin.wait(0.32 if imagen else 0.2)

    def estado(self):
        instante, datos = self.datos
        demora = time.monotonic()-instante
        if not datos or demora > VIGENCIA:
            return desconectado()
        salida = dict(datos)
        if datos["edad"] is not None:
            salida["edad"] += demora
            if salida["edad"] > VIGENCIA:
                salida.update(aviso="VIS-01", presencia="desconocida", pieza=None, lecturas=0)
        return salida
