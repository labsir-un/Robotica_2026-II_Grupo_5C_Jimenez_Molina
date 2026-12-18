# `pincher_lab5` — Laboratorio 5 PhantomX Pincher X100 (ROS 2 Lyrical)

Paquete `ament_python` con los programas de las actividades 4 a 15. **No modifica** los paquetes de la guía (`pincher_control`, `pincher_description`): reutiliza el nodo `control_servo` tal cual y agrega encima una capa con la convención DH, límites seguros, trayectorias, cinemática y registro de datos.

## 1. Arquitectura

```mermaid
flowchart LR
    S[Scripts actXX<br/>grados, convención DH] -->|/pincher/command<br/>rad, signo y offset| C[pincher_controller<br/>pincher_control, sin cambios]
    S -->|/pincher/profile_velocity| C
    C <-->|DynamixelSDK| R[(AX-12A x5)]
    C -->|/pincher/joint_states_raw| B[joint_bridge]
    B -->|/joint_states DH| RSP[robot_state_publisher<br/>URDF DH]
    B -->|/joint_states DH| S
    RSP -->|/tf| V[RViz2]
    S -->|/pincher_lab5/markers| V
```

- Comando: `q_controlador = signo · (q_DH + offset_cero)`
- Medición: `q_DH = signo · q_controlador`
- Todos los comandos pasan por la verificación de límites seguros y de altura mínima del codo, la muñeca y el TCP. **Una trayectoria se rechaza completa si cualquiera de sus puntos es inválido, antes de enviar nada.**
- Ctrl+C durante un movimiento: el robot se queda en la última posición medida.

## 2. Instalación

```bash
# 1) Copiar (o enlazar) el paquete dentro del workspace de la guía
cp -r pincher_lab5 ~/ros2_lyrical/phantom_ws/src/
#   o, para editar en el repositorio y compilar en el workspace:
#   ln -s "<ruta_repo>/Laboratorio No. 05 - .../pincher_lab5" ~/ros2_lyrical/phantom_ws/src/pincher_lab5

# 2) Dependencias (numpy y yaml suelen venir con ROS; matplotlib puede faltar)
sudo apt install -y python3-matplotlib python3-numpy python3-yaml ffmpeg

# 3) Compilar
cd ~/ros2_lyrical/phantom_ws
source /opt/ros/lyrical/setup.bash
colcon build --symlink-install --packages-select pincher_lab5
source install/setup.bash

# 4) (Recomendado) usar el lab5.yaml del código fuente: así --apply y sus
#    ediciones quedan en el archivo que se sube al repositorio
export PINCHER_LAB5_CONFIG=~/ros2_lyrical/phantom_ws/src/pincher_lab5/config/lab5.yaml
```

Pruebas sin ROS de la cinemática y las trayectorias:

```bash
cd ~/ros2_lyrical/phantom_ws/src/pincher_lab5 && python3 -m pytest -q test
```

## 3. Lanzar el sistema

```bash
# Simulación (sin abrir el puerto serie)
ros2 launch pincher_lab5 lab5.launch.py

# Robot real conectado al PC
ros2 launch pincher_lab5 lab5.launch.py use_hardware:=true port:=/dev/ttyUSB0

# Robot conectado a la Raspberry y RViz en el PC (mismo ROS_DOMAIN_ID en ambos)
#   Raspberry: ros2 launch pincher_lab5 lab5.launch.py use_hardware:=true start_rviz:=false
#   PC:        ros2 launch pincher_lab5 lab5.launch.py start_controller:=false start_bridge:=false start_rsp:=false
#   Los scripts actXX pueden correr en cualquiera de los dos equipos.
```

> No lance al mismo tiempo `pincher_system.launch.py` de la guía ni `joint_state_publisher_gui`: también publican `/joint_states`.
> La GUI Tkinter de la guía usa la convención del controlador, no la DH; no la use junto con estos scripts.

## 4. Flujo de trabajo recomendado

Cada script guarda CSV, gráficas PNG y tablas Markdown en `~/lab5_resultados/actXX_<fecha>/` (cambiar con `results_dir` en `lab5.yaml`). Siempre se puede probar primero en simulación.

