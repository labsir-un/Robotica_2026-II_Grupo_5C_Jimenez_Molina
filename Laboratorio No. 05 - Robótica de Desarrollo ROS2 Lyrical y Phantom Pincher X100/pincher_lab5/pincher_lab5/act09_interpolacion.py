#!/usr/bin/env python3
"""Actividad 9: interpolación lineal vs cúbica vs quíntica.

Mueve el robot entre dos configuraciones alejadas (activity9 en lab5.yaml)
con los tres perfiles y grafica posición, velocidad y aceleración articular
(planificadas) junto con la posición medida. Con --dry-run solo genera las
gráficas teóricas (no requiere ROS ni robot).
"""

import numpy as np

from pincher_lab5.common import markdown_table, parse_args, plt, save_log, tracking_errors
from pincher_lab5.lab_config import JOINT_LABELS, LabConfig, SafetyError, timestamp
from pincher_lab5 import trajectories as tr

METHODS = ['linear', 'cubic', 'quintic']
NAMES = {'linear': 'Lineal', 'cubic': 'Cúbica', 'quintic': 'Quíntica'}


def build(cfg, method):
    p = cfg.raw['activity9']
    dt = 1.0 / cfg.rate_hz
    q0 = np.asarray(p['q_start'], float)
    qf = np.asarray(p['q_end'], float)
    pad = 0.5  # reposo antes y después: evidencia el salto de velocidad del perfil lineal
    return tr.concatenate([tr.hold(q0, pad, dt),
                           tr.point_to_point(q0, qf, float(p['duration_s']), dt, method),
                           tr.hold(qf, pad, dt)])


def main(args=None):
    a = parse_args(__doc__, lambda p: p.add_argument('--dry-run', action='store_true'))
    robot = None
    try:
        if a.dry_run:
            cfg = LabConfig.load(a.config)
        else:
            from pincher_lab5.robot_interface import init_robot
            robot = init_robot(a.config, 'act09_interpolacion', args)
            cfg = robot.cfg
        out = cfg.results_dir / f'act09_{timestamp()}'
        out.mkdir(parents=True, exist_ok=True)
        p = cfg.raw['activity9']
        dq = np.abs(np.asarray(p['q_end']) - np.asarray(p['q_start']))
        j = int(np.argmax(dq[:4]))  # articulación con mayor desplazamiento
        plans = {m: build(cfg, m) for m in METHODS}
        logs, rows = {}, []
        for m, plan in plans.items():
            cfg.check(plan['q'][0])
            cfg.check(plan['q'][-1])
            if robot is not None:
                peak = float(np.max(np.abs(plan['qd'])))
                robot.set_speed_for(peak)
                robot.move_to(plan['q'][0], label='inicio')
                logs[m] = robot.execute(plan, settle=0.5, label=f'Interpolación {NAMES[m]}')
                save_log(logs[m], out / f'{m}.csv')
                robot.set_servo_speed()
            met = tr.smoothness_metrics(plan['t'], plan['q'][:, j])
            err = tracking_errors(logs[m], j) if m in logs else {'max': float('nan'),
                                                                 'rmse': float('nan')}
            rows.append([NAMES[m], met['max_vel'], met['max_acc'], met['rms_jerk'],
                         err['max'], err['rmse']])

        fig, axes = plt.subplots(3, len(METHODS), figsize=(13, 8), sharex=True)
        for c, m in enumerate(METHODS):
            plan = plans[m]
            t = plan['t']
            # derivadas numéricas para que el lineal muestre los picos en los extremos
            qd = np.gradient(plan['q'][:, j], t)
            qdd = np.gradient(qd, t)
            axes[0, c].plot(t, plan['q'][:, j], label='deseada')
            if m in logs and len(logs[m]['t_meas']):
                axes[0, c].plot(logs[m]['t_meas'], logs[m]['q_meas'][:, j], '.', ms=3,
                                label='medida')
            axes[1, c].plot(t, qd)
            axes[2, c].plot(t, qdd)
            axes[0, c].set_title(NAMES[m])
            axes[2, c].set_xlabel('t [s]')
            for r in range(3):
                axes[r, c].grid(alpha=0.3)
        axes[0, 0].set_ylabel(f'{JOINT_LABELS[j]} q [°]')
        axes[1, 0].set_ylabel('dq/dt [°/s]')
        axes[2, 0].set_ylabel('d²q/dt² [°/s²]')
        axes[0, 0].legend(fontsize=8)
        fig.suptitle('Actividad 9 - Comparación de interpolaciones')
        fig.tight_layout()
        fig.savefig(out / 'interpolacion.png', dpi=130)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(8, 4))
        for m in METHODS:
            ax.plot(plans[m]['t'], plans[m]['q'][:, j], label=NAMES[m])
        ax.set_xlabel('t [s]')
        ax.set_ylabel(f'{JOINT_LABELS[j]} [°]')
        ax.grid(alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(out / 'interpolacion_superpuesta.png', dpi=130)
        plt.close(fig)

        table = markdown_table(['Método', 'Vel. máx [°/s]', 'Acel. máx [°/s²]',
                                'Jerk RMS [°/s³]', 'Error máx [°]', 'RMSE [°]'], rows)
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
        if robot is not None or not a.dry_run:
            from pincher_lab5.robot_interface import shutdown_robot
            shutdown_robot(robot)


if __name__ == '__main__':
    main()
