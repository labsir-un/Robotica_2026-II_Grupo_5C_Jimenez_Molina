#!/usr/bin/env python3
"""Actividad 14: trazado de una figura con puntos cartesianos + cinemática inversa.

Figuras: square, triangle, circle, initials (parámetros en activity14 de lab5.yaml).
Proceso:
  1. Se definen los trazos como polilíneas en el plano z = z_draw.
  2. Se densifican (paso step_mm) y se resuelve la CI de cada punto con la
     orientación phi fija, escogiendo la solución más cercana a la anterior
     (continuidad). Si un punto no tiene solución válida se aborta ANTES de mover.
  3. Se asignan tiempos a rapidez constante y se ejecuta.
En RViz se publica la figura planificada (verde) y el trazo real calculado con
la FK de las posiciones medidas (rojo) en /pincher_lab5/markers.
Con --dry-run solo se genera la gráfica de la planificación.
"""

import math

import numpy as np

from pincher_lab5.common import parse_args, plt, save_log, tcp_path
from pincher_lab5.kinematics import inverse_kinematics, select_closest
from pincher_lab5.lab_config import LabConfig, SafetyError, timestamp
from pincher_lab5 import trajectories as tr

# Iniciales en una caja unitaria (u horizontal, v vertical); cada letra 0.6 de ancho
LETTERS = {
    'J': [[(0.1, 1.0), (0.6, 1.0)],
          [(0.4, 1.0), (0.4, 0.25), (0.33, 0.07), (0.2, 0.0), (0.07, 0.07), (0.0, 0.25)]],
    'M': [[(0.0, 0.0), (0.0, 1.0), (0.3, 0.5), (0.6, 1.0), (0.6, 0.0)]],
    'C': [[(0.6, 0.85), (0.45, 1.0), (0.15, 1.0), (0.0, 0.8), (0.0, 0.2), (0.15, 0.0),
           (0.45, 0.0), (0.6, 0.15)]],
    'Z': [[(0.0, 1.0), (0.6, 1.0), (0.0, 0.0), (0.6, 0.0)]],
}


def figure_strokes(p):
    """Trazos en el plano (u, v) en mm, centrados en (0, 0)."""
    s = float(p['size_mm'])
    fig = p['figure']
    if fig == 'square':
        h = s / 2
        return [[(-h, -h), (h, -h), (h, h), (-h, h), (-h, -h)]]
    if fig == 'triangle':
        r = s / math.sqrt(3)
        pts = [(r * math.cos(a), r * math.sin(a))
               for a in np.radians([90, 210, 330, 90])]
        return [pts]
    if fig == 'circle':
        n = int(p.get('circle_points', 36))
        return [[(s / 2 * math.cos(a), s / 2 * math.sin(a))
                 for a in np.linspace(0, 2 * math.pi, n + 1)]]
    if fig == 'initials':
        strokes = []
        text = str(p.get('initials', 'JM')).upper()
        width = 0.8 * len(text) - 0.2
        for k, ch in enumerate(text):
            for stroke in LETTERS.get(ch, []):
                strokes.append([((u + 0.8 * k - width / 2) * s, (v - 0.5) * s) for u, v in stroke])
        if not strokes:
            raise ValueError(f'Sin definición para las letras {text}; agregue a LETTERS.')
        return strokes
    raise ValueError(f'Figura desconocida: {fig}')


def to_robot(u, v, p):
    """Plano de dibujo -> marco base. Visto desde detrás del robot: u = -y, v = +x."""
    xc, yc = p['center_mm']
    return np.array([(xc + v) / 1000, (yc - u) / 1000, float(p['z_draw_mm']) / 1000])


def ik_path(cfg, points, phi, q_prev):
    out = []
    for k, pt in enumerate(points):
        sols, msg = inverse_kinematics(pt[0], pt[1], pt[2], phi, cfg.geometry, q_prev[0])
        for s in sols:
            s.within_limits = not cfg.limit_violations(list(np.degrees(s.q)) + [0.0])
        best = select_closest(sols, q_prev)
        if best is None:
            raise SafetyError(f'Punto {k} ({pt[0]*1000:.1f}, {pt[1]*1000:.1f}, '
                              f'{pt[2]*1000:.1f}) mm sin solución válida: {msg}')
        q_prev = np.array(best.q)
        out.append(q_prev)
    return np.degrees(np.array(out))


