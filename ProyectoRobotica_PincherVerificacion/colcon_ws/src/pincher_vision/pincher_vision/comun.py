"""Piezas compartidas: configuración, calibración, visión e IK."""

from __future__ import annotations

import json
import math
import os
import threading
import time
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import cv2
import numpy as np
import yaml
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from std_msgs.msg import String

from pincher_lab5.kinematics import forward_kinematics, inverse_kinematics, select_closest
from pincher_lab5.lab_config import SafetyError


# ----------------------------------------------------------------------------
# Configuración y calibración
# ----------------------------------------------------------------------------
def ruta_config(ruta: Optional[str] = None) -> str:
    """rutina.yaml: argumento > PINCHER_RUTINA_CONFIG > el instalado en el paquete."""
    if ruta:
        return os.path.expanduser(ruta)
    env = os.environ.get('PINCHER_RUTINA_CONFIG', '')
    if env:
        return os.path.expanduser(env)
    try:
        from ament_index_python.packages import get_package_share_directory
        return os.path.join(get_package_share_directory('pincher_vision'), 'config', 'rutina.yaml')
    except Exception:  # noqa: BLE001
        return str(Path(__file__).resolve().parents[1] / 'config' / 'rutina.yaml')


def cargar_config(ruta: Optional[str] = None) -> dict:
    ruta = ruta_config(ruta)
    with open(ruta, 'r', encoding='utf-8') as fh:
        cfg = yaml.safe_load(fh)
    cfg['_ruta'] = ruta
    return cfg


def ruta_calibracion(cfg: dict) -> Path:
    return Path(os.path.expanduser(cfg['camara']['calibracion']))


def cargar_calibracion(cfg: dict) -> np.ndarray:
    ruta = ruta_calibracion(cfg)
    if not ruta.exists():
        raise RuntimeError(f'No existe {ruta}. Primero calibre la cámara con: '
                           'ros2 run pincher_vision calibrar_camara')
    data = yaml.safe_load(ruta.read_text(encoding='utf-8'))
    return np.array(data['H'], dtype=np.float64)


def pixel_a_robot(H, punto_px: Sequence[float]) -> Tuple[float, float]:
    p = cv2.perspectiveTransform(np.array([[punto_px]], dtype=np.float64),
                                 np.asarray(H, dtype=np.float64))
    return float(p[0, 0, 0]), float(p[0, 0, 1])


def cargar_poses(ruta: str) -> dict:
    """Poses enseñadas con act13_ensenanza: {nombre: q [°]}."""
    ruta = Path(os.path.expanduser(ruta))
    if not ruta.exists():
        return {}
    data = yaml.safe_load(ruta.read_text(encoding='utf-8')) or {}
    return {p['name']: [float(v) for v in p['q_deg']] for p in data.get('poses', [])}


# ----------------------------------------------------------------------------
# Visión: nodo aparte (con su propio hilo) que escucha el evaluador y la cámara
# ----------------------------------------------------------------------------
class Vision(Node):
    def __init__(self, con_imagen: bool = False, nombre: str = 'pincher_vision'):
        super().__init__(nombre)
        self._lock = threading.Lock()
        self._estados: List[Tuple[float, list]] = []
        self._frame = None
        self.create_subscription(String, '/estado_piezas', self._estado_cb, 10)
        if con_imagen:
            from cv_bridge import CvBridge
            from sensor_msgs.msg import Image
            self._bridge = CvBridge()
            self.create_subscription(Image, '/image_raw', self._img_cb, 1)
            self.pub_img = self.create_publisher(Image, '/calibracion/imagen', 1)
        self._exe = SingleThreadedExecutor()
        self._exe.add_node(self)
        threading.Thread(target=self._exe.spin, daemon=True).start()

    def _estado_cb(self, msg: String) -> None:
        try:
            data = json.loads(msg.data)
        except ValueError:
            return
        with self._lock:
            self._estados.append((time.monotonic(), data))
            self._estados = self._estados[-50:]

    def _img_cb(self, msg) -> None:
        img = self._bridge.imgmsg_to_cv2(msg, 'bgr8')
        with self._lock:
            self._frame = img

    def frame(self, timeout: float = 3.0):
        t_end = time.monotonic() + timeout
        while time.monotonic() < t_end:
            with self._lock:
                if self._frame is not None:
                    return self._frame.copy()
            time.sleep(0.05)
        return None

    def publicar_imagen(self, img) -> None:
        self.pub_img.publish(self._bridge.cv2_to_imgmsg(img, 'bgr8'))

    def leer_estados(self, segundos: float) -> List[list]:
        """Mensajes de /estado_piezas que llegan durante 'segundos' (desde ahora)."""
        t0 = time.monotonic()
        time.sleep(segundos)
        with self._lock:
            return [d for t, d in self._estados if t >= t0]

    def cerrar(self) -> None:
        self._exe.shutdown()
        self.destroy_node()


