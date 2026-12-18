#!/usr/bin/env python3
"""Calibración cámara -> robot: convierte píxeles de la imagen en milímetros del robot.

Use como marcador un tubo negro PARADO (así queda a la altura de agarre de las
piezas) o, si no, algo negro pequeño sobre el disco blanco. Para cada punto:
  1. El brazo está lejos (comando 'arriba' o 'home').  Ponga el marcador.
  2. 'm'  -> la cámara detecta el marcador y guarda su píxel.
  3. Lleve el centro de la pinza (entre los dedos) justo encima del centro del marcador
     ('xy X Y', 'mv DX DY DZ', 'z Z', 'j N D').
  4. 'r'  -> guarda la posición del TCP (medida) junto con el píxel.
Repita en 5 o 6 puntos repartidos por todo el disco y escriba 'calcular'.

Comandos:
  m                 detectar el marcador (con el brazo fuera de la imagen)
  px U V            escribir el píxel a mano (si la detección falla)
  xy X Y            mover el TCP encima de (X, Y) mm, a la altura actual de trabajo
  z Z               cambiar la altura del TCP a Z mm (mismo x, y)
  mv DX DY DZ       mover el TCP en relativo [mm]
  j N D             mover la articulación N (1-5) D grados
  r                 registrar el par (píxel, TCP medido)
  lista | borrar N  ver / borrar puntos
  calcular          calcular la homografía y guardarla
  arriba | home     subir el brazo / ir a HOME
  q                 salir
Vea la imagen en: http://IP_RASPBERRY:8080/stream_viewer?topic=/calibracion/imagen
"""

import threading
import time
from datetime import datetime

import cv2
import numpy as np
import yaml

from pincher_lab5.common import ask, parse_args
from pincher_lab5.lab_config import SafetyError
from pincher_lab5.robot_interface import init_robot, shutdown_robot
from pincher_vision.comun import (Vision, cargar_config, detectar_disco, detectar_marcador,
                                  resolver_ik, ruta_calibracion, tcp_mm)


def calcular_homografia(px, mm):
    px = np.asarray(px, np.float64)
    mm = np.asarray(mm, np.float64)
    H, _ = cv2.findHomography(px, mm, 0)
    pred = cv2.perspectiveTransform(px.reshape(-1, 1, 2), H).reshape(-1, 2)
    err = np.linalg.norm(pred - mm, axis=1)
    return H, err


