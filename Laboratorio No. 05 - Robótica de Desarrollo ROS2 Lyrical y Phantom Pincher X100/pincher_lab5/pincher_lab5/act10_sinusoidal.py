#!/usr/bin/env python3
"""Actividad 10: trayectoria sinusoidal de una articulación.

q(t) = q0 + A sin(2 pi f t), cuatro pruebas (2 amplitudes x 2 frecuencias).
Para cada prueba grafica posición deseada y medida y calcula error máximo y
error cuadrático medio (RMSE). Con --dry-run solo genera las consignas.
"""

import numpy as np

from pincher_lab5.common import markdown_table, parse_args, plt, save_log, tracking_errors
from pincher_lab5.lab_config import JOINT_LABELS, LabConfig, SafetyError, timestamp
from pincher_lab5 import trajectories as tr


def main(args=None):
    def extra(p):
        p.add_argument('--dry-run', action='store_true')
        p.add_argument('--joint', type=int, default=None, help='1-4 (por defecto lab5.yaml)')
    a = parse_args(__doc__, extra)
    robot = None
    try:
        if a.dry_run:
            cfg = LabConfig.load(a.config)
        else:
            from pincher_lab5.robot_interface import init_robot
            robot = init_robot(a.config, 'act10_sinusoidal', args)
            cfg = robot.cfg
        p = cfg.raw['activity10']
        j = (a.joint - 1) if a.joint else int(p['joint'])
        q0 = float(p['q0_deg'])
        dt = 1.0 / cfg.rate_hz
        out = cfg.results_dir / f'act10_{timestamp()}'
        out.mkdir(parents=True, exist_ok=True)

        tests = [(A, f) for A in p['amplitudes_deg'] for f in p['frequencies_hz']]
        for A, f in tests:  # verificación previa de TODAS las pruebas
            for value in (q0 - A, q0 + A):
                q = cfg.home_deg.copy()
                q[j] = value
                cfg.check(q)

        rows = []
        fig, axes = plt.subplots(len(tests), 2, figsize=(13, 2.8 * len(tests)), squeeze=False)
        for k, (A, f) in enumerate(tests):
            duration = float(p['cycles']) / f
            sine = tr.sinusoid(q0, A, f, duration, dt)
            q_full = np.tile(cfg.home_deg, (len(sine['t']), 1))
            q_full[:, j] = sine['q'][:, 0]
            plan = {'t': sine['t'], 'q': q_full}
            label = f'A={A:g}° f={f:g} Hz'
            if robot is not None:
                start = cfg.home_deg.copy()
                start[j] = q0
                robot.move_to(start, label='q0')
                units = robot.set_speed_for(A * 2 * np.pi * f)
                log = robot.execute(plan, settle=0.5, label=f'Seno {label} (servo speed {units})')
                robot.set_servo_speed()
                save_log(log, out / f'seno_A{A:g}_f{f:g}.csv')
                err = tracking_errors(log, j)
                rows.append([label, err['max'], err['rmse'], err['mean']])
                axes[k, 0].plot(log['t_sent'], log['q_sent'][:, j], label='deseada')
                axes[k, 0].plot(log['t_meas'], log['q_meas'][:, j], '.', ms=3, label='medida')
                if 'e' in err:
                    axes[k, 1].plot(err['t'], err['e'])
                if log['interrupted']:
                    break
            else:
                axes[k, 0].plot(plan['t'], plan['q'][:, j], label='deseada')
                rows.append([label, float('nan'), float('nan'), float('nan')])
            axes[k, 0].set_ylabel(f'{JOINT_LABELS[j]} [°]')
            axes[k, 0].set_title(label)
            axes[k, 1].set_ylabel('e = q_d - q_m [°]')
            for c in range(2):
                axes[k, c].grid(alpha=0.3)
        axes[0, 0].legend(fontsize=8)
        axes[-1, 0].set_xlabel('t [s]')
        axes[-1, 1].set_xlabel('t [s]')
        fig.suptitle(f'Actividad 10 - Trayectoria sinusoidal ({JOINT_LABELS[j]}, q0={q0:g}°)')
        fig.tight_layout()
        fig.savefig(out / 'sinusoidal.png', dpi=130)
        plt.close(fig)

        table = markdown_table(['Prueba', 'Error máx [°]', 'RMSE [°]', 'Error medio [°]'], rows)
        (out / 'resumen.md').write_text(table + '\n', encoding='utf-8')
        print('\n' + table + f'\n\nResultados en: {out}')
        if robot is not None:
            robot.go_home()
    except SafetyError as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        if not a.dry_run:
            from pincher_lab5.robot_interface import shutdown_robot
            shutdown_robot(robot)


if __name__ == '__main__':
    main()
