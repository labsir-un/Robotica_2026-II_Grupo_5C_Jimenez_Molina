#!/usr/bin/env python3
"""Actividad 5: calibración de cero y error articular.

Para cada articulación envía 5 posiciones repartidas en el 80 % del rango
seguro (las demás en HOME), espera a que se estabilice, promedia la posición
reportada por el servomotor y calcula e = q_deseado - q_medido.

Resultados: CSV, tabla Markdown, gráfica deseado vs medido y el archivo
``offsets_sugeridos.yaml``. Con --apply se escribe la corrección en lab5.yaml
(zero_offsets_deg = offset_actual + error_promedio). Ejecute de nuevo sin
--apply para mostrar el error después de la corrección.
"""

import re

import numpy as np

from pincher_lab5.common import markdown_table, parse_args, plt
from pincher_lab5.lab_config import JOINT_LABELS, SafetyError, save_csv, timestamp
from pincher_lab5.robot_interface import init_robot, shutdown_robot


def apply_offsets(config_path: str, offsets) -> None:
    with open(config_path, 'r', encoding='utf-8') as fh:
        text = fh.read()
    line = 'zero_offsets_deg: [' + ', '.join(f'{v:.2f}' for v in offsets) + ']'
    text, n = re.subn(r'zero_offsets_deg:\s*\[[^\]]*\]', line, text, count=1)
    if n != 1:
        raise RuntimeError('No se encontró zero_offsets_deg en ' + config_path)
    with open(config_path, 'w', encoding='utf-8') as fh:
        fh.write(text)


def main(args=None):
    def extra(p):
        p.add_argument('--joints', default='1,2,3,4,5', help='Ej: 1,2,3')
        p.add_argument('--fraction', type=float, default=0.8)
        p.add_argument('--apply', action='store_true', help='Escribe offsets en lab5.yaml')
    a = parse_args(__doc__, extra)
    joints = [int(v) - 1 for v in a.joints.split(',')]
    robot = None
    try:
        robot = init_robot(a.config, 'act05_calibracion', args)
        cfg = robot.cfg
        out = cfg.results_dir / f'act05_{timestamp()}'
        out.mkdir(parents=True, exist_ok=True)
        rows, summary = [], []
        data = {}
        robot.go_home()
        for j in joints:
            lo, hi = cfg.lower_deg[j] * a.fraction, cfg.upper_deg[j] * a.fraction
            desired = np.round(np.linspace(lo, hi, 5), 1)
            measured = []
            for qd in desired:
                target = cfg.home_deg.copy()
                target[j] = qd
                robot.move_to(target, label=f'{JOINT_LABELS[j]} -> {qd:.1f}°')
                qm = robot.measured_average(0.6)[j]
                measured.append(qm)
                rows.append([JOINT_LABELS[j], float(qd), float(qm), float(qd - qm)])
                print(f'  {JOINT_LABELS[j]}: deseado {qd:7.2f}°  medido {qm:7.2f}°  e={qd-qm:6.2f}°')
            robot.go_home()
            measured = np.array(measured)
            e = desired - measured
            k, b = np.polyfit(desired, measured, 1)
            data[j] = (desired, measured)
            summary.append([JOINT_LABELS[j], float(np.max(np.abs(e))), float(np.mean(e)),
                            float(np.mean(np.abs(e))), float(-b), float(k)])

        save_csv(out / 'calibracion.csv', ['articulacion', 'q_deseado_deg', 'q_medido_deg',
                                           'error_deg'], rows)
        table = markdown_table(['Articulación', 'Error máx |e| [°]', 'Error promedio e [°]',
                                'Error abs. promedio [°]', 'Desplazamiento de cero -b [°]',
                                'Pendiente k'], summary)
        (out / 'resumen.md').write_text(table + '\n', encoding='utf-8')
        print('\n' + table)

        fig, axes = plt.subplots(1, len(joints), figsize=(3.6 * len(joints), 3.6), squeeze=False)
        for ax, j in zip(axes[0], joints):
            d, m = data[j]
            ax.plot(d, d, 'k--', lw=1, label='ideal')
            ax.plot(d, m, 'o-', label='medida')
            ax.set_title(JOINT_LABELS[j])
            ax.set_xlabel('q deseada [°]')
            ax.set_ylabel('q medida [°]')
            ax.grid(alpha=0.3)
        axes[0, 0].legend(fontsize=8)
        fig.suptitle('Actividad 5 - Posición deseada vs medida')
        fig.tight_layout()
        fig.savefig(out / 'calibracion.png', dpi=130)
        plt.close(fig)

        new_offsets = cfg.zero_offsets_deg.copy()
        for row in summary:
            j = JOINT_LABELS.index(row[0])
            new_offsets[j] += row[2]  # error promedio
        snippet = 'zero_offsets_deg: [' + ', '.join(f'{v:.2f}' for v in new_offsets) + ']\n'
        (out / 'offsets_sugeridos.yaml').write_text(snippet, encoding='utf-8')
        print(f'\nCorrección sugerida -> {snippet}')
        if a.apply:
            apply_offsets(cfg.path, new_offsets)
            print(f'Escrito en {cfg.path}. Ejecute de nuevo para verificar la corrección.')
        print(f'Resultados en: {out}')
    except SafetyError as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        shutdown_robot(robot)


if __name__ == '__main__':
    main()
