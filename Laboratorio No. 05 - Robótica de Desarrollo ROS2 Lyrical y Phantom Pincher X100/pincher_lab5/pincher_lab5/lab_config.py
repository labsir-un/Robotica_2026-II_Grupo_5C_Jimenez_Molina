"""Carga de configuración, verificación de límites y utilidades de archivos."""

from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Sequence

import numpy as np
import yaml

from pincher_lab5.kinematics import PincherGeometry, joint_points

JOINT_LABELS = ['Base', 'Hombro', 'Codo', 'Muñeca', 'Pinza']


def default_config_path() -> str:
    """Ruta del lab5.yaml instalado (o el del código fuente si no hay ROS)."""
    try:
        from ament_index_python.packages import get_package_share_directory
        return os.path.join(get_package_share_directory('pincher_lab5'), 'config', 'lab5.yaml')
    except Exception:  # noqa: BLE001
        return str(Path(__file__).resolve().parents[1] / 'config' / 'lab5.yaml')


class SafetyError(RuntimeError):
    """Se lanza cuando un comando viola los límites seguros."""


@dataclass
class LabConfig:
    raw: dict
    path: str

    @classmethod
    def load(cls, path: Optional[str] = None) -> 'LabConfig':
        path = os.path.expanduser(path or os.environ.get('PINCHER_LAB5_CONFIG', '')
                                  or default_config_path())
        with open(path, 'r', encoding='utf-8') as fh:
            raw = yaml.safe_load(fh)
        return cls(raw=raw, path=path)

    # ---------------- robot ----------------
    @property
    def geometry(self) -> PincherGeometry:
        g = self.raw['robot']['geometry']
        return PincherGeometry(L0=g['L0'], L1=g['L1'], L2=g['L2'], L3=g['L3'])

    @property
    def joint_names(self) -> List[str]:
        return list(self.raw['robot']['joint_names'])

    @property
    def signs(self) -> np.ndarray:
        return np.asarray(self.raw['robot']['lab_signs'], float)

    @property
    def zero_offsets_deg(self) -> np.ndarray:
        return np.asarray(self.raw['robot']['zero_offsets_deg'], float)

    @property
    def lower_deg(self) -> np.ndarray:
        return np.asarray(self.raw['robot']['safe_limits_deg']['lower'], float)

    @property
    def upper_deg(self) -> np.ndarray:
        return np.asarray(self.raw['robot']['safe_limits_deg']['upper'], float)

    @property
    def hard_lower_deg(self) -> np.ndarray:
        return np.asarray(self.raw['robot']['hard_limits_deg']['lower'], float)

    @property
    def hard_upper_deg(self) -> np.ndarray:
        return np.asarray(self.raw['robot']['hard_limits_deg']['upper'], float)

    @property
    def home_deg(self) -> np.ndarray:
        return np.asarray(self.raw['robot']['home_deg'], float)

    @property
    def min_height(self) -> float:
        return float(self.raw['robot'].get('min_height_m', 0.0))

    # ---------------- movimiento ----------------
    @property
    def rate_hz(self) -> float:
        return float(self.raw['motion']['rate_hz'])

    @property
    def v_max_deg_s(self) -> float:
        return float(self.raw['motion']['v_max_deg_s'])

    @property
    def servo_speed(self) -> int:
        speed = int(self.raw['motion']['servo_speed'])
        if speed <= 0:
            raise ValueError('servo_speed no puede ser 0: en AX-12A significa velocidad máxima.')
        return min(speed, 1023)

    @property
    def settle_s(self) -> float:
        return float(self.raw['motion']['settle_s'])

    @property
    def results_dir(self) -> Path:
        path = Path(os.path.expanduser(self.raw.get('results_dir', '~/lab5_resultados')))
        path.mkdir(parents=True, exist_ok=True)
        return path

    # ---------------- seguridad ----------------
    def limit_violations(self, q_deg: Sequence[float], hard: bool = False) -> List[str]:
        """Lista de violaciones articulares y de altura mínima (vacía si es seguro)."""
        q = np.asarray(q_deg, float)
        lo = self.hard_lower_deg if hard else self.lower_deg
        hi = self.hard_upper_deg if hard else self.upper_deg
        msgs = []
        for i, value in enumerate(q[:len(lo)]):
            if value < lo[i] - 1e-6 or value > hi[i] + 1e-6:
                msgs.append(f'{JOINT_LABELS[i]}={value:.1f}° fuera de [{lo[i]:.1f}, {hi[i]:.1f}]')
        pts = joint_points(np.radians(q[:4]), self.geometry)
        for name, idx in (('codo', 2), ('muñeca', 3), ('TCP', 4)):
            if pts[idx, 2] < self.min_height - 1e-9:
                msgs.append(f'{name} a z={pts[idx, 2]*1000:.1f} mm '
                            f'(< {self.min_height*1000:.0f} mm)')
        return msgs

    def check(self, q_deg: Sequence[float], hard: bool = False) -> None:
        msgs = self.limit_violations(q_deg, hard)
        if msgs:
            raise SafetyError('Comando rechazado: ' + '; '.join(msgs))


def timestamp() -> str:
    return datetime.now().strftime('%Y%m%d_%H%M%S')


def save_csv(path: Path, header: Sequence[str], rows) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for row in rows:
            writer.writerow([f'{v:.6f}' if isinstance(v, float) else v for v in row])
    return path


def deg(values) -> np.ndarray:
    return np.degrees(np.asarray(values, float))


def rad(values) -> np.ndarray:
    return np.radians(np.asarray(values, float))


def fmt_q(q_deg: Sequence[float]) -> str:
    return '[' + ', '.join(f'{v:7.2f}' for v in q_deg) + ']'


def wrap_deg(a: float) -> float:
    return math.degrees(math.atan2(math.sin(math.radians(a)), math.cos(math.radians(a))))
