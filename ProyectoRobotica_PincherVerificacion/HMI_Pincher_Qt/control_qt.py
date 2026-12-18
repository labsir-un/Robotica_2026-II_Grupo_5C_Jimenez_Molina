"""Control del proceso automático por una sesión SSH independiente del observador."""
import re
import time
from PySide6.QtCore import QObject, QProcess, QTimer, Qt
from PySide6.QtWidgets import QMessageBox
from proceso import VIGENCIA

DESTINO = "pincher@192.168.1.6"
ARGUMENTOS = ["-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
              "-o", "ConnectTimeout=6", "-o", "ServerAliveInterval=2",
              "-o", "ServerAliveCountMax=2", "-o", "ClearAllForwardings=yes",
              "-o", "ForwardAgent=no", "-o", "ControlPath=none",
              DESTINO, "bash ~/hmi_pincher/ciclo_ros.sh"]


def vigente(d):
    return (d["edad"] is not None and 0 <= d["edad"] <= VIGENCIA
            and d["aviso"] not in ("RED-01", "VIS-01", "VIS-03"))


def disponible(d):
    return vigente(d) and not d["aviso"] and "entrega" in d and not d["entrega_invalida"]


class ControlCiclo(QObject):
    def __init__(self, ventana, datos):
        super().__init__(ventana)
        self.w = ventana
        self.datos = datos
        self.ssh = QProcess(self)
        self.ssh.readyReadStandardOutput.connect(self.leer)
        self.ssh.readyReadStandardError.connect(self.error_ssh)
        self.ssh.errorOccurred.connect(self.fallo)
        self.ssh.finished.connect(self.finalizar)
        self.w.iniciarAuto.clicked.connect(self.iniciar)
        self.w.detenerAuto.clicked.connect(self.detener)
        self.dialogo = None
        self.cerrar = False
        self.cambiar("libre", "Supervisión")

    def cambiar(self, fase, texto):
        self.fase = fase
        self.w.modo.setText("PINCHER   /   " + texto)
        self.w.iniciarAuto.setEnabled(fase == "libre" and disponible(self.datos()))
        self.w.detenerAuto.setEnabled(fase not in ("libre", "fin", "deteniendo"))

    def iniciar(self):
        if self.fase != "libre" or not disponible(self.datos()):
            return
        self.enviado = False
        self.fin = self.error = self.motivo = ""
        self.limite = self.silencio = time.monotonic() + 14
        self.cambiar("conectando", "Verificando en la Pi…")
        self.ssh.start("ssh", ARGUMENTOS)

    def confirmar(self):
        self.limite = time.monotonic() + 20
        self.cambiar("confirmar", "Pendiente de inicio")
        caja = self.dialogo = QMessageBox(self.w)
        caja.setWindowTitle("Pincher X100  |  " + DESTINO)
        caja.setIcon(QMessageBox.Warning)
        caja.setText("¿Iniciar el ciclo automático del Pincher?")
        caja.setInformativeText(
            "El brazo irá a HOME de inmediato y seguirá tomando piezas del disco.\n\n"
            "Confirma desde la celda, con la zona despejada, las protecciones "
            "operativas y la parada física accesible. Detener rutina puede dejar "
            "que termine un movimiento ya enviado.\n\nLa solicitud vence en 20 segundos.")
        inicio = caja.addButton("Iniciar automático", QMessageBox.AcceptRole)
        cancelar = caja.addButton("Cancelar", QMessageBox.RejectRole)
        caja.setDefaultButton(cancelar)
        caja.setEscapeButton(cancelar)

        def respuesta(_):
            if self.dialogo is not caja:
                return
            self.dialogo = None
            if (caja.clickedButton() is inicio and self.fase == "confirmar"
                    and time.monotonic() < min(self.limite, self.silencio)
                    and disponible(self.datos())):
                self.limite = time.monotonic() + 1.5
                self.cambiar("autorizado", "Solicitando inicio…")
            else:
                self.detener()

        caja.finished.connect(respuesta)
        caja.setAttribute(Qt.WA_DeleteOnClose)
        caja.open()

    def cancelar_dialogo(self):
        if self.dialogo:
            caja, self.dialogo = self.dialogo, None
            caja.reject()

    def detener(self, motivo=""):
        if self.fase in ("libre", "fin", "deteniendo"):
            return
        self.motivo = motivo
        self.limite = time.monotonic() + 4
        self.cambiar("deteniendo", "Finalizando…")
        self.cancelar_dialogo()
        if self.ssh.state() == QProcess.Running:
            self.ssh.write(b"STOP\n")
            self.ssh.closeWriteChannel()
        else:
            self.ssh.kill()

    def actualizar(self, d):
        if self.fase == "libre":
            listo = disponible(d)
            self.w.iniciarAuto.setEnabled(listo)
            self.w.iniciarAuto.setToolTip("Comprobar la Raspberry antes de confirmar el arranque."
                                        if listo else "Revisar conexión y avisos en F4.")
            return
        ahora = time.monotonic()
        if self.fase in ("fin", "deteniendo"):
            if ahora >= self.limite:
                self.ssh.kill()
        elif ahora >= min(self.limite, self.silencio):
            self.detener("Tiempo de espera agotado.")
        elif not vigente(d) or (not self.enviado and not disponible(d)):
            self.detener("Se perdió la supervisión o hay datos inválidos.")

    def leer(self):
        while self.ssh.canReadLine():
            linea = bytes(self.ssh.readLine()).decode("utf8", "replace").strip()
            if not linea.startswith("HMI1 ") or self.fase in ("libre", "fin"):
                continue
            codigo, _, dato = linea[5:].partition(" ")
            if codigo == "FIN":
                self.fin = dato or "Sesión finalizada."
                self.limite = time.monotonic() + 3
                self.cambiar("fin", "Sesión finalizada")
                self.cancelar_dialogo()
                continue
            self.actualizar(self.datos())
            if self.fase == "deteniendo":
                continue
            ahora = time.monotonic()
            if codigo == "PING" and re.fullmatch("[0-9a-f]{24}", dato):
                self.silencio = ahora + 2.2
                orden = "OK"
                if self.fase == "autorizado":
                    self.enviado = True
                    self.limite = ahora + 13
                    self.cambiar("iniciando", "Iniciando rutina…")
                    orden = "START"
                self.ssh.write(f"{orden} {dato}\n".encode("ascii"))
            elif codigo == "LISTO" and self.fase == "conectando":
                self.confirmar()
            elif codigo == "ACTIVO" and self.fase in ("iniciando", "activo"):
                self.limite = ahora + 3
                self.cambiar("activo", "Automático en ejecución")
            elif codigo != "INICIANDO" or self.fase != "iniciando":
                self.detener("Respuesta del supervisor no reconocida.")

    def error_ssh(self):
        self.error = (self.error + bytes(self.ssh.readAllStandardError()).decode(
            "utf8", "replace"))[-1200:]

    def fallo(self, error):
        if error == QProcess.FailedToStart:
            self.error = "No se pudo abrir OpenSSH en el PC."
            self.finalizar()

    def finalizar(self):
        if self.fase == "libre":
            return
        self.leer()
        self.error_ssh()
        self.cancelar_dialogo()
        incierto = self.enviado and not self.fin
        aviso = self.motivo
        if incierto:
            aviso = ("No se confirmó el fin de la rutina. El brazo puede seguir en movimiento. "
                     "Verifica la celda y el proceso en la Raspberry antes de reiniciar.")
        elif self.fin and self.fin != "Solicitud de fin recibida.":
            aviso = self.fin
        elif not self.fin and self.fase != "deteniendo":
            aviso = "No se pudo verificar la Pi. Revisa la clave SSH y la instalación de ciclo_ros.sh."
        texto = "Verificar brazo" if incierto else "Fin de rutina" if self.enviado else "Supervisión"
        self.cambiar("libre", texto)
        if aviso:
            self.cerrar = False
            caja = QMessageBox(QMessageBox.Warning, "Control del Pincher", aviso,
                               QMessageBox.Ok, self.w)
            caja.setTextFormat(Qt.PlainText)
            if self.error:
                caja.setDetailedText(self.error)
            caja.setAttribute(Qt.WA_DeleteOnClose)
            caja.open()
        elif self.cerrar:
            self.cerrar = False
            QTimer.singleShot(0, self.w.close)

    def aplazar_cierre(self):
        if self.fase == "libre":
            return False
        self.cerrar = True
        self.detener()
        return True
