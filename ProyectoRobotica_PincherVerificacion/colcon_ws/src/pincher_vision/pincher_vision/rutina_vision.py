#!/usr/bin/env python3
"""Rutina con visión: detectar la pieza en el disco -> agarrarla -> llevarla a la caneca azul.

Cada ciclo empieza al presionar Enter:
  1. Lee /estado_piezas (lo publica detector_pvc recetas): receta, estado,
     centro de la pieza y centros de sus tubos, en píxeles.
  2. Los pasa a milímetros del robot con la calibración (calibrar_camara).
  3. Escoge POR DÓNDE agarrarla (cuerpo o un tubo) según hacia dónde cierran los dedos.
  4. Planea todo el recorrido y lo valida contra los límites de lab5.yaml ANTES de mover.
  5. Abre pinza -> encima -> baja -> cierra -> sube -> caneca azul -> suelta -> HOME.

Opciones:
  --solo-vision   no mueve el robot: muestra qué ve, dónde y por dónde agarraría
  --rutina RUTA   otro rutina.yaml
Ctrl+C detiene el brazo en la posición actual.
"""

import csv
import json
from collections import Counter
from datetime import datetime

import numpy as np
from std_msgs.msg import String

from pincher_lab5.common import ask, parse_args
from pincher_lab5.lab_config import LabConfig, SafetyError, fmt_q
from pincher_vision.agarre import candidatos, sugerencia
from pincher_vision.comun import (Vision, cargar_calibracion, cargar_config, cargar_poses,
                                  pixel_a_robot, resolver_ik, tcp_mm)


def analizar(lecturas, H):
    """Resume las lecturas de /estado_piezas de UNA pieza (en mm del robot). dict o texto de error."""
    if not lecturas:
        return 'No llegan mensajes de /estado_piezas. ¿Está corriendo "ros2 run detector_pvc recetas"?'
    con_una = [m for m in lecturas if len(m) == 1]
    if not con_una:
        n = Counter(len(m) for m in lecturas).most_common(1)[0][0]
        return ('No veo ninguna pieza sobre el disco.' if n == 0 else
                f'Veo {n} piezas: deje solo una sobre el disco.')
    piezas = [m[0] for m in con_una]
    pieza = Counter(p['pieza'] for p in piezas).most_common(1)[0][0]
    piezas = [p for p in piezas if p['pieza'] == pieza]
    n_tubos = Counter(len(p.get('tubos_centros', [])) for p in piezas).most_common(1)[0][0]
    con_tubos = [p for p in piezas if len(p.get('tubos_centros', [])) == n_tubos]
    u = float(np.mean([p['centro'][0] for p in piezas]))
    v = float(np.mean([p['centro'][1] for p in piezas]))
    tubos_px = np.mean([p['tubos_centros'] for p in con_tubos], axis=0).tolist() if n_tubos else []
    return {
        'pieza': pieza,
        'receta': piezas[0]['receta'],
        'estado': Counter(p['estado'] for p in piezas).most_common(1)[0][0],
        'tubos': n_tubos,
        'centro_px': (u, v),
        'centro': pixel_a_robot(H, (u, v)),
        'tubos_mm': [pixel_a_robot(H, t) for t in tubos_px],
        'lecturas': len(piezas),
    }


def destino(cfg, lab):
    """Configuración q del punto donde se suelta la pieza (caneca azul)."""
    d = cfg['destino']
    pz = cfg['pinza']
    if d.get('pose'):
        poses = cargar_poses(d['poses_archivo'])
        if d['pose'] not in poses:
            raise RuntimeError(f'No hay una pose "{d["pose"]}" en {d["poses_archivo"]}.')
        return list(poses[d['pose']][:4]) + [float(pz['cerrada_deg'])]
    x, y, z = (float(v) for v in d['xyz_mm'])
    q, _ = resolver_ik(lab, x, y, z, d['phi_deg'], float(pz['cerrada_deg']), lab.home_deg)
    return q


def planear(lab, cfg, cand, q0, q_destino):
    """Recorrido completo para un candidato de agarre. SafetyError si algún punto falla."""
    ag, pz = cfg['agarre'], cfg['pinza']
    ab, ce = float(pz['abierta_deg']), float(pz['cerrada_deg'])
    x, y, z = cand['x'], cand['y'], cand['z']
    q_sobre, phi = resolver_ik(lab, x, y, z + ag['aproximacion_mm'], ag['phi_deg'], ab, q0)
    q_abajo, _ = resolver_ik(lab, x, y, z, [phi] + list(ag['phi_deg']), ab, q_sobre)
    pasos = [
        (q_sobre, None, 'encima de la pieza'),
        (q_abajo, 'lento', 'bajar'),
        (list(q_abajo[:4]) + [ce], 'pinza', 'cerrar pinza'),
        (list(q_sobre[:4]) + [ce], 'lento', 'subir con la pieza'),
        (list(q_destino[:4]) + [ce], None, f'ir a {cfg["destino"]["nombre"]}'),
        (list(q_destino[:4]) + [ab], 'pinza', 'soltar'),
    ]
    for q, _, nombre in pasos:
        v = lab.limit_violations(q)
        if v:
            raise SafetyError(f'Paso "{nombre}" {fmt_q(q)}: ' + '; '.join(v))
    return pasos, phi


