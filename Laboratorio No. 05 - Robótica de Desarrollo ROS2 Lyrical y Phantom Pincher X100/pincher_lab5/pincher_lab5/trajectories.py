"""Generación de trayectorias articulares y cartesianas (sin dependencias de ROS).

Todas las funciones trabajan con arreglos numpy. Una trayectoria muestreada se
representa como un diccionario {'t', 'q', 'qd', 'qdd'} donde q tiene forma (N, n).
"""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Sequence

import numpy as np


# --------------------------------------------------------------------------
# Perfiles normalizados s(tau), tau en [0, 1]
# --------------------------------------------------------------------------

def profile_linear(tau: np.ndarray):
    s = tau
    sd = np.ones_like(tau)
    sdd = np.zeros_like(tau)
    return s, sd, sdd


def profile_cubic(tau: np.ndarray):
    """Velocidad nula en los extremos: s = 3tau^2 - 2tau^3."""
    s = 3 * tau ** 2 - 2 * tau ** 3
    sd = 6 * tau - 6 * tau ** 2
    sdd = 6 - 12 * tau
    return s, sd, sdd


def profile_quintic(tau: np.ndarray):
    """Velocidad y aceleración nulas en los extremos: s = 10tau^3 - 15tau^4 + 6tau^5."""
    s = 10 * tau ** 3 - 15 * tau ** 4 + 6 * tau ** 5
    sd = 30 * tau ** 2 - 60 * tau ** 3 + 30 * tau ** 4
    sdd = 60 * tau - 180 * tau ** 2 + 120 * tau ** 3
    return s, sd, sdd


PROFILES: Dict[str, Callable] = {
    'linear': profile_linear,
    'cubic': profile_cubic,
    'quintic': profile_quintic,
}

# Velocidad pico normalizada de cada perfil (max ds/dtau)
PEAK_SPEED = {'linear': 1.0, 'cubic': 1.5, 'quintic': 1.875}


def min_duration(q0, qf, v_max: float, method: str = 'quintic', t_min: float = 0.5) -> float:
    """Duración mínima para no superar v_max [unid/s] en ninguna articulación."""
    dq = float(np.max(np.abs(np.asarray(qf, float) - np.asarray(q0, float))))
    if v_max <= 0:
        raise ValueError('v_max debe ser positivo')
    return max(t_min, PEAK_SPEED[method] * dq / v_max)


def point_to_point(q0, qf, T: float, dt: float, method: str = 'quintic') -> dict:
    """Trayectoria sincronizada (todas las articulaciones terminan juntas)."""
    q0 = np.asarray(q0, float)
    qf = np.asarray(qf, float)
    n_steps = max(1, int(math.ceil(T / dt)))
    t = np.linspace(0.0, T, n_steps + 1)
    tau = t / T
    s, sd, sdd = PROFILES[method](tau)
    dq = qf - q0
    q = q0 + np.outer(s, dq)
    qd = np.outer(sd / T, dq)
    qdd = np.outer(sdd / T ** 2, dq)
    return {'t': t, 'q': q, 'qd': qd, 'qdd': qdd}


def concatenate(segments: List[dict]) -> dict:
    """Une segmentos consecutivos, desplazando el tiempo."""
    out = {k: [] for k in ('t', 'q', 'qd', 'qdd')}
    t_offset = 0.0
    for i, seg in enumerate(segments):
        start = 0 if i == 0 else 1  # evita duplicar el punto de unión
        out['t'].append(seg['t'][start:] + t_offset)
        for k in ('q', 'qd', 'qdd'):
            out[k].append(seg[k][start:])
        t_offset += seg['t'][-1]
    return {k: np.concatenate(v) for k, v in out.items()}


def hold(q, T: float, dt: float) -> dict:
    """Mantiene la posición durante T segundos."""
    q = np.asarray(q, float)
    n_steps = max(1, int(math.ceil(T / dt)))
    t = np.linspace(0.0, T, n_steps + 1)
    return {'t': t, 'q': np.tile(q, (len(t), 1)),
            'qd': np.zeros((len(t), len(q))), 'qdd': np.zeros((len(t), len(q)))}


def sequential(q0, qf, order: Sequence[int], v_max: float, dt: float,
               method: str = 'quintic') -> dict:
    """Mueve una articulación a la vez en el orden indicado."""
    current = np.asarray(q0, float).copy()
    segs = []
    for j in order:
        target = current.copy()
        target[j] = qf[j]
        if abs(target[j] - current[j]) < 1e-9:
            continue
        T = min_duration(current, target, v_max, method)
        segs.append(point_to_point(current, target, T, dt, method))
        current = target
    if not segs:
        return hold(q0, dt, dt)
    return concatenate(segs)


def via_points(points: Sequence[Sequence[float]], times: Sequence[float], dt: float,
               method: str = 'quintic') -> dict:
    """Pasa por cada punto en el instante dado (reposo en cada punto)."""
    if len(points) != len(times):
        raise ValueError('points y times deben tener la misma longitud')
    segs = []
    if times[0] > 0:
        segs.append(hold(points[0], times[0], dt))
    for k in range(1, len(points)):
        T = times[k] - times[k - 1]
        if T <= 0:
            raise ValueError(f'Los tiempos deben ser crecientes (índice {k}).')
        segs.append(point_to_point(points[k - 1], points[k], T, dt, method))
    return concatenate(segs)


def sinusoid(q0: float, amplitude: float, freq: float, duration: float, dt: float) -> dict:
    """q(t) = q0 + A sin(2 pi f t) para una articulación."""
    n_steps = max(1, int(math.ceil(duration / dt)))
    t = np.linspace(0.0, duration, n_steps + 1)
    w = 2 * math.pi * freq
    q = q0 + amplitude * np.sin(w * t)
    qd = amplitude * w * np.cos(w * t)
    qdd = -amplitude * w ** 2 * np.sin(w * t)
    return {'t': t, 'q': q[:, None], 'qd': qd[:, None], 'qdd': qdd[:, None]}


def densify_polyline(points: Sequence[Sequence[float]], step: float) -> np.ndarray:
    """Interpola linealmente una polilínea cartesiana con separación <= step."""
    pts = np.asarray(points, float)
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        for k in range(1, n + 1):
            out.append(a + (b - a) * k / n)
    return np.array(out)


def time_by_speed(points: np.ndarray, speed: float) -> np.ndarray:
    """Asigna tiempos a puntos cartesianos recorridos a rapidez constante."""
    seg = np.linalg.norm(np.diff(points, axis=0), axis=1)
    return np.concatenate([[0.0], np.cumsum(seg) / speed])


def smoothness_metrics(t: np.ndarray, q: np.ndarray) -> dict:
    """Métricas de suavidad a partir de posiciones muestreadas (diferencias finitas)."""
    if len(t) < 4:
        return {'max_vel': float('nan'), 'max_acc': float('nan'), 'rms_jerk': float('nan')}
    q = np.atleast_2d(q.T).T
    qd = np.gradient(q, t, axis=0)
    qdd = np.gradient(qd, t, axis=0)
    qddd = np.gradient(qdd, t, axis=0)
    return {
        'max_vel': float(np.max(np.abs(qd))),
        'max_acc': float(np.max(np.abs(qdd))),
        'rms_jerk': float(np.sqrt(np.mean(qddd ** 2))),
    }