# ----------------------------------------------------------------------------
# Disco blanco y marcador negro (calibración)
# ----------------------------------------------------------------------------
def detectar_disco(img, v_min: int = 150, s_max: int = 140):
    """Círculo (x, y, r) del disco blanco o None."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 2] > v_min) & (hsv[..., 1] < s_max)).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    mejor, puntaje = None, 0.0
    for c in cs:
        a = cv2.contourArea(c)
        if a < 3000:
            continue
        (x, y), r = cv2.minEnclosingCircle(c)
        circ = a / (math.pi * r * r)
        if circ > 0.6 and a * circ > puntaje:
            mejor, puntaje = (x, y, r), a * circ
    return mejor


def detectar_marcador(img, v_disco: int = 150, v_marcador: int = 80):
    """Centro (u, v) en píxeles del marcador oscuro sobre el disco.

    Ignora lo que toca el borde del disco (por ejemplo la base del robot) y
    avisa si ve más de un marcador.
    """
    disco = detectar_disco(img, v_disco)
    if disco is None:
        return None, 'No encuentro el disco blanco en la imagen.'
    x, y, r = disco
    v = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 2]
    mask = np.zeros(img.shape[:2], np.uint8)
    cv2.circle(mask, (int(x), int(y)), int(r * 0.97), 255, -1)
    oscuro = ((v < v_marcador) & (mask > 0)).astype(np.uint8) * 255
    oscuro = cv2.morphologyEx(oscuro, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    cs, _ = cv2.findContours(oscuro, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    area_min = (r * 0.06) ** 2            # descarta puntitos (ruido, rayas)
    buenos = []
    for c in cs:
        if cv2.contourArea(c) < area_min:
            continue
        d = np.hypot(c[:, 0, 0] - x, c[:, 0, 1] - y)
        if d.max() > r * 0.90:            # toca el borde: es algo que entra desde afuera
            continue
        buenos.append(c)
    if not buenos:
        return None, 'No veo ningún marcador sobre el disco (lo que toca el borde no cuenta).'
    if len(buenos) > 1:
        return None, f'Veo {len(buenos)} marcadores: deje UNA sola tapa sobre el disco.'
    mo = cv2.moments(buenos[0])
    return (mo['m10'] / mo['m00'], mo['m01'] / mo['m00']), f'área {cv2.contourArea(buenos[0]):.0f} px'


# ----------------------------------------------------------------------------
# Cinemática con límites
# ----------------------------------------------------------------------------
def resolver_ik(cfg_lab, x_mm: float, y_mm: float, z_mm: float, phis: Sequence[float],
                pinza: float, q_ref: Sequence[float], solo_frente: bool = True):
    """q (5 valores, grados) y phi usado para llevar el TCP a (x, y, z). SafetyError si no hay."""
    motivo = ''
    for phi in phis:
        sols, msg = inverse_kinematics(x_mm / 1000, y_mm / 1000, z_mm / 1000, math.radians(phi),
                                       cfg_lab.geometry, math.radians(q_ref[0]))
        if solo_frente:
            sols = [s for s in sols if s.base == 'frente']
        for s in sols:
            s.violations = cfg_lab.limit_violations(list(np.degrees(s.q)) + [pinza])
            s.within_limits = not s.violations
        best = select_closest(sols, np.radians(q_ref))
        if best is not None:
            return list(np.degrees(best.q)) + [pinza], phi
        motivo = msg if not sols else '; '.join(sols[0].violations)
    raise SafetyError(f'El punto ({x_mm:.0f}, {y_mm:.0f}, {z_mm:.0f}) mm no tiene solución '
                      f'dentro de los límites ({motivo}).')


def tcp_mm(cfg_lab, q_deg: Sequence[float]) -> Tuple[float, float, float, float]:
    """x, y, z [mm] y phi [°] del TCP para una configuración q [°]."""
    fk = forward_kinematics(np.radians(q_deg[:4]), cfg_lab.geometry)
    return fk['x'] * 1000, fk['y'] * 1000, fk['z'] * 1000, math.degrees(fk['phi'])
