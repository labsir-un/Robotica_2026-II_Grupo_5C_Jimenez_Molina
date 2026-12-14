#!/usr/bin/env python3
"""Actividad 4: movimiento individual de articulaciones.

Modo interactivo (por defecto): se selecciona la articulación (1-5) y el ángulo.
Modo --demo: para cada articulación ejecuta tres posiciones dentro de los
límites seguros y regresa a la referencia después de cada una; guarda CSV y
gráficas en results_dir.
"""

import numpy as np

from pincher_lab5.common import ask, parse_args, plot_joints, save_log
from pincher_lab5.lab_config import JOINT_LABELS, SafetyError, fmt_q, timestamp
from pincher_lab5.robot_interface import init_robot, shutdown_robot
from pincher_lab5 import trajectories as tr


def demo(robot):
    cfg = robot.cfg
    out = cfg.results_dir / f'act04_{timestamp()}'
    out.mkdir(parents=True, exist_ok=True)
    robot.go_home()
    for j in range(robot.n):
        lo, hi = cfg.lower_deg[j], cfg.upper_deg[j]
        positions = [round(0.6 * lo, 1), round(0.6 * hi, 1), round(0.3 * hi, 1)]
        segs = []
        current = cfg.home_deg.copy()
        dt = 1.0 / cfg.rate_hz
        for p in positions:
            target = cfg.home_deg.copy()
            target[j] = p
            for a, b in ((current, target), (target, cfg.home_deg)):
                T = tr.min_duration(a, b, cfg.v_max_deg_s)
                segs.append(tr.point_to_point(a, b, T, dt))
                segs.append(tr.hold(b, 0.8, dt))
            current = cfg.home_deg.copy()
        traj = tr.concatenate(segs)
        log = robot.execute(traj, settle=0.5,
                            label=f'{JOINT_LABELS[j]}: {positions} y regreso a referencia')
        save_log(log, out / f'{JOINT_LABELS[j]}.csv')
        plot_joints(log, f'Actividad 4 - {JOINT_LABELS[j]} {positions} °',
                    out / f'{JOINT_LABELS[j]}.png', joints=[j])
        if log['interrupted']:
            break
    print(f'\nResultados en: {out}')


def interactive(robot):
    cfg = robot.cfg
    print('\nMovimiento individual. Comandos: número de articulación (1-5), h = HOME, q = salir')
    for j in range(robot.n):
        print(f'  {j+1}: {JOINT_LABELS[j]:7s} límites [{cfg.lower_deg[j]:.0f}, {cfg.upper_deg[j]:.0f}]°')
    while True:
        sel = ask('\nArticulación (1-5/h/q): ').lower()
        if sel in ('q', 'quit', 'salir'):
            break
        if sel == 'h':
            robot.go_home()
            continue
        if sel not in [str(i + 1) for i in range(robot.n)]:
            print('Opción no válida.')
            continue
        j = int(sel) - 1
        try:
            value = float(ask(f'Ángulo para {JOINT_LABELS[j]} [°]: '))
        except ValueError:
            print('Valor no numérico.')
            continue
        target = robot.last_cmd.copy()
        target[j] = value
        try:
            robot.move_to(target)
            print(f'Medido: {fmt_q(robot.measured())}')
        except SafetyError as exc:
            print(exc)


def main(args=None):
    a = parse_args(__doc__, lambda p: p.add_argument('--demo', action='store_true'))
    robot = None
    try:
        robot = init_robot(a.config, 'act04_individual', args)
        demo(robot) if a.demo else interactive(robot)
        robot.go_home()
    except SafetyError as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        shutdown_robot(robot)


if __name__ == '__main__':
    np.set_printoptions(precision=2, suppress=True)
    main()
