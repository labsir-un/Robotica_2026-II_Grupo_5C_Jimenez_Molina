#!/usr/bin/env python3
"""Actividad 12: cinemática inversa (x, y, z, phi) -> (q1, q2, q3, q4).

Para cada objetivo (activity12_targets en lab5.yaml, o --interactive):
  * calcula todas las soluciones (frente/atrás x codo arriba/abajo);
  * marca las que violan límites articulares o la altura mínima;
  * informa si el punto no es alcanzable;
  * ejecuta la solución válida más cercana a la configuración actual y mide el
    error cartesiano final con la cinemática directa de la posición medida.
phi = ángulo de la pinza respecto a la horizontal (-90° = apuntando hacia abajo).
"""

import math

import numpy as np

from pincher_lab5.common import ask, markdown_table, parse_args
from pincher_lab5.kinematics import forward_kinematics, inverse_kinematics, select_closest
from pincher_lab5.lab_config import LabConfig, SafetyError, fmt_q, timestamp


def solve(cfg, target, q_current_deg, verbose=True):
    x, y, z, phi = target
    sols, msg = inverse_kinematics(x / 1000, y / 1000, z / 1000, math.radians(phi),
                                   cfg.geometry, q1_hint=math.radians(q_current_deg[0]))
    for s in sols:
        s.violations = cfg.limit_violations(list(np.degrees(s.q)) + [q_current_deg[4]])
        s.within_limits = not s.violations
    if verbose:
        print(f'\nObjetivo x={x:.1f} y={y:.1f} z={z:.1f} mm, phi={phi:.1f}°')
        if not sols:
            print('  ' + msg)
        for k, s in enumerate(sols):
            state = 'VÁLIDA' if s.within_limits else 'descartada: ' + '; '.join(s.violations)
            print(f'  Sol {k+1}: {fmt_q(np.degrees(s.q))}  {s.base:6s} {s.elbow:14s} {state}')
    best = select_closest(sols, np.radians(q_current_deg))
    if sols and best is None and verbose:
        print('  Ninguna solución respeta los límites: punto alcanzable geométricamente '
              'pero no permitido.')
    return sols, best, msg


def main(args=None):
    def extra(p):
        p.add_argument('--interactive', action='store_true')
        p.add_argument('--no-move', action='store_true', help='Solo calcula (sin ROS)')
    a = parse_args(__doc__, extra)
    robot = None
    try:
        if a.no_move:
            cfg = LabConfig.load(a.config)
        else:
            from pincher_lab5.robot_interface import init_robot
            robot = init_robot(a.config, 'act12_cinematica_inversa', args)
            cfg = robot.cfg
            robot.go_home()

        def current():
            return robot.last_cmd if robot is not None else cfg.home_deg

        def run(target):
            sols, best, msg = solve(cfg, target, current())
            if best is None:
                return [fmt_q(target), len(sols), '-', '-', 'no ejecutado' if sols else msg]
            q_goal = np.degrees(best.q)
            print(f'  -> Ejecutando la más cercana: {fmt_q(q_goal)} ({best.base}, {best.elbow})')
            err = float('nan')
            if robot is not None:
                robot.move_to(list(q_goal) + [current()[4]], label='CI')
                fk = forward_kinematics(np.radians(robot.measured_average(0.5)[:4]), cfg.geometry)
                err = math.dist((fk['x'] * 1000, fk['y'] * 1000, fk['z'] * 1000), target[:3])
                print(f'  Error cartesiano final (FK de q medido): {err:.2f} mm')
            return [fmt_q(target), len(sols), fmt_q(q_goal), f'{best.base}, {best.elbow}',
                    f'{err:.2f} mm']

        rows = []
        if a.interactive:
            print('Ingrese: x y z phi   (mm, mm, mm, grados)   o  q para salir')
            while True:
                line = ask('> ')
                if line.lower() in ('q', 'quit', 'salir'):
                    break
                try:
                    target = [float(v) for v in line.replace(',', ' ').split()]
                    assert len(target) == 4
                except (ValueError, AssertionError):
                    print('Formato: 150 0 100 -90')
                    continue
                try:
                    rows.append(run(target))
                except SafetyError as exc:
                    print(exc)
        else:
            for target in cfg.raw['activity12_targets']:
                try:
                    rows.append(run([float(v) for v in target]))
                except SafetyError as exc:
                    print(exc)
        table = markdown_table(['Objetivo [x,y,z mm, phi°]', 'N° soluciones', 'q ejecutada [°]',
                                'Tipo', 'Error final / estado'], rows)
        out = cfg.results_dir / f'act12_{timestamp()}.md'
        out.write_text(table + '\n', encoding='utf-8')
        print('\n' + table + f'\n\nGuardado en {out}')
        if robot is not None:
            robot.go_home()
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        if robot is not None:
            from pincher_lab5.robot_interface import shutdown_robot
            shutdown_robot(robot)


if __name__ == '__main__':
    main()