| Paso | Actividad | Comando | Resultado |
|---|---|---|---|
| 1 | 1 – Sentidos de giro | `ros2 run pincher_lab5 act01_verificar_sentidos` | línea `lab_signs` para `lab5.yaml` (relanzar después) |
| 2 | 6 – Límites seguros | `ros2 run pincher_lab5 act06_limites --margin 10 --apply` | tabla de límites y `safe_limits_deg` actualizado |
| 3 | 4 – Movimiento individual | `ros2 run pincher_lab5 act04_individual` (interactivo) o `--demo` | CSV y PNG por articulación |
| 4 | 5 – Calibración | `ros2 run pincher_lab5 act05_calibracion` → `--apply` → ejecutar de nuevo | tabla de errores, gráfica, `zero_offsets_deg` |
| 5 | 7 – Simultáneo | `ros2 run pincher_lab5 act07_simultaneo` | tiempos, trayectoria TCP 3D |
| 6 | 8 – Secuencial | `ros2 run pincher_lab5 act08_secuencial --config-index 2` | comparación de tiempo, recorrido y suavidad |
| 7 | 9 – Interpolación | `ros2 run pincher_lab5 act09_interpolacion` (`--dry-run` sin robot) | q, q̇, q̈ lineal/cúbica/quíntica |
| 8 | 10 – Sinusoidal | `ros2 run pincher_lab5 act10_sinusoidal --joint 1` | 4 pruebas, error máx y RMSE |
| 9 | 11 – CD | `ros2 run pincher_lab5 act11_cinematica_directa` (`--no-move` solo tabla) | FK vs TF de RViz |
| 10 | 12 – CI | `ros2 run pincher_lab5 act12_cinematica_inversa` (`--interactive`) | soluciones, codo arriba/abajo, error final |
| 11 | 13 – Enseñanza | `ros2 run pincher_lab5 act13_ensenanza` | `poses.yaml` (≥ 8 poses) |
| 12 | 14 – Trazado | `ros2 run pincher_lab5 act14_trazado --figure square` | figura en RViz (verde = plan, rojo = medido) |
| 13 | 15 – Coreografía | `ros2 run pincher_lab5 act15_coreografia --dry-run`, luego `--audio cancion.mp3` | ejecución sincronizada ≥ 45 s |

El orden es intencional: primero se confirman los sentidos de giro y los límites seguros, porque todas las demás actividades dependen de ellos.

## 5. Parámetros importantes (`config/lab5.yaml`)

- `lab_signs`: valor inicial tomado de la tabla de la Actividad 2. **Confírmelo con `act01`** antes de mover el robot con trayectorias.
- `safe_limits_deg`: los valores iniciales son conservadores; la pinza está en ±15° hasta que se midan sus topes reales.
- `min_height_m`: altura mínima (marco de la base) para el codo, la muñeca y el TCP.
- `servo_speed`: Moving Speed del AX‑12A (≈ 0,666 °/s por unidad). **0 significa velocidad máxima**, por eso el código no lo permite. Las actividades 9, 10 y 15 lo suben temporalmente según la velocidad pico de la consigna.
- `activity7_configs`, `activity9`, `activity10`, `activity12_targets`, `activity14`: datos de cada actividad.
- `config/coreografia.yaml`: **plantilla** de 53 s; ajuste cada `t` a momentos identificables de la canción elegida.

## 6. Convención DH y cinemática

| i | θᵢ | dᵢ | aᵢ | αᵢ |
|---|---|---|---|---|
| 1 | q₁ | L₀ = 130 mm | 0 | −π/2 |
| 2 | q₂ − π/2 | 0 | L₁ = 105 mm | 0 |
| 3 | q₃ | 0 | L₂ = 105 mm | 0 |
| 4 | q₄ | 0 | L₃ = 90 mm | 0 |

T₄ᵀᶜᴾ = R_y(π/2), para que z_TCP apunte a lo largo de la pinza. Con q = 0 el brazo está recto; q₁ > 0 gira en sentido antihorario visto desde arriba; q₂, q₃, q₄ > 0 inclinan el brazo hacia +x. La orientación de la cinemática inversa es φ = π/2 − (q₂+q₃+q₄): el ángulo de la pinza respecto a la horizontal (−90° = hacia abajo). La deducción completa está en el borrador del informe.
