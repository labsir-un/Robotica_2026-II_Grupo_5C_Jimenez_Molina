#!/usr/bin/env python3
"""
Laboratorio 3 - Robotica Industrial (EPSON T3-401S)
Animacion de la cubeta de 30 huevos (6x5) con dos huevos que recorren las 30 celdas
siguiendo el movimiento del caballo de ajedrez.

Reproduce exactamente la secuencia del programa SPEL+ (Main_Junior.prg):
    For k = 1 To 29
        Call MoverHuevo(Tour((k - 1) Mod 30), Tour(k Mod 30))          'huevo A
        Call MoverHuevo(Tour((k + 14) Mod 30), Tour((k + 15) Mod 30))  'huevo B
    Next

Color de cada celda segun cuantos huevos han pasado por ella:
    rojo = ninguno, amarillo = uno, verde = los dos.
(La celda donde un huevo empieza cuenta como "ya pasado" por ese huevo.)

Requisitos: Python 3 y Pillow (pip install pillow). ffmpeg en el PATH, o bien
            pip install imageio-ffmpeg (el script lo usa si no encuentra ffmpeg).
Uso:
    python3 animacion_cubeta_huevos.py                      # genera el MP4 completo
    python3 animacion_cubeta_huevos.py --preview 0,20,45    # PNG de esos segundos (prueba)
    python3 animacion_cubeta_huevos.py --speed 1.5          # 1.5x mas rapido
"""
import argparse
import math
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ----------------------------------------------------------------------------
# Datos del programa (mismos valores que InitTour en EPSON RC+)
# Numero de celda del pallet (1..30) en orden de recorrido. Celda 1 = Origin,
# celda 6 = PointX, celda 25 = PointY.
# ----------------------------------------------------------------------------
TOUR = [1, 14, 25, 21, 29, 18, 5, 16, 27, 19,
        8, 4, 12, 23, 10, 6, 17, 30, 22, 26,
        13, 2, 15, 28, 24, 11, 3, 7, 20, 9]
COLS, ROWS = 6, 5

# ----------------------------------------------------------------------------
# Parametros visuales y de tiempo (segundos de video por cada movimiento de huevo)
# ----------------------------------------------------------------------------
W, H, FPS = 1920, 1080, 30
INTRO, OUTRO = 2.0, 4.0
P_LIFT, P_MOVE, P_DROP = 0.25, 0.75, 0.30      # subir / trasladar / bajar
BLEND = 0.30                                    # transicion de color de la celda

CELL, GAP = 140, 10
PITCH = CELL + GAP
GX, GY = 110, 190                               # esquina superior izquierda de la cuadricula
EGG_R = 40
EGG_DY = 8                                      # baja el huevo para no tapar el numero de la celda

BG = (24, 28, 36)
PANEL = (36, 41, 52)
TXT = (235, 238, 245)
TXT_DIM = (150, 158, 172)
RED, YELLOW, GREEN = (214, 69, 69), (242, 194, 48), (63, 174, 90)
PALETTE = [RED, YELLOW, GREEN]
EGG_COL = {"A": (38, 99, 191), "B": (143, 59, 178)}

# Fuentes candidatas (Windows, Linux, macOS). Pillow tambien busca por nombre en las
# carpetas de fuentes del sistema (C:\Windows\Fonts en Windows).
FONTS_REG = ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
             "/System/Library/Fonts/Supplemental/Arial.ttf", "LiberationSans-Regular.ttf"]
FONTS_BOLD = ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "LiberationSans-Bold.ttf"]


def font(size, bold=False):
    for name in (FONTS_BOLD if bold else FONTS_REG):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)   # ultimo recurso (Pillow >= 10.1)


F_TITLE, F_SUB = font(44, True), font(26)
F_LABEL, F_BIG, F_MED, F_SMALL = font(22), font(76, True), font(40, True), font(34)
F_NUM = font(24, True)


# ----------------------------------------------------------------------------
# Secuencia de movimientos (identica al bucle de main)
# ----------------------------------------------------------------------------
def build_moves():
    moves = []
    for k in range(1, 30):
        moves.append(("A", TOUR[(k - 1) % 30], TOUR[k % 30]))
        moves.append(("B", TOUR[(k + 14) % 30], TOUR[(k + 15) % 30]))
    return moves


