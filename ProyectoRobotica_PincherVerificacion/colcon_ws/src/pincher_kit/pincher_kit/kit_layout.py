#!/usr/bin/env python3
"""Distribución del KIT expresada en el marco DH del robot y verificación de alcance.

Las posiciones vienen de kit.xacro (marco baseFija_link = placa del KIT). El
marco DH {0} (dh_base_link) está en (0.3125 mm, 0, 127 mm - L0) sobre la placa,
de modo que el eje del hombro coincide con el del KIT.

Uso (no requiere ROS en ejecución):
  ros2 run pincher_kit kit_info                 # tabla de puntos y alcanzabilidad
  ros2 run pincher_kit kit_info --clearance 30  # altura de aproximación sobre canecas [mm]
  ros2 run pincher_kit kit_info --plano ~/plano_kit.png   # plano de planta con alcance
"""

from __future__ import annotations

import argparse
import math
import sys
from typing import Dict, List, Optional

import numpy as np

from pincher_lab5.kinematics import inverse_kinematics, select_closest
from pincher_lab5.lab_config import LabConfig

SHOULDER_X, SHOULDER_Z = 0.0003125, 0.127
CANECA_H = 0.051          # altura de las canecas (STL canecaGrande)
CANECA_Z = 0.016          # base de las canecas sobre la placa
ZONA_TOP_Z = 0.015        # superficie de la zona de recolección

# Centros en el marco de la placa (baseFija_link), metros
ELEMENTS: Dict[str, Dict] = {
    'zona_recoleccion': {'xy': (0.096, 0.0), 'z_top': ZONA_TOP_Z, 'color': 'blanca'},
    'caneca_roja': {'xy': (-0.0135, 0.12775), 'z_top': CANECA_Z + CANECA_H, 'color': 'lateral izquierda'},
    'caneca_amarilla': {'xy': (-0.0135, -0.12775), 'z_top': CANECA_Z + CANECA_H, 'color': 'lateral derecha'},
    'caneca_azul': {'xy': (0.19397558339, -0.09252160722), 'z_top': CANECA_Z + CANECA_H, 'color': 'frontal derecha'},
    'caneca_verde': {'xy': (0.19397558339, 0.09252160722), 'z_top': CANECA_Z + CANECA_H, 'color': 'frontal izquierda'},
}


def plate_to_dh(p_plate, L0: float) -> np.ndarray:
    """Convierte un punto del marco de la placa al marco DH {0}."""
    x, y, z = p_plate
    return np.array([x - SHOULDER_X, y, z - (SHOULDER_Z - L0)])


def dh_to_plate(p_dh, L0: float) -> np.ndarray:
    x, y, z = p_dh
    return np.array([x + SHOULDER_X, y, z + (SHOULDER_Z - L0)])


def element_point_dh(name: str, L0: float, height_above: float = 0.0) -> np.ndarray:
    e = ELEMENTS[name]
    return plate_to_dh((e['xy'][0], e['xy'][1], e['z_top'] + height_above), L0)


def best_phi(cfg: LabConfig, p_dh, phis=range(-90, 31, 5), q_ref=None) -> Optional[dict]:
    """Primer phi (de -90 hacia arriba) con solución de CI dentro de los límites."""
    q_ref = np.radians(q_ref if q_ref is not None else cfg.home_deg)
    for phi in phis:
        sols, _ = inverse_kinematics(p_dh[0], p_dh[1], p_dh[2], math.radians(phi),
                                     cfg.geometry, q_ref[0])
        for s in sols:
            s.within_limits = not cfg.limit_violations(list(np.degrees(s.q)) + [0.0])
        best = select_closest(sols, q_ref)
        if best is not None:
            return {'phi': phi, 'q': np.degrees(best.q), 'elbow': best.elbow, 'base': best.base}
    return None


def reach_map(cfg: LabConfig, z_dh: float, step: float = 0.008, extent: float = 0.32):
    """Malla (x, y) en el marco DH con True donde existe CI válida a la altura z_dh."""
    xs = np.arange(-extent, extent + 1e-9, step)
    ys = np.arange(-extent, extent + 1e-9, step)
    ok = np.zeros((len(ys), len(xs)), bool)
    for i, y in enumerate(ys):
        for j, x in enumerate(xs):
            if math.hypot(x, y) > 0.30:
                continue
            ok[i, j] = best_phi(cfg, (x, y, z_dh), phis=range(-90, 31, 15)) is not None
    return xs, ys, ok


