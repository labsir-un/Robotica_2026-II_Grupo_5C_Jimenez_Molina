"""Por dónde agarrar una pieza, según dónde están sus tubos (sin ROS).

El Pincher no tiene giro de muñeca: sus dedos siempre cierran en dirección
PERPENDICULAR a la línea base->punto de agarre (dirección "tangencial"). Tipos de agarre:

  * 'blanco k': la parte BLANCA de la boca donde entra el tubo k (a
    'distancia_blanco_mm' del centro, hacia ese tubo). Sirve si ese tubo
    apunta hacia la base: los dedos cierran atravesando la boca blanca.
  * 'cuerpo':   el centro del cuerpo blanco. Sirve si ningún tubo sale
    hacia donde cierran los dedos.
  * 'tubo k':   el tubo negro k (solo si se incluye 'tubo' en la preferencia).

Todos los puntos están en milímetros, en el marco del robot (x adelante, y izquierda).
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence


def _ang(dx: float, dy: float) -> float:
    return math.degrees(math.atan2(dy, dx))


def desvio_de_radial(direccion: float, punto: Sequence[float]) -> float:
    """0° = la dirección apunta hacia/desde la base; 90° = va de lado (por donde cierran los dedos)."""
    radial = _ang(punto[0], punto[1])
    d = (direccion - radial + 90.0) % 180.0 - 90.0      # eje sin sentido: módulo 180
    return abs(d)


def candidatos(pieza: str, centro: Sequence[float], tubos: List[Sequence[float]],
               cfg_agarre: dict) -> List[Dict]:
    """Puntos de agarre posibles, en el orden de preferencia de la configuración.

    Cada candidato: {'tipo', 'x', 'y', 'z', 'ok', 'motivo'}.
    """
    z = cfg_agarre['z_mm'].get(pieza, {'cuerpo': 35.0, 'tubo': 32.0})
    margen = float(cfg_agarre['margen_cuerpo_deg'])
    tol = float(cfg_agarre['tolerancia_tubo_deg'])
    dist_blanco = float(cfg_agarre.get('distancia_blanco_mm', 22.0))
    pref = cfg_agarre.get('preferencia', ['blanco', 'cuerpo'])
    orden = list(pref.get(pieza, ['blanco', 'cuerpo']) if isinstance(pref, dict) else pref)
    dirs = [_ang(t[0] - centro[0], t[1] - centro[1]) for t in tubos]

    lista = []
    # --- centro del cuerpo blanco ---
    if 'cuerpo' in orden:
        if dirs:
            peores = [desvio_de_radial(d, centro) for d in dirs]
            ok = max(peores) <= 90.0 - margen
            motivo = ('ningún tubo estorba a los dedos' if ok else
                      f'un tubo sale de lado ({max(peores):.0f}° de la línea de la base) '
                      'y chocaría con un dedo')
        else:
            ok, motivo = True, 'sin tubos: no se puede verificar la orientación'
        lista.append({'tipo': 'cuerpo', 'x': centro[0], 'y': centro[1], 'z': float(z['cuerpo']),
                      'ok': ok, 'motivo': motivo})
    # --- parte blanca junto a cada tubo, y el tubo negro ---
    for k, (t, d) in enumerate(zip(tubos, dirs), 1):
        if 'blanco' in orden:
            px = centro[0] + dist_blanco * math.cos(math.radians(d))
            py = centro[1] + dist_blanco * math.sin(math.radians(d))
            dev = desvio_de_radial(d, (px, py))
            ok = dev <= tol
            lista.append({'tipo': f'blanco {k}', 'x': px, 'y': py, 'z': float(z['cuerpo']),
                          'ok': ok, 'motivo': (f'boca blanca del tubo {k}, que apunta hacia la base '
                                               f'({dev:.0f}°)' if ok else
                                               f'el tubo {k} no apunta hacia la base ({dev:.0f}°)')})
        if 'tubo' in orden:
            dev = desvio_de_radial(d, t)
            ok = dev <= tol
            lista.append({'tipo': f'tubo {k}', 'x': t[0], 'y': t[1], 'z': float(z['tubo']), 'ok': ok,
                          'motivo': (f'tubo negro, apunta hacia la base ({dev:.0f}°)' if ok else
                                     f'no apunta hacia la base ({dev:.0f}°)')})

    lista.sort(key=lambda c: (not c['ok'], orden.index(c['tipo'].split()[0])))
    return lista


def sugerencia(pieza: str, centro: Sequence[float], tubos: List[Sequence[float]]) -> str:
    """Qué decirle al operador cuando ningún punto sirve."""
    if pieza == 'union' or not tubos:
        return 'Gire la pieza para que sus tubos queden apuntando hacia la base del robot.'
    return ('Gire la pieza para que uno de sus tubos apunte hacia la base del robot '
            '(o hacia afuera, en línea con la base).')
