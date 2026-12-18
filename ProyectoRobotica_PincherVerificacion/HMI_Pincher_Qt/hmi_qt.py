"""HMI de la celda de PVC. El diseño se carga desde Qt Designer al iniciar."""
import argparse
import re
import sys
import time
from pathlib import Path

from PySide6.QtCore import QDir, QEvent, QObject, QPointF, Qt, QTime, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QPolygonF, QShortcut
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QApplication, QButtonGroup, QWidget, QLabel
from instrumentos import dibujar_escala

from conexion import AVISOS, Cliente
from control_qt import ControlCiclo
from proceso import DESTINOS, ESTADOS, LECTURAS, RECETAS, VIGENCIA, Pieza

BASE = Path(__file__).resolve().parent


def propiedad(widget, nombre, valor):
    """Actualizar selectores de la hoja de estilo del .ui al cambiar de estado."""
    if widget.property(nombre) != valor:
        widget.setProperty(nombre, valor)
        for control in [widget, *widget.findChildren(QObject)]:
            if control.isWidgetType():
                control.style().unpolish(control)
                control.style().polish(control)
                control.update()


def esquema(pieza, lado):
    """El esquema describe los tubos, sin pretender localizar los daños."""
    imagen = QPixmap(lado, lado)
    imagen.fill(Qt.transparent)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.Antialiasing)
    pintor.scale(lado / 200, lado / 200)
    pintor.setPen(QPen(QColor("#171717"), 1.8))
    pintor.setBrush(QColor("white"))
    pintor.drawEllipse(2, 2, 196, 196)
    if pieza is None:
        pintor.setPen(QColor("#202020"))
        fuente = pintor.font()
        fuente.setPixelSize(17)
        pintor.setFont(fuente)
        pintor.drawText(0, 0, 200, 200, Qt.AlignCenter, "Sin captura")
    else:
        bocas = {"union": [180, 0], "tee": [180, 0, 90], "codo": [180, 90]}
        lados = bocas[pieza.pieza]
        pintor.translate(126 if pieza.pieza == "codo" else 100,
                         100 if pieza.pieza == "union" else 78)

        def trazo(angulo, inicio, fin, grosor, color):
            pintor.save()
            pintor.rotate(angulo)
            pintor.setPen(QPen(QColor(color), grosor, Qt.SolidLine, Qt.FlatCap))
            pintor.drawLine(inicio, 0, fin, 0)
            pintor.restore()

        for giro in lados[:pieza.tubos]:
            trazo(giro, 36, 82, 22, "#171717")
        for grosor, color in [(32, "#181818"), (28, "#e4e4e4")]:
            for giro in lados:
                trazo(giro, -grosor // 2, 40, grosor, color)
        for giro in lados:
            trazo(giro, 22, 46, 38, "#181818")
            trazo(giro, 24, 44, 34, "#f2f2f2")
        if pieza.danado:
            pintor.setPen(QPen(QColor("#171717"), 4))
            pintor.drawPolyline(QPolygonF([QPointF(x,y) for x,y in
                                          [(-10,-13), (0,0), (-5,2), (6,15)]]))
    pintor.end()
    return imagen


class Estacion(QObject):
    def __init__(self):
        super().__init__()
        loader = QUiLoader()
        loader.setWorkingDirectory(QDir(str(BASE)))
        self.ui = w = loader.load(str(BASE / "CeldaPVC.ui"))
        self.estilo = w.styleSheet()
        self.escala_fuente = None
        self.instrumentos = {}
        # Posiciones editables en Designer, relativas al lienzo de 1240 × 540.
        self.plano = [(obj, obj.geometry()) for obj in w.vistaResumen.findChildren(
            QWidget, options=Qt.FindDirectChildrenOnly)]
        w.vistaResumen.installEventFilter(self)
        for obj, _ in self.plano:
            if isinstance(obj, QLabel) and obj.pixmap() and not obj.pixmap().isNull():
                obj.setScaledContents(True)
        self.red = Cliente()
        self.control = ControlCiclo(w, self.red.estado)
        self.imagenes = {}
        self.ultima_foto = None
        self.foto = QPixmap()
        self.navegacion = QButtonGroup(self)
        for i in range(4):
            boton = getattr(w, f"nav{i}")
            self.navegacion.addButton(boton, i)
            boton.setShortcut(f"F{i+1}")
        self.navegacion.idClicked.connect(self.navegar)
        w.verDiagnostico.clicked.connect(lambda: self.navegar(3))
        w.franja.installEventFilter(self)
        w.franja.setCursor(Qt.PointingHandCursor)
        w.installEventFilter(self)
        QShortcut("Esc", w, activated=w.close)
        w.setWindowTitle(w.windowTitle()+"   •   Pincher X100")
        pantalla = w.screen().availableGeometry()
        w.resize(min(w.width(), pantalla.width()-40), min(w.height(), pantalla.height()-65))
        self.adaptar()
        self.navegar(0)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.actualizar)
        self.timer.start(125)

    def eventFilter(self, objeto, evento):
        if objeto is self.ui:
            if evento.type() == QEvent.Resize:
                self.adaptar()
            elif evento.type() == QEvent.Close:
                if self.control.aplazar_cierre():
                    evento.ignore()
                    return True
                if self.red:
                    self.red.fin.set()
                if hasattr(self, "timer"):
                    self.timer.stop()
        elif objeto is self.ui.vistaResumen and evento.type() == QEvent.Resize:
            self.ajustar_plano()
        elif objeto is self.ui.franja and evento.type() == QEvent.MouseButtonRelease:
            if evento.button() == Qt.LeftButton:
                self.navegar(3)
        return False

    def ajustar_plano(self):
        pagina = self.ui.vistaResumen
        ancho, alto = pagina.width(), pagina.height()
        factor = min(ancho / 1240, alto / 540)
        dx = (ancho - 1240*factor)/2
        dy = (alto - 540*factor)/2
        for obj, rect in self.plano:
            obj.setGeometry(round(dx+rect.x()*factor), round(dy+rect.y()*factor),
                            round(rect.width()*factor), round(rect.height()*factor))

    def adaptar(self):
        w = self.ui
        factor = min(w.width()/1280, w.height()/800)
        escala = round(max(0.78, min(factor, 1.35)), 2)
        if self.escala_fuente != escala:
            self.escala_fuente = escala
            estilo = re.sub(r"(\d+)px(?= \"Arial\"|;)", lambda m:
                            str(round(int(m[1])*escala))+"px" if int(m[1])>=15 else m[0],
                            self.estilo)
            w.setStyleSheet(estilo)
            w.layoutZona.setSpacing(4 if escala<0.95 else 8)
        self.ajustar_plano()

    def navegar(self, indice):
        self.ui.paginas.setCurrentIndex(indice)
        self.navegacion.button(indice).setChecked(True)
        self.red.viendo = indice == 2
        self.actualizar()

    def actualizar(self):
        self.mostrar(self.red.estado())

    def mostrar(self, d):
        w = self.ui
        aviso, fase = d["aviso"], d["fase"]
        p = Pieza(**d["pieza"]) if d["pieza"] else None
        incidencia = ("DEP-02" if "entrega" not in d else
                      "DEP-01" if d["entrega_invalida"] else "")
        aviso = aviso or incidencia
        self.control.actualizar(d)
        w.hora.setText(QTime.currentTime().toString("HH:mm:ss"))
        propiedad(w.franja, "alarma", "si" if aviso else "no")
        w.simbolo.setText("!" if aviso else "✓")
        w.alerta.setText(aviso+"   "+AVISOS[aviso][0] if aviso else "Sin alarmas activas")
        w.detalle.setText(AVISOS[aviso][1] if aviso else "Visión disponible   /   "+("Depósito reportado" if d.get("entrega") else "Esperando reporte de la rutina"))
        w.ciclo.setText("INSPECCIÓN  "+(f'{d["ciclo"]:04d}' if d["ciclo"] else "—"))
        if aviso:
            titulo = AVISOS[aviso][0]
        elif fase:
            titulo = "Inspección registrada"
        else:
            titulo = {"libre":"Esperando pieza", "verificando":"Verificando disco libre"}.get(
                d["presencia"], "Identificando pieza")
        w.fase.setText(titulo)
        propiedad(w.simbolo, "alarma", "si" if aviso else "no")
        self.transferencia(d)
        self.vision(d,p)
        self.diagnostico(d, aviso)
        self.resumen(d,p)

    def dibujar(self, destino, p):
        lado = 360 if destino is self.ui.piezaGrafica else max(50, min(destino.width(), destino.height())-16)
        clave = (lado, p)
        if self.imagenes.get(destino) != clave:
            destino.setPixmap(esquema(p, lado))
            self.imagenes[destino] = clave

    def resumen(self, d, p):
        w = self.ui
        self.dibujar(w.piezaGrafica, p)
        w.resultado.setText(ESTADOS[p.resultado] if p else "Sin datos" if d["aviso"] else
                            "En espera" if d["presencia"]=="libre" else "Evaluando…")
        w.receta.setText(RECETAS[p.pieza][0] if p else "—")
        w.pieza.setText(RECETAS[p.pieza][2] if p else "—")
        w.tubos.setText(f"{p.tubos} de {RECETAS[p.pieza][1]}" if p else "—")
        w.dano.setText(("Sí" if p.danado else "No") if p else "—")
        c = d["cuentas"]
        total = sum(c) if c else None
        w.historialVision.setText(str(total) if c else "—")
        e = d.get("entrega")
        w.total.setText(w.totalCajas.text())
        w.horaDeposito.setText(e["hora"][11:19] if e else "—")
        for i, destino in enumerate(DESTINOS.values()):
            getattr(w, f"cuenta{i}").setText(str(e["conteo"][destino]) if e else "—")
        a = d["aviso"]
        w.estadoCamara.setText({"RED-01":"SIN ENLACE","VIS-01":"SIN DATOS",
                                "VIS-02":"VARIAS PIEZAS","VIS-03":"DATO INVÁLIDO",
                                "VIS-04":"REVISAR LECTURA"}.get(a,"OPERATIVA"))
        w.estadoDisco.setText("Vista del ciclo" if p else d["presencia"].capitalize())
        w.medidaLecturas.setText(w.lecturas.text())
        w.estadoBrazo.setText("Último reporte" if e else "Sin reporte")
        w.ultimaCaja.setText(w.ultimo.text() if e else "Sin reporte")
        w.fin.setText(w.registro.text())
        w.resultadoDeposito.setText(w.estadoDeposito.text())
        w.referencias.setText(a)
        w.deposito.setText(w.pincher.text())
        valores = [100*n/total if total else None for n in (c or [0,0,0])]
        valores.extend((d["edad"], d["lecturas"] if not a else None))
        for i, val in enumerate(valores):
            alarma = i == 3 and a in ("VIS-01", "RED-01")
            clave = (None if val is None else round(val, 2), alarma)
            if self.instrumentos.get(i) != clave:
                dibujar_escala(getattr(w, f"escala{i}"), i, val, alarma)
                self.instrumentos[i] = clave

    def transferencia(self, d):
        w = self.ui
        e = d.get("entrega")
        w.registro.setText(f'{e["ciclo"]:04d}' if e else "—")
        w.pincher.setText(f'{e["receta"]} · {RECETAS[e["pieza"]][2]}' if e else "—")
        w.estadoDeposito.setText(e["estado"].capitalize() if e else "—")
        w.ultimo.setText(e["destino"].replace("caneca ", "Caja ") if e else "—")
        w.origen.setText(e["hora"][:19].replace("T","  ") if e else "—")
        for widget, destino in zip((w.cajaVerde,w.cajaAmarilla,w.cajaRoja), DESTINOS.values()):
            widget.setText(str(e["conteo"][destino]) if e else "—")
        w.totalCajas.setText(str(sum(e["conteo"].values())) if e else "—")

    def vision(self, d, p):
        w = self.ui
        edad = d["edad"]
        w.presencia.setText(d["presencia"].capitalize())
        w.lecturas.setText(f'{d["lecturas"]} de {LECTURAS}' if edad is not None and edad<=VIGENCIA else "—")
        w.verPieza.setText(RECETAS[p.pieza][2] if p else "—")
        w.clasificacion.setText(ESTADOS[p.resultado] if p else "—")
        w.edad.setText(f"{edad:.1f} s".replace(".",",") if edad is not None else "—")
        if w.paginas.currentIndex() != 2:
            return
        hora, raw = self.red.foto
        if self.ultima_foto != hora:
            self.ultima_foto = hora
            self.foto = QPixmap()
            if raw:
                self.foto.loadFromData(raw)
        if not self.foto.isNull() and time.monotonic()-hora < VIGENCIA:
            w.captura.setPixmap(self.foto.scaled(w.captura.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            w.piecaptura.setText("Última imagen recibida   /   Canal independiente de la inspección")
        else:
            w.captura.setText("Imagen no disponible")
            w.piecaptura.setText("Revisar web_video_server y el puerto 8080")

    def diagnostico(self, d, a):
        w = self.ui
        w.enlace.setText("Sin conexión" if a=="RED-01" else "Disponible")
        w.topico.setText("Sin datos" if a in ("VIS-01","RED-01") else
                         "Inválido" if a=="VIS-03" else "Disponible")
        w.senal.setText("Sin conexión" if a=="RED-01" else "Actualizar observador" if "entrega" not in d
                        else "Inválido" if d["entrega_invalida"] else "Recibido" if d["entrega"] else "Sin reporte")
        w.historial.setText("No disponible" if a=="RED-01" else "SQLite en la Pi")
        propiedad(w.condicion, "alarma", "si" if a else "no")
        w.condicion.setText(a+"   "+AVISOS[a][0] if a else "Sin incidencias")
        w.instruccion.setText(AVISOS[a][2] if a else
            "Los depósitos corresponden al último acumulado enviado por el Pincher tras volver a HOME. Las cajas representan la banda del ABB. La rutina no verifica la presencia física en las cajas.")


def main():
    parser = argparse.ArgumentParser(description="Supervisión de PVC en Qt")
    # Se conserva la compatibilidad con el iniciador de versiones anteriores.
    parser.add_argument("--real", action="store_true", help=argparse.SUPPRESS)
    parser.parse_args()
    app = QApplication([sys.argv[0]])
    estacion = Estacion()
    estacion.ui.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
