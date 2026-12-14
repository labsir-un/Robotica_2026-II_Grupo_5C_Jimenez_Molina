"""Utilidades compartidas por los scripts: argumentos, gráficas y registros."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence

import numpy as np

import matplotlib
matplotlib.use('Agg')  # genera PNG sin necesidad de ventana
import matplotlib.pyplot as plt  # noqa: E402

from pincher_lab5.kinematics import PincherGeometry, joint_points  # noqa: E402
from pincher_lab5.lab_config import JOINT_LABELS, save_csv  # noqa: E402


def parse_args(description: str, extra=None, argv: Optional[Sequence[str]] = None):
    """argparse que ignora los argumentos propios de ROS (--ros-args ...)."""
    try:
        from rclpy.utilities import remove_ros_args
        clean = remove_ros_args(args=list(argv if argv is not None else sys.argv))[1:]
    except Exception:  # noqa: BLE001
        clean = list(argv if argv is not None else sys.argv[1:])
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('--config', default=None, help='Ruta a lab5.yaml')
    if extra:
        extra(parser)
    return parser.parse_args(clean)


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:
        return 'q'


def confirm(prompt: str) -> bool:
    return ask(prompt + ' [s/N]: ').lower() in ('s', 'si', 'sí', 'y', 'yes')


def tcp_path(q_deg: np.ndarray, geo: PincherGeometry) -> np.ndarray:
    """Trayectoria del TCP (N x 3, metros) a partir de q en grados."""
    if len(q_deg) == 0:
        return np.zeros((0, 3))
    return np.array([joint_points(np.radians(q[:4]), geo)[4] for q in q_deg])


def path_length(points: np.ndarray) -> float:
    if len(points) < 2:
        return 0.0
    return float(np.sum(np.linalg.norm(np.diff(points, axis=0), axis=1)))


def save_log(log: dict, path: Path, names: Sequence[str] = JOINT_LABELS) -> Path:
    """Guarda consignas y mediciones en un CSV ancho (tipo, t, q1..q5)."""
    rows = []
    for t, q in zip(log['t_sent'], log['q_sent']):
        rows.append(['deseado', float(t)] + [float(v) for v in q])
    for t, q in zip(log['t_meas'], log['q_meas']):
        rows.append(['medido', float(t)] + [float(v) for v in q])
    return save_csv(path, ['tipo', 't_s'] + [f'{n}_deg' for n in names], rows)


def plot_joints(log: dict, title: str, path: Path, joints: Optional[List[int]] = None) -> Path:
    """Posición deseada vs medida de cada articulación en función del tiempo."""
    joints = joints if joints is not None else list(range(log['q_sent'].shape[1]))
    fig, axes = plt.subplots(len(joints), 1, figsize=(9, 2.2 * len(joints)), sharex=True,
                             squeeze=False)
    for ax, j in zip(axes[:, 0], joints):
        ax.plot(log['t_sent'], log['q_sent'][:, j], label='deseada', lw=1.6)
        if len(log['t_meas']):
            ax.plot(log['t_meas'], log['q_meas'][:, j], '.', ms=3, label='medida')
        ax.set_ylabel(f'{JOINT_LABELS[j]} [°]')
        ax.grid(alpha=0.3)
    axes[0, 0].legend(loc='upper right', fontsize=8)
    axes[-1, 0].set_xlabel('t [s]')
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def tracking_errors(log: dict, joint: int) -> dict:
    """Error deseado - medido interpolando la consigna en los instantes medidos."""
    if len(log['t_meas']) < 2:
        return {'max': float('nan'), 'rmse': float('nan'), 'mean': float('nan')}
    q_des = np.interp(log['t_meas'], log['t_sent'], log['q_sent'][:, joint])
    err = q_des - log['q_meas'][:, joint]
    return {'max': float(np.max(np.abs(err))), 'rmse': float(np.sqrt(np.mean(err ** 2))),
            'mean': float(np.mean(err)), 't': log['t_meas'], 'e': err}


def markdown_table(header: Sequence[str], rows) -> str:
    lines = ['| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
    for row in rows:
        lines.append('| ' + ' | '.join(f'{v:.2f}' if isinstance(v, float) else str(v)
                                         for v in row) + ' |')
    return '\n'.join(lines)
