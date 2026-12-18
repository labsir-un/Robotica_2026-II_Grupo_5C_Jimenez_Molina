"""Modelo compartido. No contiene órdenes para robots ni depende de Pygame."""
from dataclasses import dataclass, asdict
import json
import sqlite3
import time
from datetime import datetime

RECETAS = {"union": ("R1", 2, "Unión"), "tee": ("R2", 3, "Tee"), "codo": ("R3", 2, "Codo")}
ESTADOS = ("Aprobado", "Reproceso", "Rechazado")
VIGENCIA = 2.0
LECTURAS = 3
DESTINOS = {"aprobado": "caneca verde", "reproceso": "caneca amarilla", "rechazado": "caneca roja"}


def entrega_valida(evento):
    """Validar el resumen acumulado que publica rutina_vision al volver a HOME."""
    if not isinstance(evento, dict):
        return False
    pieza, estado = evento.get("pieza"), evento.get("estado")
    ciclo, conteo = evento.get("ciclo"), evento.get("conteo")
    if (not isinstance(pieza, str) or pieza not in RECETAS
            or evento.get("receta") != RECETAS[pieza][0]
            or not isinstance(estado, str) or estado not in DESTINOS
            or evento.get("destino") != DESTINOS[estado]
            or not isinstance(evento.get("agarre"), str)
            or type(ciclo) is not int or ciclo < 1 or not isinstance(conteo, dict)
            or set(conteo) != set(DESTINOS.values())
            or any(type(n) is not int or n < 0 for n in conteo.values())):
        return False
    return sum(conteo.values()) == ciclo and conteo[DESTINOS[estado]] > 0


@dataclass(frozen=True)
class Pieza:
    pieza: str
    tubos: int
    danado: bool

    @property
    def resultado(self):
        if self.danado or not self.tubos:
            return 2
        return int(self.tubos < RECETAS[self.pieza][1])

    @classmethod
    def desde_ros(cls, valor):
        p = cls(valor["pieza"], valor["tubos"], valor["danado"])
        receta, total, _ = RECETAS[p.pieza]
        if (type(p.tubos) is not int or not 0 <= p.tubos <= total
                or type(p.danado) is not bool or valor["receta"] != receta
                or valor["requeridos"] != total
                or valor["estado"] != ESTADOS[p.resultado].lower()):
            raise ValueError("Resultado incompatible")
        return p


def desconectado():
    return dict(real=True, ciclo=None, fase=0, pieza=None, cuentas=None, recibidas=None,
                confirmado=False, aviso="RED-01", espera=None, lecturas=0, edad=None,
                presencia="desconocida", entrega=None, entrega_invalida=False)


class Registro:
    """Un único escritor en la Pi. La última fila abierta bloquea nuevos registros."""
    def __init__(self, ruta):
        self.db = sqlite3.connect(ruta)
        self.db.execute("""CREATE TABLE IF NOT EXISTS inspeccion(
            ciclo INTEGER PRIMARY KEY, fecha TEXT DEFAULT CURRENT_TIMESTAMP,
            datos TEXT NOT NULL, clase INTEGER NOT NULL, retirada INTEGER DEFAULT 0)""")
        self.cuentas = [0, 0, 0]
        for i, cantidad in self.db.execute("SELECT clase,COUNT(*) FROM inspeccion GROUP BY clase"):
            self.cuentas[i] = cantidad
        fila = self.db.execute("SELECT datos FROM inspeccion WHERE retirada=0 ORDER BY ciclo DESC LIMIT 1").fetchone()
        self.abierta = Pieza(**json.loads(fila[0])) if fila else None
        self.ultimo = None
        self.entrega = None
        self.entrega_invalida = False
        self.aviso = ""
        self.presencia = "desconocida"
        self.reiniciar()

    def reiniciar(self):
        self.candidata = None
        self.lecturas = self.vacias = 0

    def observar_entrega(self, texto):
        # Cada mensaje contiene los totales de su ejecución. Nunca sumar mensajes.
        try:
            evento = json.loads(texto)
        except (TypeError, ValueError):
            evento = None
        self.entrega_invalida = not entrega_valida(evento)
        if self.entrega_invalida:
            self.entrega = None
            return
        self.entrega = {k: evento[k] for k in
                        ("ciclo", "receta", "pieza", "estado", "destino", "conteo", "agarre")}
        self.entrega["hora"] = datetime.now().astimezone().isoformat(timespec="seconds")

    def observar(self, texto, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        if self.ultimo is None or ahora - self.ultimo > VIGENCIA:
            self.reiniciar()
        self.ultimo = ahora
        self.aviso = ""
        try:
            lista = json.loads(texto)
            if not isinstance(lista, list):
                raise ValueError()
            if len(lista) > 1:
                self.aviso = "VIS-02"
                raise ValueError()
            p = Pieza.desde_ros(lista[0]) if lista else None
        except (KeyError, TypeError, ValueError, IndexError):
            self.aviso = self.aviso or "VIS-03"
            self.presencia = "desconocida"
            self.reiniciar()
            return
        if p is None:
            self.candidata = None
            self.lecturas = 0
            self.vacias += 1
            self.presencia = "libre" if self.vacias >= LECTURAS else "verificando"
            if self.abierta and self.vacias >= LECTURAS:
                with self.db:
                    self.db.execute("UPDATE inspeccion SET retirada=1 WHERE retirada=0")
                self.abierta = None
            return
        self.presencia = "presente"
        self.vacias = 0
        self.lecturas = min(LECTURAS, self.lecturas+1 if p == self.candidata else 1)
        self.candidata = p
        if self.lecturas == LECTURAS and not self.abierta:
            with self.db:
                self.db.execute("INSERT INTO inspeccion(datos, clase) VALUES(?,?)",
                                (json.dumps(asdict(p)), p.resultado))
            self.cuentas[p.resultado] += 1
            self.abierta = p
        if self.abierta and p != self.abierta:
            self.aviso = "VIS-04"

    def estado(self, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        edad = None if self.ultimo is None else ahora-self.ultimo
        vencido = edad is None or edad > VIGENCIA
        aviso = "VIS-01" if vencido else self.aviso
        datos = desconectado()
        datos.update(entrega=self.entrega, entrega_invalida=self.entrega_invalida,
                     cuentas=self.cuentas.copy(), ciclo=sum(self.cuentas)+int(not self.abierta),
                     aviso=aviso, edad=edad, fase=int(bool(self.abierta)),
                     lecturas=0 if vencido else self.lecturas,
                     presencia="desconocida" if vencido else self.presencia,
                     pieza=asdict(self.abierta) if self.abierta and not aviso else None)
        return datos
