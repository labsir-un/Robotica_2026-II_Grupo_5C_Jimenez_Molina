#!/usr/bin/env python3
"""Actividad 13: enseñanza y repetición de poses (archivo YAML).

Comandos:
  j N D            mueve la articulación N (1-5) D grados (relativo)
  a q1 q2 q3 q4 q5 mueve a una configuración absoluta [°]
  x X Y Z PHI      mueve el TCP con cinemática inversa [mm, °]
  save NOMBRE      guarda la configuración actual con un nombre
  list             lista las poses guardadas
  goto NOMBRE      va a una pose guardada
  del NOMBRE       borra una pose
  time T           tiempo de transición entre poses [s]
  play [N]         reproduce las poses en el orden registrado (N veces)
                   -> Ctrl+C DETIENE la reproducción y deja el robot quieto
  home             va a HOME
  quit             guarda y sale
"""

import math
from pathlib import Path

import numpy as np
import yaml

from pincher_lab5.common import ask, parse_args
from pincher_lab5.kinematics import inverse_kinematics, select_closest
from pincher_lab5.lab_config import SafetyError, fmt_q
from pincher_lab5.robot_interface import init_robot, shutdown_robot
from pincher_lab5 import trajectories as tr


class PoseBook:
    def __init__(self, path: Path):
        self.path = path
        self.poses = []
        self.transition = 2.0
        if path.exists():
            data = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
            self.transition = float(data.get('transition_time_s', 2.0))
            self.poses = [{'name': p['name'], 'q_deg': [float(v) for v in p['q_deg']]}
                          for p in data.get('poses', [])]

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {'transition_time_s': self.transition,
                'poses': [{'name': p['name'], 'q_deg': [round(v, 2) for v in p['q_deg']]}
                          for p in self.poses]}
        self.path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
                             encoding='utf-8')

    def find(self, name):
        return next((p for p in self.poses if p['name'] == name), None)


def main(args=None):
    a = parse_args(__doc__, lambda p: p.add_argument('--file', default=None,
                                                     help='YAML de poses'))
    robot = None
    try:
        robot = init_robot(a.config, 'act13_ensenanza', args)
        cfg = robot.cfg
        book = PoseBook(Path(a.file).expanduser() if a.file else cfg.results_dir / 'poses.yaml')
        print(__doc__)
        print(f'Archivo de poses: {book.path} ({len(book.poses)} poses cargadas)')
        robot.go_home()
        while True:
            parts = ask(f'[{len(book.poses)} poses | T={book.transition:.1f}s] > ').split()
            if not parts:
                continue
            cmd, rest = parts[0].lower(), parts[1:]
            try:
                if cmd == 'j' and len(rest) == 2:
                    target = robot.last_cmd.copy()
                    target[int(rest[0]) - 1] += float(rest[1])
                    robot.move_to(target)
                elif cmd == 'a' and len(rest) == 5:
                    robot.move_to([float(v) for v in rest])
                elif cmd == 'x' and len(rest) == 4:
                    x, y, z, phi = (float(v) for v in rest)
                    sols, msg = inverse_kinematics(x / 1000, y / 1000, z / 1000,
                                                   math.radians(phi), cfg.geometry,
                                                   math.radians(robot.last_cmd[0]))
                    for s in sols:
                        s.within_limits = not cfg.limit_violations(
                            list(np.degrees(s.q)) + [robot.last_cmd[4]])
                    best = select_closest(sols, np.radians(robot.last_cmd))
                    if best is None:
                        print(msg if not sols else 'Sin solución dentro de límites.')
                    else:
                        robot.move_to(list(np.degrees(best.q)) + [robot.last_cmd[4]])
                elif cmd == 'save' and rest:
                    name = ' '.join(rest)
                    q = [float(v) for v in robot.measured_average(0.4)]
                    if book.find(name):
                        book.find(name)['q_deg'] = q
                    else:
                        book.poses.append({'name': name, 'q_deg': q})
                    book.save()
                    print(f'Pose "{name}" = {fmt_q(q)} guardada ({len(book.poses)} en total).')
                elif cmd == 'list':
                    for i, p in enumerate(book.poses, 1):
                        print(f'  {i:2d}. {p["name"]:15s} {fmt_q(p["q_deg"])}')
                elif cmd == 'goto' and rest:
                    pose = book.find(' '.join(rest))
                    if pose:
                        robot.move_to(pose['q_deg'], duration=book.transition)
                    else:
                        print('No existe esa pose.')
                elif cmd == 'del' and rest:
                    pose = book.find(' '.join(rest))
                    if pose:
                        book.poses.remove(pose)
                        book.save()
                elif cmd == 'time' and rest:
                    book.transition = max(0.3, float(rest[0]))
                    book.save()
                elif cmd == 'play':
                    reps = int(rest[0]) if rest else 1
                    if len(book.poses) < 8:
                        print(f'Aviso: la guía pide al menos 8 poses (hay {len(book.poses)}).')
                    for p in book.poses:
                        cfg.check(p['q_deg'])
                    dt = 1.0 / cfg.rate_hz
                    seq = [robot.last_cmd] + [np.asarray(p['q_deg']) for p in book.poses] * reps
                    segs = []
                    for q0, q1 in zip(seq[:-1], seq[1:]):
                        T = max(book.transition, tr.min_duration(q0, q1, cfg.v_max_deg_s * 2))
                        segs += [tr.point_to_point(q0, q1, T, dt), tr.hold(q1, 0.3, dt)]
                    log = robot.execute(tr.concatenate(segs), label='Reproducción de poses')
                    print('Reproducción DETENIDA.' if log['interrupted'] else 'Reproducción terminada.')
                elif cmd == 'home':
                    robot.go_home()
                elif cmd in ('quit', 'q', 'salir'):
                    book.save()
                    break
                else:
                    print('Comando no reconocido. Escriba quit para salir; ver ayuda arriba.')
            except SafetyError as exc:
                print(exc)
            except (ValueError, IndexError):
                print('Argumentos inválidos.')
        robot.go_home()
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        shutdown_robot(robot)


if __name__ == '__main__':
    main()
