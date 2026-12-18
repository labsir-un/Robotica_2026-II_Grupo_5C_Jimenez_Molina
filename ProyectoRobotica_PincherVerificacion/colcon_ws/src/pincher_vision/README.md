# `pincher_vision`: detectar → agarrar → caneca azul

La cámara (con `detector_pvc recetas`) detecta la pieza, su receta y su estado, y dónde están sus tubos. La rutina pasa esa posición a milímetros del robot, escoge **por dónde** agarrar la pieza, la recoge y la suelta en la caneca azul.

## Por qué importa por dónde se agarra

El Pincher no tiene giro de muñeca: **sus dedos siempre cierran perpendiculares a la línea base → pieza**. Por eso:
- **El cuerpo blanco** sirve si ningún tubo sale hacia los lados, porque si no un dedo choca con ese tubo.
- **Un tubo** sirve si apunta más o menos hacia la base del robot, porque así los dedos atraviesan su diámetro.

Si ningún punto sirve, la rutina dice cómo girar la pieza. Si el punto no se alcanza, sugiere acercarla al centro.

## Programas

| Comando | Qué hace |
|---|---|
| `ros2 run pincher_vision calibrar_camara` | Calibra una sola vez la conversión de píxeles a mm, con un marcador negro y la pinza |
| `ros2 run pincher_vision rutina_vision --solo-vision` | Muestra qué ve, dónde y por dónde agarraría, sin mover el robot |
| `ros2 run pincher_vision rutina_vision` | Rutina real: un ciclo cada vez que presionas Enter |

## Archivos

- `config/rutina.yaml`: alturas de agarre por pieza, pinza, preferencias y destino.
- `~/pincher_vision/calibracion_camara.yaml`: lo escribe `calibrar_camara`.
- `~/lab5_resultados/rutina_vision_*.csv`: registro de cada ciclo.
- Publica `/rutina/pieza_entregada` en JSON (`receta`, `pieza`, `estado`, `agarre`).