def plot_plano(cfg: LabConfig, path: str, heights_mm=(40.0, 100.0, 150.0)) -> None:
    """Plano de planta del KIT (marco de la placa) con el área alcanzable."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon

    L0 = cfg.geometry.L0
    fig, ax = plt.subplots(figsize=(9, 7))

    def rect(cx, cy, w, h, yaw=0.0, **kw):
        c, s = math.cos(yaw), math.sin(yaw)
        pts = [(cx + c * dx - s * dy, cy + s * dx + c * dy)
               for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))]
        ax.add_patch(Polygon(np.array(pts) * 1000, closed=True, **kw))

    rect(0.155, 0, 0.554, 0.360, fc='0.85', ec='0.4')                       # placa
    rect(0.154, 0, 0.600, 0.400, fc='none', ec='royalblue', ls='--')         # canastilla
    rect(-0.112, 0, 0.020, 0.136, fc='0.3', ec='k')
    rect(0.422, 0, 0.020, 0.136, fc='0.3', ec='k')
    rect(0.345875, -0.0375, 0.13213, 0.285, fc='0.35', ec='k', alpha=0.8)    # electrónica
    rect(0.330, 0.1425, 0.134, 0.075, fc='orange', ec='k')                    # raspberry
    rect(0.26025, 0, 0.040, 0.062, fc='purple', ec='k')                      # soporte cámara
    rect(-0.0647, 0, 0.067, 0.062, fc='0.2', ec='k')                         # bomba de aire
    ax.add_patch(Circle((96, 0), 73, fc='white', ec='k'))
    for (x, y), yaw, col, lab in (((-0.0135, 0.12775), -math.pi/2, 'red', 'roja'),
                                  ((-0.0135, -0.12775), math.pi/2, 'gold', 'amarilla'),
                                  ((0.19398, -0.09252), math.radians(154.5), 'blue', 'azul'),
                                  ((0.19398, 0.09252), math.radians(205.5), 'green', 'verde')):
        rect(x, y, 0.100, 0.148, yaw, fc=col, ec='k', alpha=0.6)
        ax.text(x * 1000, y * 1000, lab, ha='center', va='center', fontsize=8)
    rect(0.0, 0, 0.074, 0.066, fc='k', ec='k')                               # base del robot

    colors = ('tab:green', 'tab:cyan', 'tab:pink')
    for h, col in zip(heights_mm, colors):
        z_dh = (h / 1000) - (SHOULDER_Z - L0)
        xs, ys, ok = reach_map(cfg, z_dh)
        X, Y = np.meshgrid(xs + SHOULDER_X, ys)
        n = int(ok.sum())
        if n:
            ax.contour(X * 1000, Y * 1000, ok.astype(float), levels=[0.5], colors=[col],
                       linewidths=2.5)
        ax.plot([], [], color=col, lw=2.5,
                label=f'límite alcanzable a z = {h:.0f} mm' + ('' if n else ' (ningún punto)'))
    ax.annotate('', xy=(80, -215), xytext=(0, -215), arrowprops=dict(arrowstyle='->'))
    ax.text(40, -210, 'x (frente del robot)', ha='center', va='bottom', fontsize=8)
    ax.set_xlim(-170, 470)
    ax.set_ylim(-235, 235)
    ax.set_aspect('equal')
    ax.set_xlabel('x placa [mm]  (z medido desde la superficie de la placa)')
    ax.set_ylabel('y placa [mm]')
    ax.grid(alpha=0.3)
    ax.legend(loc='lower right', fontsize=8)
    lo, hi = cfg.lower_deg, cfg.upper_deg
    ax.set_title(f'Plano de planta del KIT - alcance con hombro [{lo[1]:.1f}, {hi[1]:.1f}]°')
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def main(argv: Optional[List[str]] = None) -> None:
    try:
        from rclpy.utilities import remove_ros_args
        argv = remove_ros_args(args=list(argv if argv is not None else sys.argv))[1:]
    except Exception:  # noqa: BLE001
        argv = list(argv if argv is not None else sys.argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default=None)
    parser.add_argument('--clearance', type=float, default=30.0,
                        help='Altura sobre la superficie para aproximar/soltar [mm]')
    parser.add_argument('--grasp', type=float, default=15.0,
                        help='Altura del agarre sobre la zona de recolección [mm]')
    parser.add_argument('--plano', default=None,
                        help='Ruta PNG para el plano de planta con el área alcanzable')
    a = parser.parse_args(argv)
    cfg = LabConfig.load(a.config)
    if a.plano:
        plot_plano(cfg, a.plano)
        print(f'Plano de planta guardado en {a.plano}')
    L0 = cfg.geometry.L0
    print(f'Configuración: {cfg.path}\nMarco DH {{0}} sobre la placa en '
          f'(0.31, 0, {(SHOULDER_Z - L0)*1000:.1f}) mm\n')
    print('| Elemento | Ubicación | Punto (DH) x, y, z [mm] | Alcanzable | phi [°] | q [°] |')
    print('|---|---|---|---|---|---|')
    for name, e in ELEMENTS.items():
        h = a.grasp if name == 'zona_recoleccion' else a.clearance
        p = element_point_dh(name, L0, h / 1000)
        sol = best_phi(cfg, p)
        q = ', '.join(f'{v:.1f}' for v in sol['q']) if sol else '-'
        print(f'| {name} | {e["color"]} | {p[0]*1000:.1f}, {p[1]*1000:.1f}, {p[2]*1000:.1f} | '
              f'{"sí" if sol else "NO"} | {sol["phi"] if sol else "-"} | {q} |')
    print('\nphi: ángulo de la pinza respecto a la horizontal (se busca desde -90°, hacia abajo).')


if __name__ == '__main__':
    main()
