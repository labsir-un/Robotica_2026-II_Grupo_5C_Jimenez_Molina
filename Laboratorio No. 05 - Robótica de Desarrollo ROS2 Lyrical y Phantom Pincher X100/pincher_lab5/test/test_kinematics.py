"""Pruebas sin ROS: python3 -m pytest test/ (desde la carpeta del paquete)."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pincher_lab5.kinematics import (PincherGeometry, forward_kinematics,  # noqa: E402
                                     inverse_kinematics, joint_points)
from pincher_lab5 import trajectories as tr  # noqa: E402

GEO = PincherGeometry()


def test_zero_is_vertical():
    fk = forward_kinematics([0, 0, 0, 0], GEO)
    assert abs(fk['x']) < 1e-9 and abs(fk['y']) < 1e-9
    assert abs(fk['z'] - (GEO.L0 + GEO.L1 + GEO.L2 + GEO.L3)) < 1e-9


def test_positive_q2_tilts_forward():
    pts = joint_points(np.radians([0, 30, 0, 0]), GEO)
    assert pts[2, 0] > 0  # codo hacia +x


def test_ik_roundtrip():
    rng = np.random.default_rng(0)
    for _ in range(300):
        q = np.radians(rng.uniform([-150, -90, -100, -90], [150, 90, 100, 90]))
        fk = forward_kinematics(q, GEO)
        sols, msg = inverse_kinematics(fk['x'], fk['y'], fk['z'], fk['phi'], GEO, q1_hint=q[0])
        assert sols, msg
        found = False
        for s in sols:
            fk2 = forward_kinematics(s.q, GEO)
            err = math.dist((fk['x'], fk['y'], fk['z']), (fk2['x'], fk2['y'], fk2['z']))
            assert err < 1e-6
            assert abs(math.remainder(fk2['phi'] - fk['phi'], 2 * math.pi)) < 1e-6
            if np.allclose(np.remainder(np.array(s.q) - q + np.pi, 2 * np.pi) - np.pi, 0, atol=1e-6):
                found = True
        assert found


def test_unreachable():
    sols, msg = inverse_kinematics(0.5, 0, 0.1, 0, GEO)
    assert not sols and 'no alcanzable' in msg


def test_quintic_boundary():
    traj = tr.point_to_point([0, 0], [10, -20], 2.0, 0.01, 'quintic')
    assert np.allclose(traj['q'][-1], [10, -20])
    assert np.allclose(traj['qd'][0], 0) and np.allclose(traj['qd'][-1], 0)
    assert np.allclose(traj['qdd'][0], 0) and np.allclose(traj['qdd'][-1], 0)
