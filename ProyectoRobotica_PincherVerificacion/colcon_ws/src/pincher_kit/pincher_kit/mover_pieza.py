#!/usr/bin/env python3
"""Lleva una pieza de la zona circular de recolección a una caneca del KIT.

Secuencia: HOME -> sobre la pieza -> (bajar) -> cerrar pinza -> (subir)
           -> sobre la caneca -> (bajar) -> abrir pinza -> (subir)
           -> levantar el brazo -> girar la base a HOME

Por ahora las tres alturas son iguales (Z_TRANSITO), así que el robot NO baja a
tomar la pieza: solo recorre el movimiento en planta. Para agarrar de verdad,
reduzca --z-recogida cuando haya ajustado safe_limits_deg en lab5.yaml.

Posiciones en mm en el marco de la placa (baseFija_link en RViz): x hacia el
frente del robot, y hacia su izquierda, z desde la superficie de la placa.

Toda la secuencia se calcula y se valida ANTES de mover. Si algún punto viola
los límites seguros, se rechaza completa y el robot no se mueve.

Uso:
  ros2 run pincher_kit mover_pieza --dry-run               # solo calcula
  ros2 run pincher_kit mover_pieza                         # centro -> caneca azul
  ros2 run pincher_kit mover_pieza --x 110 --y 20          # pieza en otro punto
  ros2 run pincher_kit mover_pieza --caneca roja

Desde otro programa (p. ej. la visión), con (x, y) en mm y un LabRobot iniciado:
  segmentos = planificar(robot.cfg, (x, y), 'azul')
  ejecutar(robot, segmentos)
"""

from __future__ import annotations

import math
from typing import List, Tuple

import numpy as np

from pincher_kit.kit_layout import ELEMENTS, dh_to_plate, plate_to_dh
from pincher_lab5 import trajectories as tr
from pincher_lab5.act14_trazado import ik_path
from pincher_lab5.common import confirm, parse_args
from pincher_lab5.kinematics import joint_points
from pincher_lab5.lab_config import LabConfig, SafetyError, fmt_q

# ---------------------------------------------------------------------
# Parámetros para ajustar (alturas del TCP sobre la placa, en mm)
# ---------------------------------------------------------------------
Z_TRANSITO = 125.0     # altura de los recorridos horizontales
Z_RECOGIDA = 125.0     # altura al cerrar la pinza (bajar al ajustar el alcance)
Z_ENTREGA = 125.0      # altura al abrir la pinza sobre la caneca

PINZA_ABIERTA = -45.0  # grados; positivo = cerrar
PINZA_CERRADA = 45.0   # grados; CALIBRAR con la pieza real
ESPERA_PINZA_S = 0.5   # pausa después de abrir o cerrar

HOLGURA_CANECA = 20.0  # mm mínimos del TCP sobre el borde de las canecas
PASO_Z = 3.0           # mm entre puntos de las bajadas y subidas

# Zona circular y poste de la cámara (marco de la placa, mm)
ZONA_CENTRO = tuple(1000 * v for v in ELEMENTS['zona_recoleccion']['xy'])
ZONA_RADIO = 73.0
POSTE_X, POSTE_Y = (240.25, 280.25), (-31.0, 31.0)
POSTE_MARGEN = 30.0

CANECAS = ('azul', 'verde', 'roja', 'amarilla')
Segmento = Tuple[str, dict]


def _vertical(cfg: LabConfig, xy_mm, z_alto: float, z_bajo: float, q_ref_deg) -> np.ndarray:
    """Configuraciones (N x 4, grados) de una bajada vertical de z_alto a z_bajo.

    La inclinación de la pinza (phi) varía linealmente entre los dos extremos.
    Se elige la combinación más cercana a -90° (hacia abajo), con prioridad en
    el punto bajo, para la que TODOS los puntos quedan dentro de los límites.
    """
    n = max(1, math.ceil((z_alto - z_bajo) / PASO_Z)) if z_alto != z_bajo else 0
    puntos = [plate_to_dh((xy_mm[0] / 1000, xy_mm[1] / 1000, z / 1000), cfg.geometry.L0)
              for z in np.linspace(z_alto, z_bajo, n + 1)]
    q_ref = np.radians(q_ref_deg[:4])

    def resolver(phis):
        q, out = q_ref, []
        for p, phi in zip(puntos, phis):
            q = np.radians(ik_path(cfg, [p], math.radians(phi), q)[0])
            out.append(np.degrees(q))
        return np.array(out)

    def alcanzables(p):
        validos = []
        for phi in range(-120, 31, 5):
            try:
                ik_path(cfg, [p], math.radians(phi), q_ref)
                validos.append(phi)
            except SafetyError:
                pass
        return validos

    altos, bajos = alcanzables(puntos[0]), alcanzables(puntos[-1])
    pares = [(a, b) for a in altos for b in bajos if n or a == b]
    for a, b in sorted(pares, key=lambda v: 2 * abs(v[1] + 90) + abs(v[0] + 90)):
        try:
            return resolver(np.linspace(a, b, n + 1))
        except SafetyError:
            continue
    raise SafetyError(f'({xy_mm[0]:.1f}, {xy_mm[1]:.1f}) mm no es alcanzable entre '
                      f'z = {z_alto:.0f} y {z_bajo:.0f} mm con los límites de {cfg.path}')