def plan_drawing(cfg, q_start_deg):
    """Devuelve lista de (nombre, trayectoria, es_trazo) y la figura en el marco base."""
    p = cfg.raw['activity14']
    phi = math.radians(float(p['phi_deg']))
    lift = float(p['z_lift_mm']) / 1000
    dt = 1.0 / cfg.rate_hz
    speed = float(p['speed_mm_s']) / 1000
    step = float(p['step_mm']) / 1000
    grip = q_start_deg[4]
    segments, figure_xyz = [], []
    q_prev = np.radians(q_start_deg[:4])
    q_last = np.asarray(q_start_deg, float)
    for n, stroke in enumerate(figure_strokes(p)):
        pts = np.array([to_robot(u, v, p) for u, v in stroke])
        figure_xyz.append(pts)
        above = pts[0] + [0, 0, lift]
        # 1) aproximación en espacio articular hasta encima del primer punto
        q_above = ik_path(cfg, [above], phi, q_prev)[0]
        q_above_full = np.append(q_above, grip)
        T = tr.min_duration(q_last, q_above_full, cfg.v_max_deg_s)
        segments.append((f'aproximación trazo {n+1}',
                         tr.point_to_point(q_last, q_above_full, T, dt), False))
        # 2) bajar, dibujar y subir en línea recta cartesiana
        for name, poly, drawing in (('bajar', [above, pts[0]], False),
                                    (f'trazo {n+1}', pts, True),
                                    ('subir', [pts[-1], pts[-1] + [0, 0, lift]], False)):
            dense = tr.densify_polyline(poly, step)
            q_dense = ik_path(cfg, dense, phi, np.radians(segments[-1][1]['q'][-1][:4]))
            times = tr.time_by_speed(dense, speed if drawing else 2 * speed)
            t = np.arange(0.0, times[-1] + 1e-9, dt)
            if t[-1] < times[-1]:
                t = np.append(t, times[-1])
            q = np.column_stack([np.interp(t, times, q_dense[:, j]) for j in range(4)]
                                + [np.full(len(t), grip)])
            segments.append((name, {'t': t, 'q': q}, drawing))
        q_last = segments[-1][1]['q'][-1]
        q_prev = np.radians(q_last[:4])
    return segments, figure_xyz


def make_markers(stamp, figure_xyz, ink_xyz):
    from geometry_msgs.msg import Point
    from visualization_msgs.msg import Marker, MarkerArray
    arr = MarkerArray()
    mid = 0
    for color, ns, strokes, width in (((0.1, 0.9, 0.1), 'plan', figure_xyz, 0.002),
                                      ((0.9, 0.1, 0.1), 'tinta', ink_xyz, 0.003)):
        for pts in strokes:
            if len(pts) < 2:
                continue
            m = Marker()
            m.header.frame_id = 'base_link'
            m.header.stamp = stamp
            m.ns, m.id = ns, mid
            mid += 1
            m.type, m.action = Marker.LINE_STRIP, Marker.ADD
            m.scale.x = width
            m.color.r, m.color.g, m.color.b, m.color.a = (*color, 1.0)
            m.pose.orientation.w = 1.0
            m.points = [Point(x=float(a), y=float(b), z=float(c)) for a, b, c in pts]
            arr.markers.append(m)
    return arr


def main(args=None):
    def extra(p):
        p.add_argument('--dry-run', action='store_true')
        p.add_argument('--figure', default=None, help='square|triangle|circle|initials')
    a = parse_args(__doc__, extra)
    robot = None
    try:
        if a.dry_run:
            cfg = LabConfig.load(a.config)
            q_start = cfg.home_deg
        else:
            from pincher_lab5.robot_interface import init_robot
            robot = init_robot(a.config, 'act14_trazado', args)
            cfg = robot.cfg
            q_start = cfg.home_deg
        if a.figure:
            cfg.raw['activity14']['figure'] = a.figure
        fig_name = cfg.raw['activity14']['figure']
        segments, figure_xyz = plan_drawing(cfg, q_start)
        total = sum(s[1]['t'][-1] for s in segments)
        print(f'Figura "{fig_name}": {len(figure_xyz)} trazo(s), {len(segments)} segmentos, '
              f'{total:.1f} s. Todos los puntos tienen solución de CI dentro de límites.')
        out = cfg.results_dir / f'act14_{fig_name}_{timestamp()}'
        out.mkdir(parents=True, exist_ok=True)

        ink = []
        if robot is not None:
            from rclpy.qos import DurabilityPolicy, QoSProfile
            from visualization_msgs.msg import MarkerArray
            qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
            pub = robot.create_publisher(MarkerArray, '/pincher_lab5/markers', qos)
            pub.publish(make_markers(robot.get_clock().now().to_msg(), figure_xyz, []))
            robot.go_home()
            for k, (name, traj, drawing) in enumerate(segments):
                log = robot.execute(traj, label=name)
                if drawing:
                    ink.append(tcp_path(log['q_meas'], cfg.geometry))
                    save_log(log, out / f'{k:02d}_{name.replace(" ", "_")}.csv')
                    pub.publish(make_markers(robot.get_clock().now().to_msg(), figure_xyz, ink))
                if log['interrupted']:
                    break
            robot.go_home()

        fig, ax = plt.subplots(figsize=(6, 6))
        for k, pts in enumerate(figure_xyz):
            ax.plot(pts[:, 1] * 1000, pts[:, 0] * 1000, 'g-', lw=2,
                    label='planificada' if k == 0 else None)
        for k, pts in enumerate(ink):
            if len(pts):
                ax.plot(pts[:, 1] * 1000, pts[:, 0] * 1000, 'r.', ms=3,
                        label='TCP medido' if k == 0 else None)
        ax.set_xlabel('y [mm]')
        ax.set_ylabel('x [mm]')
        ax.invert_xaxis()  # visto desde detrás del robot
        ax.axis('equal')
        ax.grid(alpha=0.3)
        ax.legend()
        ax.set_title(f'Actividad 14 - {fig_name} (z = {cfg.raw["activity14"]["z_draw_mm"]} mm)')
        fig.tight_layout()
        fig.savefig(out / 'trazado.png', dpi=130)
        plt.close(fig)
        print(f'Resultados en: {out}')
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
