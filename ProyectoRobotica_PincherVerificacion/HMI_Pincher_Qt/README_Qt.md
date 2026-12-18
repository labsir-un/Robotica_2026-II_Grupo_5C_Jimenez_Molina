# LabSIR · Sinóptico de inspección de PVC en Qt

**Iniciar_Qt.cmd** abre la supervisión de la Raspberry. **Leer_Raspberry_Qt.cmd** abre la misma aplicación con los mismos mandos. Abrir la ventana o reconectar la supervisión nunca inicia el brazo. Si falta el enlace, aparece RED-01 y se reintenta la lectura. Los guiones indican ausencia de datos. El cero se reserva para valores medidos.

Para la instalación sigue [Conectar la HMI a la Raspberry](#conectar-la-hmi-a-la-raspberry). La ventana funciona desde 960 × 620. El diseño de referencia mide 1280 × 800.

## Iniciar el Pincher desde el PC

1. Con la celda preparada y bajo supervisión presencial, abre **Tunel_Raspberry.cmd** y **Iniciar_Qt.cmd**. Comprueba en F4 que llegan datos. Mantén cerrada cualquier otra instancia de `rutina_vision` y evita otros mandos del brazo.
2. Pulsa **Iniciar automático** en la parte superior derecha. El programa comprueba el acceso SSH, los publicadores de ROS 2, el controlador, la visión y las cinco articulaciones. Si todo está disponible aparece una confirmación con la dirección de la Pi. Para comprobar la instalación sin ordenar movimientos, pulsa **Cancelar** en ese diálogo.
3. **Confirmar el inicio mueve el brazo a HOME de inmediato.** Verifica la identidad del equipo, la zona despejada, las protecciones y el acceso al paro físico antes de confirmar. La rutina `rutina_vision --auto` trabaja de forma continua y deposita las piezas en las cajas. «Automático en ejecución» indica que el proceso y sus nodos están presentes. No confirma una posición física.
4. **Detener rutina** solicita finalizar únicamente el proceso de esta ventana. Cerrar la HMI también solicita el fin y espera la respuesta. Se mantienen activos el controlador, el observador y la cámara. El supervisor no ordena otro HOME ni deshabilita el torque. Si falta la confirmación, verifica la celda desde una posición segura antes de cualquier nuevo inicio.

**Un movimiento ya enviado puede continuar.** La HMI y su vigilancia de conexión no son funciones de seguridad. No uses el botón como paro de emergencia. Valida las protecciones, el procedimiento de parada y la recuperación con el responsable de la celda antes de habilitar el uso real. Consulta la [guía de OSHA sobre sistemas robóticos](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4).

## Editar en Qt Widgets Designer

1. Abre `CeldaPVC.ui` con **Editar_Qt.cmd**. Conserva todos los SVG en la misma carpeta. El formulario se abre sin lecturas de producción.
2. Busca **paginas** en el inspector de objetos. Cambia la propiedad **currentIndex** entre 0 y 3 para ver Sinóptico, Depósitos, Visión y Diagnóstico. También puedes usar las flechas del contenedor de páginas.
3. En **vistaResumen** puedes mover símbolos y lecturas mediante la propiedad **geometry**. Las coordenadas de diseño se escalan a partir de 1240 × 540. Los trazos de la ruta están en `flujo.svg`. Los equipos están en `camara.svg` y `pincher.svg`. El brazo es un símbolo funcional y no representa su postura real. Los colores y fuentes están en **CeldaPVC → styleSheet**. Las piezas durante el ciclo se dibujan en la función `esquema` de `hmi_qt.py`.
4. Mantén los valores de **objectName** que utiliza el programa. Las cifras, la etapa, la lectura de la cámara y las alarmas se actualizan desde Python. Las propiedades de texto de estos campos solo sirven de ejemplo en el editor.
5. Guarda con Ctrl+S, cierra la ventana de operación anterior y abre **Iniciar_Qt.cmd**. Se carga directamente el formulario guardado. No hace falta convertirlo a Python. La vista previa de Designer solo muestra la composición estática.

## Ejecución

En otro PC, extrae el ZIP, instala Python 3.12, abre PowerShell en la carpeta y ejecuta estos comandos.

```powershell
python -m pip install -r requirements_qt.txt
python hmi_qt.py
```

F1 abre el sinóptico, F2 los depósitos, F3 la cámara y F4 el diagnóstico. Esc cancela la confirmación o solicita cerrar la aplicación.

Para verificar la aplicación sin acceder al hardware, ejecuta `python -m unittest -v pruebas_qt` en la carpeta del proyecto.

![Sinóptico de la aplicación Qt](Resumen_Qt.png)

## Lectura del sinóptico

El Pincher clasifica las piezas en tres cajas. El depósito en caja representa la entrega a la banda del ABB. La HMI no tiene conexión física con el ABB.

| Clasificación | Caja | Valor de destino en ROS 2 |
|---|---|---|
| Aprobado | Verde | `caneca verde` |
| Reproceso | Amarilla | `caneca amarilla` |
| Rechazado | Roja | `caneca roja` |

**F1 · Sinóptico.** Los tres porcentajes y el total de inspecciones proceden del histórico de visión en SQLite. Los dos indicadores restantes son la antigüedad del mensaje y las lecturas coincidentes. La última pieza depositada puede ser distinta de la que está en inspección. La hora del reporte corresponde a la recepción del mensaje en la Raspberry.

**F2 · Depósitos.** La rutina publica un JSON en `/rutina/pieza_entregada` después del regreso a HOME. Cada reporte trae el acumulado por caja de esa ejecución. Se usa el valor recibido sin sumar mensajes. El primer reporte de otra ejecución sustituye el acumulado anterior. La HMI conserva el último reporte y su fecha mientras siga activo el observador. Los guiones indican que falta un reporte. Si el observador se reinicia debe llegar otro mensaje, ya que el publicador es volátil.

El reporte registra el fin de la secuencia programada. No acredita la presencia física de la pieza en la caja. Tampoco indica que esté en curso un movimiento.

El archivo `instrumentos.py` genera los indicadores al ejecutar la HMI. Los archivos `escala0.svg` a `escala4.svg` sirven como ejemplo en Designer. Los límites y los rótulos de las estaciones son provisionales hasta validar la celda.

## Conectar la HMI a la Raspberry

El observador de solo lectura supervisa `/estado_piezas` y `/rutina/pieza_entregada`. La HMI consulta imágenes de `/image_recetas` con web_video_server. El conteo se ejecuta en la Raspberry mientras esté activo el observador. El arranque utiliza una segunda sesión SSH, independiente del túnel de lectura. No se ha probado el hardware en esta entrega.

Si ya tienes el observador con depósitos, basta con copiar `ciclo_pi.py` y `ciclo_ros.sh` a la misma carpeta y comprobar la clave SSH. No hace falta modificar los paquetes instalados del Pincher.

### 1. Copiar los archivos desde Windows

Abre PowerShell en esta carpeta. Verifica la huella SSH del equipo antes de aceptar una conexión nueva. Si cambió la dirección, actualiza también `DESTINO` en `control_qt.py` y el destino en `Tunel_Raspberry.cmd`. Ambos deben identificar la misma Pi.

```powershell
ssh pincher@192.168.1.6 "mkdir -p ~/hmi_pincher"
scp .\proceso.py .\puente_ros.py .\ciclo_pi.py .\ciclo_ros.sh pincher@192.168.1.6:~/hmi_pincher/
```

### 2. Iniciar el observador en la Raspberry

Desde Windows puedes entrar con `ssh pincher@192.168.1.6`. Deja activos los procesos de la celda, incluidos pincher_controller, pincher_lab5_bridge, usb_cam y evaluador_recetas. Para F3 también se usa web_video_server. No inicies la rutina automática en paralelo. El informe de referencia ya mostraba una instancia de rutina_vision, que bloquearía un segundo inicio.

```bash
source /opt/ros/lyrical/setup.bash
source ~/colcon_ws/install/setup.bash
export ROS_DOMAIN_ID=57
ros2 topic info /estado_piezas
ros2 topic echo /estado_piezas --once
python3 ~/hmi_pincher/puente_ros.py
```

Mantén el proceso abierto, por ejemplo en tmux. Usa Python de ROS en la Pi. No requiere Qt en la Raspberry. El observador escucha en la interfaz local de la Pi y guarda sus registros en `~/inspecciones_pincher.sqlite3`. Si el observador está detenido, no hay registro de nuevas piezas.

### 3. Enlazar Windows y la Pi

En otra ventana de PowerShell ejecuta el siguiente comando y déjalo activo. El puerto 8765 lleva los datos. El puerto 8080 lleva las imágenes.

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 -L 127.0.0.1:8080:127.0.0.1:8080 pincher@192.168.1.6
```

También puedes abrir el túnel con **Tunel_Raspberry.cmd** si mantienes la IP indicada. Usa un solo túnel.

Haz doble clic en **Iniciar_Qt.cmd**. Comprueba la etiqueta **PINCHER / Supervisión**. F3 solicita imágenes JPEG periódicas durante la consulta. La imagen y el resultado pueden corresponder a instantes distintos. Sin conexión aparece RED-01.

### 4. Preparar el inicio por SSH una sola vez

El mando requiere OpenSSH con clave y host conocido. No guarda contraseñas. Prueba desde PowerShell con esta comprobación de archivos, que no ejecuta la rutina.

```powershell
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes pincher@192.168.1.6 "test -r ~/hmi_pincher/ciclo_pi.py && bash -n ~/hmi_pincher/ciclo_ros.sh && echo OK"
```

Si devuelve **OK**, pasa a la prueba con **Cancelar**. Si pide configurar una clave, usa la cuenta autorizada del laboratorio. Si ya tienes una clave autorizada, cárgala con `ssh-add`. Si solo usas contraseña y tienes autorización para registrar una clave de acceso a esa cuenta, sigue estos pasos. Usa una frase de contraseña y conserva la clave privada en el PC. La [guía de Microsoft sobre OpenSSH](https://learn.microsoft.com/es-es/windows-server/administration/openssh/openssh_keymanagement) explica el uso de ssh-agent.

Si el agente está deshabilitado, en PowerShell como administrador ejecuta lo siguiente.

```powershell
Set-Service -Name ssh-agent -StartupType Automatic
Start-Service -Name ssh-agent
```

Luego en PowerShell normal con tu usuario de Windows, crea la clave solo si no existe. El último comando agrega la clave pública al acceso SSH de la cuenta pincher. No sobrescribas claves existentes.

```powershell
$clave = "$env:USERPROFILE\.ssh\pincher_hmi"
if (!(Test-Path $clave) -and !(Test-Path "$clave.pub")) { ssh-keygen -t ed25519 -f $clave }
ssh-add $clave
Get-Content "$clave.pub" | ssh pincher@192.168.1.6 "umask 077 && mkdir -p ~/.ssh && tr -d '\r' >> ~/.ssh/authorized_keys"
```

Repite la comprobación de archivos. Si la IP o la huella no corresponden al equipo, detén la configuración y verifica el destino. Si el arranque falla, revisa los detalles de la ventana y `~/hmi_pincher/ciclo.log`. El archivo `ciclo_ros.sh` usa ROS 2 Lyrical, dominio 57 y la ruta de lab5.yaml del informe. Conserva sus saltos de línea LF.

### Qué ocurre al perder la conexión

El supervisor de la Pi solicita respuestas periódicas a Qt. Si una respuesta vence a los 2 s, intenta finalizar su propio proceso hijo. También comprueba la antigüedad de las articulaciones y de la visión. El momento real de parada depende del sistema y del movimiento ya ordenado. Al recuperar la conexión se exige una nueva confirmación. El bloqueo de sesión evita otra copia desde esta HMI. No impide que otro programa externo envíe órdenes por ROS.

## Límites y validación

- La Raspberry clasifica la pieza con el modelo del proyecto. El observador exige tres mensajes consecutivos con pieza, tubos y daño coincidentes. La clasificación debe concordar con la receta.
- La misma inspección permanece registrada hasta recibir tres listas vacías consecutivas. Una detección perdida durante más tiempo podría causar duplicados. Dos piezas consecutivas sin una pausa visible podrían contar como una sola. El JSON actual carece de un identificador de imagen y de ciclo físico. Antes de usar el registro como conteo oficial, validar el criterio con piezas reales e integrar una señal inequívoca de cambio de ciclo.
- Un silencio superior a 2 s produce VIS-01. Varias piezas producen VIS-02, una lectura incompatible VIS-03 y una lectura distinta con el ciclo abierto VIS-04. No se cuenta una pieza adicional ante estas anomalías.
- DEP-01 significa que el reporte no concuerda con los destinos o el conteo configurado. DEP-02 indica que está activo un observador anterior sin información de depósitos.
- Antes de dar por terminada la puesta en marcha, contrastar las tres cajas con el último mensaje y verificar que la nueva ejecución inicia su propio acumulado.
