"""Pruebas de la HMI Qt sin acceder a la celda física."""
import os
import json
import sys
from pathlib import Path
import time
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt, QObject
from PySide6.QtWidgets import QApplication, QMessageBox

from ciclo_pi import Sesion, validar
from hmi_qt import Estacion
from proceso import desconectado, Registro, VIGENCIA
from conexion import Cliente, estado_valido


# Sustituye SSH por un intérprete local y el brazo por un objeto sin hardware.
PI_LOCAL = """
import sys
import ciclo_pi as pi
from unittest.mock import Mock
from types import SimpleNamespace
import time
class Grafo:
    activo = False
    def sondear(self):
        time.sleep(.01)
    def grafo(self):
        n = int(self.activo)
        return dict(articulaciones=True, vision=True, controlador=True, camara=True,
                    lectura_valida=True, rutinas=n, camaras_rutina=n,
                    ordenes=[["rutina_vision"]*n]*2)
grafo = Grafo()
def lanzar():
    assert not grafo.activo
    grafo.activo = True
    return Mock(poll=lambda: None)
pi.lanzar = lanzar
pi.detener_hijo = lambda hijo: None
# Los selectores de Windows solo admiten sockets. Leer una respuesta por reto.
class Lector:
    def register(self, *args): pass
    def close(self): pass
    def select(self, timeout):
        leer, pendiente[0] = pendiente[0], False
        return leer
pendiente = [False]
pi.selectors.DefaultSelector = Lector
def emitir(codigo, detalle=""):
    pendiente[0] = codigo == "PING"
    print("HMI1", codigo, detalle, flush=True)
pi.emitir = emitir
pi.os = SimpleNamespace(read=lambda fd, cantidad: sys.stdin.buffer.readline())
emitir("FIN", pi.supervisar(grafo))
"""


class PruebaSupervisor(unittest.TestCase):
    def test_orden_unica(self):
        s = Sesion()
        self.assertEqual(s.aceptar("START falso", 0), "fin")
        self.assertEqual(s.aceptar("START " + s.retar(0), 2), "fin")
        self.assertFalse(s.activa)
        self.assertEqual(s.aceptar("OK " + s.retar(3), 3.1), "seguir")
        self.assertFalse(s.activa)
        self.assertEqual(s.aceptar("START " + s.retar(4), 4.1), "inicio")
        self.assertEqual(s.aceptar("START " + s.retar(5), 5.1), "fin")
        self.assertEqual(s.aceptar("STOP", 6), "fin")

    def test_bloqueos(self):
        g = dict(articulaciones=True, vision=True, controlador=True, camara=True,
                 lectura_valida=True, rutinas=0, camaras_rutina=0, ordenes=[[], []])
        self.assertFalse(validar(g))
        for k in ("articulaciones", "vision", "controlador", "camara", "lectura_valida"):
            self.assertTrue(validar(dict(g, **{k:False})))
        for cambio in (dict(rutinas=1),dict(camaras_rutina=1),dict(ordenes=[[],["otro"]])):
            self.assertTrue(validar(dict(g, **cambio)))
        self.assertTrue(validar(dict(g, rutinas=2), True))


