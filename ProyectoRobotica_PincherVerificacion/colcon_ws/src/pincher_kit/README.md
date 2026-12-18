# `pincher_kit` — PhantomX Pincher en el entorno del KIT (RViz)

Paquete para el proyecto final. Muestra el robot sobre el KIT del laboratorio (placa, caja base, zona circular de recolección, 4 canecas, soporte de cámara, electrónica, Raspberry y canastilla) y lo mueve con el mismo sistema del Laboratorio 5 (`pincher_controller` sin cambios + `joint_bridge` de `pincher_lab5`). Así, todos los programas `actXX` y los nuevos del proyecto funcionan igual: solo cambia lo que dibuja RViz.

## Opciones

| Argumento | Valor | Qué muestra | Requisitos |
|---|---|---|---|
| `env` | `primitivo` (por defecto) | entorno con cajas y cilindros, con las posiciones y medidas reales del KIT | ninguno |
| `env` | `mallas` | entorno con las mallas originales del KIT (`kit.xacro`) | paquete `phantomx_pincher_description` + mallas Git LFS |
| `arm` | `dh` (por defecto) | brazo DH de `pincher_lab5`, con las longitudes de `lab5.yaml` | ninguno |
| `arm` | `kit` | brazo del KIT con mallas Bioloid/AX‑12 | igual que `env:=mallas` |

En todos los casos, el eje del hombro queda donde lo ubica el KIT (z = 127 mm sobre la placa), y RViz publica los marcos `dh_base_link` (marco {0} de la cinemática DH, para expresar objetivos del proyecto) y `tcp`.

**Verificado numéricamente:** el brazo del KIT tiene el mismo cero (recto) y los mismos sentidos positivos que la convención DH del laboratorio. Moviéndolo con los mismos ángulos, su TCP coincide con la FK DH (diferencia ~10⁻¹⁵ m) cuando se usan sus longitudes. **Diferencia a revisar:** el KIT modela 99,5 / 99,5 mm entre ejes (hombro–codo, codo–muñeca), mientras que en la Actividad 3 se midieron 105 / 105 mm. Conviene medir de nuevo de eje a eje con el calibrador. Con `arm:=kit` y 105 mm en `lab5.yaml`, el marco `tcp` (calculado con DH) y la pinza dibujada en RViz se separan algunos milímetros.

## Instalación

```bash
cp -r pincher_kit ~/ros2_lyrical/phantom_ws/src/
cd ~/ros2_lyrical/phantom_ws
source /opt/ros/lyrical/setup.bash
colcon build --symlink-install --packages-select pincher_kit
source install/setup.bash
ros2 launch pincher_kit kit.launch.py                      # entorno simple, simulación
ros2 launch pincher_kit kit.launch.py use_hardware:=true   # con el robot real
```

### Para `env:=mallas` y `arm:=kit`

En el repositorio del KIT, las mallas `.dae`/`.stl` están en Git LFS. Si `git lfs` no está instalado, quedan como archivos de ~130 bytes ("version https://git-lfs…") y RViz no las puede cargar.

```bash
sudo apt install git-lfs
cd ~/ros2_lyrical/KIT_Phantom_X_Pincher_ROS2
git lfs install
git lfs pull                 # descarga ~180 MB de mallas
find . -name '*.dae' -size -1k   # debe salir vacío

# Enlazar SOLO el paquete de descripción en el workspace.
# No agregue toda la carpeta src del KIT: trae otro paquete llamado pincher_control
# que choca con el de la guía.
ln -s ~/ros2_lyrical/KIT_Phantom_X_Pincher_ROS2/phantom_ws/src/phantomx_pincher_description \
      ~/ros2_lyrical/phantom_ws/src/
cd ~/ros2_lyrical/phantom_ws
colcon build --symlink-install --packages-select phantomx_pincher_description pincher_kit
source install/setup.bash
ros2 launch pincher_kit kit.launch.py env:=mallas arm:=kit
```

Si `colcon build` se queja por dependencias de Gazebo (`ros_ign_gazebo`), no afectan a RViz y pueden ignorarse; `rosdep` las reporta, pero el paquete solo instala archivos.

## Distribución del KIT y alcance (`kit_info`)

```bash
ros2 run pincher_kit kit_info                          # tabla en el marco DH
ros2 run pincher_kit kit_info --plano ~/plano_kit.png  # plano de planta con contornos de alcance
```

`pincher_kit/kit_layout.py` contiene las posiciones del KIT y las funciones `plate_to_dh()` y `element_point_dh()` para usarlas como objetivos de la cinemática inversa en los programas del proyecto.

Resultado con los límites actuales de `lab5.yaml` (hombro [−10,8; 31,1]°), aproximando 30 mm sobre canecas y agarrando a 15 mm sobre la zona de recolección:

| Elemento | Punto en marco DH x, y, z [mm] | ¿Alcanzable? |
|---|---|---|
| Zona de recolección (centro) | 95,7; 0; 33 | **No** |
| Caneca roja (lateral izq.) | −13,8; 127,8; 100 | sí (φ = −90°) |
| Caneca amarilla (lateral der.) | −13,8; −127,8; 100 | sí (φ = −90°) |
| Caneca azul (frontal der.) | 193,7; −92,5; 100 | **No** (sí a 80 mm sobre la caneca) |
| Caneca verde (frontal izq.) | 193,7; 92,5; 100 | **No** (sí a 80 mm sobre la caneca) |

Con el hombro limitado a 31,1° no existe ningún punto alcanzable a 40 mm sobre la placa. El centro de la zona de recolección queda demasiado cerca de la base para cualquier configuración dentro de esos límites; su borde exterior necesita unos 40° de hombro, y las canecas frontales (a 30 mm), unos 34°. Antes de diseñar las rutinas del proyecto conviene revisar el tope superior del hombro (observado en 41,06°, con 10° de margen) o reubicar los puntos de trabajo.
