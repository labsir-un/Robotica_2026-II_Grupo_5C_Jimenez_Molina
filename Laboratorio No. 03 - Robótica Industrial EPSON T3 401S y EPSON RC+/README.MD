# Informe de Laboratorio 03

- [Informe de Laboratorio 03](#informe-de-laboratorio-03)
  - [Descripción de problema y solución](#descripción-de-problema-y-solución)
  - [Tareas a desarrollar](#tareas-a-desarrollar)
    - [Comparar las especificaciones técnicas del EPSON T3-401S, Motoman MH6 y el ABB IRB140 en un cuadro comparativo.](#comparar-las-especificaciones-técnicas-del-epson-t3-401s-motoman-mh6-y-el-abb-irb140-en-un-cuadro-comparativo)
    - [Describir las diferencias entre los diferentes tipos de trayectorias disponibles en el software EPSON RC+ 7.0.](#describir-las-diferencias-entre-los-diferentes-tipos-de-trayectorias-disponibles-en-el-software-epson-rc-70)
      - [1. Trayectorias Punto a Punto (`PTP` - *Point-to-Point*)](#1-trayectorias-punto-a-punto-ptp---point-to-point)
      - [2. Trayectorias de Ruta Continua (`CP` - *Continuous Path*)](#2-trayectorias-de-ruta-continua-cp---continuous-path)
      - [3. Movimientos Articulares Directos (*Joint Motion*)](#3-movimientos-articulares-directos-joint-motion)
    - [Descripción de las configuraciones Home del EPSON T3-401S.](#descripción-de-las-configuraciones-home-del-epson-t3-401s)
    - [Describir el procedimiento y cuáles teclas se usan para realizar el movimiento manual del manipulador EPSON T3-401S por articulaciones, cambiar a movimientos cartesianos y realizar movimientos de traslación y rotación en los ejes X, Y, Z.](#describir-el-procedimiento-y-cuáles-teclas-se-usan-para-realizar-el-movimiento-manual-del-manipulador-epson-t3-401s-por-articulaciones-cambiar-a-movimientos-cartesianos-y-realizar-movimientos-de-traslación-y-rotación-en-los-ejes-x-y-z)
      - [1. Preparación y Habilitación de Servomotores](#1-preparación-y-habilitación-de-servomotores)
      - [2. Movimiento Manual por Articulaciones (`Joint`)](#2-movimiento-manual-por-articulaciones-joint)
      - [3. Cambio a Movimientos Cartesianos y Ejecución de Traslaciones y Rotaciones (X, Y, Z, U)](#3-cambio-a-movimientos-cartesianos-y-ejecución-de-traslaciones-y-rotaciones-x-y-z-u)
    - [Detallar los niveles de velocidad del EPSON T3-401S para movimientos manuales y su configuración, ¿Cómo se hace el cambio entre niveles de velocidad?, ¿Cómo se identifica en la pantalla el nivel de velocidad establecido?](#detallar-los-niveles-de-velocidad-del-epson-t3-401s-para-movimientos-manuales-y-su-configuración-cómo-se-hace-el-cambio-entre-niveles-de-velocidad-cómo-se-identifica-en-la-pantalla-el-nivel-de-velocidad-establecido)
      - [1. Niveles y Parámetros de Velocidad Manual](#1-niveles-y-parámetros-de-velocidad-manual)
      - [2. Procedimiento para Cambiar entre Niveles de Velocidad](#2-procedimiento-para-cambiar-entre-niveles-de-velocidad)
      - [3. Identificación Visual en Pantalla](#3-identificación-visual-en-pantalla)
    - [Explicar las aplicaciones principales de EPSON RC+ 7.0 y cómo se comunica con el manipulador, ¿Qué hace EPSON RC+ 7.0 para mover el manipulador?](#explicar-las-aplicaciones-principales-de-epson-rc-70-y-cómo-se-comunica-con-el-manipulador-qué-hace-epson-rc-70-para-mover-el-manipulador)
      - [Aplicaciones Principales de EPSON RC+ 7.0](#aplicaciones-principales-de-epson-rc-70)
      - [Pipeline Interno: ¿Qué hace EPSON RC+ 7.0 para mover el manipulador?](#pipeline-interno-qué-hace-epson-rc-70-para-mover-el-manipulador)
    - [¿Cómo se comunica EPSON RC+ 7.0 con el manipulador?](#cómo-se-comunica-epson-rc-70-con-el-manipulador)
      - [1. Comunicación vía USB (Puerto USB 2.0 Tipo B — Método por Defecto)](#1-comunicación-vía-usb-puerto-usb-20-tipo-b--método-por-defecto)
      - [2. Comunicación vía Ethernet TCP/IP (Puerto LAN RJ45 10/100 Mbps)](#2-comunicación-vía-ethernet-tcpip-puerto-lan-rj45-10100-mbps)
      - [3. Operación Autónoma / Remota (*Standalone* / E/S Digitales)](#3-operación-autónoma--remota-standalone--es-digitales)
    - [Analizar las diferencias entre EPSON RC+ 7.0, RoboDK y RobotStudio y describir los usos específicos de cada herramienta, ¿Qué significa para usted cada una de esas herramientas?](#analizar-las-diferencias-entre-epson-rc-70-robodk-y-robotstudio-y-describir-los-usos-específicos-de-cada-herramienta-qué-significa-para-usted-cada-una-de-esas-herramientas)
      - [Matriz Comparativa Técnica: EPSON RC+ 7.0 vs. RoboDK vs. ABB RobotStudio](#matriz-comparativa-técnica-epson-rc-70-vs-robodk-vs-abb-robotstudio)
      - [Análisis de Diferencias Arquitectónicas](#análisis-de-diferencias-arquitectónicas)
      - [Usos Específicos de Cada Herramienta](#usos-específicos-de-cada-herramienta)
        - [Usos Específicos de EPSON RC+ 7.0](#usos-específicos-de-epson-rc-70)
        - [Usos Específicos de RoboDK](#usos-específicos-de-robodk)
        - [Usos Específicos de ABB RobotStudio](#usos-específicos-de-abb-robotstudio)
      - [Significado Personal](#significado-personal)
    - [Programar una trayectoria en EPSON RC+ 7.0 que permita manipular dos huevos ubicados inicialmente en los extremos de una cubeta de 30 huevos (6x5), moviéndolos alternadamente siguiendo el patrón de movimiento del caballo en el ajedrez hasta cubrir todas las posiciones.](#programar-una-trayectoria-en-epson-rc-70-que-permita-manipular-dos-huevos-ubicados-inicialmente-en-los-extremos-de-una-cubeta-de-30-huevos-6x5-moviéndolos-alternadamente-siguiendo-el-patrón-de-movimiento-del-caballo-en-el-ajedrez-hasta-cubrir-todas-las-posiciones)
      - [Rutina principal](#rutina-principal)
      - [Subrutina MoverHuevo](#subrutina-moverhuevo)
    - [Integrantes del equipo](#integrantes-del-equipo)
  - [Resultado](#resultado)
    - [Animación de rutina](#animación-de-rutina)
    - [Video](#video)

## Descripción de problema y solución

En esta práctica se aborda el análisis técnico, la configuración operativa y la programación del manipulador industrial tipo SCARA **EPSON T3-401S** mediante el entorno de desarrollo **EPSON RC+ 7.0**. El problema técnico consiste en comparar las capacidades cinemáticas y operativas de este robot frente a manipuladores articulados de 6 ejes previamente estudiados (**ABB IRB140** y **Yaskawa Motoman MH6**), dominar su operación manual y generación de trayectorias en lenguaje **SPEL+**, diseñar un efector final neumático por vacío acoplado a las E/S digitales del brazo y programar una rutina de manipulación alternada de dos huevos sobre una cubeta de 6 × 5 (30 posiciones) siguiendo el patrón de desplazamiento del caballo de ajedrez.

Como solución, se documentan las especificaciones técnicas y arquitectónicas del **EPSON T3-401S** (destacando su controlador integrado en la base y su alta velocidad en planos horizontales), se establecen los protocolos de movimiento manual y control de velocidad en *Robot Manager*, se analizan las instrucciones de trayectoria punto a punto (`PTP`) y ruta continua (`CP`) de **EPSON RC+ 7.0**, y se estructura la implementación de la celda robótica con el gripper de vacío y el algoritmo de recorrido en **SPEL+** para su validación tanto en el simulador 3D como en el manipulador físico.

---

## Tareas a desarrollar

### Comparar las especificaciones técnicas del EPSON T3-401S, Motoman MH6 y el ABB IRB140 en un cuadro comparativo.

| Característica Técnica            | EPSON T3-401S                                                                                                  | Yaskawa Motoman MH6                                                                                 | ABB IRB140                                                                                    |
| :-------------------------------- | :------------------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------- |
| **Arquitectura Cinemática**       | SCARA (4 ejes: R-R-P-R)                                                                                        | Articulado vertical (6 ejes: 6R)                                                                    | Articulado vertical (6 ejes: 6R)                                                              |
| **Grados de libertad (GDL)**      | 4                                                                                                              | 6                                                                                                   | 6 (8 con 2 ejes externos en celda)                                                            |
| **Carga útil máxima (*Payload*)** | 3 kg (1 kg nominal)                                                                                            | 6 kg                                                                                                | 6 kg                                                                                          |
| **Alcance máximo (*Reach*)**      | 400 mm (225 mm + 175 mm; carrera Z: 150 mm)                                                                    | 1422 mm                                                                                             | 810 mm                                                                                        |
| **Repetibilidad**                 | ±0,02 mm (J1–J3) / ±0,02° (J4)                                                                                 | ±0,08 mm                                                                                            | ±0,03 mm                                                                                      |
| **Velocidad máxima**              | Resultante J1+J2: 3700 mm/s<br>J3: 1000 mm/s<br>J4: 2600 °/s                                                   | J1–J3: 220 °/s<br>J4–J5: 410 °/s<br>J6: 610 °/s                                                     | TCP máx.: 2500 mm/s<br>J1–J3: 200 °/s<br>J4–J5: 360 °/s; J6: 450 °/s                          |
| **Peso del manipulador**          | ≈ 16 kg (sin cables; controlador integrado)                                                                    | ≈ 130 kg                                                                                            | ≈ 98 kg (sin ejes externos)                                                                   |
| **Controlador y Lenguaje**        | Controlador integrado Serie T / **SPEL+**                                                                      | DX100 / **INFORM III**                                                                              | IRC5 / **RAPID**                                                                              |
| **Alimentación y Consumo**        | Monofásico 100–240 V CA, 660 VA                                                                                | Trifásico 200–230 V CA, 1,5 kVA                                                                     | Trifásico 200–600 V CA                                                                        |
| **Opciones de Montaje**           | Sobremesa (*Table Top*)                                                                                        | Piso, pared o techo                                                                                 | Piso, invertido o pared (cualquier ángulo)                                                    |
| **Aplicaciones Típicas**          | *Pick & Place* de ultra alta velocidad, ensamblaje electrónico, dispensado e inspección en espacios compactos. | Manipulación de materiales, soldadura por arco, atención de máquinas (*machine tending*) y sellado. | Soldadura por arco, desbarbado, pulido, empaque y manipulación de piezas en celdas compactas. |

---

### Describir las diferencias entre los diferentes tipos de trayectorias disponibles en el software EPSON RC+ 7.0.

En el lenguaje de programación **SPEL+** de **EPSON RC+ 7.0**, los comandos de generación de trayectorias se dividen en tres categorías fundamentales según la forma en que se interpola el movimiento entre el punto inicial y el punto destino:

#### 1. Trayectorias Punto a Punto (`PTP` - *Point-to-Point*)

En este modo, el controlador interpola directamente en el espacio articular para que todos los ejes inicien y finalicen su recorrido simultáneamente. El efector final no sigue necesariamente una línea recta en el espacio cartesiano, pero alcanza la máxima velocidad operativa y evita singularidades cinemáticas. Su velocidad y aceleración se configuran porcentualmente mediante `Speed` (1–100 %) y `Accel` (1–120 %).

- **`Go` (y variantes `TGo`, `BGo`):** Desplaza el manipulador directamente desde la pose actual hasta el punto objetivo mediante movimiento `PTP` (`TGo` realiza desplazamientos relativos en el sistema de herramienta y `BGo` en el sistema base/local).
- **`Jump`:** Ejecuta un perfil de trayectoria tipo puente diseñado específicamente para operaciones de *Pick & Place* en robots SCARA:
  1. Eleva verticalmente la articulación Z (`J3`) hasta el plano de seguridad definido por `LimZ`.
  2. Realiza el desplazamiento horizontal en modo `PTP` hasta ubicarse sobre las coordenadas (X, Y, U) del destino.
  3. Desciende verticalmente hasta el punto final siguiendo los perfiles de altura de despegue y aproximación configurados en la tabla `Arch`.
- **`Jump3`:** Extiende el movimiento tipo puente a 3 dimensiones arbitrarias: se retira en línea recta manteniendo la orientación hasta un punto de retirada (*recede point*), ejecuta un tramo `PTP` entre los puntos de retirada y desciende linealmente hacia el objetivo.
- **`Pass`:** Permite transitar cerca de una lista de puntos intermedios sin detenerse completamente en cada uno, suavizando las transiciones en secuencias `PTP`.

#### 2. Trayectorias de Ruta Continua (`CP` - *Continuous Path*)

En este modo, el controlador resuelve la cinemática inversa de forma continua a lo largo de la ruta para garantizar que el *Tool Center Point* (TCP) describa una geometría cartesiana exacta y controlada. La velocidad tangencial (mm/s) y aceleración lineal (mm/s²) se definen con `SpeedS` y `AccelS`.

- **`Move` (y variantes `TMove`, `BMove`):** Desplaza el TCP en **línea recta** en el espacio cartesiano desde la posición actual hasta el punto destino, interpolando de manera uniforme la orientación de la herramienta.
- **`Jump3CP`:** Equivalente tridimensional de `Jump3`, pero tanto los segmentos de retirada/aproximación como el desplazamiento superior intermedio se ejecutan mediante interpolación lineal continua (`CP`).
- **`Arc` y `Arc3`:** Generan una trayectoria de **interpolación circular** desde el punto actual, pasando obligatoriamente por un punto intermedio (`Point1`), hasta finalizar en un punto destino (`Point2`). `Arc` opera en el plano y `Arc3` permite arcos en el espacio 3D.
- **`Curve` y `CVMove`:** Permiten definir (`Curve`) y ejecutar (`CVMove`) trayectorias suaves mediante **splines cúbicos** que atraviesan una serie consecutiva de puntos manteniendo continuidad en velocidad y aceleración.
- **Modificadores `CP` y `ECP`:** El parámetro opcional `CP` (*Continuous Path On*) encadena instrucciones consecutivas sin desacelerar a velocidad cero en los vértices; por su parte, `ECP` (*External Control Point*) ejecuta movimientos `Move`, `Arc3` o `CVMove` relativos a una herramienta fija externa.

#### 3. Movimientos Articulares Directos (*Joint Motion*)

- **`JTran`, `PTran` y `Pulse`:** Comandan directamente el desplazamiento de ejes individuales en unidades físicas (`JTran`: grados o milímetros), en pulsos de *encoder* (`PTran`), o el movimiento simultáneo de las 4 articulaciones hacia coordenadas específicas de pulsos (`Pulse`), utilizando perfiles `PTP`.

---

### Descripción de las configuraciones Home del EPSON T3-401S.

A diferencia de los manipuladores con *encoders* incrementales que requieren una búsqueda de cero mecánica al energizarse, el **EPSON T3-401S** incorpora **encoders absolutos respaldados por batería**, por lo que conserva su referencia angular incluso tras apagar el equipo. En este sistema existen dos conceptos asociados a la posición inicial:

- **Posición de Cero de Pulsos (Calibración de Fábrica):** Corresponde al origen absoluto (0 pulsos) de cada articulación, utilizado como referencia cinemática base del manipulador:
  - **Articulación 1 (`J1` - Hombro rotacional):** 0° (0 pulsos; rango operativo total de ±132° o [-95 574, +505 174] pls), con el brazo n.º 1 alineado frontalmente sobre el eje +X.
  - **Articulación 2 (`J2` - Codo rotacional):** 0° (0 pulsos; rango operativo total de ±141° o ±320 854 pls), con el brazo n.º 2 completamente extendido en línea recta con el brazo n.º 1.
  - **Articulación 3 (`J3` - Husillo vertical Z):** 0 mm (0 pulsos; carrera vertical total de 150 mm o [-187 734, 0] pls), con el eje completamente retraído en su límite superior de seguridad.
  - **Articulación 4 (`J4` - Rotación de muñeca U):** 0° (0 pulsos; rango operativo total de ±360° o ±71 760 pls), con la ranura de referencia alineada hacia la punta del brazo n.º 2.
- **Posición de Home de Usuario (`Home` / `HomeSet`):** Es una posición segura de estacionamiento o reposo (*park/idle position*) definida por el programador mediante el comando `HomeSet` o desde `[Tools] -> [Robot Manager] -> [Home Config]`. Al ejecutar la instrucción `Home`, el robot desplaza sus articulaciones según la secuencia de seguridad establecida en `Hordr` (*Home Order*), elevando primero el eje vertical `J3` para evitar colisiones con obstáculos en la mesa antes de posicionar `J1`, `J2` y `J4`.

![Home](../assets/lab03/home.png)

---

### Describir el procedimiento y cuáles teclas se usan para realizar el movimiento manual del manipulador EPSON T3-401S por articulaciones, cambiar a movimientos cartesianos y realizar movimientos de traslación y rotación en los ejes X, Y, Z.

Dado que el manipulador **EPSON T3-401S** cuenta con controlador integrado y se opera principalmente desde la estación PC mediante el software **EPSON RC+ 7.0** (a través de la interfaz `[Tools] -> [Robot Manager] -> [Jog & Teach]`), el procedimiento y los controles utilizados son los siguientes:

#### 1. Preparación y Habilitación de Servomotores

1. Verificar que los pulsadores de **Parada de Emergencia (*E-Stop*)** estén liberados y que el conector de derivación TP (o el *Teach Pendant* opcional TP2/TP3) esté correctamente acoplado en el puerto TP del manipulador.
2. Energizar el manipulador y comprobar en el panel LED frontal que no existan indicadores activos de `Error` o `E-STOP`.
3. En **EPSON RC+ 7.0**, abrir `[Tools] -> [Robot Manager]`, seleccionar la pestaña **`[Control Panel]`**, hacer clic en **`<Reset>`** (en caso de alarma previa) y pulsar **`<Motor On>`**. Por seguridad, durante el movimiento manual (*jogging*) el controlador opera automáticamente en modo de baja potencia (`Low Power`).

#### 2. Movimiento Manual por Articulaciones (`Joint`)

1. Ingresar a la pestaña **`[Jog & Teach]`** dentro de `[Robot Manager]`.
2. En el panel superior izquierdo **`[Jogging]`**, desplegar la lista **`Mode`** y seleccionar la opción **`Joint`**.
3. Al activar este modo, la interfaz habilita los botones de control individual para cada eje del manipulador SCARA:
   - **`-J1` / `+J1`:** Rotación de la base (brazo n.º 1).
   - **`-J2` / `+J2`:** Rotación del codo (brazo n.º 2).
   - **`-J3` / `+J3`:** Desplazamiento vertical lineal del husillo (eje Z).
   - **`-J4` / `+J4`:** Rotación de la muñeca (eje U).
4. Hacer clic con el botón izquierdo del ratón (en modo paso discreto) o mantenerlo presionado (en modo continuo) sobre el botón de la articulación deseada; durante el desplazamiento, el botón cambia de color **amarillo a cian**.

#### 3. Cambio a Movimientos Cartesianos y Ejecución de Traslaciones y Rotaciones (X, Y, Z, U)

1. En el mismo menú desplegable **`Mode`** del panel `[Jogging]`, cambiar la selección de `Joint` a **`World`** (sistema de coordenadas base del robot), **`Tool`** (sistema de coordenadas ligado al efector final), **`Local`** (sistema definido por el usuario) o **`ECP`**.
2. La interfaz reemplaza automáticamente los botones articulares por los controles cartesianos correspondientes a un robot de 4 GDL:
   - **Traslaciones lineales:**
     - **`-X` / `+X`:** Desplazamiento lineal longitudinal a lo largo del eje X.
     - **`-Y` / `+Y`:** Desplazamiento lineal transversal a lo largo del eje Y.
     - **`-Z` / `+Z`:** Desplazamiento vertical ascendente o descendente a lo largo del eje Z.
   - **Rotación:**
     - **`-U` / `+U`:** Rotación (*Roll*) de la herramienta alrededor del eje vertical Z. *(Nota: En manipuladores EPSON de 6 ejes se habilitan adicionalmente los botones `V` para rotación en Y [Pitch] y `W` para rotación en X [Yaw]).*
3. Al accionar cualquiera de estas teclas en pantalla, el controlador calcula la cinemática inversa en tiempo real para desplazar el TCP de forma rectilínea a lo largo del eje cartesiano seleccionado.

![Captura Mover y Enseñar](../assets/lab03/jog_teach.png)

---

### Detallar los niveles de velocidad del EPSON T3-401S para movimientos manuales y su configuración, ¿Cómo se hace el cambio entre niveles de velocidad?, ¿Cómo se identifica en la pantalla el nivel de velocidad establecido?

#### 1. Niveles y Parámetros de Velocidad Manual

En la interfaz **`[Jog & Teach]`** de **EPSON RC+ 7.0**, la velocidad de operación manual (siempre restringida al régimen seguro de baja potencia *Low Power*) se configura mediante dos grupos de control complementarios:

- **Nivel de Velocidad Base (`Speed`):**
  - **`Low` (Baja — seleccionada por defecto al abrir *Robot Manager*):**
    - Traslación continua cartesiana (`World / Tool / Local / ECP`): **10 mm/s**.
    - Rotación continua cartesiana (`U`): **2 °/s**.
    - Movimiento por pasos (*Step*): **1/5 de la velocidad PTP predeterminada**.
  - **`High` (Alta — máxima permitida en modo *Low Power*):**
    - Traslación continua cartesiana (`World / Tool / Local / ECP`): **50 mm/s**.
    - Rotación continua cartesiana (`U`): **10 °/s**.
    - Movimiento por pasos (*Step*): **Velocidad PTP predeterminada**.
- **Modo de Avance y Distancia de Paso (`Jog Distance`):**
  - **`Continuous`:** El manipulador se desplaza de manera continua a la velocidad seleccionada (`Low` o `High`) mientras se mantenga presionado el botón de movimiento.
  - **`Long`, `Medium` y `Short` (Modo Paso / *Step*):** Con cada clic sobre un botón de eje, el robot avanza una distancia fija preconfigurada por el usuario en las casillas numéricas de cada eje (`X, Y, Z, U` o `J1–J4`), permitiendo aproximaciones milimétricas de alta precisión.

#### 2. Procedimiento para Cambiar entre Niveles de Velocidad

1. Abrir `[Tools] -> [Robot Manager] -> [Jog & Teach]` en **EPSON RC+ 7.0**.
2. En el grupo **`[Jogging]`**, ubicar el apartado **`Speed`** y hacer clic sobre el botón de opción (*radio button*) **`Low`** o **`High`** según el nivel requerido.
3. En el grupo **`[Jog Distance]`**, seleccionar **`Continuous`** para desplazamiento continuo o elegir entre **`Long`**, **`Medium`** y **`Short`** para desplazamiento incremental, ajustando si es necesario el valor numérico de paso en la casilla del eje correspondiente.
4. *(En caso de emplear el Teach Pendant opcional TP2/TP3, el cambio entre velocidad baja y alta se realiza mediante la tecla dedicada `SPEED` / `High-Low` del terminal).*

#### 3. Identificación Visual en Pantalla

- En la ventana **`[Jog & Teach]`**, el nivel establecido se identifica directamente observando cuál botón de opción está marcado en **`Speed`** (**`Low`** o **`High`**) y cuál modo está activo en **`Jog Distance`**; cuando **`Continuous`** está seleccionado, los cuadros de texto de distancia de paso aparecen sombreados en gris (deshabilitados), mientras que al activar **`Long`**, **`Medium`** o **`Short`** se habilitan mostrando la magnitud exacta del incremento programado.
- En la barra de estado inferior de **EPSON RC+ 7.0** y en los indicadores LED frontales del manipulador T3-401S se muestra simultáneamente el estado operativo activo (`Low Power` / `TEACH`).

---

### Explicar las aplicaciones principales de EPSON RC+ 7.0 y cómo se comunica con el manipulador, ¿Qué hace EPSON RC+ 7.0 para mover el manipulador?

#### Aplicaciones Principales de EPSON RC+ 7.0

De acuerdo con el manual de usuario oficial (**EPSON RC+ 7.0 User's Guide**), esta plataforma es un entorno integrado de desarrollo (IDE) sobre Windows diseñado para programar, simular y controlar celdas robóticas completas basadas en manipuladores EPSON (series SCARA T, LS, RS y robots de 6 ejes C, N, S). Sus aplicaciones principales son:

- **Programación Multitarea en Lenguaje SPEL+:** Desarrollo, compilación y depuración de programas en **SPEL+** (lenguaje estructurado tipo BASIC especializado en robótica), con soporte para ejecución concurrente de múltiples tareas (*multitasking*), manejo de interrupciones (`TRAP`) y tareas en segundo plano (*Background tasks*).
- **Simulación 3D y Validación de Celdas (*Simulator*):** Verificación virtual de trayectorias, detección de colisiones, comprobación de alcance y medición precisa de tiempos de ciclo antes de ejecutar movimientos en el hardware real.
- **Automatización de Procesos de Alta Velocidad y Precisión:** Implementación de celdas industriales de *Pick & Place*, ensamblaje electrónico/mecánico ligero, dispensado de adhesivos, atornillado, empaque y clasificación.
- **Integración con Visión Artificial (*Vision Guide*):** Calibración cámara-robot y guiado de trayectorias en tiempo real mediante sistemas de visión compacta EPSON (como la serie CV1/CV2).
- **Control de Fuerza (*Force Guide / Force Sensing*):** Ejecución de tareas de inserción de precisión, pulido y ensamblaje delicado mediante sensores de fuerza/torque de 6 ejes acoplados a la muñeca.
- **Integración Industrial y Buses de Campo:** Comunicación con PLCs maestros, bases de datos, sistemas SCADA y periféricos mediante E/S digitales, puertos TCP/IP, RS-232 y protocolos industriales (PROFINET, EtherNet/IP, CC-Link, DeviceNet, Modbus).

#### Pipeline Interno: ¿Qué hace EPSON RC+ 7.0 para mover el manipulador?

Para transformar una rutina programada en el movimiento físico de las articulaciones del **EPSON T3-401S**, el sistema ejecuta la siguiente secuencia:

1. **Compilación a Código Objeto:** El entorno **EPSON RC+ 7.0** verifica la sintaxis de los archivos fuente (`.prg`) y tablas de coordenadas (`.pts`), compilándolos en un archivo objeto ejecutable.
2. **Transferencia al Controlador Integrado:** Envía el programa compilado hacia la memoria del controlador integrado en la base del manipulador T3-401S mediante la interfaz USB o Ethernet.
3. **Transformación de Sistemas de Coordenadas:** Evalúa las matrices de transformación entre el sistema base (`World`), sistemas locales (`Local`), herramientas (`Tool` / `TLSet`) y puntos externos (`ECP`) para determinar la pose cartesiana objetivo (X, Y, Z, U).
4. **Resolución Cinemática y Verificación de Límites:** Calcula la cinemática directa e inversa para la arquitectura SCARA de 4 ejes, verificando la configuración del brazo (*Hand*: orientación derecha/izquierda) y comprobando que los desplazamientos se encuentren dentro del rango de pulsos autorizado (`JRange`) y sin colisiones con el límite superior `LimZ`.
5. **Planificación de Perfil e Interpolación (`PTP` / `CP`):** Genera los perfiles de posición, velocidad y aceleración en tiempo real según el tipo de trayectoria (`Go`, `Move`, `Jump`, `Arc`), aplicando automáticamente la regulación dinámica de aceleración en la articulación Z (`J3`) según su altura vertical.
6. **Cierre de Lazos Servodigitales:** El controlador integrado ejecuta los lazos de control digital de CA de posición, velocidad y corriente sobre los 4 servomotores, leyendo continuamente la posición real desde los *encoders* absolutos.

---

### ¿Cómo se comunica EPSON RC+ 7.0 con el manipulador?

Una característica distintiva del **EPSON T3-401S** es su arquitectura **todo en uno (*All-in-One*)**, en la cual la electrónica del controlador está integrada directamente dentro de la base del manipulador, eliminando la necesidad de un gabinete externo voluminoso. La comunicación entre la PC con **EPSON RC+ 7.0** y el manipulador se realiza mediante dos interfaces físicas principales y un modo autónomo:

```text
+-----------------------------------+                     +---------------------------------------+
|       PC (EPSON RC+ 7.0)          |   USB 2.0 (Tipo B)  |   Manipulador EPSON T3-401S           |
|                                   | ==================> |   (Controlador Integrado en Base)     |
|  - IDE y Compilador SPEL+         |   o Ethernet LAN    |  - Ejecución Código Objeto SPEL+      |
|  - Simulador 3D y Robot Manager   | <================== |  - Planificador Cinemático (PTP / CP) |
|  - Monitoreo de Variables y E/S   |  Estado / Encoders  |  - Lazos Servo CA y Control E/S 24V   |
+-----------------------------------+                     +---------------------------------------+
```

#### 1. Comunicación vía USB (Puerto USB 2.0 Tipo B — Método por Defecto)

- Permite establecer una conexión directa punto a punto entre la PC de desarrollo y el conector USB-B del manipulador sin requerir configuración de red.
- En **EPSON RC+ 7.0**, se habilita ingresando a `[Setup] -> [PC to Controller Communications]`, seleccionando la conexión fija **`#1 (USB)`** y pulsando **`<Connect>`**. A través de este enlace se descargan los proyectos compilados, se opera el robot en tiempo real desde *Robot Manager* y se monitorean señales y variables.

#### 2. Comunicación vía Ethernet TCP/IP (Puerto LAN RJ45 10/100 Mbps)

- Permite conectar una misma PC con uno o múltiples controladores EPSON simultáneamente mediante cable directo o switch Ethernet bajo protocolo **TCP/IPv4** (el controlador no soporta IPv6).
- Para habilitarla, primero se conecta el robot por USB y se asigna una dirección IP estática, máscara de subred y puerta de enlace en `[Setup] -> [System Configuration] -> [Controller] -> [Configuration]`. Posteriormente se registra dicha IP en `[PC to Controller Communications]`. Además, soporta hasta 16 puertos TCP/IP *peer-to-peer* para comunicación con cámaras de visión artificial o servidores externos.

#### 3. Operación Autónoma / Remota (*Standalone* / E/S Digitales)

- Una vez que el código objeto **SPEL+** ha sido transferido y guardado en la memoria del controlador integrado, el **EPSON T3-401S** puede desconectarse de la PC y operar de manera autónoma o como esclavo de un PLC industrial mediante sus **E/S estándar** (18 entradas y 12 salidas de 24 V en la parte posterior) y **E/S de mano** (6 entradas y 4 salidas en el conector D-Sub de 15 pines del brazo n.º 2).

---

### Analizar las diferencias entre EPSON RC+ 7.0, RoboDK y RobotStudio y describir los usos específicos de cada herramienta, ¿Qué significa para usted cada una de esas herramientas?

#### Matriz Comparativa Técnica: EPSON RC+ 7.0 vs. RoboDK vs. ABB RobotStudio

| Característica Técnica             | EPSON RC+ 7.0                                                                                  | RoboDK                                                                                                    | ABB RobotStudio                                                                                       |
| :--------------------------------- | :--------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------- |
| **Alcance de Fabricantes**         | **Exclusivo EPSON:** Toda la gama de robots SCARA (T, LS, RS) y 6 ejes (C, N, S) de EPSON.     | **Multimarca (Agnóstico):** +900 manipuladores de >50 fabricantes (ABB, KUKA, Fanuc, UR, Yaskawa, EPSON). | **Exclusivo ABB:** Toda la gama de manipuladores ABB (IRB, GoFa, YuMi, FlexPicker).                   |
| **Motor de Simulación**            | Simulador cinemático-temporal integrado nativo acoplado al compilador **SPEL+**.               | **Modelado Cinemático Geométrico:** Resuelve IK/FK propios y traduce mediante post-procesadores.          | **Virtual Robot Controller (VRC):** Ejecuta una instancia exacta del firmware real (**RobotWare**).   |
| **Fidelidad de Tiempo de Ciclo**   | Alta (calculada con los perfiles reales de aceleración/velocidad de controladores EPSON).      | Aproximada (basada en perfiles cinemáticos teóricos de velocidad/aceleración).                            | **Exacta (Determinista):** Tiempos de ciclo idénticos al controlador físico IRC5 u OmniCore.          |
| **Lenguaje de Programación**       | **Nativo SPEL+** (lenguaje multitarea estructurado tipo BASIC).                                | Interfaz gráfica, Python, C++, C#, MATLAB (exportado vía post-procesadores al lenguaje destino).          | **Nativo RAPID** (con *FlexPendant* virtual y compilador nativo).                                     |
| **Integración CAD / CAM**          | Importación de modelos CAD 3D para celda y generación de puntos desde bordes (*CAD to Point*). | Muy alta y nativa para mecanizado robótico (conversión directa de G-code/APT a trayectorias).             | Alta para diseño de estaciones CAD; requiere *PowerPacs* adicionales para mecanizado o soldadura.     |
| **Integración de Visión y Fuerza** | Muy alta y nativa en el mismo entorno (**Vision Guide** y **Force Guide** integrados).         | Mediante APIs externas (Python/C++) y librerías de terceros (OpenCV, etc.).                               | Mediante complementos dedicados (Integrated Vision, Force Control) y *Smart Components*.              |
| **Seguridad Funcional**            | Configuración de zonas virtuales, límites de pulsos (`JRange`), `LimZ` y modo *Low Power*.     | Verificación geométrica de colisiones y envolventes de trabajo en simulación.                             | Configuración y validación certificada de **ABB SafeMove** (supervisión segura de velocidad y zonas). |

---

#### Análisis de Diferencias Arquitectónicas

1. **Entorno Nativo Monomarca (EPSON RC+ 7.0 y RobotStudio) vs. Abstracción Multimarca (RoboDK):**
   Tanto **EPSON RC+ 7.0** como **ABB RobotStudio** están diseñados específicamente para explotar al máximo el hardware, los protocolos de comunicación, las E/S y los algoritmos de control propios de sus fabricantes. En particular, **RobotStudio** emula el firmware completo del controlador (`RobotWare`), mientras que **EPSON RC+ 7.0** integra en una sola interfaz la compilación de **SPEL+**, la configuración del controlador integrado, el ajuste de parámetros dinámicos (`Arch`, `LimZ`, `Inertia`) y los módulos de visión y fuerza. Por el contrario, **RoboDK** abstrae el hardware mediante un motor cinemático universal y traduce las trayectorias a través de post-procesadores, sacrificando acceso a configuraciones de bajo nivel del controlador a cambio de poder programar flotas heterogéneas desde un único entorno.
2. **Especialización en Ensamblaje/Visión de Alta Velocidad vs. Manufactura CAD/CAM vs. Células Pesadas:**
   **EPSON RC+ 7.0** destaca por su rapidez de puesta en marcha en aplicaciones de ensamblaje electrónico, *Pick & Place* de alta cadencia y guiado por visión artificial en celdas compactas. **RoboDK** sobresale cuando el flujo de trabajo parte de un software CAM (fresado, impresión 3D, corte) o de algoritmos externos en Python/MATLAB. **RobotStudio** lidera en puesta en marcha virtual (*Virtual Commissioning*) de líneas industriales complejas con múltiples robots sincronizados (`MultiMove`), lógica avanzada en `RAPID` y certificación de seguridad colaborativa (`SafeMove`).

---

#### Usos Específicos de Cada Herramienta

##### Usos Específicos de EPSON RC+ 7.0

- **Celdas de *Pick & Place* y Ensamblaje de Alta Velocidad:** Programación y optimización de ciclos cortos con robots SCARA (como el T3-401S) ajustando tablas `Arch` y planos de seguridad `LimZ`.
- **Aplicaciones Guiadas por Visión y Fuerza:** Integración directa de cámaras industriales y sensores de torque/fuerza dentro de un mismo proyecto SPEL+ sin middleware externo.
- **Despliegue Rápido en Celdas Compactas:** Puesta en operación directa vía USB o Ethernet sobre manipuladores con controlador integrado.

##### Usos Específicos de RoboDK

- **Manufactura Robótica desde CAD/CAM:** Conversión directa de trayectorias de fresado, corte láser/plasma o manufactura aditiva desde código G/APT.
- **Células Multimarca e Investigación Académica (I+D):** Control y simulación unificada de robots de distintos fabricantes bajo una misma API en Python, C++ o MATLAB.
- **Calibración Cinemática:** Compensación de errores geométricos mediante metrología externa para elevar la precisión absoluta del manipulador.

##### Usos Específicos de ABB RobotStudio

- **Puesta en Marcha Virtual (*Virtual Commissioning*):** Validación integral de líneas automotrices y de manufactura pesada antes de instalar el hardware en planta.
- **Cálculo Determinista de *Takt Time*:** Simulación exacta de tiempos de ciclo y comportamiento dinámico real del controlador IRC5 u OmniCore.
- **Sistemas Coordinados y Seguridad Certificada:** Programación de sistemas **MultiMove** y configuración de zonas seguras **ABB SafeMove**.

---

#### Significado Personal

Desde la perspectiva de un ingeniero mecatrónico especialista en robótica, estas tres herramientas representan enfoques complementarios para abordar distintos niveles de integración industrial:

- **EPSON RC+ 7.0 significa eficiencia de integración, velocidad de despliegue y control directo orientado a tareas de precisión:** Permite pasar rápidamente del diseño de la rutina en SPEL+ y la validación en simulador a la operación física en celda, integrando de forma transparente neumática, E/S digitales, visión artificial y cinemática SCARA sin complejidad innecesaria de infraestructura.
- **RoboDK significa interoperabilidad, flexibilidad algorítmica y puente CAD/CAM:** Es la herramienta ideal cuando se requiere independencia de fabricante, conexión directa con algoritmos externos en Python/MATLAB o traducción rápida de trayectorias complejas provenientes de manufactura asistida por computadora.
- **ABB RobotStudio significa determinismo industrial y gemelo digital de máxima fidelidad:** Representa el estándar de ingeniería de detalle para líneas de producción críticas, donde emular exactamente el controlador real (`RobotWare`), las comunicaciones de campo y la seguridad funcional garantiza que lo validado en simulación se comportará de forma idéntica en planta.

---

### Programar una trayectoria en EPSON RC+ 7.0 que permita manipular dos huevos ubicados inicialmente en los extremos de una cubeta de 30 huevos (6x5), moviéndolos alternadamente siguiendo el patrón de movimiento del caballo en el ajedrez hasta cubrir todas las posiciones.

- **Planteamiento geométrico y algorítmico:** La cubeta de 6 × 5 define una matriz discreta de 30 posiciones cartesianas (Xᵢⱼ, Yᵢⱼ, Z_pick/place) con índices de fila i ∈ {0, 1, 2, 3, 4, 5} y columna j ∈ {0, 1, 2, 3, 4}. Dos huevos parten desde esquinas opuestas de la cubeta y se desplazan de forma alternada ejecutando saltos válidos del caballo de ajedrez (Δi, Δj) ∈ {(±2, ±1), (±1, ±2)} mediante trayectorias tipo puente (`Jump` con plano de seguridad `LimZ` configurado por encima de la altura de la cubeta y los huevos) sincronizadas con la activación y liberación del gripper neumático por vacío.

[Codigo de rutina programado](./Main_Junior.prg)

#### Rutina principal

```mermaid
flowchart TD
    A(["Inicio: main"]) --> B["Motor On<br/>Power High<br/>Tool 1"]
    B --> C["Accel 100, 100<br/>Speed 100"]
    C --> D[["InitTour<br/>carga Tour(0..29)<br/>circuito del caballo"]]
    D --> E["Pallet 1, Origin, PointX, PointY, 6, 5"]
    E --> F["Off DO_09"]
    F --> G["Home"]
    G --> H["k = 1"]
    H --> I{"k ≤ 29 ?"}
    I -- Sí --> J[["MoverHuevo (huevo A)<br/>desde: Tour((k-1) Mod 30)<br/>hasta: Tour(k Mod 30)"]]
    J --> K[["MoverHuevo (huevo B)<br/>desde: Tour((k+14) Mod 30)<br/>hasta: Tour((k+15) Mod 30)"]]
    K --> L["k = k + 1"]
    L --> I
    I -- No --> M["Home"]
    M --> N(["Fin"])
```

#### Subrutina MoverHuevo

```mermaid
flowchart TD
    A(["Inicio: MoverHuevo<br/>(desde, hasta)"]) --> B["Jump Pallet(1, desde)<br/>ir a la celda de origen"]
    B --> C["On DO_09<br/>activar vacío (agarrar huevo)"]
    C --> D["Wait 0.5 s"]
    D --> E["Jump Pallet(1, hasta)<br/>trasladar a la celda destino"]
    E --> F["Off DO_09<br/>desactivar vacío (soltar huevo)"]
    F --> G["Wait 0.5 s"]
    G --> H(["Retorno a main"])
```

### Integrantes del equipo

- Alejandro Jiménez Zabala
- Juan David Molina

---

## Resultado

### Animación de rutina

![rutina](../assets/lab03/animacion_cubeta_huevos.gif)

### [Video](https://drive.google.com/drive/folders/1HzqU3A4912Fw2H3J6bXafuGszf0ylIwT)

```
https://drive.google.com/drive/folders/1HzqU3A4912Fw2H3J6bXafuGszf0ylIwT
```