def _validar(cfg: LabConfig, nombre: str, traj: dict, horizontal: bool) -> None:
    """Límites, altura sobre las canecas y choque con el poste de la cámara."""
    z_min = 1000 * max(ELEMENTS[f'caneca_{c}']['z_top'] for c in CANECAS) + HOLGURA_CANECA
    for q in traj['q']:
        msgs = cfg.limit_violations(q)
        pts = np.array([1000 * dh_to_plate(p, cfg.geometry.L0)
                        for p in joint_points(np.radians(q[:4]), cfg.geometry)])
        if horizontal and pts[4, 2] < z_min - 1e-6:
            msgs.append(f'TCP a z={pts[4, 2]:.0f} mm en un recorrido horizontal (< {z_min:.0f})')
        for a, b in zip(pts[1:-1], pts[2:]):       # eslabones hombro..TCP
            for p in np.linspace(a, b, 10):
                if (POSTE_X[0] - POSTE_MARGEN < p[0] < POSTE_X[1] + POSTE_MARGEN
                        and POSTE_Y[0] - POSTE_MARGEN < p[1] < POSTE_Y[1] + POSTE_MARGEN):
                    msgs.append('el brazo pasa demasiado cerca del poste de la cámara')
                    break
        if msgs:
            raise SafetyError(f'Segmento "{nombre}" rechazado: ' + '; '.join(msgs))


def planificar(cfg: LabConfig, xy_pieza_mm, caneca: str = 'azul',
               z_transito: float = Z_TRANSITO, z_recogida: float = Z_RECOGIDA,
               z_entrega: float = Z_ENTREGA, abierta: float = PINZA_ABIERTA,
               cerrada: float = PINZA_CERRADA) -> List[Segmento]:
    """Secuencia completa, desde HOME hasta HOME, ya validada. No mueve el robot."""
    if caneca not in CANECAS:
        raise ValueError(f'Caneca desconocida: {caneca}. Use una de {CANECAS}.')
    if math.dist(xy_pieza_mm, ZONA_CENTRO) > ZONA_RADIO:
        raise SafetyError(f'La pieza {tuple(xy_pieza_mm)} mm está fuera de la zona circular '
                          f'(centro {ZONA_CENTRO}, radio {ZONA_RADIO} mm)')
    if max(z_recogida, z_entrega) > z_transito:
        raise SafetyError('z_transito debe ser mayor o igual que z_recogida y z_entrega')
    z_min = 1000 * ELEMENTS[f'caneca_{caneca}']['z_top'] + HOLGURA_CANECA
    if z_entrega < z_min:
        raise SafetyError(f'z_entrega debe ser de al menos {z_min:.0f} mm')

    xy_caneca = [1000 * v for v in ELEMENTS[f'caneca_{caneca}']['xy']]
    home = np.asarray(cfg.home_deg, float)
    toma = _vertical(cfg, xy_pieza_mm, z_transito, z_recogida, home)
    deja = _vertical(cfg, xy_caneca, z_transito, z_entrega, toma[0])

    dt = 1.0 / cfg.rate_hz
    segmentos: List[Segmento] = []
    actual = home.copy()

    def mover(nombre, q4, pinza, horizontal=True):
        nonlocal actual
        destino = np.append(q4, pinza)
        T = tr.min_duration(actual, destino, cfg.v_max_deg_s)
        traj = tr.point_to_point(actual, destino, T, dt)
        _validar(cfg, nombre, traj, horizontal)
        segmentos.append((nombre, traj))
        actual = destino

    def recorrer(nombre, camino, pinza):
        """Recta vertical: perfil quíntico sobre los puntos de la CI."""
        nonlocal actual
        if len(camino) < 2:
            return
        q = np.column_stack([camino, np.full(len(camino), pinza)])
        s = np.linspace(0.0, 1.0, len(q))
        pendiente = float(np.max(np.abs(np.diff(q, axis=0)))) * (len(q) - 1)
        T = max(0.5, tr.PEAK_SPEED['quintic'] * pendiente / cfg.v_max_deg_s)
        t = np.linspace(0.0, T, max(2, math.ceil(T / dt) + 1))
        u = tr.profile_quintic(t / T)[0]
        traj = {'t': t, 'q': np.column_stack([np.interp(u, s, q[:, j]) for j in range(5)])}
        _validar(cfg, nombre, traj, False)
        segmentos.append((nombre, traj))
        actual = q[-1].copy()

    mover('ir sobre la pieza (pinza abierta)', toma[0], abierta)
    recorrer('bajar a la pieza', toma, abierta)
    mover('cerrar pinza', toma[-1], cerrada, False)
    recorrer('subir con la pieza', toma[::-1], cerrada)
    mover(f'llevar a la caneca {caneca}', deja[0], cerrada)
    recorrer('bajar a la caneca', deja, cerrada)
    mover('abrir pinza', deja[-1], abierta, False)
    recorrer('subir de la caneca', deja[::-1], abierta)
    # Primero levanta el brazo y luego gira, para no acercarse al poste de la cámara
    mover('levantar el brazo', np.append(deja[0][0], home[1:4]), home[4])
    mover('girar la base a HOME', home[:4], home[4])
    return segmentos