def check(moves):
    """Verifica: saltos de caballo validos, sin choques y 30 celdas por huevo."""
    pos = {"A": TOUR[0], "B": TOUR[15]}
    seen = {"A": {pos["A"]}, "B": {pos["B"]}}
    for egg, a, b in moves:
        assert pos[egg] == a, "el huevo no esta donde se espera"
        ca, ra = (a - 1) % COLS, (a - 1) // COLS
        cb, rb = (b - 1) % COLS, (b - 1) // COLS
        assert sorted((abs(ca - cb), abs(ra - rb))) == [1, 2], f"salto invalido {a}->{b}"
        other = "B" if egg == "A" else "A"
        assert pos[other] != b, f"choque en la celda {b}"
        pos[egg] = b
        seen[egg].add(b)
    assert len(seen["A"]) == 30 and len(seen["B"]) == 30, "un huevo no cubre las 30 celdas"


# ----------------------------------------------------------------------------
# Utilidades graficas
# ----------------------------------------------------------------------------
def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mix(c1, c2, a):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * a)) for i in range(3))


def darker(c, f=0.65):
    return tuple(int(v * f) for v in c)


def lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def cell_xy(n):
    """Esquina superior izquierda de la celda n. Fila 1 abajo (cerca de la base del robot)."""
    c, r = (n - 1) % COLS, (n - 1) // COLS
    return GX + c * PITCH, GY + (ROWS - 1 - r) * PITCH


def cell_center(n):
    x, y = cell_xy(n)
    return x + CELL / 2, y + CELL / 2 + EGG_DY


def rr_mask(size, inset, radius):
    s = 4
    m = Image.new("L", (size * s, size * s), 0)
    ImageDraw.Draw(m).rounded_rectangle(
        [inset * s, inset * s, (size - inset) * s - 1, (size - inset) * s - 1], radius=radius * s, fill=255)
    return m.resize((size, size), Image.LANCZOS)


MASK_OUT = rr_mask(CELL, 0, 20)
MASK_IN = rr_mask(CELL, 6, 15)

SPR = 160
_egg_cache, _shadow_cache = {}, {}


