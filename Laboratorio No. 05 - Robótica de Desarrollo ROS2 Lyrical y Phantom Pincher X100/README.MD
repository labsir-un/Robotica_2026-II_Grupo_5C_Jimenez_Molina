# Informe de Laboratorio 05

- [Informe de Laboratorio 05](#informe-de-laboratorio-05)
  - [Preparación del robot](#preparación-del-robot)
  - [Identificación de motores y articulaciones](#identificación-de-motores-y-articulaciones)
  - [Medición del robot](#medición-del-robot)
  - [Diagrama de flujo de las acciones del robot](#diagrama-de-flujo-de-las-acciones-del-robot)
  - [Plano de planta](#plano-de-planta)
  - [Movimiento individual de articulaciones](#movimiento-individual-de-articulaciones)
  - [Calibración de cero y error articular](#calibración-de-cero-y-error-articular)
  - [Determinación de límites seguros](#determinación-de-límites-seguros)
  - [Movimiento simultáneo](#movimiento-simultáneo)
  - [Movimiento secuencial](#movimiento-secuencial)
  - [Interpolación de trayectorias](#interpolación-de-trayectorias)
  - [Trayectoria sinusoidal de una articulación](#trayectoria-sinusoidal-de-una-articulación)
  - [Cinemática directa](#cinemática-directa)
  - [Cinemática inversa](#cinemática-inversa)
  - [Enseñanza y repetición de poses](#enseñanza-y-repetición-de-poses)
  - [Trazado de una figura](#trazado-de-una-figura)
  - [Reto final: Coreografía robótica](#reto-final-coreografía-robótica)


## Preparación del robot

![Posicion Segura](../assets/lab05/posSeguridad.jpeg)

## Identificación de motores y articulaciones

![ID motores y articulaciones](../assets/lab05/reconMotores.jpeg)

En la imágen anterior se enumeran los motores en el mismo orden que son asignados los números de identificación.

![Sentidos de motores](../assets/lab05/rotPositiva.jpeg)

En la imgágen anterior se gráfica el sentido de giro positivo para cada uno de los motores del robot Phantom X Pincher X100

| Articulación | ID  | Referencia | Sentido positivo                                      | Función |
| ------------ | --- | ---------- | ----------------------------------------------------- | ------- |
| Base         | 1   | AX-12A     | En sentido horario visto desde arriba                 |         |
| Hombro       | 2   | AX-12A     | Rotación hacia afuera del área del entorno de trabajo |         |
| Codo         | 3   | AX-12A     | Rotación hacia afuera del área del entorno de trabajo |         |
| Muñeca       | 4   | AX-12A     | Rotación hacia afuera del área del entorno de trabajo |         |
| Pinza        | 5   | AX-12A     | En sentido horario visto desde arriba, cierra pinza   |         |

## Medición del robot

![Diagrama Pincher](../assets/lab05/diagramaPincher.png)

| Designación | Descripción                                       | Longitud (mm) |
| ----------- | ------------------------------------------------- | ------------- |
| $L_0$       | Distancia de base de manipulador a hombro         | 130           |
| $L_1$       | Distancia de hombro a codo                        | 105           |
| $L_2$       | Distancia de codo a muñeca                        | 105           |
| $L_3$       | Distancia de muñeca a TCP                         | 90            |
|             | Distancia de base de mordazas a punta de mordazas | 40            |
|             | Apertura máxima de mordazas                       | 35            |

## Diagrama de flujo de las acciones del robot

```mermaid
flowchart TD
    A([Inicio]) --> B[Lanzar lab5.launch.py<br/>controlador + puente + RViz]
    B --> C[Leer /joint_states y fijar Moving Speed]
    C --> D[Mover a HOME con trayectoria quíntica]
    D --> E[Generar consigna de la actividad<br/>articular, cartesiana con CI, seno o keyframes]
    E --> F{¿Todos los puntos dentro de los<br/>límites seguros y de la altura mínima?}
    F -- No --> G[Rechazar e informar la causa] --> K
    F -- Sí --> H[Enviar consignas a rate_hz<br/>y registrar q deseada / q medida]
    H --> I{¿Ctrl+C?}
    I -- Sí --> J[Mantener la última posición medida] --> K
    I -- No --> L{¿Terminó la trayectoria?}
    L -- No --> H
    L -- Sí --> M[Guardar CSV, gráficas y tablas]
    M --> K[Regresar a HOME]
    K --> N([Fin])
```

## Plano de planta

![Plano de planta](../assets/lab05/plano_planta_kit.png)

## Movimiento individual de articulaciones

| Base                                  | Hombro                                | Codo                                |
| ------------------------------------- | ------------------------------------- | ----------------------------------- |
| ![](../assets/lab05/act04_Base.png)   | ![](../assets/lab05/act04_Hombro.png) | ![](../assets/lab05/act04_Codo.png) |
| **Muñeca**                            | **Pinza**                             |                                     |
| ![](../assets/lab05/act04_Muñeca.png) | ![](../assets/lab05/act04_Pinza.png)  |                                     |

## Calibración de cero y error articular

**Antes de la corrección** (offsets en cero):

| Articulación | Error máx \|e\| [°] | Error promedio e [°] | Error abs. promedio [°] | Desplazamiento de cero −b [°] | Pendiente k |
| ------------ | ------------------- | -------------------- | ----------------------- | ----------------------------- | ----------- |
| Base         | 0,94                | 0,57                 | 0,57                    | 0,57                          | 1,00        |
| Hombro       | 1,87                | 0,84                 | 1,10                    | 0,63                          | 0,97        |
| Codo         | 0,51                | 0,13                 | 0,24                    | 0,32                          | 1,01        |
| Muñeca       | 1,04                | 0,62                 | 0,63                    | 0,62                          | 1,00        |
| Pinza        | 1,21                | 0,80                 | 0,89                    | 0,80                          | 0,99        |

Una segunda corrida sin corrección dio valores muy parecidos (diferencias ≤ 0,14° en el error promedio), lo que confirma que el sesgo es repetible. Con ella se fijó `zero_offsets_deg = [0,58; 0,70; 0,14; 0,61; 0,71]`.

**Después de la corrección:**

| Articulación | Error máx \|e\| [°] | Error promedio e [°] | Error abs. promedio [°] | Desplazamiento de cero −b [°] | Pendiente k |
| ------------ | ------------------- | -------------------- | ----------------------- | ----------------------------- | ----------- |
| Base         | 0,66                | −0,09                | 0,18                    | −0,09                         | 1,00        |
| Hombro       | 1,54                | −0,02                | 0,61                    | −0,27                         | 0,97        |
| Codo         | 0,53                | −0,05                | 0,32                    | 0,16                          | 1,01        |
| Muñeca       | 0,62                | 0,05                 | 0,30                    | 0,05                          | 1,00        |
| Pinza        | 0,82                | 0,04                 | 0,37                    | 0,04                          | 0,99        |


**Antes**
![](../assets/lab05/act05_calibracion_antes.png)
**Despues**
![](../assets/lab05/act05_calibracion_despues.png) |

## Determinación de límites seguros

| Articulación | Tope inferior observado [°] | Tope superior observado [°] | Límite inferior [°] | Límite superior [°] | Margen [°] |
| ------------ | --------------------------- | --------------------------- | ------------------- | ------------------- | ---------- |
| Base         | −149,85                     | 149,27                      | −139,85             | 139,27              | 10         |
| Hombro       | −20,82                      | 41,06                       | −10,82              | 31,06               | 10         |
| Codo         | −41,06                      | 120,23                      | −31,06              | 110,23              | 10         |
| Muñeca       | −90,32                      | 89,74                       | −80,32              | 79,74               | 10         |
| Pinza        | −59,82                      | 59,53                       | −49,82              | 49,53               | 10         |

## Movimiento simultáneo

| #   | q deseada [°]       | Estado    | T [s] | Recorrido TCP medido [mm] | q medida final [°]                |
| --- | ------------------- | --------- | ----- | ------------------------- | --------------------------------- |
| 1   | 0, 0, 0, 0, 0       | ejecutada | 0,50  | 0,0                       | 0,29; 0,29; −0,59; 0,29; 0,59     |
| 2   | 25, 25, 20, −20, 0  | ejecutada | 1,17  | 196,7                     | 24,34; 26,10; 19,94; −18,77; 0,59 |
| 3   | −35, 35, −30, 30, 0 | rechazada | —     | —                         | hombro 35° > 31,06°               |
| 4   | 85, −20, 55, 25, 0  | rechazada | —     | —                         | hombro −20° < −10,82°             |
| 5   | 80, −35, 55, −45, 0 | rechazada | —     | —                         | hombro −35° < −10,82°             |

**Configuraciones 3, 4 y 5:** Las tres violan el rango seguro del hombro medido en la Actividad 6. Se conservan los valores de las demás articulaciones y solo se lleva el hombro al valor permitido más cercano, con al menos 3° de margen adicional:

| #   | Original            | Modificada          | Cambio                                                    |
| --- | ------------------- | ------------------- | --------------------------------------------------------- |
| 3′  | −35, 35, −30, 30, 0 | −35, 28, −28, 30, 0 | hombro 35 → 28; codo −30 → −28 (estaba a 1,1° del límite) |
| 4′  | 85, −20, 55, 25, 0  | 85, −8, 55, 25, 0   | hombro −20 → −8                                           |
| 5′  | 80, −35, 55, −45, 0 | 80, −8, 55, −45, 0  | hombro −35 → −8                                           |

## Movimiento secuencial

| Modo       | T planificado [s] | T real [s] | Recorrido TCP plan [mm] | Recorrido TCP medido [mm] | Acel. articular máx [°/s²] | Jerk RMS TCP [mm/s³] |
| ---------- | ----------------- | ---------- | ----------------------- | ------------------------- | -------------------------- | -------------------- |
| Simultáneo | 1,17              | 1,17       | 171,5                   | 190,2                     | 103,4                      | 3012                 |
| Secuencial | 4,22              | 4,22       | 230,4                   | 244,4                     | 128,6                      | 1515                 |

![](../assets/lab05/act08_tcp_comparacion.png)

| Simultáneo                                | Secuencial                                |
| ----------------------------------------- | ----------------------------------------- |
| ![](../assets/lab05/act08_simultaneo.png) | ![](../assets/lab05/act08_secuencial.png) |

## Interpolación de trayectorias

| Método   | $s(\tau)$                       | Condiciones de frontera                                |
| -------- | ------------------------------- | ------------------------------------------------------ |
| Lineal   | $\tau$                          | solo posición; la velocidad salta al inicio y al final |
| Cúbica   | $3\tau^2 - 2\tau^3$             | posición y velocidad nula                              |
| Quíntica | $10\tau^3 - 15\tau^4 + 6\tau^5$ | posición, velocidad y aceleración nulas                |

El ensayo se hizo entre q₀ = (−60, −10, 40, 30, 0)° y q_f = (60, 30, −30, −40, 0)° en T = 4 s; ambas quedan dentro de los límites medidos. Se grafica la base, que tiene el mayor desplazamiento (120°).

| Método   | Vel. máx [°/s] | Acel. máx [°/s²] | Jerk RMS [°/s³] | Error máx [°] | RMSE [°] | τ [s] | RMSE con τ compensado [°] |
| -------- | -------------- | ---------------- | --------------- | ------------- | -------- | ----- | ------------------------- |
| Lineal   | 30,0           | 382,4            | 967,8           | 18,99         | 15,12    | 0,61  | 0,49                      |
| Cúbica   | 45,0           | 43,2             | 75,3            | 29,40         | 17,82    | 0,64  | 0,39                      |
| Quíntica | 56,2           | 43,3             | 43,4            | 36,18         | 19,13    | 0,64  | 0,52                      |

![](../assets/lab05/act09_interpolacion.png)

## Trayectoria sinusoidal de una articulación

| Prueba              | Error máx [°] | RMSE [°] | Error medio [°] | τ [s] | RMSE con τ compensado [°] | 2A·sen(πfτ) [°] |
| ------------------- | ------------- | -------- | --------------- | ----- | ------------------------- | --------------- |
| A = 10°, f = 0,2 Hz | 7,52          | 4,96     | −0,28           | 0,59  | 0,34                      | 7,3             |
| A = 10°, f = 0,5 Hz | 15,94         | 10,67    | −0,26           | 0,61  | 0,67                      | 16,4            |
| A = 25°, f = 0,2 Hz | 19,98         | 13,13    | −0,23           | 0,63  | 0,63                      | 19,3            |
| A = 25°, f = 0,5 Hz | 40,62         | 27,46    | −0,51           | 0,64  | 1,07                      | 42,3            |

![](../assets/lab05/act10_sinusoidal.png)

## Cinemática directa

| i   | θᵢ       | dᵢ  | aᵢ  | αᵢ   |
| --- | -------- | --- | --- | ---- |
| 1   | q₁       | L₀  | 0   | −π/2 |
| 2   | q₂ − π/2 | 0   | L₁  | 0    |
| 3   | q₃       | 0   | L₂  | 0    |
| 4   | q₄       | 0   | L₃  | 0    |

con L₀ = 130 mm, L₁ = 105 mm, L₂ = 105 mm y L₃ = 90 mm, y $T_4^{TCP} = R_y(\pi/2)$ para que $z_{TCP}$ apunte a lo largo de la pinza. Usando $A_i = R_z(\theta_i)\,T_z(d_i)\,T_x(a_i)\,R_x(\alpha_i)$ y $T_0^{TCP} = A_1A_2A_3A_4\,T_4^{TCP}$:

$$r = L_1\sin q_2 + L_2\sin(q_2+q_3) + L_3\sin(q_2+q_3+q_4)$$
$$x = r\cos q_1,\quad y = r\sin q_1,\quad z = L_0 + L_1\cos q_2 + L_2\cos(q_2+q_3) + L_3\cos(q_2+q_3+q_4)$$

Roll, pitch y yaw se obtienen de la matriz de rotación con la convención ZYX ($R = R_z(\text{yaw})R_y(\text{pitch})R_x(\text{roll})$), la misma de TF.

| #   | q₁..q₄ [°]       | x [mm] | y [mm] | z [mm] | roll [°] | pitch [°] | yaw [°] |
| --- | ---------------- | ------ | ------ | ------ | -------- | --------- | ------- |
| 1   | 0, 0, 0, 0       | 0,0    | 0,0    | 430,0  | 0,0      | 0,0       | −90,0   |
| 2   | 25, 25, 20, −20  | 142,0  | 66,2   | 381,0  | −25,0    | 0,0       | −65,0   |
| 3   | −35, 35, −30, 30 | 99,1   | −69,4  | 394,3  | −35,0    | 0,0       | −125,0  |
| 4   | 85, −20, 55, 25  | 8,9    | 101,9  | 359,7  | −60,0    | 0,0       | −5,0    |
| 5   | 80, −35, 55, −45 | −10,8  | −61,4  | 396,3  | 25,0     | 0,0       | −10,0   |

| #   | FK(q deseado) x, y, z [mm] | RViz/TF x, y, z [mm] | RViz/TF roll, pitch, yaw [°] | \|FK(q deseado) − TF\| [mm] | \|FK(q medido) − TF\| [mm] |
| --- | -------------------------- | -------------------- | ---------------------------- | --------------------------- | -------------------------- |
| 1   | (0,0; 0,0; 430,0)          | (−1,5; 0,0; 430,0)   | (0,3; 0,0; −89,4)            | 1,54                        | 0,00                       |
| 2   | (142,0; 66,2; 381,0)       | (150,0; 68,8; 375,6) | (−27,6; 0,0; −65,4)          | 10,02                       | 0,23                       |

## Cinemática inversa

Entrada: $(x, y, z, \phi)$, donde $\phi$ es el ángulo de la pinza respecto a la horizontal ($\phi = \pi/2 - (q_2+q_3+q_4)$; −90° significa hacia abajo).

1. **Base:** $q_1 = \operatorname{atan2}(y, x)$ con $r = +\sqrt{x^2+y^2}$ (frente), o $q_1 + \pi$ con $r = -\sqrt{x^2+y^2}$ (atrás).
2. **Centro de la muñeca:** $r_w = r - L_3\cos\phi$, $z_w = z - L_0 - L_3\sin\phi$.
3. **Codo:** $D = \dfrac{r_w^2 + z_w^2 - L_1^2 - L_2^2}{2L_1L_2}$. Si $|D| > 1$, el punto no es alcanzable. Si no, $q_3 = \pm\arccos D$.
4. **Hombro:** $q_2 = \operatorname{atan2}(r_w, z_w) - \operatorname{atan2}(L_2\sin q_3,\ L_1 + L_2\cos q_3)$.
5. **Muñeca:** $q_4 = \pi/2 - \phi - q_2 - q_3$.

| Objetivo x, y, z [mm], φ [°] | Soluciones | q ejecutada [°]       | Tipo                | Resultado                                                    |
| ---------------------------- | ---------- | --------------------- | ------------------- | ------------------------------------------------------------ |
| 247, 0, 221, 0               | 2          | 0,0; 29,7; 60,4; −0,1 | frente, codo arriba | error final 9,3 mm                                           |
| 177, 148, 229, 0             | 2          | 39,9; 19,9; 70,0; 0,1 | frente, codo arriba | error final 19,6 mm                                          |
| 186, −186, 210, 0            | 2          | —                     | —                   | descartadas: hombro 40,4° > 31,06°                           |
| 0, 213, 233, 0               | 2          | 90,0; 9,9; 80,4; −0,2 | frente, codo arriba | error final 16,0 mm                                          |
| 160, 0, 60, −90              | 4          | —                     | —                   | descartadas: hombro fuera de límites                         |
| 200, 0, 150, 0               | 2          | —                     | —                   | descartadas por límites                                      |
| 400, 0, 100, 0               | 0          | —                     | —                   | no alcanzable (muñeca a 311 mm del hombro; alcance ≤ 210 mm) |

## Enseñanza y repetición de poses

![Poses guardadas](../assets/lab05/act13_POSES.png)

```yaml
transition_time_s: 2.0
poses:
- name: POSE1
  q_deg: [20.23, 17.01, 20.53, 29.91, 29.91]
- name: POSE2
  q_deg: [-39.3, 31.09, -30.5, -49.56, -39.3]
```

## Trazado de una figura

| Figura              | Duración del trazo [s] | Distancia media TCP medido–figura [mm] | Distancia máx [mm] | z medida media [mm] (plan 140) |
| ------------------- | ---------------------- | -------------------------------------- | ------------------ | ------------------------------ |
| Cuadrado            | 10,7                   | 7,9                                    | 12,5               | 132,5                          |
| Círculo (36 puntos) | 8,4                    | 8,4                                    | 12,0               | 132,2                          |

| Cuadrado                                | Círculo                                |
| --------------------------------------- | -------------------------------------- |
| ![](../assets/lab05/act14_cuadrado.png) | ![](../assets/lab05/act14_circulo.png) |

## Reto final: Coreografía robótica - Pedro

![Lectura de coreografia](../assets/lab05/act15_coreografia_ejecutada.png)

## [Videos](https://drive.google.com/drive/folders/1BIRKO9a4SxQkePaOnOH9a3vrY0Z35Gwv?usp=drive_link)

[Enlace a carpeta de videos sin editar](https://drive.google.com/drive/folders/1BIRKO9a4SxQkePaOnOH9a3vrY0Z35Gwv?usp=drive_link)
