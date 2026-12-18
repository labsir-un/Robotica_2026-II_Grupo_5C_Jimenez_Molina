# PhantomX Pincher con visión (ROS 2)

> Integrantes:
> - Carlos Guzman
> - Alejandro Jiménez
> - Juan Ruiz
> - Juan Molina

Sistema de clasificación de piezas de PVC con un brazo PhantomX Pincher (5 servos Dynamixel AX-12A) y una cámara cenital. Un modelo YOLO evalúa cada pieza que está sobre un disco blanco y el brazo la lleva a la caneca que corresponde a su estado:

| Estado | Condición | Caneca |
|---|---|---|
| Aprobado | Tiene todos los tubos que exige su receta | Verde |
| Reproceso | Tiene al menos un tubo, pero le faltan | Amarilla |
| Rechazado | No tiene tubos o está dañada | Roja |

Todo corre en una Raspberry con Ubuntu 26.04 y ROS 2 Lyrical. En la sesión del 17 de diciembre de 2026 el sistema entregó 32 de 34 piezas (94 %); los 2 fallos fueron "sin agarre posible". Más detalle en el informe técnico del sistema.

## Recetas

| Receta | Pieza | Tubos requeridos |
|---|---|---|
| R1 | unión | 2 |
| R2 | tee | 3 |
| R3 | codo | 2 |

## Cómo funciona

```
usb_cam ──/image_raw──> evaluador_recetas ──/estado_piezas──> rutina_vision ──/pincher/command──> pincher_controller ──> servos
                          (YOLO + reglas)                      (calibración, agarre, IK)                  ^
                                                                                                          |
                                         /joint_states <── pincher_lab5_bridge <── /pincher/joint_states_raw
```

1. `usb_cam` publica la imagen (640×480).
2. `evaluador_recetas` corre el modelo YOLO, asocia tubos y daños a cada pieza y publica el estado en `/estado_piezas` (JSON).
3. `rutina_vision` convierte el píxel de la pieza a milímetros del robot con una homografía, decide por dónde agarrarla, valida todo el recorrido contra los límites y lo ejecuta.
4. `pincher_controller` es el único nodo que escribe en los servos.

## Paquetes

| Paquete | Contenido |
|---|---|
| `pincher_control` | Controlador Dynamixel (AX-12A y XL430), GUI Tkinter y escáner de IDs |
| `pincher_lab5` | Convención DH, cinemática directa e inversa, trayectorias, límites de seguridad y actividades 1 a 15 |
| `detector_pvc` | Visión con YOLO exportado a ONNX: `detector` (3 clases de piezas) y `recetas` (5 clases y reglas de aprobación) |
| `pincher_vision` | Calibración cámara → robot, selección del agarre y rutina de clasificación |
| `usb_cam` | Captura de la cámara USB (paquete de terceros, compilado desde fuente) |

## Requisitos

