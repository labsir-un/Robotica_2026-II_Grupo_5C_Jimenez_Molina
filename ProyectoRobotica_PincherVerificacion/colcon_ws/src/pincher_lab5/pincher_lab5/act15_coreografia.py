#!/usr/bin/env python3
"""Actividad 15: coreografía robótica sincronizada con la canción.

Lee config/coreografia.yaml: una lista de keyframes {t, q, nota} donde t es el
instante (s) de la canción en que el robot debe estar en q. Entre keyframes se
interpola con quínticas (reposo en cada keyframe = acento del movimiento).

Validaciones antes de mover: inicia y termina en HOME, duración >= 45 s, usa
las 5 articulaciones, respeta límites en TODOS los puntos interpolados y la
velocidad requerida no supera v_max_choreo.

  ros2 run pincher_lab5 act15_coreografia --dry-run          # solo valida y grafica
  ros2 run pincher_lab5 act15_coreografia --audio cancion.mp3 --audio-offset 0.0
"""

import shutil
import subprocess
import time
from pathlib import Path

import numpy as np
import yaml

from pincher_lab5.common import parse_args, plt
from pincher_lab5.lab_config import JOINT_LABELS, LabConfig, SafetyError, timestamp
from pincher_lab5 import trajectories as tr


def load_choreo(path):
    data = yaml.safe_load(Path(path).expanduser().read_text(encoding='utf-8'))
    frames = data['keyframes']
    times = [float(f['t']) for f in frames]
    qs = [np.asarray(f['q'], float) for f in frames]
    notes = [str(f.get('nota', '')) for f in frames]
    return data, times, qs, notes


def validate(cfg, data, times, qs, plan):
    problems = []
    home = cfg.home_deg
    if not np.allclose(qs[0], home, atol=1.0) or not np.allclose(qs[-1], home, atol=1.0):
        problems.append('Debe iniciar y terminar en HOME (posición segura).')
    if times[-1] - times[0] < float(data.get('duracion_minima_s', 45)):
        problems.append(f'Duración {times[-1]-times[0]:.1f} s < {data.get("duracion_minima_s", 45)} s.')
    span = np.ptp(np.array(qs), axis=0)
    for j, s in enumerate(span):
        if s < 5.0:
            problems.append(f'{JOINT_LABELS[j]} casi no se usa (rango {s:.1f}°).')
    for k, q in enumerate(plan['q']):
        msgs = cfg.limit_violations(q)
        if msgs:
            problems.append(f't={plan["t"][k]:.2f}s: ' + '; '.join(msgs))
            break
    v_peak = float(np.max(np.abs(plan['qd'])))
    v_lim = float(data.get('v_max_choreo_deg_s', 120.0))
    if v_peak > v_lim:
        problems.append(f'Velocidad pico {v_peak:.0f}°/s > {v_lim:.0f}°/s: separe más los keyframes.')
    return problems, v_peak


def start_audio(path, offset):
    for player, extra in (('ffplay', ['-nodisp', '-autoexit', '-loglevel', 'quiet', '-ss']),
                          ('mpv', ['--no-video', '--really-quiet', '--start='])):
        if shutil.which(player):
            if player == 'ffplay':
                cmd = [player] + extra + [str(offset), str(path)]
            else:
                cmd = [player, extra[0], extra[1], f'{extra[2]}{offset}', str(path)]
            return subprocess.Popen(cmd)
    print('No se encontró ffplay ni mpv (sudo apt install ffmpeg). Se ejecuta sin audio.')
    return None


def main(args=None):
    def extra(p):
        p.add_argument('--choreo', default=None, help='YAML de la coreografía')
        p.add_argument('--audio', default=None, help='Archivo de audio de la canción')
        p.add_argument('--audio-offset', type=float, default=0.0,
                       help='Segundo de la canción donde empieza t=0')
        p.add_argument('--dry-run', action='store_true')
    a = parse_args(__doc__, extra)
    robot = None
    player = None
    try:
        cfg = LabConfig.load(a.config)
        choreo_path = a.choreo or str(Path(cfg.path).parent / 'coreografia.yaml')
        data, times, qs, notes = load_choreo(choreo_path)
        dt = 1.0 / cfg.rate_hz
        plan = tr.via_points(qs, times, dt, 'quintic')
        problems, v_peak = validate(cfg, data, times, qs, plan)
        print(f'Coreografía "{data.get("titulo", "")}" : {len(qs)} keyframes, '
              f'{plan["t"][-1]:.1f} s, velocidad pico {v_peak:.0f}°/s')
        out = cfg.results_dir / f'act15_{timestamp()}'
        out.mkdir(parents=True, exist_ok=True)

        fig, axes = plt.subplots(5, 1, figsize=(12, 10), sharex=True)
        for j in range(5):
            axes[j].plot(plan['t'], plan['q'][:, j])
            axes[j].plot(times, [q[j] for q in qs], 'o', ms=4)
            axes[j].axhspan(cfg.lower_deg[j], cfg.upper_deg[j], color='g', alpha=0.05)
            axes[j].set_ylabel(f'{JOINT_LABELS[j]} [°]')
            axes[j].grid(alpha=0.3)
        for t, n in zip(times, notes):
            if n:
                axes[0].annotate(n, (t, axes[0].get_ylim()[1]), fontsize=6, rotation=60)
        axes[-1].set_xlabel('t [s] (tiempo de la canción)')
        fig.suptitle('Actividad 15 - Coreografía planificada')
        fig.tight_layout()
        fig.savefig(out / 'coreografia.png', dpi=130)
        plt.close(fig)
        print(f'Gráfica: {out / "coreografia.png"}')

        if problems:
            print('\nLa coreografía NO es válida:')
            for p in problems:
                print('  - ' + p)
            return
        print('Validación OK.')
        if a.dry_run:
            return

        from pincher_lab5.robot_interface import init_robot
        robot = init_robot(a.config, 'act15_coreografia', args)
        robot.go_home()
        units = robot.set_speed_for(v_peak)
        print(f'Moving Speed ajustado a {units}. Inicia en 3 s...')
        time.sleep(3.0)
        if a.audio:
            player = start_audio(a.audio, a.audio_offset)
            time.sleep(0.15)  # latencia aproximada de arranque del reproductor
        log = robot.execute(plan, label='Coreografía')
        robot.set_servo_speed()
        from pincher_lab5.common import plot_joints, save_log
        save_log(log, out / 'coreografia_ejecutada.csv')
        plot_joints(log, 'Actividad 15 - Coreografía ejecutada', out / 'coreografia_ejecutada.png')
        robot.go_home()
        print(f'Resultados en: {out}')
    except SafetyError as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        if player is not None and player.poll() is None:
            player.terminate()
        if robot is not None:
            from pincher_lab5.robot_interface import shutdown_robot
            shutdown_robot(robot)


if __name__ == '__main__':
    main()