def main(args=None):
    def extra(p):
        p.add_argument('--rutina', default=None, help='Ruta a rutina.yaml')
        p.add_argument('--solo-vision', action='store_true', help='No mueve el robot')
    a = parse_args(__doc__, extra)
    cfg = cargar_config(a.rutina)
    H = cargar_calibracion(cfg)
    pz = cfg['pinza']

    import rclpy
    robot = vision = log_f = None
    try:
        if a.solo_vision:
            rclpy.init(args=args)
            lab = LabConfig.load(a.config)
        else:
            from pincher_lab5.robot_interface import init_robot
            robot = init_robot(a.config, 'rutina_vision', args)
            lab = robot.cfg
        vision = Vision(nombre='rutina_vision_camara')
        pub = vision.create_publisher(String, '/rutina/pieza_entregada', 10)
        q_dest = destino(cfg, lab)
        x, y, z, _ = tcp_mm(lab, q_dest)
        print(f'Configuración: {cfg["_ruta"]}\nDestino ({cfg["destino"]["nombre"]}): '
              f'({x:.0f}, {y:.0f}, {z:.0f}) mm')

        dur = {'lento': float(cfg['agarre']['tiempo_bajada_s']), 'pinza': float(pz['tiempo_s']),
               None: None}
        log_path = lab.results_dir / f'rutina_vision_{datetime.now():%Y%m%d_%H%M%S}.csv'
        log_f = open(log_path, 'w', newline='', encoding='utf-8')
        log = csv.writer(log_f)
        log.writerow(['hora', 'receta', 'pieza', 'estado', 'tubos', 'x_mm', 'y_mm',
                      'agarre', 'resultado'])

        if robot is not None:
            robot.go_home()
        ciclo = 0
        while True:
            if ask('\nPonga UNA pieza en el disco y presione Enter (q = salir): ').lower() in ('q', 'salir'):
                break
            info = analizar(vision.leer_estados(float(cfg['camara']['tiempo_lectura_s'])), H)
            if isinstance(info, str):
                print(info)
                continue
            if info['lecturas'] < int(cfg['camara']['min_lecturas']):
                print('La pieza no se ve estable; espere un momento y vuelva a intentar.')
                continue
            cx, cy = info['centro']
            print(f'{info["receta"]} {info["pieza"].upper()} -> {info["estado"].upper()} '
                  f'({info["tubos"]} tubos) en ({cx:.0f}, {cy:.0f}) mm')

            # ---------------- por dónde agarrarla ----------------
            q0 = robot.last_cmd if robot is not None else lab.home_deg
            elegido = plan = None
            for c in candidatos(info['pieza'], info['centro'], info['tubos_mm'], cfg['agarre']):
                estado = 'sirve' if c['ok'] else 'no sirve'
                if not c['ok']:
                    print(f'  {c["tipo"]:7s}: {estado} ({c["motivo"]})')
                    continue
                try:
                    plan, phi = planear(lab, cfg, c, q0, q_dest)
                except SafetyError as exc:
                    print(f'  {c["tipo"]:7s}: no se alcanza ({exc})')
                    continue
                print(f'  {c["tipo"]:7s}: {estado} ({c["motivo"]}) -> agarre en '
                      f'({c["x"]:.0f}, {c["y"]:.0f}, {c["z"]:.0f}) mm, pinza a {phi:.0f}°')
                elegido = c
                break
            if elegido is None:
                print('  >> ' + sugerencia(info['pieza'], info['centro'], info['tubos_mm']) +
                      ' Si no alcanza, acérquela al centro del disco.')
                log.writerow([datetime.now().isoformat(timespec='seconds'), info['receta'],
                              info['pieza'], info['estado'], info['tubos'], f'{cx:.1f}',
                              f'{cy:.1f}', '-', 'sin agarre posible'])
                continue
            if robot is None:
                print('  (--solo-vision: no se mueve el robot)')
                continue

            # ---------------- ejecución ----------------
            ciclo += 1
            interrumpido = False
            for q, d, nombre in plan:
                res = robot.move_to(q, duration=dur[d], label=f'ciclo {ciclo}: {nombre}')
                if res['interrupted']:
                    interrumpido = True
                    break
            if interrumpido:
                print('Ciclo detenido. El brazo quedó en su posición actual.')
                break
            robot.go_home()
            pub.publish(String(data=json.dumps({
                'ciclo': ciclo, 'receta': info['receta'], 'pieza': info['pieza'],
                'estado': info['estado'], 'agarre': elegido['tipo']})))
            log.writerow([datetime.now().isoformat(timespec='seconds'), info['receta'],
                          info['pieza'], info['estado'], info['tubos'], f'{cx:.1f}', f'{cy:.1f}',
                          elegido['tipo'], 'entregada'])
            log_f.flush()
            print(f'  Pieza en la {cfg["destino"]["nombre"]} ({info["receta"]} {info["estado"]}).')
        print(f'Registro guardado en {log_path}')
        if robot is not None:
            robot.go_home()
    except (SafetyError, RuntimeError) as exc:
        print(exc)
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        if log_f:
            log_f.close()
        if vision:
            vision.cerrar()
        if robot is not None:
            from pincher_lab5.robot_interface import shutdown_robot
            shutdown_robot(robot)
        elif rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