def ejecutar(robot, segmentos: List[Segmento]) -> bool:
    """Ejecuta la secuencia con un LabRobot iniciado. False si se interrumpe (Ctrl+C)."""
    if robot.go_home()['interrupted']:
        return False
    for nombre, traj in segmentos:
        espera = ESPERA_PINZA_S if nombre in ('cerrar pinza', 'abrir pinza') else 0.1
        if robot.execute(traj, settle=espera, label=nombre)['interrupted']:
            return False
    return True


def imprimir(cfg: LabConfig, segmentos: List[Segmento]) -> None:
    print(f'Configuración: {cfg.path}')
    print(f'{"Segmento":36s} {"t [s]":>6s}  {"TCP final x, y, z [mm]":24s} q final [°]')
    for nombre, traj in segmentos:
        q = traj['q'][-1]
        p = 1000 * dh_to_plate(joint_points(np.radians(q[:4]), cfg.geometry)[4], cfg.geometry.L0)
        pos = ', '.join(f'{v:.1f}' for v in p)
        print(f'{nombre:36s} {traj["t"][-1]:6.2f}  {pos:24s} {fmt_q(q)}')
    print(f'Duración total: {sum(s[1]["t"][-1] for s in segmentos):.1f} s (sin esperas)')


def main(args=None) -> None:
    def extra(p):
        p.add_argument('--x', type=float, default=ZONA_CENTRO[0], help='x de la pieza [mm, placa]')
        p.add_argument('--y', type=float, default=ZONA_CENTRO[1], help='y de la pieza [mm, placa]')
        p.add_argument('--caneca', choices=CANECAS, default='azul')
        p.add_argument('--z-transito', type=float, default=Z_TRANSITO)
        p.add_argument('--z-recogida', type=float, default=Z_RECOGIDA)
        p.add_argument('--z-entrega', type=float, default=Z_ENTREGA)
        p.add_argument('--dry-run', action='store_true', help='calcula y valida sin mover')
    a = parse_args('Mueve una pieza de la zona circular a una caneca del KIT.', extra)

    robot = None
    try:
        # Se planifica primero: si no es válido, ni siquiera se conecta al robot
        cfg = LabConfig.load(a.config)
        segmentos = planificar(cfg, (a.x, a.y), a.caneca,
                               a.z_transito, a.z_recogida, a.z_entrega)
        imprimir(cfg, segmentos)
        if a.dry_run:
            return
        if not confirm('¿Área despejada? El robot irá a HOME y ejecutará la secuencia'):
            print('Cancelado.')
            return
        from pincher_lab5.robot_interface import init_robot
        robot = init_robot(a.config, 'mover_pieza', args)
        print('Secuencia terminada.' if ejecutar(robot, segmentos) else 'Secuencia interrumpida.')
    except SafetyError as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot is not None:
            robot.hold()
    finally:
        if robot is not None:
            from pincher_lab5.robot_interface import shutdown_robot
            shutdown_robot(robot)


if __name__ == '__main__':
    main()
