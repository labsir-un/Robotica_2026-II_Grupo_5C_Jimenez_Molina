"""Cinemática directa e inversa del PhantomX Pincher (4 GDL + pinza).

Este módulo no depende de ROS, por lo que puede probarse con ``python3``.

Convención (ángulos en radianes dentro del módulo):

* q = 0 en todas las articulaciones -> brazo completamente recto y vertical.
* q1 (base): positivo antihorario visto desde arriba (regla de la mano derecha
  sobre z0 hacia arriba).
* q2, q3, q4: positivo inclina el brazo hacia adelante (+x0 cuando q1 = 0).
* El TCP tiene su eje z_tcp a lo largo de la pinza (dirección de aproximación).

Tabla Denavit-Hartenberg estándar (Craig usa la modificada; aquí se usa la
estándar Rz(theta) Tz(d) Tx(a) Rx(alpha)):

    i | theta_i      | d_i | a_i | alpha_i
    1 | q1           | L0  | 0   | -pi/2
    2 | q2 - pi/2    | 0   | L1  | 0
    3 | q3           | 0   | L2  | 0
    4 | q4           | 0   | L3  | 0

    T_4^TCP = Ry(pi/2)   (z_TCP = x_4)

El ángulo de orientación usado por la cinemática inversa, ``phi``, es el ángulo
del eje de la pinza respecto al plano horizontal, positivo hacia arriba:
phi = -90° significa pinza apuntando hacia abajo (útil para dibujar).
Se cumple: q2 + q3 + q4 = pi/2 - phi.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import List, Optional, Sequence, Tuple

import numpy as np


@dataclass
class PincherGeometry:
    """Longitudes en metros (medidas de la Actividad 3)."""

    L0: float = 0.130  # base del manipulador -> eje del hombro
    L1: float = 0.105  # hombro -> codo
    L2: float = 0.105  # codo -> muñeca
    L3: float = 0.090  # muñeca -> TCP

    def dh_table(self, q: Sequence[float]) -> List[Tuple[float, float, float, float]]:
        """Devuelve [(theta, d, a, alpha)] para q = (q1, q2, q3, q4)."""
        q1, q2, q3, q4 = q[:4]
        return [
            (q1, self.L0, 0.0, -math.pi / 2),
            (q2 - math.pi / 2, 0.0, self.L1, 0.0),
            (q3, 0.0, self.L2, 0.0),
            (q4, 0.0, self.L3, 0.0),
        ]


def dh_matrix(theta: float, d: float, a: float, alpha: float) -> np.ndarray:
    """Matriz homogénea DH estándar: Rz(theta) Tz(d) Tx(a) Rx(alpha)."""
    ct, st = math.cos(theta), math.sin(theta)
    ca, sa = math.cos(alpha), math.sin(alpha)
    return np.array([
        [ct, -st * ca, st * sa, a * ct],
        [st, ct * ca, -ct * sa, a * st],
        [0.0, sa, ca, d],
        [0.0, 0.0, 0.0, 1.0],
    ])


T_4_TCP = np.array([
    [0.0, 0.0, 1.0, 0.0],
    [0.0, 1.0, 0.0, 0.0],
    [-1.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 1.0],
])


def fk_frames(q: Sequence[float], geo: PincherGeometry) -> List[np.ndarray]:
    """Transformaciones T_0^i para i = 0..4 y el TCP (6 matrices)."""
    frames = [np.eye(4)]
    T = np.eye(4)
    for params in geo.dh_table(q):
        T = T @ dh_matrix(*params)
        frames.append(T.copy())
    frames.append(T @ T_4_TCP)
    return frames


def rotation_to_rpy(R: np.ndarray) -> Tuple[float, float, float]:
    """Roll, pitch, yaw (convención ZYX: R = Rz(yaw) Ry(pitch) Rx(roll)), igual que TF."""
    pitch = math.atan2(-R[2, 0], math.hypot(R[0, 0], R[1, 0]))
    if abs(math.cos(pitch)) < 1e-9:  # singularidad (gimbal lock)
        roll = 0.0
        yaw = math.atan2(-R[0, 1], R[1, 1])
    else:
        roll = math.atan2(R[2, 1], R[2, 2])
        yaw = math.atan2(R[1, 0], R[0, 0])
    return roll, pitch, yaw


def forward_kinematics(q: Sequence[float], geo: PincherGeometry) -> dict:
    """Pose del TCP: x, y, z [m], roll, pitch, yaw [rad], phi [rad] y matriz T."""
    T = fk_frames(q, geo)[-1]
    roll, pitch, yaw = rotation_to_rpy(T[:3, :3])
    phi = math.pi / 2 - (q[1] + q[2] + q[3])
    return {
        'x': float(T[0, 3]), 'y': float(T[1, 3]), 'z': float(T[2, 3]),
        'roll': roll, 'pitch': pitch, 'yaw': yaw, 'phi': phi, 'T': T,
    }


def joint_points(q: Sequence[float], geo: PincherGeometry) -> np.ndarray:
    """Posiciones (6x3) de base, hombro, codo, muñeca, TCP (origenes de marcos)."""
    frames = fk_frames(q, geo)
    pts = [frames[0][:3, 3], frames[1][:3, 3], frames[2][:3, 3],
           frames[3][:3, 3], frames[4][:3, 3]]
    return np.array(pts)


@dataclass
class IKSolution:
    q: List[float]                  # [q1, q2, q3, q4] en rad
    elbow: str                      # 'codo arriba' / 'codo abajo'
    base: str                       # 'frente' / 'atrás'
    within_limits: bool = True
    violations: List[str] = field(default_factory=list)


def _wrap(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


def inverse_kinematics(
    x: float, y: float, z: float, phi: float,
    geo: PincherGeometry,
    q1_hint: float = 0.0,
) -> Tuple[List[IKSolution], str]:
    """Calcula todas las soluciones (hasta 4) para (x, y, z, phi).

    Devuelve (soluciones, mensaje). Si la lista está vacía el punto no es
    alcanzable y el mensaje explica la causa.
    """
    r_xy = math.hypot(x, y)
    if r_xy < 1e-9:
        base_angles = [(q1_hint, 1.0)]  # sobre el eje z: q1 libre, se conserva
    else:
        a = math.atan2(y, x)
        base_angles = [(a, 1.0), (_wrap(a + math.pi), -1.0)]

    solutions: List[IKSolution] = []
    reasons: List[str] = []
    for q1, sign_r in base_angles:
        r = sign_r * r_xy                # coordenada radial en el plano del brazo
        zp = z - geo.L0                  # altura respecto al hombro
        rw = r - geo.L3 * math.cos(phi)  # centro de muñeca
        zw = zp - geo.L3 * math.sin(phi)
        D = (rw ** 2 + zw ** 2 - geo.L1 ** 2 - geo.L2 ** 2) / (2 * geo.L1 * geo.L2)
        if D > 1.0 + 1e-9 or D < -1.0 - 1e-9:
            dist = math.hypot(rw, zw)
            reasons.append(
                f'muñeca a {dist*1000:.1f} mm del hombro; alcance '
                f'[{abs(geo.L1-geo.L2)*1000:.1f}, {(geo.L1+geo.L2)*1000:.1f}] mm'
            )
            continue
        D = max(-1.0, min(1.0, D))
        for q3 in {math.acos(D), -math.acos(D)}:
            q2 = math.atan2(rw, zw) - math.atan2(geo.L2 * math.sin(q3),
                                                   geo.L1 + geo.L2 * math.cos(q3))
            q4 = math.pi / 2 - phi - q2 - q3
            q = [_wrap(q1), _wrap(q2), _wrap(q3), _wrap(q4)]
            # Codo arriba: el codo queda por encima de la recta hombro-muñeca.
            ex, ez = geo.L1 * math.sin(q2), geo.L1 * math.cos(q2)
            cross = rw * ez - zw * ex
            elbow = 'codo arriba' if cross * (1 if rw >= 0 else -1) > 0 else 'codo abajo'
            if abs(q3) < 1e-9:
                elbow = 'codo extendido'
            solutions.append(IKSolution(q=q, elbow=elbow,
                                        base='frente' if sign_r > 0 else 'atrás'))
    msg = 'ok' if solutions else 'Punto no alcanzable: ' + '; '.join(reasons)
    return solutions, msg


def select_closest(
    solutions: List[IKSolution], q_current: Sequence[float],
    weights: Sequence[float] = (1.0, 1.0, 1.0, 1.0),
) -> Optional[IKSolution]:
    """Escoge la solución válida (dentro de límites) más cercana a q_current."""
    valid = [s for s in solutions if s.within_limits]
    if not valid:
        return None
    w = np.asarray(weights)

    def cost(s: IKSolution) -> float:
        diff = np.array([_wrap(a - b) for a, b in zip(s.q, q_current[:4])])
        return float(np.sum(w * diff ** 2))

    return min(valid, key=cost)