def egg_sprite(letter, scale):
    key = (letter, round(scale / 0.02))
    if key not in _egg_cache:
        s = 4
        im = Image.new("RGBA", (SPR * s, SPR * s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r, c = EGG_R * scale * s, SPR * s / 2
        d.ellipse([c - r - 5 * s, c - r - 5 * s, c + r + 5 * s, c + r + 5 * s], fill=(255, 255, 255, 255))
        d.ellipse([c - r, c - r, c + r, c + r], fill=EGG_COL[letter] + (255,))
        d.text((c, c), letter, font=font(int(46 * scale * s), True), fill=(255, 255, 255, 255), anchor="mm")
        _egg_cache[key] = im.resize((SPR, SPR), Image.LANCZOS)
    return _egg_cache[key]


def shadow_sprite(scale):
    key = round(scale / 0.02)
    if key not in _shadow_cache:
        im = Image.new("RGBA", (SPR, SPR), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r, c = EGG_R * scale * 0.95, SPR / 2
        dy = (scale - 1) * 55
        d.ellipse([c - r, c - r + dy, c + r, c + r + dy], fill=(0, 0, 0, 120))
        _shadow_cache[key] = im.filter(ImageFilter.GaussianBlur(5 + (scale - 1) * 12))
    return _shadow_cache[key]


def paste_center(base, sprite, cx, cy):
    base.paste(sprite, (int(round(cx - SPR / 2)), int(round(cy - SPR / 2))), sprite)


def dashed(draw, p1, p2, color, width=5, dash=16, gap=12):
    (x1, y1), (x2, y2) = p1, p2
    L = math.hypot(x2 - x1, y2 - y1)
    if L == 0:
        return
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    d = 0.0
    while d < L:
        e = min(d + dash, L)
        draw.line([(x1 + ux * d, y1 + uy * d), (x1 + ux * e, y1 + uy * e)], fill=color, width=width)
        d += dash + gap


# ----------------------------------------------------------------------------
# Modelo temporal de la animacion
# ----------------------------------------------------------------------------
class Timeline:
    def __init__(self, speed):
        self.moves = build_moves()
        check(self.moves)
        k = 1.0 / speed
        self.p_lift, self.p_move, self.p_drop = P_LIFT * k, P_MOVE * k, P_DROP * k
        self.dur = self.p_lift + self.p_move + self.p_drop
        self.t_intro = INTRO
        self.t_end = INTRO + len(self.moves) * self.dur
        self.total = self.t_end + OUTRO
        # posicion de los huevos antes de cada movimiento
        pos = {"A": TOUR[0], "B": TOUR[15]}
        self.before = []
        for egg, a, b in self.moves:
            self.before.append(dict(pos))
            pos[egg] = b
        self.final = dict(pos)
        # instantes en que cada celda recibe un huevo (inicio: -100 s)
        self.visits = {n: [] for n in range(1, COLS * ROWS + 1)}
        self.visits[TOUR[0]].append(-100.0)
        self.visits[TOUR[15]].append(-100.0)
        for m, (egg, a, b) in enumerate(self.moves):
            self.visits[b].append(self.t_intro + m * self.dur + self.p_lift + self.p_move)

    def cell_color(self, n, t):
        v = sorted(self.visits[n])
        k = sum(1 for x in v if x <= t)
        col = PALETTE[k]
        if k > 0 and 0 <= t - v[k - 1] < BLEND:
            col = mix(PALETTE[k - 1], PALETTE[k], (t - v[k - 1]) / BLEND)
        return col, k

    def state(self, t):
        """Devuelve (indice_mov, posiciones, huevo_en_mov, vacio_on, fase)."""
        if t < self.t_intro:
            return -1, {e: (cell_center(c), 1.0) for e, c in self.before[0].items()}, None, False
        if t >= self.t_end:
            return len(self.moves), {e: (cell_center(c), 1.0) for e, c in self.final.items()}, None, False
        m = int((t - self.t_intro) // self.dur)
        m = min(m, len(self.moves) - 1)
        u = t - (self.t_intro + m * self.dur)
        egg, a, b = self.moves[m]
        out = {e: (cell_center(c), 1.0) for e, c in self.before[m].items()}
        pa, pb = cell_center(a), cell_center(b)
        if u < self.p_lift:
            pos, sc = pa, 1.0 + 0.3 * smooth(u / self.p_lift)
        elif u < self.p_lift + self.p_move:
            f = smooth((u - self.p_lift) / self.p_move)
            pos, sc = (pa[0] + (pb[0] - pa[0]) * f, pa[1] + (pb[1] - pa[1]) * f), 1.3
        else:
            pos, sc = pb, 1.3 - 0.3 * smooth((u - self.p_lift - self.p_move) / self.p_drop)
        out[egg] = (pos, sc)
        vac = u < self.p_lift + self.p_move + self.p_drop * 0.5
        return m, out, (egg, a, b), vac


# ----------------------------------------------------------------------------
# Fondo estatico
# ----------------------------------------------------------------------------
def build_background():
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # d.text((GX, 40), "Laboratorio 3 · Trayectoria de dos huevos (patrón de caballo)", font=F_TITLE, fill=TXT)
    # d.text((GX, 106), "Cubeta 6×5 · EPSON T3-401S · rojo: ningún huevo · amarillo: un huevo · verde: los dos huevos",
    #        font=F_SUB, fill=TXT_DIM)
    # panel derecho
    d.rounded_rectangle([1060, 170, 1840, 1010], radius=22, fill=PANEL)
    d.text((1100, 200), "MOVIMIENTO", font=F_LABEL, fill=TXT_DIM)
    d.text((1100, 340), "HUEVO EN MOVIMIENTO", font=F_LABEL, fill=TXT_DIM)
    d.text((1100, 450), "RECORRIDO (celdas del pallet)", font=F_LABEL, fill=TXT_DIM)
    d.text((1100, 560), "VACÍO (DO_09)", font=F_LABEL, fill=TXT_DIM)
    d.text((1100, 690), "CELDAS SEGÚN HUEVOS QUE HAN PASADO", font=F_LABEL, fill=TXT_DIM)
    for i, col in enumerate(PALETTE):
        y = 735 + i * 62
        d.rounded_rectangle([1100, y, 1146, y + 46], radius=8, fill=col)
    # referencia de orientacion
    gx2 = GX + COLS * PITCH - GAP
    gy2 = GY + ROWS * PITCH - GAP
    d.text(((GX + gx2) / 2, gy2 + 38), "Base del robot  -  fila 1 (celdas 1 a 6) más cercana",
           font=F_SUB, fill=TXT_DIM, anchor="mm")
    return im


def render(tl, bg, t):
    im = bg.copy()
    d = ImageDraw.Draw(im)
    m, eggs, mv, vac = tl.state(t)
    transporting = False
    if mv:
        u = t - (tl.t_intro + m * tl.dur)
        transporting = tl.p_lift <= u < tl.p_lift + tl.p_move + tl.p_drop
    # celdas
    counts = [0, 0, 0]
    for n in range(1, COLS * ROWS + 1):
        col, k = tl.cell_color(n, t)
        counts[k] += 1
        x, y = cell_xy(n)
        hl = mv is not None and n == mv[2] and transporting
        im.paste((255, 255, 255) if hl else darker(col), (x, y), MASK_OUT)
        im.paste(col, (x, y), MASK_IN)
        d.text((x + 14, y + 9), str(n), font=F_NUM, fill=(20, 20, 20) if lum(col) > 120 else (250, 250, 250))
    # trayectoria del huevo en movimiento
    if mv and transporting:
        c1, c2 = cell_center(mv[1]), cell_center(mv[2])
        dashed(d, c1, c2, mix(EGG_COL[mv[0]], (255, 255, 255), 0.35))
    # huevos (el que se mueve se dibuja al final)
    order = sorted(eggs.items(), key=lambda kv: (mv is not None and kv[0] == mv[0]))
    for letter, ((cx, cy), sc) in order:
        if sc > 1.001:
            paste_center(im, shadow_sprite(sc), cx, cy)
        paste_center(im, egg_sprite(letter, sc), cx, cy)
    # panel derecho (dinámico)
    total = len(tl.moves)
    if m < 0:
        d.text((1100, 235), "Inicio", font=F_BIG, fill=TXT)
        d.text((1100, 372), "—", font=F_MED, fill=TXT)
        d.text((1100, 482), "A en celda %d · B en celda %d" % (TOUR[0], TOUR[15]), font=F_SMALL, fill=TXT)
    elif m >= total:
        d.text((1100, 235), "%d / %d" % (total, total), font=F_BIG, fill=TXT)
        d.text((1100, 372), "Completado", font=F_MED, fill=GREEN)
        d.text((1100, 482), "2 huevos × 30 celdas", font=F_SMALL, fill=TXT)
    else:
        d.text((1100, 235), "%d / %d" % (m + 1, total), font=F_BIG, fill=TXT)
        egg, a, b = mv
        paste_center(im, egg_sprite(egg, 0.6), 1128, 392)
        d.text((1175, 372), "Huevo %s" % egg, font=F_MED, fill=TXT)
        d.text((1100, 482), "Celda %d  →  %d" % (a, b), font=F_SMALL, fill=TXT)
    on = bool(vac)
    d.ellipse([1100, 598, 1126, 624], fill=GREEN if on else (95, 102, 116))
    d.text((1142, 592), "ON" if on else "OFF", font=F_MED, fill=TXT if on else TXT_DIM)
    labels = ["0 huevos", "1 huevo", "2 huevos"]
    for i in range(3):
        d.text((1170, 737 + i * 62), "%s:  %d" % (labels[i], counts[i]), font=F_SMALL, fill=TXT)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=r"..\assets\lab03\animacion_cubeta_huevos.mp4")
    ap.add_argument("--speed", type=float, default=0.4, help="factor de velocidad (1.0 = normal)")
    ap.add_argument("--preview", default="", help="segundos separados por coma: guarda PNG de prueba")
    a = ap.parse_args()

    tl = Timeline(a.speed)
    bg = build_background()
    if a.preview:
        for s in a.preview.split(","):
            t = float(s)
            fn = "preview_%05.1f.png" % t
            render(tl, bg, t).save(fn)
            print("guardado", fn)
        return

    n_frames = int(tl.total * FPS)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        try:
            import imageio_ffmpeg                      # pip install imageio-ffmpeg (incluye el binario)
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            sys.exit("No se encontro ffmpeg. Instala con:  pip install imageio-ffmpeg")
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-c:v", "libx264",
           "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n_frames):
        p.stdin.write(render(tl, bg, i / FPS).tobytes())
        if i % 300 == 0:
            print("fotograma %d / %d" % (i, n_frames), flush=True)
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg fallo")
    print("listo:", a.out, "(%.1f s)" % tl.total)


if __name__ == "__main__":
    main()