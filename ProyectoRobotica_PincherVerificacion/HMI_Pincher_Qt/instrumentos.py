"""Símbolos de proceso y escalas verticales del sinóptico."""
from PySide6.QtCore import Qt
from proceso import VIGENCIA, LECTURAS
from PySide6.QtGui import QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer

ESCALAS = (
    ("Aprobadas", "%", 100, None),
    ("Reproceso", "%", 100, None),
    ("Rechazadas", "%", 100, None),
    ("Edad visión", "s", 3, int(VIGENCIA)),
    ("Lecturas", "de 3", LECTURAS, None),
)


def escala_svg(indice, valor, alarma=False):
    """El azul indica proporción en calidad y rango de prueba en los tiempos."""
    _, _, techo, limite = ESCALAS[indice]
    def y(v):
        return 251 - max(0, min(1, v/techo))*205
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="196" height="544" viewBox="0 0 98 272">',
         '<g font-family="Arial" font-size="12" fill="#222">',
         '<rect x="58" y="32" width="18" height="233" fill="#ebebeb"/>']
    banda = limite if limite is not None else valor
    if banda is not None:
        s.append(f'<rect x="58" y="{y(banda)}" width="18" height="{251-y(banda)}" fill="#b6d9f2" stroke="#426c86" stroke-width="0.8"/>')
    s.append('<path d="M58 32h18v14H58Z M58 251h18v14H58Z" fill="#989898" stroke="#222" stroke-width="0.8"/>')
    s.append('<rect x="58" y="32" width="18" height="233" fill="none" stroke="#141414" stroke-width="1.1"/>')
    for i in range(11):
        s.append(f'<path d="M76 {y(techo*i/10)}h{6 if i%5==0 else 3}" stroke="#333" stroke-width="0.9"/>')
    s.append(f'<text x="67" y="24" text-anchor="middle">{techo}</text><text x="83" y="255">0</text>')
    if limite is not None:
        s.append(f'<path d="M55 {y(limite)}h27" stroke="#161616" stroke-width="1.5"/><text x="83" y="{y(limite)+4}">{limite}</text>')
    if valor is not None:
        pos=y(valor)
        texto=f"{valor:.1f}".replace(".",",") if valor <= techo else f"&gt;{techo}"
        s.append(f'<path d="M32 {pos-10}L55 {pos}L32 {pos+10}Z" fill="#858585" stroke="#141414" stroke-width="1.25"/>')
        s.append(f'<text x="51" y="{pos-14 if pos>235 else pos+27}" text-anchor="end" fill="#14297b" font-size="16" font-weight="bold">{texto}</text>')
    else:
        s.append('<text x="46" y="154" text-anchor="end" font-size="20">—</text>')
    if alarma:
        s.append('<path d="M23 1L37 25H9Z" fill="#ffed19" stroke="#111" stroke-width="1.4"/><text x="23" y="21" text-anchor="middle" font-size="17" font-weight="bold">!</text>')
    return "".join(s) + "</g></svg>"


def dibujar_escala(destino, indice, valor, alarma):
    nombre, unidad, _, _ = ESCALAS[indice]
    lectura = f"{valor:.1f} {unidad}".replace(".", ",") if valor is not None else "Sin lectura"
    destino.setAccessibleName(nombre)
    destino.setAccessibleDescription(lectura)
    destino.setToolTip(nombre+" · "+lectura)
    codigo = escala_svg(indice, valor, alarma)
    imagen = QPixmap(294, 816)
    imagen.fill(Qt.transparent)
    pintor = QPainter(imagen)
    QSvgRenderer(codigo.encode("utf-8")).render(pintor)
    pintor.end()
    destino.setPixmap(imagen)
