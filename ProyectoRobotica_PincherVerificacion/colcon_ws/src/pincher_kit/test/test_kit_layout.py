"""Pruebas sin ROS: PYTHONPATH=<ruta>/pincher_lab5 python3 -m pytest test/"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pincher_kit.kit_layout import dh_to_plate, plate_to_dh, SHOULDER_Z  # noqa: E402


def test_roundtrip():
    p = np.array([0.1, -0.05, 0.03])
    assert np.allclose(dh_to_plate(plate_to_dh(p, 0.13), 0.13), p)


def test_shoulder_axis_matches_kit():
    # El origen del hombro en DH es (0, 0, L0); en la placa debe quedar a 127 mm
    assert np.isclose(dh_to_plate((0, 0, 0.13), 0.13)[2], SHOULDER_Z)