def main(args=None):
    a = parse_args(__doc__, lambda p: p.add_argument('--rutina', default=None,
                                                     help='Ruta a rutina.yaml'))
    cfg = cargar_config(a.rutina)
    cam = cfg['camara']
    robot = None
    vision = None
    puntos = []          # [{'px': [u, v], 'mm': [x, y, z]}]
    pendiente = {'px': None}
    try:
        robot = init_robot(a.config, 'calibrar_camara', args)
        vision = Vision(con_imagen=True, nombre='calibrar_camara_vision')
        lab = robot.cfg
        z_trabajo = 80.0
        phis = list(cfg['agarre']['phi_deg'])
        print(__doc__)

        # Publica la imagen con el disco, el marcador y los puntos (para verla en el navegador)
        stop = threading.Event()

        def publicar():
            while not stop.is_set():
                img = vision.frame(1.0)
                if img is not None:
                    d = detectar_disco(img, cam['umbral_disco_v'])
                    if d:
                        cv2.circle(img, (int(d[0]), int(d[1])), int(d[2]), (0, 255, 0), 3)
                    mk, _ = detectar_marcador(img, cam['umbral_disco_v'], cam['umbral_marcador_v'])
                    if mk:
                        cv2.drawMarker(img, (int(mk[0]), int(mk[1])), (0, 0, 255),
                                       cv2.MARKER_CROSS, 40, 4)
                    for k, p in enumerate(puntos, 1):
                        u, v = int(p['px'][0]), int(p['px'][1])
                        cv2.circle(img, (u, v), 4, (255, 0, 255), -1)
                        cv2.putText(img, str(k), (u + 6, v - 6), cv2.FONT_HERSHEY_SIMPLEX,
                                    0.5, (255, 0, 255), 2)
                    cv2.putText(img, f'{len(puntos)} puntos', (10, 25),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
                    vision.publicar_imagen(img)
                time.sleep(0.3)

        threading.Thread(target=publicar, daemon=True).start()

        def ir(x, y, z):
            q, phi = resolver_ik(lab, x, y, z, phis, robot.last_cmd[4], robot.last_cmd)
            robot.move_to(q, label=f'TCP a ({x:.0f}, {y:.0f}, {z:.0f}) mm, phi {phi:.0f}°')

        robot.go_home()
        while True:
            parts = ask(f'[{len(puntos)} puntos | píxel pendiente: '
                        f'{"sí" if pendiente["px"] else "no"}] > ').split()
            if not parts:
                continue
            cmd, r = parts[0].lower(), parts[1:]
            try:
                if cmd == 'm':
                    img = vision.frame(3.0)
                    if img is None:
                        print('No llega imagen de /image_raw. ¿Está corriendo usb_cam?')
                        continue
                    mk, info = detectar_marcador(img, cam['umbral_disco_v'], cam['umbral_marcador_v'])
                    if mk is None:
                        print(info)
                    else:
                        pendiente['px'] = [float(mk[0]), float(mk[1])]
                        print(f'Marcador en píxel ({mk[0]:.1f}, {mk[1]:.1f}) - {info}. '
                              'Ahora lleve la pinza encima y escriba r.')
                elif cmd == 'px' and len(r) == 2:
                    pendiente['px'] = [float(r[0]), float(r[1])]
                    print(f'Píxel ({r[0]}, {r[1]}) guardado como pendiente.')
                elif cmd == 'xy' and len(r) == 2:
                    ir(float(r[0]), float(r[1]), z_trabajo)
                elif cmd == 'z' and len(r) == 1:
                    x, y, _, _ = tcp_mm(lab, robot.last_cmd)
                    z_trabajo = float(r[0])
                    ir(x, y, z_trabajo)
                elif cmd == 'mv' and len(r) == 3:
                    x, y, z, _ = tcp_mm(lab, robot.last_cmd)
                    z_trabajo = z + float(r[2])
                    ir(x + float(r[0]), y + float(r[1]), z_trabajo)
                elif cmd == 'j' and len(r) == 2:
                    q = robot.last_cmd.copy()
                    q[int(r[0]) - 1] += float(r[1])
                    robot.move_to(q)
                elif cmd == 'r':
                    if pendiente['px'] is None:
                        print('Primero detecte el marcador con m (o escriba px U V).')
                        continue
                    x, y, z, phi = tcp_mm(lab, robot.measured_average(0.5))
                    puntos.append({'px': pendiente['px'], 'mm': [x, y, z]})
                    pendiente['px'] = None
                    print(f'Punto {len(puntos)}: píxel {puntos[-1]["px"]} -> '
                          f'TCP ({x:.1f}, {y:.1f}, {z:.1f}) mm, phi {phi:.0f}°')
                    print('Suba el brazo (arriba), mueva el marcador y repita con m.')
                elif cmd == 'lista':
                    for k, p in enumerate(puntos, 1):
                        print(f'  {k}. píxel ({p["px"][0]:.1f}, {p["px"][1]:.1f}) -> '
                              f'({p["mm"][0]:.1f}, {p["mm"][1]:.1f}, {p["mm"][2]:.1f}) mm')
                elif cmd == 'borrar' and r:
                    puntos.pop(int(r[0]) - 1)
                elif cmd == 'calcular':
                    if len(puntos) < 4:
                        print('Se necesitan al menos 4 puntos (mejor 5 o 6).')
                        continue
                    H, err = calcular_homografia([p['px'] for p in puntos],
                                                 [p['mm'][:2] for p in puntos])
                    for k, e in enumerate(err, 1):
                        print(f'  punto {k}: error {e:.1f} mm')
                    print(f'Error medio {err.mean():.1f} mm, máximo {err.max():.1f} mm')
                    if err.max() > 8:
                        print('AVISO: algún punto tiene error alto; bórrelo y repítalo.')
                    ruta = ruta_calibracion(cfg)
                    ruta.parent.mkdir(parents=True, exist_ok=True)
                    ruta.write_text(yaml.safe_dump({
                        'fecha': datetime.now().isoformat(timespec='seconds'),
                        'H': [[float(v) for v in fila] for fila in H],
                        'error_medio_mm': float(err.mean()),
                        'error_max_mm': float(err.max()),
                        'puntos': puntos,
                    }, sort_keys=False, allow_unicode=True), encoding='utf-8')
                    print(f'Calibración guardada en {ruta}')
                elif cmd == 'arriba':
                    q = robot.last_cmd.copy()
                    q[1:4] = 0.0
                    robot.move_to(q, label='brazo arriba')
                elif cmd == 'home':
                    robot.go_home()
                elif cmd in ('q', 'quit', 'salir'):
                    break
                else:
                    print('Comando no reconocido (vea la ayuda arriba).')
            except SafetyError as exc:
                print(exc)
            except (ValueError, IndexError):
                print('Argumentos inválidos.')
        stop.set()
        robot.go_home()
    except KeyboardInterrupt:
        if robot:
            robot.hold()
    finally:
        if vision:
            vision.cerrar()
        shutdown_robot(robot)


if __name__ == '__main__':
    main()