class PruebaQt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        for letra in ["arial", "arialbd", "segoeui", "seguisb", "segoeuib", "seguisym"]:
            ruta = Path("C:/Windows/Fonts") / (letra+".ttf")
            if ruta.exists():
                QFontDatabase.addApplicationFont(str(ruta))

    def setUp(self):
        patcher = patch("hmi_qt.Cliente")
        self.cliente = patcher.start().return_value
        self.addCleanup(patcher.stop)
        self.cliente.estado.return_value = desconectado()
        self.cliente.foto = (0, None)
        self.est = Estacion()
        self.est.timer.stop()
        self.w = self.est.ui
        self.w.show()
        self.w.activateWindow()
        self.app.processEvents()
        self.addCleanup(self.w.close)
        self.registro = Registro(":memory:")
        self.addCleanup(self.registro.db.close)

    def observar(self, veces=3):
        evento = dict(receta="R2", pieza="tee", tubos=3, requeridos=3,
                      danado=False, estado="aprobado")
        for _ in range(veces):
            self.registro.observar(json.dumps([evento]))
        self.cliente.estado.return_value = self.registro.estado()
        self.est.actualizar()

    def test_controles_de_operacion(self):
        for nombre in ("pie","escenario","pausa","caso0","caso1","caso2","infoCaso"):
            self.assertIsNone(self.w.findChild(QObject, nombre))
        for tecla in (Qt.Key_1, Qt.Key_2, Qt.Key_3, Qt.Key_Space):
            QTest.keyClick(self.w, tecla)
        self.assertIn("RED-01", self.w.alerta.text())
        self.assertEqual(self.w.historialVision.text(), "—")
        for i in (1,2,3,0):
            QTest.keyClick(self.w, Qt.Key(Qt.Key_F1+i))
            QTest.qWait(160)
            self.assertEqual(self.w.paginas.currentIndex(), i)
        self.w.verDiagnostico.click()
        self.assertEqual(self.w.paginas.currentIndex(), 3)

    def esperar(self, fase, segundos=6):
        fin = time.monotonic() + segundos
        while self.est.control.fase != fase and time.monotonic() < fin:
            QTest.qWait(25)
        self.assertEqual(self.est.control.fase, fase, self.est.control.error)

    def conectar_local(self):
        c = self.est.control
        self.assertFalse(self.w.iniciarAuto.isEnabled())
        self.observar()
        self.assertTrue(self.w.iniciarAuto.isEnabled())
        iniciar = c.ssh.start
        def limpiar():
            if c.fase != "libre":
                c.ssh.kill()
                c.ssh.waitForFinished(2000)
        self.addCleanup(limpiar)
        with patch.object(c.ssh, "start", side_effect=lambda *args:
                          iniciar(sys.executable, ["-u", "-X", "utf8", "-c", PI_LOCAL])) as mock:
            self.w.iniciarAuto.click()
            self.w.iniciarAuto.click()
            mock.assert_called_once()
            self.esperar("confirmar")
        self.assertFalse(c.enviado)
        self.assertEqual(c.dialogo.defaultButton().text(), "Cancelar")
        return c

    def test_cancelar_inicio(self):
        c = self.conectar_local()
        c.dialogo.defaultButton().click()
        self.esperar("libre")
        self.assertFalse(c.enviado)
        self.assertTrue(self.w.iniciarAuto.isEnabled())

    def test_confirmacion_vencida(self):
        c = self.conectar_local()
        c.limite = time.monotonic() - 1
        self.est.actualizar()
        self.esperar("libre")
        self.assertFalse(c.enviado)
        self.assertIsNone(c.dialogo)

    def autorizar_local(self):
        c = self.conectar_local()
        next(b for b in c.dialogo.buttons() if b.text() == "Iniciar automático").click()
        self.esperar("activo")
        self.assertFalse(self.w.iniciarAuto.isEnabled())
        self.assertTrue(c.enviado)
        return c

    def test_automatico(self):
        c = self.autorizar_local()
        self.w.detenerAuto.click()
        self.esperar("libre")
        self.assertEqual(c.fin, "Solicitud de fin recibida.")
        self.assertFalse(self.w.detenerAuto.isEnabled())

    def test_cancelar_por_desconexion(self):
        c = self.autorizar_local()
        self.cliente.estado.return_value = desconectado()
        self.est.actualizar()
        self.esperar("libre")
        self.assertFalse(self.w.iniciarAuto.isEnabled())
        self.assertTrue(c.fin)
        self.observar()
        self.assertEqual(c.fase, "libre")

    def test_cerrar_ventana(self):
        c = self.autorizar_local()
        self.w.close()
        self.assertTrue(self.w.isVisible())
        self.esperar("libre")
        QTest.qWait(60)
        self.assertFalse(self.w.isVisible())
        self.assertTrue(c.fin)

    def test_enlace_sin_confirmacion_de_fin(self):
        c = self.autorizar_local()
        c.ssh.kill()
        self.esperar("libre")
        self.assertFalse(c.fin)
        self.assertIn("Verificar brazo", self.w.modo.text())
        self.assertTrue(any("puede seguir" in aviso.text()
                            for aviso in self.w.findChildren(QMessageBox)))

    def test_conteo(self):
        self.observar(2)
        self.assertEqual(self.w.historialVision.text(), "0")
        self.observar(25)
        self.assertEqual(self.w.historialVision.text(), "1")
        self.assertEqual(self.w.escala0.accessibleDescription(), "100,0 %")
        self.assertEqual(self.w.pieza.text(), "Tee")
        self.assertEqual(self.w.ultimaCaja.text(),"Sin reporte")
        self.assertEqual(self.w.total.text(), "—")
        for _ in range(3):
            self.registro.observar("[]")
        self.observar()
        self.assertEqual(self.w.historialVision.text(), "2")

    def test_cajas_por_rutina(self):
        self.observar()
        e = {"ciclo":10,"receta":"R3","pieza":"codo","estado":"rechazado",
             "agarre":"guiado","destino":"caneca roja",
             "conteo":{"caneca verde":1,"caneca amarilla":2,"caneca roja":7}}
        def enviar():
            self.registro.observar_entrega(json.dumps(e))
            datos = self.registro.estado()
            self.assertTrue(estado_valido(datos))
            self.est.mostrar(datos)
        enviar()
        enviar()
        self.assertEqual(self.w.total.text(), "10")
        self.assertEqual(self.w.historialVision.text(), "1")
        self.assertEqual(self.w.ultimaCaja.text(), "Caja roja")
        self.assertEqual(self.w.cajaRoja.text(), "7")
        self.assertEqual(self.w.cajaVerde.text(), "1")
        self.assertEqual(self.w.cajaAmarilla.text(), "2")
        e["destino"] = "caneca verde"
        enviar()
        self.assertEqual(self.w.total.text(), "—")
        self.assertIn("DEP-01", self.w.alerta.text())
        e.update(estado="aprobado", ciclo=1, conteo={"caneca verde":1,"caneca amarilla":0,"caneca roja":0})
        enviar()
        self.assertEqual(self.w.total.text(), "1")
        self.assertEqual(self.w.cajaRoja.text(), "0")
        self.assertEqual(self.w.ultimaCaja.text(), "Caja verde")
        self.est.mostrar(desconectado())
        self.assertEqual(self.w.total.text(), "—")

    def test_observador_anterior(self):
        self.observar()
        d = self.registro.estado()
        del d["entrega"], d["entrega_invalida"]
        self.assertTrue(estado_valido(d))
        self.est.mostrar(d)
        self.assertIn("DEP-02", self.w.alerta.text())
        self.assertEqual(self.w.historialVision.text(), "1")
        self.assertEqual(self.w.total.text(), "—")

    def test_perdida_y_reconexion(self):
        self.observar()
        self.cliente.estado.return_value = self.registro.estado(self.registro.ultimo+VIGENCIA+1)
        self.est.actualizar()
        self.assertIn("VIS-01", self.w.alerta.text())
        self.assertEqual(self.w.pieza.text(), "—")
        self.assertEqual(self.w.historialVision.text(), "1")
        self.cliente.estado.return_value = desconectado()
        self.est.actualizar()
        self.assertEqual(self.w.historialVision.text(), "—")
        self.assertEqual(self.w.escala0.accessibleDescription(), "Sin lectura")
        self.observar()
        self.assertEqual(self.w.historialVision.text(), "1")
        self.assertEqual(self.w.franja.property("alarma"), "no")

    def test_camara(self):
        self.est.navegar(2)
        self.assertTrue(self.cliente.viendo)
        self.assertEqual(self.w.captura.text(), "Imagen no disponible")
        self.cliente.foto = (time.monotonic(), Path(__file__).with_name("disco.svg").read_bytes())
        self.est.actualizar()
        self.assertFalse(self.w.captura.pixmap().isNull())
        self.cliente.foto = (time.monotonic()-5, self.cliente.foto[1])
        self.est.actualizar()
        self.assertEqual(self.w.captura.text(), "Imagen no disponible")
        self.est.navegar(0)
        self.assertFalse(self.cliente.viendo)

    def test_resoluciones(self):
        for ancho, alto in ((960,620),(1280,800),(1600,900)):
            self.w.resize(ancho, alto)
            for i in range(4):
                self.est.navegar(i)
                self.app.processEvents()
                self.assertLessEqual(self.w.minimumSizeHint().width(), ancho)
                self.assertLessEqual(self.w.minimumSizeHint().height(), alto)
                self.assertFalse(self.w.grab().isNull())
            self.est.navegar(0)
            self.app.processEvents()
            for control, _ in self.est.plano:
                self.assertTrue(self.w.vistaResumen.rect().contains(control.geometry()), control.objectName())

    def test_rechazo_de_datos_invalidos(self):
        self.assertTrue(estado_valido(self.registro.estado()))
        self.observar()
        d = self.registro.estado()
        self.assertTrue(estado_valido(d))
        for cambio in ({"real":False},{"pieza":{}},{"cuentas":[1]},{"edad":-1},
                       {"edad":float("nan")},{"recibidas":5},{"confirmado":True}):
            self.assertFalse(estado_valido(dict(d,**cambio)))
        lector = Cliente.__new__(Cliente)
        lector.datos = time.monotonic()-4, d
        self.assertEqual(lector.estado(), desconectado())


if __name__ == "__main__":
    unittest.main()