- Raspberry (aarch64) con Ubuntu 26.04 y ROS 2 Lyrical.
- PhantomX Pincher con 5 AX-12A, adaptador USB-serie FTDI (`/dev/ttyUSB0`, 1 Mbaud, protocolo 1.0) y cámara USB (`/dev/video0`).
- Python 3.14, OpenCV 4.10 y NumPy 2.3.
- Paquetes apt: `cv-bridge`, `dynamixel-sdk`, `image-transport` con sus plugins, `robot-state-publisher`, `web-video-server` y `xacro`.
- Los modelos ONNX no se incluyen en el repositorio (ver [Modelos](#modelos)).

Recomendado: una regla udev que fije `latency_timer=1` en `ftdi_sio`, lo que baja la latencia USB de 16 ms a 1 ms.

## Instalación

```bash
cd ~/colcon_ws
colcon build --symlink-install
source install/setup.bash
```

Agregue al `~/.bashrc`:

```bash
source /opt/ros/lyrical/setup.bash
source ~/colcon_ws/install/setup.bash
export ROS_DOMAIN_ID=57
export PINCHER_LAB5_CONFIG=~/colcon_ws/src/pincher_lab5/config/lab5.yaml
```

## Modelos

Los dos modelos son YOLO26n exportados a ONNX (entrada 640×640, sin NMS integrado; el NMS se hace en el nodo):

| Modelo | Clases | Ruta por defecto |
|---|---|---|
| Piezas | `tee`, `codo`, `union` | `/home/pincher/modelos/pvc/best.onnx` |
| Recetas | `tee`, `codo`, `union`, `tubo`, `danado` | `/home/pincher/modelos/recetas/best.onnx` |

Se entrenaron en Colab. Copie los `best.onnx` a esas rutas, o indique otra con el parámetro `modelo`.

## Uso

Cada comando va en una terminal distinta, con el entorno cargado.

**1. Controlador, puente DH y estado del robot** (con hardware):

```bash
ros2 launch pincher_lab5 lab5.launch.py
```

Cada nodo se puede apagar con `start_controller`, `start_bridge`, `start_rsp` o `start_rviz`, para repartir el sistema entre la Raspberry y un PC. No lance a la vez `pincher_system.launch.py`: los dos publican `/joint_states`.

**2. Cámara:**

```bash
ros2 run usb_cam usb_cam_node_exe --ros-args --params-file <ruta/a/params.yaml>
```

Configuración usada: `/dev/video0`, 640×480, `yuyv`. Hay ejemplos en `src/usb_cam/config/`.

**3. Evaluador de recetas:**

```bash
ros2 run detector_pvc recetas
```

Parámetros: `modelo`, `confianza` (0,5), `imgsz` (640) y `margen` (12 px, distancia máxima para considerar que un tubo toca una pieza).

**4. Servidor de video (opcional)**, para ver las imágenes en el navegador:

```bash
ros2 run web_video_server web_video_server
```

Abra `http://IP_RASPBERRY:8080/stream_viewer?topic=/image_recetas`.

**5. Calibración cámara → robot** (una sola vez, o cuando se mueva la cámara):

```bash
ros2 run pincher_vision calibrar_camara
```

Ponga un marcador negro sobre el disco, escriba `m` para detectarlo, lleve el centro de la pinza encima y escriba `r`. Repita en 5 o 6 puntos repartidos por el disco y escriba `calcular`. Guarda la homografía en `~/pincher_vision/calibracion_camara.yaml` y avisa si algún punto supera 8 mm de error. La última calibración tuvo 3,0 mm de error medio y 6,9 mm de máximo. Es válida para el plano de la altura del marcador.

**6. Rutina de clasificación:**

```bash
ros2 run pincher_vision rutina_vision --solo-vision   # muestra qué ve y por dónde agarraría, sin mover el robot
ros2 run pincher_vision rutina_vision                 # un ciclo cada vez que se presiona Enter
ros2 run pincher_vision rutina_vision --auto          # espera a que la pieza quede quieta 10 s y la entrega
```

Un ciclo completo dura unos 25 a 30 s, incluido el regreso a HOME. Con `Ctrl+C` el brazo se detiene en la posición actual.

Ponga **una sola pieza** sobre el disco. La rutina descarta las piezas a más de 80 mm del centro del disco.

## Cómo se agarra la pieza

El Pincher no tiene giro de muñeca: los dedos siempre cierran perpendiculares a la línea base → pieza. Por eso `agarre.py` prueba varios puntos, en este orden de preferencia según la pieza:

| Agarre | Punto | Sirve si |
|---|---|---|
| `cuerpo` | Centro de la pieza | Ningún tubo sale de lado y estorba a un dedo |
| `blanco k` | Boca blanca donde entra el tubo k | El tubo k apunta hacia la base del robot (± 30°) |
| `tubo k` | Centro del tubo k | Igual que `blanco k` (solo si se activa en la configuración) |
| `guiado` | Calculado con la caja de YOLO | Piezas sin tubos colocadas según una regla |

Antes de mover, la rutina valida los 8 pasos del recorrido (encima, bajar, cerrar, subir, ir a la caneca, bajar, soltar, subir) contra los límites de `lab5.yaml`. Si ningún punto sirve, indica cómo girar la pieza.

## Configuración

| Archivo | Qué controla |
|---|---|
| `pincher_lab5/config/lab5.yaml` | Longitudes, signos, offsets de cero, límites articulares, altura mínima y velocidades |
| `pincher_lab5/config/coreografia.yaml` | Keyframes de la actividad 15 |
| `pincher_vision/config/rutina.yaml` | Alturas de agarre, pinza, preferencias, ángulos φ y posición de las canecas |
| `pincher_control/config/ax12a.yaml`, `xl430.yaml` | Plantillas del controlador por modelo de motor |

Posiciones de las canecas en el marco del robot (mm): verde (170, 78, 85), amarilla (−15, −130, 60) y roja (−15, 130, 60).

## Tópicos principales

| Tópico | Tipo | Descripción |
|---|---|---|
| `/image_raw` | `sensor_msgs/Image` | Imagen de la cámara |
| `/image_recetas` | `sensor_msgs/Image` | Imagen anotada con el veredicto por pieza |
| `/estado_piezas` | `std_msgs/String` (JSON) | Lista de piezas evaluadas |
| `/pincher/command` | `sensor_msgs/JointState` | Consigna al controlador |
| `/joint_states` | `sensor_msgs/JointState` | Posición medida en convención DH |
| `/rutina/imagen` | `sensor_msgs/Image` | Caja de la pieza y punto de agarre |
| `/rutina/pieza_entregada` | `std_msgs/String` (JSON) | Resultado de cada ciclo |

Ejemplo de `/estado_piezas`:

```json
[{"receta": "R3", "pieza": "codo", "tubos": 0, "requeridos": 2, "danado": false,
  "estado": "rechazado", "confianza": 0.93, "caja": [x0, y0, x1, y1],
  "centro": [u, v], "tubos_centros": [[u, v]]}]
```

Ejemplo de `/rutina/pieza_entregada`:

```json
{"ciclo": 1, "receta": "R1", "pieza": "union", "estado": "aprobado",
 "agarre": "cuerpo", "destino": "caneca verde", "conteo": {"caneca verde": 1}}
```

## Resultados

Cada corrida de la rutina escribe `~/lab5_resultados/rutina_vision_<fecha>.csv`. Las actividades de `pincher_lab5` guardan CSV, gráficas y tablas en `~/lab5_resultados/actXX_<fecha>/`.

Sesión del 17 de diciembre de 2026 (32 piezas entregadas):

| Receta | Aprobado | Reproceso | Rechazado | Total |
|---|---|---|---|---|
| R1 (unión) | 2 | 4 | 4 | 10 |
| R2 (tee) | 4 | 0 | 8 | 12 |
| R3 (codo) | 6 | 1 | 3 | 10 |
| Total | 12 | 5 | 15 | 32 |

## Actividades de laboratorio

`pincher_lab5` incluye las actividades 1 a 15 como ejecutables (`ros2 run pincher_lab5 actXX_...`). Las que aceptan `--dry-run` o `--no-move` funcionan sin robot.

| Actividad | Ejecutable |
|---|---|
| 1. Sentidos de giro | `act01_verificar_sentidos` |
| 4. Movimiento individual | `act04_individual` |
| 5. Calibración de cero | `act05_calibracion` |
| 6. Límites seguros | `act06_limites` |
| 7. Movimiento simultáneo | `act07_simultaneo` |
| 8. Secuencial frente a simultáneo | `act08_secuencial` |
| 9. Interpolación | `act09_interpolacion` |
| 10. Trayectoria sinusoidal | `act10_sinusoidal` |
| 11. Cinemática directa | `act11_cinematica_directa` |
| 12. Cinemática inversa | `act12_cinematica_inversa` |
| 13. Enseñanza y repetición | `act13_ensenanza` |
| 14. Trazado | `act14_trazado` |
| 15. Coreografía | `act15_coreografia` |

Las actividades 2 y 3 (tabla de sentidos y medición de longitudes) se hicieron a mano; sus resultados están en `lab5.yaml`.

## Pruebas

```bash
cd ~/colcon_ws
colcon test --packages-select pincher_lab5
```

`pincher_lab5` tiene 5 pruebas de cinemática con pytest. Los demás paquetes solo traen las pruebas de plantilla de ament (copyright, flake8, mypy, pep257 y xmllint); no hay pruebas de la lógica de recetas.

## Limitaciones conocidas

- Las pruebas se hicieron con piezas cerca del centro del disco (x entre 92 y 115 mm).
- En las primeras pruebas el modelo contó tubos de más (4 o 5 en una tee de 3 bocas). No cambia el estado, pero sí puede afectar la elección del agarre.
- El estado depende de que el modelo detecte cada tubo. Con tubos de colores o texturas distintos a los del entrenamiento puede contar mal.
- La cámara entrega unos 13 Hz de los 30 pedidos y la evaluación publica a 2 Hz, por la carga de la Raspberry. `usb_cam` publica 5 transportes de imagen y solo se usa `raw`.
- Al cerrar el controlador puede aparecer "Port is in use!" y dejar los motores con torque. No use la GUI de `pincher_control` junto con la rutina: usa otra convención de signos.