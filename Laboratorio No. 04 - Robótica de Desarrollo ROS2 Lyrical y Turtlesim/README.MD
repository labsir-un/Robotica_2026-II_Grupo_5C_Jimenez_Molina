# Informe de Laboratorio 04

- [Informe de Laboratorio 04](#informe-de-laboratorio-04)
  - [1. Descripción general](#1-descripción-general)
  - [2. Estructura del repositorio](#2-estructura-del-repositorio)
  - [3. Compilación y ejecución](#3-compilación-y-ejecución)
  - [4. Control manual](#4-control-manual)
  - [5. Funciones automáticas](#5-funciones-automáticas)
    - [5.1 Motor de pasos no bloqueante](#51-motor-de-pasos-no-bloqueante)
    - [5.2 Figuras geométricas (lazo abierto)](#52-figuras-geométricas-lazo-abierto)
    - [5.3 Reinicio (R) y lápiz (P)](#53-reinicio-r-y-lápiz-p)
    - [5.4 Trayectoria automática con control de límites (A)](#54-trayectoria-automática-con-control-de-límites-a)
    - [5.5 Detención (Q)](#55-detención-q)
  - [6. Dibujo de letras personalizadas](#6-dibujo-de-letras-personalizadas)
  - [7. Sistema líder-seguidor](#7-sistema-líder-seguidor)
  - [8. Arquitectura ROS 2: nodos, tópicos y servicios](#8-arquitectura-ros-2-nodos-tópicos-y-servicios)
    - [8.1 Resumen](#81-resumen)
    - [8.2 `ros2 node list`](#82-ros2-node-list)
    - [8.3 `ros2 topic list`](#83-ros2-topic-list)
    - [8.4 `ros2 topic echo /turtle1/pose`](#84-ros2-topic-echo-turtle1pose)
    - [8.5 `ros2 topic info /turtle1/cmd_vel`](#85-ros2-topic-info-turtle1cmd_vel)
    - [8.6 `ros2 service list`](#86-ros2-service-list)
    - [8.7 `rqt_graph`](#87-rqt_graph)
  - [9. Diagrama de flujo](#9-diagrama-de-flujo)
  - [10. Evidencias de funcionamiento](#10-evidencias-de-funcionamiento)
    - [10.1 Movimiento manual](#101-movimiento-manual)
    - [10.2 Figuras geométricas y acciones complementarias (S, T, R, P)](#102-figuras-geométricas-y-acciones-complementarias-s-t-r-p)
    - [10.3 Trayectoria automática dentro de los límites (A)](#103-trayectoria-automática-dentro-de-los-límites-a)
    - [10.4 Letras personalizadas (J y Z)](#104-letras-personalizadas-j-y-z)
    - [10.5 Sistema líder-seguidor](#105-sistema-líder-seguidor)
    - [10.6 Comandos de inspección](#106-comandos-de-inspección)
    - [10.7 Arquitectura con rqt\_graph](#107-arquitectura-con-rqt_graph)
  - [11. Decisiones de diseño y manejo de errores](#11-decisiones-de-diseño-y-manejo-de-errores)
  - [12. Referencias](#12-referencias)


## 1. Descripción general

El objetivo del laboratorio es conocer los conceptos básicos de ROS 2 (nodos, tópicos, servicios y herramientas de inspección) aplicándolos al simulador `turtlesim`. Para ello se desarrollaron dos nodos propios en Python con `rclpy`, dentro del paquete `my_turtle_controller`:

| Nodo | Archivo | Función |
|---|---|---|
| `turtle_controller` | `move_turtle.py` | Controla `turtle1` desde el teclado: movimiento manual, figuras, trayectoria automática, letras, reinicio y lápiz. |
| `turtle_follower` | `turtle_follower.py` | Crea `turtle2` y la hace seguir automáticamente a `turtle1`. |

Restricciones que se cumplen:
- El teclado se lee directamente en `move_turtle.py`.
- Ninguna rutina automática bloquea el nodo: todas se ejecutan desde un timer de 50 Hz.
- El código está organizado por funciones independientes.

## 2. Estructura del repositorio

```
.
├── README.md
├── src/
│   └── my_turtle_controller/
│       ├── package.xml
│       ├── setup.py
│       └── my_turtle_controller/
│           ├── move_turtle.py          # Nodo turtle_controller (turtle1)
│           └── turtle_follower.py      # Nodo turtle_follower (turtle2)
├── capturar_arquitectura.sh        # Guarda la salida de los comandos de inspección
└── assets/
    └── lab04/                          # Evidencias: GIF, salidas de consola y rqt_graph
```

## 3. Compilación y ejecución

**Dependencias del paquete** (`package.xml`): `rclpy`, `geometry_msgs`, `std_srvs` y `turtlesim_msgs`. En ROS 2 Lyrical los mensajes y servicios de turtlesim están en el paquete `turtlesim_msgs`.

**Puntos de entrada** (`setup.py`):
```python
'console_scripts': [
    'move_turtle = my_turtle_controller.move_turtle:main',
    'turtle_follower = my_turtle_controller.turtle_follower:main',
],
```

**Compilación:**
```bash
source /opt/ros/lyrical/setup.bash
cd <workspace>
colcon build
source install/setup.bash
```

**Ejecución** (una terminal por comando, cada una con `source install/setup.bash`):
```bash
ros2 run turtlesim turtlesim_node                    # Terminal 1: simulador
ros2 run my_turtle_controller turtle_follower        # Terminal 2: seguidor (crea turtle2)
ros2 run my_turtle_controller move_turtle            # Terminal 3: control por teclado
```
La terminal de `move_turtle` debe tener el foco para recibir las teclas.

**Resumen de teclas**

| Tecla | Acción |
|---|---|
| ↑ / ↓ | Avanzar / retroceder |
| ← / → | Girar a la izquierda / derecha |
| S | Dibujar un cuadrado |
| T | Dibujar un triángulo equilátero |
| R | Reiniciar la posición de `turtle1` y limpiar el dibujo |
| P | Activar o desactivar el lápiz |
| A | Trayectoria automática sin salir de la ventana |
| J | Dibujar la letra J (Jiménez) |
| Z | Dibujar la letra Z (Zabala) |
| Q | Detener completamente el movimiento |
| Ctrl+C | Salir de forma segura |

## 4. Control manual

**Lectura del teclado.** Un hilo secundario pone la terminal en modo `cbreak` y lee las teclas con `select()` y `os.read()`. Se usa `os.read()` sobre el descriptor de la terminal, y no `sys.stdin.read()`, porque el búfer interno de Python retiene los bytes de las flechas y `select()` deja de detectarlos. Las flechas llegan como secuencias de escape de tres bytes y se traducen así:

| Secuencia | Tecla |
|---|---|
| `ESC [ A` | ↑ |
| `ESC [ B` | ↓ |
| `ESC [ C` | → |
| `ESC [ D` | ← |

**Procesamiento.** El hilo solo deja las teclas en una cola (`queue.Queue`). El timer del nodo las procesa dentro del *executor* de `rclpy`, de modo que la publicación de mensajes y las llamadas a servicios ocurren siempre en el mismo hilo y `rclpy.spin()` nunca se bloquea.

**Movimiento.** Cada pulsación de una flecha cancela cualquier rutina automática en curso y publica un `geometry_msgs/msg/Twist` en `/turtle1/cmd_vel`:

| Flecha | `linear.x` [u/s] | `angular.z` [rad/s] |
|---|---|---|
| ↑ | +2,0 | 0 |
| ↓ | −2,0 | 0 |
| ← | 0 | +1,5 |
| → | 0 | −1,5 |

`turtlesim` aplica cada comando durante aproximadamente 1 s, por lo que mantener la tecla presionada produce un movimiento continuo.

## 5. Funciones automáticas

### 5.1 Motor de pasos no bloqueante

Las figuras y letras se describen como una **cola de pasos** (`collections.deque`) que el timer ejecuta a 50 Hz:

- `('move', v, ω, t)`: publica `v` y `ω` durante `t` segundos.
- `('call', función)`: ejecuta una función una sola vez, por ejemplo una llamada a un servicio.

Así, el nodo sigue atendiendo el teclado mientras dibuja, y Q o cualquier flecha interrumpen la figura al instante porque vacían la cola. El periodo de 20 ms limita el error de cada tramo a un ciclo del lazo (≈0,02 rad en los giros).

### 5.2 Figuras geométricas (lazo abierto)

Las figuras se generan definiendo velocidades y tiempos de ejecución, con `v = 1,5 u/s` y `ω = 1,0 rad/s`:

- Avanzar una distancia `L`: `t = L / v`.
- Girar un ángulo `θ` en sitio: `t = θ / ω`.

| Tecla | Figura | Secuencia | Tiempos |
|---|---|---|---|
| S | Cuadrado de lado 3,0 | 4 × (avanzar 3,0; girar 90°) | 2,00 s por lado; 1,57 s por giro |
| T | Triángulo equilátero de lado 3,5 | 3 × (avanzar 3,5; girar 120°) | 2,33 s por lado; 2,09 s por giro |

En el triángulo la tortuga gira el **ángulo externo**, 180° − 60° = 120°, ya que cada ángulo interno mide 60°.

### 5.3 Reinicio (R) y lápiz (P)

- **R** devuelve `turtle1` al centro (5,54; 5,54; 0) y limpia el dibujo. No se usa el servicio `/reset` porque elimina todas las tortugas, incluida `turtle2`. En su lugar se encadenan, mediante *callbacks* de las respuestas asíncronas, cuatro llamadas en orden:
  1. `set_pen` (levantar el lápiz)
  2. `teleport_absolute`
  3. `/clear`
  4. `set_pen` (restaurar el lápiz)

  Levantar el lápiz primero evita que quede una raya entre la posición anterior y el centro.
- **P** alterna el estado del lápiz con `/turtle1/set_pen` (campo `off`).

### 5.4 Trayectoria automática con control de límites (A)

A diferencia de las figuras, esta trayectoria es **en lazo cerrado**: en cada ciclo se lee la pose de `/turtle1/pose` y se calcula la distancia al borde más cercano de la ventana, que mide 11,09 × 11,09.

| Modo | Condición | Comando |
|---|---|---|
| Crucero | Distancia al borde > 2,5 | `v = 2,0`, `ω = 0,8·sin(0,6·t)`, lo que da una trayectoria ondulada |
| Evasión | Distancia al borde < 1,5 | Se orienta hacia el centro con `ω = 3·eθ` (saturada a ±2,5 rad/s) y avanza solo cuando `|eθ| < 0,15 rad` |

El rumbo deseado es `θ_obj = atan2(5,54 − y, 5,54 − x)`. El error `eθ = θ_obj − θ` se normaliza a [−π, π] para girar siempre por el lado más corto. Los dos umbrales distintos (1,5 y 2,5) forman una **histéresis** que evita que la tortuga oscile en el límite. La trayectoria termina sola a los 40 s, o antes con Q.

### 5.5 Detención (Q)

Vacía la cola de pasos, desactiva el modo automático y publica `v = 0, ω = 0`.

## 6. Dibujo de letras personalizadas

| Tecla | Letra | Origen |
|---|---|---|
| J | J | Jiménez |
| Z | Z | Zabala |

**Preparación común** (`prepare_letter`). Cada letra ocupa una caja de 2 × 3 unidades. La esquina inferior izquierda de la caja se ubica en la posición actual de `turtle1`, ajustada si hace falta para que la letra quepa completa en la ventana. Luego se encolan tres pasos:
1. Levantar el lápiz.
2. Teletransportarse al punto inicial del trazo con θ = 0.
3. Bajar el lápiz.

Empezar siempre con la misma orientación es necesario porque el dibujo es en lazo abierto. Entre cada llamada a un servicio hay una pausa de 0,2 s para que `turtlesim` la aplique. Al terminar, el lápiz vuelve al estado elegido con la tecla P.

**Letra J** (coordenadas relativas a la esquina inferior izquierda de la caja):
1. Barra superior: de (0, 3) a (2, 3).
2. Giro de 180° y regreso hasta (1, 3).
3. Giro de 90° y tallo vertical de 2,5 hacia abajo.
4. Gancho: semicírculo hacia la derecha de radio 0,5 (`v = ω·r`, publicando `v` y `ω` a la vez).

**Letra Z:**
1. Barra superior: de (0, 3) a (2, 3).
2. Giro de −123,7° (`atan2(−3, −2)`) y diagonal de √13 ≈ 3,61 hasta (0, 0).
3. Giro de +123,7° y barra inferior de (0, 0) a (2, 0).

## 7. Sistema líder-seguidor

El nodo `turtle_follower` implementa el seguimiento de `turtle2` hacia `turtle1`:

1. **Creación de `turtle2`.** Llama al servicio `/spawn` en (1,5; 1,5; 0) cuando el servicio está disponible. Lo verifica con un timer, sin bloquear el nodo con `wait_for_service()`. Después cambia el lápiz de `turtle2` a naranja con `/turtle2/set_pen` para distinguir su trazo.
2. **Lectura de posiciones.** Se suscribe a `/turtle1/pose` (líder) y `/turtle2/pose` (seguidor).
3. **Cálculo de la posición relativa:**

   ```
   dx = x1 − x2,   dy = y1 − y2
   d  = √(dx² + dy²)                      distancia
   eθ = atan2(dy, dx) − θ2                orientación relativa, normalizada a [−π, π]
   ```
4. **Control proporcional** (50 Hz), publicado en `/turtle2/cmd_vel`:

   ```
   ω = Kw · eθ                            Kw = 4,0,  |ω| ≤ 3,0 rad/s
   v = Kv · (d − d_stop) · max(cos eθ, 0)  Kv = 1,2,  v ≤ 2,5 u/s,  d_stop = 1,0
   ```
   El factor `cos eθ` hace que `turtle2` primero se oriente y luego avance; si está de espaldas al líder, solo gira. Cuando `d ≤ 1,0` se detiene para no chocar con `turtle1`.

Como el controlador es solo proporcional, cuando el líder se mueve rápido el seguidor lo sigue con una distancia de retraso. En simulación, con el líder a 2 u/s, la distancia se estabiliza alrededor de 2,2 unidades.

## 8. Arquitectura ROS 2: nodos, tópicos y servicios

### 8.1 Resumen

| Nodo | Publica | Se suscribe | Cliente de servicios |
|---|---|---|---|
| `/turtlesim` | `/turtleX/pose`, `/turtleX/color_sensor` | `/turtleX/cmd_vel` | Es el servidor de todos los servicios de turtlesim |
| `/turtle_controller` | `/turtle1/cmd_vel` | `/turtle1/pose` | `/clear`, `/turtle1/set_pen`, `/turtle1/teleport_absolute` |
| `/turtle_follower` | `/turtle2/cmd_vel` | `/turtle1/pose`, `/turtle2/pose` | `/spawn`, `/turtle2/set_pen` |

| Interfaz | Tipo |
|---|---|
| `/turtleX/cmd_vel` | `geometry_msgs/msg/Twist` |
| `/turtleX/pose` | `turtlesim_msgs/msg/Pose` |
| `/spawn` | `turtlesim_msgs/srv/Spawn` |
| `/turtleX/set_pen` | `turtlesim_msgs/srv/SetPen` |
| `/turtle1/teleport_absolute` | `turtlesim_msgs/srv/TeleportAbsolute` |
| `/clear` | `std_srvs/srv/Empty` |

Las salidas completas están en [`assets/lab04/`](assets/lab04/) y se generaron con [`scripts/capturar_arquitectura.sh`](capturar_arquitectura.sh).

### 8.2 `ros2 node list`

```
/turtle_controller
/turtle_follower
/turtlesim
```
Muestra los **nodos** activos en el grafo de ROS 2: el simulador y los dos nodos propios. Cada nodo es un proceso independiente que se comunica con los demás solo a través de tópicos y servicios.

### 8.3 `ros2 topic list`

```
/parameter_events [rcl_interfaces/msg/ParameterEvent]
/rosout [rcl_interfaces/msg/Log]
/turtle1/cmd_vel [geometry_msgs/msg/Twist]
/turtle1/color_sensor [turtlesim_msgs/msg/Color]
/turtle1/pose [turtlesim_msgs/msg/Pose]
/turtle2/cmd_vel [geometry_msgs/msg/Twist]
/turtle2/color_sensor [turtlesim_msgs/msg/Color]
/turtle2/pose [turtlesim_msgs/msg/Pose]
```
Lista los **tópicos**, que son los canales de comunicación publicador/suscriptor, junto con el tipo de mensaje de cada uno (opción `-t`). Los tópicos de `turtle2` existen porque `turtle_follower` la creó con `/spawn`. `/rosout` y `/parameter_events` los crea ROS 2 en todos los nodos para el registro de mensajes y los eventos de parámetros.

### 8.4 `ros2 topic echo /turtle1/pose`

```
x: 5.544445037841797
y: 5.544445037841797
theta: 0.0
linear_velocity: 0.0
angular_velocity: 0.0
```
Muestra en tiempo real los mensajes `Pose` que publica `turtlesim`: posición, orientación y velocidades de `turtle1`. Es la **retroalimentación** que usan la trayectoria automática (tecla A) y el nodo seguidor. Con `--once` se imprime un solo mensaje.

### 8.5 `ros2 topic info /turtle1/cmd_vel`

```
Type: geometry_msgs/msg/Twist
Publisher count: 1        (Node name: turtle_controller)
Subscription count: 1     (Node name: turtlesim)
```
Indica el tipo de mensaje y cuántos nodos publican y se suscriben al tópico; con `-v` muestra cuáles son y su perfil de QoS (`RELIABLE`, `KEEP_LAST`). Confirma que `turtle1` se controla **únicamente** desde `turtle_controller` (no hay `turtle_teleop_key`) y que `turtlesim` es quien recibe los comandos.

### 8.6 `ros2 service list`

```
/clear [std_srvs/srv/Empty]
/kill [turtlesim_msgs/srv/Kill]
/reset [std_srvs/srv/Empty]
/spawn [turtlesim_msgs/srv/Spawn]
/turtle1/set_pen [turtlesim_msgs/srv/SetPen]
/turtle1/teleport_absolute [turtlesim_msgs/srv/TeleportAbsolute]
/turtle1/teleport_relative [turtlesim_msgs/srv/TeleportRelative]
/turtle2/set_pen [turtlesim_msgs/srv/SetPen]
/turtle2/teleport_absolute [turtlesim_msgs/srv/TeleportAbsolute]
/turtle2/teleport_relative [turtlesim_msgs/srv/TeleportRelative]
/turtle_controller/... /turtle_follower/... /turtlesim/...   (servicios de parámetros)
```
Lista los **servicios**, es decir, la comunicación petición/respuesta. Todos los servicios de la tortuga los ofrece `turtlesim`; los nodos propios solo son **clientes**, por eso no aparece ningún servicio de aplicación a su nombre. Lo único que aparece a nombre de cada nodo son los servicios de parámetros (`describe_parameters`, `get_parameters`, etc.), que ROS 2 crea automáticamente. Con `ros2 node info` (archivos [`06`](assets/lab04/06_node_info_controller.txt) y [`07`](assets/lab04/07_node_info_follower.txt)) se ve qué servicios llama cada nodo en la sección *Service Clients*.

### 8.7 `rqt_graph`

Se ejecutó con:
```bash
ros2 run rqt_graph rqt_graph
```
con la vista **Nodes/Topics (all)**.

![rqt_graph](../assets/lab04/rosgraph.png)

Representa gráficamente el flujo de datos entre nodos (elipses) a través de tópicos (rectángulos):
- `turtle_controller` → `/turtle1/cmd_vel` → `turtlesim`
- `turtlesim` → `/turtle1/pose` → `turtle_controller` y `turtle_follower`
- `turtlesim` → `/turtle2/pose` → `turtle_follower`
- `turtle_follower` → `/turtle2/cmd_vel` → `turtlesim`

`rqt_graph` solo muestra tópicos; los servicios no aparecen en el grafo, y su uso se verifica con `ros2 service list` y `ros2 node info`.

## 9. Diagrama de flujo

```mermaid
flowchart TD
    A(["Inicio: ros2 run my_turtle_controller move_turtle / turtle_follower"]) --> B["rclpy.init y creación de nodos<br/>publicadores, suscriptores y clientes de servicio"]
    B --> C["turtle_follower: llama /spawn y crea turtle2"]
    B --> D["turtle_controller: inicia hilo de teclado y timer de 50 Hz"]

    subgraph CTRL ["Nodo turtle_controller (timer 50 Hz)"]
        D --> E{"¿Hay tecla en la cola?"}
        E -- No --> J{"¿Modo automático A activo?"}
        E -- Sí --> F{"Tipo de tecla"}
        F -- "Flechas" --> G1["Control manual: cancela rutinas<br/>y fija v o ω"]
        F -- "S / T" --> G2["Encola pasos de cuadrado o triángulo<br/>t = L/v, t = θ/ω"]
        F -- "J / Z" --> G3["Encola trazos de la letra<br/>set_pen y teleport_absolute"]
        F -- "R / P" --> G4["Servicios: teleport_absolute, clear, set_pen"]
        F -- "A" --> G5["Activa modo automático"]
        F -- "Q" --> G6["Vacía la cola y publica v = 0, ω = 0"]
        G1 --> J
        G2 --> J
        G3 --> J
        G4 --> J
        G5 --> J
        G6 --> J
        J -- Sí --> K["Lee /turtle1/pose<br/>¿cerca del borde? gira al centro : crucero ondulado"]
        J -- No --> L["Ejecuta el paso actual de la cola"]
        K --> M["Publica Twist en /turtle1/cmd_vel"]
        L --> M
        M --> E
    end

    subgraph FOL ["Nodo turtle_follower (timer 50 Hz)"]
        C --> N["Lee /turtle1/pose y /turtle2/pose"]
        N --> O["Calcula d = √(dx² + dy²)<br/>eθ = atan2(dy, dx) − θ2"]
        O --> P{"¿d > 1,0?"}
        P -- Sí --> Q["v = Kv·(d − 1)·max(cos eθ, 0)<br/>ω = Kw·eθ"]
        P -- No --> R["v = 0, ω = 0"]
        Q --> S["Publica Twist en /turtle2/cmd_vel"]
        R --> S
        S --> N
    end

    M -. "Ctrl+C" .-> T(["Finalización segura: publica velocidad cero,<br/>restaura la terminal, destroy_node y rclpy.shutdown"])
    S -. "Ctrl+C" .-> T
```

## 10. Evidencias de funcionamiento

### 10.1 Movimiento manual
![Movimiento manual con las flechas](../assets/lab04/1movManual.gif)

### 10.2 Figuras geométricas y acciones complementarias (S, T, R, P)
![Cuadrado, triángulo, reinicio y lápiz](../assets/lab04/2compYtrayectorias.gif)

### 10.3 Trayectoria automática dentro de los límites (A)
![Trayectoria automática](../assets/lab04/2auto.gif)

### 10.4 Letras personalizadas (J y Z)
![Letras J y Z](../assets/lab04/3letras.gif)

### 10.5 Sistema líder-seguidor
![turtle2 siguiendo a turtle1](../assets/lab04/4seguidor.gif)

### 10.6 Comandos de inspección
![Comandos de inspección en consola](../assets/lab04/5cliCommands.gif)

Salidas en texto:

| Archivo | Comando |
|---|---|
| [`01_node_list.txt`](../assets/lab04/01_node_list.txt) | `ros2 node list` |
| [`02_topic_list.txt`](../assets/lab04/02_topic_list.txt) | `ros2 topic list -t` |
| [`03_topic_echo_pose.txt`](../assets/lab04/03_topic_echo_pose.txt) | `ros2 topic echo /turtle1/pose --once` |
| [`04_topic_info_cmd.txt`](../assets/lab04/04_topic_info_cmd.txt) | `ros2 topic info /turtle1/cmd_vel -v` |
| [`05_service_list.txt`](../assets/lab04/05_service_list.txt) | `ros2 service list -t` |
| [`06_node_info_controller.txt`](../assets/lab04/06_node_info_controller.txt) | `ros2 node info /turtle_controller` |
| [`07_node_info_follower.txt`](../assets/lab04/07_node_info_follower.txt) | `ros2 node info /turtle_follower` |

### 10.7 Arquitectura con rqt_graph
Ver la [sección 8.7](#87-rqt_graph). El grafo también está disponible en [SVG](../assets/lab04/rosgraph.svg) y en formato [DOT](../assets/lab04/rosgraph.dot).

## 11. Decisiones de diseño y manejo de errores

| Decisión | Motivo |
|---|---|
| Hilo de teclado + cola + timer | Lee el teclado sin bloquear `rclpy.spin()`; toda la comunicación ROS ocurre en el *executor*. |
| `os.read()` en lugar de `sys.stdin.read()` | El búfer de Python ocultaba a `select()` los bytes de las flechas. |
| Cola de pasos ejecutada a 50 Hz | Las rutinas automáticas no bloquean el nodo y pueden cancelarse en cualquier momento. |
| Figuras en lazo abierto; tecla A y seguidor en lazo cerrado | Las figuras se definen por velocidades y tiempos, como pide el enunciado. Evitar los bordes y seguir a otra tortuga requiere conocer la pose. |
| R con `teleport_absolute` + `clear`, no `/reset` | `/reset` elimina a `turtle2`. |
| Servicios con `call_async` y *callbacks* encadenados | No bloquean el nodo y garantizan el orden levantar lápiz → teletransportar → limpiar → restaurar lápiz. |
| Histéresis en la evasión de bordes | Evita oscilaciones en el límite. |
| Factor `cos eθ` en el seguidor | Primero se orienta y luego avanza, lo que evita trayectorias en espiral. |

**Manejo de errores:**
- Antes de llamar un servicio se verifica `service_is_ready()`. Si no está disponible se registra una advertencia, en lugar de detener el programa.
- Las respuestas con excepción se registran como error.
- Si `turtle2` ya existe al lanzar el seguidor, se reutiliza la tortuga existente.
- La tecla A se ignora con aviso si aún no hay pose de `turtle1`.
- Al salir con Ctrl+C, ambos nodos publican velocidad cero y `move_turtle` restaura la configuración de la terminal.

## 12. Referencias

1. LabSIR UN. *Intro Linux*. https://github.com/labsir-un/ROB_Intro_Linux
2. LabSIR UN. *Intro ROS 2 Lyrical Luth*. https://github.com/labsir-un/Robotica_2026-II_Instalacion_ROS2_Lyrical_Ubuntu_26.04
3. LabSIR UN. *Intro Turtlesim con ROS 2 Lyrical Luth*. https://github.com/labsir-un/Robotica_2026-II_Turtlesim_ROS2_Lyrical
4. LabSIR UN. *Arquitectura de funcionamiento de ROS 2 Lyrical Luth*. https://github.com/labsir-un/Robotica_2026-II_Arquitectura_Funcionamiento_ROS2_Graph
5. Open Robotics. *ROS 2 Lyrical Luth Installation Guide*. https://docs.ros.org/en/lyrical/Get-Started/Installation.html
6. Open Robotics. *Using turtlesim, ros2, and rqt*. https://docs.ros.org/en/lyrical/Get-Started/Introducing-Turtlesim/Introducing-Turtlesim.html
