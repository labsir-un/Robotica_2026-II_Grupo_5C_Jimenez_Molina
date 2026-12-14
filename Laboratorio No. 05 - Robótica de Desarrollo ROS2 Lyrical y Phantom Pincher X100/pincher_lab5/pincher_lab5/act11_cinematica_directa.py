#!/usr/bin/env python3
"""Actividad 11: cinemática directa (DH) y comparación con RViz/TF.

Para cada configuración de la Actividad 7 calcula (x, y, z, roll, pitch, yaw)
con la tabla DH. Si el sistema está corriendo, mueve el robot (o la
simulación), consulta la transformación base_link -> tcp que publica
robot_state_publisher (lo que dibuja RViz) y compara:
  * FK(q_deseado)  vs TF  -> incluye el error de posicionamiento del servo
  * FK(q_medido)   vs TF  -> valida que el modelo DH y el URDF coinciden
Con --no-move solo imprime la tabla de cinemática directa.
"""

import math
import time

import numpy as np

from pincher_lab5.common import markdown_table, parse_args
from pincher_lab5.kinematics import forward_kinematics, rotation_to_rpy
from pincher_lab5.lab_config import LabConfig, SafetyError, fmt_q, save_csv, timestamp


def fk_row(q_deg, geo):
    fk = forward_kinematics(np.radians(q_deg[:4]), geo)
    return [fk['x'] * 1000, fk['y'] * 1000, fk['z'] * 1000,
            math.degrees(fk['roll']), math.degrees(fk['pitch']), math.degrees(fk['yaw'])]


def lookup_tcp(buffer, timeout=2.0):
    from rclpy.time import Time
    t_end = time.monotonic() + timeout
    while time.monotonic() < t_end:
        try:
            tf = buffer.lookup_transform('base_link', 'tcp', Time())
            tr, rot = tf.transform.translation, tf.transform.rotation
            x, y, z, w = rot.x, rot.y, rot.z, rot.w
            R = np.array([
                [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
            ])
            r, p, yw = rotation_to_rpy(R)
            return [tr.x * 1000, tr.y * 1000, tr.z * 1000,
                    math.degrees(r), math.degrees(p), math.degrees(yw)]
        except Exception:  # noqa: BLE001
            time.sleep(0.1)
    return None


def main(args=None):
    a = parse_args(__doc__, lambda p: p.add_argument('--no-move', action='store_true'))
    robot = None
    header = ['#', 'q [°]', 'x [mm]', 'y [mm]', 'z [mm]', 'roll [°]', 'pitch [°]', 'yaw [°]']
    try:
        cfg = LabConfig.load(a.config)
        configs = [np.asarray(c, float) for c in cfg.raw['activity7_configs']]
        rows = [[i + 1, fmt_q(q[:4])] + fk_row(q, cfg.geometry) for i, q in enumerate(configs)]
        table = markdown_table(header, rows)
        print('\nCinemática directa (DH):\n' + table)
        out = cfg.results_dir / f'act11_{timestamp()}'
        out.mkdir(parents=True, exist_ok=True)
        (out / 'fk.md').write_text(table + '\n', encoding='utf-8')
        if a.no_move:
            return

        from tf2_ros import Buffer, TransformListener
        from pincher_lab5.robot_interface import init_robot
        robot = init_robot(a.config, 'act11_cinematica_directa', args)
        buffer = Buffer()
        listener = TransformListener(buffer, robot)  # noqa: F841 (debe mantenerse vivo)
        comp, csv_rows = [], []
        robot.go_home()
        for i, q in enumerate(configs):
            if cfg.limit_violations(q):
                print(f'Config {i+1} omitida (no segura).')
                continue
            robot.move_to(q, label=f'Config {i+1}')
            time.sleep(0.5)
            q_meas = robot.measured_average(0.5)
            tf_vals = lookup_tcp(buffer)
            if tf_vals is None:
                print('No se pudo consultar TF base_link -> tcp (¿robot_state_publisher activo?).')
                break
            fk_des = fk_row(q, cfg.geometry)
            fk_meas = fk_row(q_meas, cfg.geometry)
            d_des = np.linalg.norm(np.subtract(fk_des[:3], tf_vals[:3]))
            d_meas = np.linalg.norm(np.subtract(fk_meas[:3], tf_vals[:3]))
            comp.append([i + 1, f'({fk_des[0]:.1f}, {fk_des[1]:.1f}, {fk_des[2]:.1f})',
                         f'({tf_vals[0]:.1f}, {tf_vals[1]:.1f}, {tf_vals[2]:.1f})',
                         f'({tf_vals[3]:.1f}, {tf_vals[4]:.1f}, {tf_vals[5]:.1f})',
                         float(d_des), float(d_meas)])
            csv_rows.append([i + 1] + fk_des + tf_vals + list(q_meas))
            robot.go_home()
        table2 = markdown_table(['#', 'FK(q deseado) x,y,z [mm]', 'RViz/TF x,y,z [mm]',
                                 'RViz/TF roll,pitch,yaw [°]', '|FK des - TF| [mm]',
                                 '|FK med - TF| [mm]'], comp)
        print('\nComparación con RViz (TF base_link -> tcp):\n' + table2)
        (out / 'fk_vs_rviz.md').write_text(table2 + '\n', encoding='utf-8')
        save_csv(out / 'fk_vs_rviz.csv',
                 ['config', 'fk_x', 'fk_y', 'fk_z', 'fk_roll', 'fk_pitch', 'fk_yaw',
                  'tf_x', 'tf_y', 'tf_z', 'tf_roll', 'tf_pitch', 'tf_yaw',
                  'q1m', 'q2m', 'q3m', 'q4m', 'q5m'], csv_rows)
        print(f'\nResultados en: {out}')
    except SafetyError as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        if robot is not None:
            from pincher_lab5.robot_interface import shutdown_robot
            shutdown_robot(robot)


if __name__ == '__main__':
    main()
