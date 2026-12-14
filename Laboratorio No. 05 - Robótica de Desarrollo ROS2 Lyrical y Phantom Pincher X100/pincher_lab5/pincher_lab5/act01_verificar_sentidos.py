#!/usr/bin/env python3
"""Actividad 1 (verificación): sentidos de giro robot real vs RViz.

Mueve cada articulación +15° (pinza +10°) desde HOME y pregunta si el robot
real se movió igual que el modelo en RViz. Al final sugiere la línea
``lab_signs`` para lab5.yaml. Ejecutar con el robot real (use_hardware:=true).
"""

from pincher_lab5.common import ask, parse_args
from pincher_lab5.lab_config import JOINT_LABELS, SafetyError
from pincher_lab5.robot_interface import init_robot, shutdown_robot


def main(args=None):
    a = parse_args(__doc__, lambda p: p.add_argument('--step', type=float, default=15.0))
    robot = None
    try:
        robot = init_robot(a.config, 'act01_verificar_sentidos', args)
        signs = list(robot.cfg.signs)
        print('\nObserve el robot real y RViz al mismo tiempo.')
        print('Convención esperada en RViz: base + = antihorario visto desde arriba;'
              ' hombro/codo/muñeca + = inclinan el brazo hacia +x (frente); pinza + = cierra.\n')
        robot.go_home()
        for j in range(robot.n):
            step = a.step if j < 4 else min(a.step, 10.0)
            target = robot.cfg.home_deg.copy()
            target[j] += step
            robot.move_to(target, label=f'{JOINT_LABELS[j]} +{step:.0f}°')
            ans = ask(f'¿{JOINT_LABELS[j]}: el robot real se movió en el MISMO sentido '
                      f'que RViz? [s/n]: ').lower()
            if ans.startswith('n'):
                signs[j] = -signs[j]
            robot.go_home()
        print('\nCopie esta línea en config/lab5.yaml (robot.lab_signs):')
        print(f'  lab_signs: [{", ".join(f"{s:.1f}" for s in signs)}]')
        print('Luego recompile/relance lab5.launch.py (el puente lee los signos al iniciar).')
    except SafetyError as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        shutdown_robot(robot)


if __name__ == '__main__':
    main()
