#!/usr/bin/env python3
"""Actividad 7: movimiento simultáneo de todas las articulaciones.

Ejecuta las configuraciones de ``activity7_configs`` (lab5.yaml) con una
trayectoria quíntica sincronizada: todas las articulaciones arrancan y terminan
al mismo tiempo. Antes de mover verifica límites articulares y altura mínima;
las configuraciones inseguras se reportan y NO se ejecutan (modifíquelas en
lab5.yaml y justifique el cambio en el informe).
"""

import numpy as np

from pincher_lab5.common import (markdown_table, parse_args, path_length, plot_joints,
                                 plt, save_log, tcp_path)
from pincher_lab5.kinematics import forward_kinematics
from pincher_lab5.lab_config import SafetyError, fmt_q, timestamp
from pincher_lab5.robot_interface import init_robot, shutdown_robot


def main(args=None):
    a = parse_args(__doc__, lambda p: p.add_argument('--only', default='',
                                                     help='Índices 1-5 separados por coma'))
    robot = None
    try:
        robot = init_robot(a.config, 'act07_simultaneo', args)
        cfg = robot.cfg
        out = cfg.results_dir / f'act07_{timestamp()}'
        out.mkdir(parents=True, exist_ok=True)
        configs = cfg.raw['activity7_configs']
        selected = [int(i) - 1 for i in a.only.split(',')] if a.only else range(len(configs))
        rows = []
        fig = plt.figure(figsize=(7, 6))
        ax3 = fig.add_subplot(111, projection='3d')
        robot.go_home()
        for i in selected:
            q = np.asarray(configs[i], float)
            problems = cfg.limit_violations(q)
            if problems:
                print(f'Config {i+1} {fmt_q(q)} NO SEGURA: {"; ".join(problems)}')
                rows.append([i + 1, fmt_q(q), 'no ejecutada', '-', '-', '; '.join(problems)])
                continue
            log = robot.move_to(q, label=f'Config {i+1} {fmt_q(q)}')
            q_meas = robot.measured_average(0.5)
            path = tcp_path(log['q_meas'], cfg.geometry)
            fk = forward_kinematics(np.radians(q[:4]), cfg.geometry)
            save_log(log, out / f'config{i+1}.csv')
            plot_joints(log, f'Actividad 7 - configuración {i+1} {fmt_q(q)}', out / f'config{i+1}.png')
            if len(path):
                ax3.plot(path[:, 0] * 1000, path[:, 1] * 1000, path[:, 2] * 1000, label=f'C{i+1}')
            rows.append([i + 1, fmt_q(q), f'{log["duration"]:.2f}',
                         f'{path_length(path)*1000:.1f}',
                         f'({fk["x"]*1000:.0f}, {fk["y"]*1000:.0f}, {fk["z"]*1000:.0f})',
                         f'medido {fmt_q(q_meas)}'])
            robot.go_home()
            if log['interrupted']:
                break
        ax3.set_xlabel('x [mm]')
        ax3.set_ylabel('y [mm]')
        ax3.set_zlabel('z [mm]')
        ax3.legend()
        ax3.set_title('Trayectoria del TCP (HOME -> configuración)')
        fig.savefig(out / 'tcp_3d.png', dpi=130)
        plt.close(fig)
        table = markdown_table(['#', 'q deseada [°]', 'Tiempo [s]', 'Recorrido TCP [mm]',
                                'TCP FK (x,y,z) [mm]', 'Observación'], rows)
        (out / 'resumen.md').write_text(table + '\n', encoding='utf-8')
        print('\n' + table + f'\n\nResultados en: {out}')
    except SafetyError as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        shutdown_robot(robot)


if __name__ == '__main__':
    main()
