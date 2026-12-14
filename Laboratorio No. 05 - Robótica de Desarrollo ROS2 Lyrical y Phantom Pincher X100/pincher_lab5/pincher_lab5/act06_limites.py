#!/usr/bin/env python3
"""Actividad 6: determinación experimental de límites seguros.

Jog paso a paso de una articulación (con los límites absolutos ``hard_limits``
y la verificación de altura mínima). El operador detiene el avance ANTES de
llegar al tope mecánico y registra el valor. El límite seguro se obtiene
restando un margen. Con --apply se escriben en lab5.yaml.

Comandos:  +  avanzar   -  retroceder   p N  paso N°   l  registrar inferior
           u  registrar superior   n  siguiente articulación   q  terminar
"""

import re

import numpy as np

from pincher_lab5.common import ask, markdown_table, parse_args
from pincher_lab5.lab_config import JOINT_LABELS, SafetyError, timestamp
from pincher_lab5.robot_interface import init_robot, shutdown_robot


def apply_limits(path, lower, upper):
    with open(path, 'r', encoding='utf-8') as fh:
        text = fh.read()
    fmt = lambda v: '[' + ', '.join(f'{x:7.1f}' for x in v) + ']'  # noqa: E731
    block = re.search(r'safe_limits_deg:\s*\n\s*lower:\s*\[[^\]]*\]\s*\n\s*upper:\s*\[[^\]]*\]', text)
    if not block:
        raise RuntimeError('No se encontró safe_limits_deg en ' + path)
    new = (f'safe_limits_deg:\n    lower: {fmt(lower)}\n    upper: {fmt(upper)}')
    text = text[:block.start()] + new + text[block.end():]
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)


def main(args=None):
    def extra(p):
        p.add_argument('--joints', default='1,2,3,4,5')
        p.add_argument('--margin', type=float, default=10.0, help='Margen de seguridad [°]')
        p.add_argument('--step', type=float, default=5.0)
        p.add_argument('--apply', action='store_true')
    a = parse_args(__doc__, extra)
    robot = None
    try:
        robot = init_robot(a.config, 'act06_limites', args)
        cfg = robot.cfg
        robot.set_servo_speed(min(cfg.servo_speed, 60))  # lento para buscar topes
        lower, upper = cfg.lower_deg.copy(), cfg.upper_deg.copy()
        found_lo, found_hi = {}, {}
        print(__doc__)
        robot.go_home()
        for j in [int(v) - 1 for v in a.joints.split(',')]:
            step = a.step
            print(f'\n=== {JOINT_LABELS[j]} === (límite absoluto '
                  f'[{cfg.hard_lower_deg[j]:.0f}, {cfg.hard_upper_deg[j]:.0f}]°)')
            while True:
                cmd = ask(f'{JOINT_LABELS[j]} q={robot.last_cmd[j]:7.1f}° '
                          f'(medido {robot.measured()[j]:7.1f}°) > ').lower()
                if cmd in ('+', '-'):
                    target = robot.last_cmd.copy()
                    target[j] += step if cmd == '+' else -step
                    try:
                        robot.move_to(target, hard=True, settle=0.3, duration=max(0.6, step / 15))
                    except SafetyError as exc:
                        print(exc)
                elif cmd.startswith('p'):
                    try:
                        step = abs(float(cmd.split()[1]))
                    except (IndexError, ValueError):
                        print('Uso: p 2.5')
                elif cmd == 'l':
                    found_lo[j] = float(robot.measured()[j])
                    print(f'Inferior registrado: {found_lo[j]:.1f}°')
                elif cmd == 'u':
                    found_hi[j] = float(robot.measured()[j])
                    print(f'Superior registrado: {found_hi[j]:.1f}°')
                elif cmd in ('n', 'q'):
                    break
            robot.move_to(cfg.home_deg, hard=True, label='HOME')
            if cmd == 'q':
                break

        rows = []
        for j in range(robot.n):
            if j in found_lo:
                lower[j] = found_lo[j] + a.margin
            if j in found_hi:
                upper[j] = found_hi[j] - a.margin
            rows.append([JOINT_LABELS[j], found_lo.get(j, float('nan')), found_hi.get(j, float('nan')),
                         float(lower[j]), float(upper[j]), a.margin])
        table = markdown_table(['Articulación', 'Tope inferior obs. [°]', 'Tope superior obs. [°]',
                                'Límite inferior [°]', 'Límite superior [°]', 'Margen [°]'], rows)
        out = cfg.results_dir / f'act06_{timestamp()}.md'
        out.write_text(table + '\n', encoding='utf-8')
        print('\n' + table + f'\n\nGuardado en {out}')
        if np.any(lower >= upper):
            print('ADVERTENCIA: algún límite inferior es mayor o igual al superior; no se aplica.')
        elif a.apply:
            apply_limits(cfg.path, lower, upper)
            print(f'Límites escritos en {cfg.path}')
    except SafetyError as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        shutdown_robot(robot)


if __name__ == '__main__':
    main()
