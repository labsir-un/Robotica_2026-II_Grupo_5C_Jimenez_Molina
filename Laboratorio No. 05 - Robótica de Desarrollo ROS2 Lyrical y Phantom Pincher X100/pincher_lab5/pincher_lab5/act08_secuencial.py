#!/usr/bin/env python3
"""Actividad 8: movimiento secuencial vs simultáneo.

Lleva el robot de HOME a una configuración de la Actividad 7 de dos formas:
  1. simultánea (todas las articulaciones a la vez, quíntica sincronizada);
  2. secuencial (base -> hombro -> codo -> muñeca -> pinza).
Compara tiempo de ejecución, longitud y forma de la trayectoria del TCP y
suavidad (jerk RMS del TCP planificado y aceleración máxima articular).
"""

import numpy as np

from pincher_lab5.common import (markdown_table, parse_args, path_length, plot_joints,
                                 plt, save_log, tcp_path)
from pincher_lab5.lab_config import SafetyError, fmt_q, timestamp
from pincher_lab5.robot_interface import init_robot, shutdown_robot
from pincher_lab5 import trajectories as tr


def tcp_jerk(traj, geo):
    pts = tcp_path(traj['q'], geo)
    t = traj['t']
    if len(t) < 4:
        return float('nan')
    v = np.gradient(pts, t, axis=0)
    acc = np.gradient(v, t, axis=0)
    jerk = np.gradient(acc, t, axis=0)
    return float(np.sqrt(np.mean(np.sum(jerk ** 2, axis=1))))


def main(args=None):
    a = parse_args(__doc__, lambda p: p.add_argument('--config-index', type=int, default=2,
                                                     help='Configuración 1-5 de la Actividad 7'))
    robot = None
    try:
        robot = init_robot(a.config, 'act08_secuencial', args)
        cfg = robot.cfg
        geo = cfg.geometry
        dt = 1.0 / cfg.rate_hz
        q_target = np.asarray(cfg.raw['activity7_configs'][a.config_index - 1], float)
        cfg.check(q_target)
        out = cfg.results_dir / f'act08_{timestamp()}'
        out.mkdir(parents=True, exist_ok=True)
        home = cfg.home_deg

        plans = {
            'simultaneo': tr.point_to_point(home, q_target,
                                            tr.min_duration(home, q_target, cfg.v_max_deg_s), dt),
            'secuencial': tr.sequential(home, q_target, [0, 1, 2, 3, 4], cfg.v_max_deg_s, dt),
        }
        logs, rows = {}, []
        for name, plan in plans.items():
            robot.go_home()
            log = robot.execute(plan, settle=cfg.settle_s, label=f'{name} -> {fmt_q(q_target)}')
            logs[name] = log
            save_log(log, out / f'{name}.csv')
            plot_joints(log, f'Actividad 8 - {name}', out / f'{name}_articulaciones.png')
            plan_path = tcp_path(plan['q'], geo)
            meas_path = tcp_path(log['q_meas'], geo)
            metrics = tr.smoothness_metrics(plan['t'], plan['q'])
            rows.append([name, float(plan['t'][-1]), float(log['duration']),
                         path_length(plan_path) * 1000, path_length(meas_path) * 1000,
                         metrics['max_acc'], tcp_jerk(plan, geo) * 1000])
            if log['interrupted']:
                break
        robot.go_home()

        fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))
        for name, plan in plans.items():
            p = tcp_path(plan['q'], geo) * 1000
            for ax, (i, k, lx, ly) in zip(axes, [(0, 1, 'x', 'y'), (0, 2, 'x', 'z'),
                                                 (1, 2, 'y', 'z')]):
                ax.plot(p[:, i], p[:, k], label=f'{name} (plan)')
                if name in logs:
                    m = tcp_path(logs[name]['q_meas'], geo) * 1000
                    if len(m):
                        ax.plot(m[:, i], m[:, k], '.', ms=2, label=f'{name} (medido)')
                ax.set_xlabel(f'{lx} [mm]')
                ax.set_ylabel(f'{ly} [mm]')
                ax.axis('equal')
                ax.grid(alpha=0.3)
        axes[0].legend(fontsize=7)
        fig.suptitle(f'Actividad 8 - Trayectoria del TCP hacia {fmt_q(q_target)}')
        fig.tight_layout()
        fig.savefig(out / 'tcp_comparacion.png', dpi=130)
        plt.close(fig)

        table = markdown_table(['Modo', 'T plan [s]', 'T real [s]', 'Recorrido TCP plan [mm]',
                                'Recorrido TCP medido [mm]', 'Acel. art. máx [°/s²]',
                                'Jerk RMS TCP [mm/s³]'], rows)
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
