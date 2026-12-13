"""Blocos básicos: placas, rasgos, grades de furos e padrões de laboratório óptico.

Os sólidos positivos (`placa`, `bloco`) ficam apoiados em z = 0, com o canto em (0, 0)
quando `canto=True` ou centrados em x/y quando `canto=False`.
As ferramentas de corte (`rasgo`) seguem a convenção dos fixadores: a origem fica no
centro da face de entrada e o corte avança para -Z.
"""
from __future__ import annotations

from build123d import Align, Box, Location, Part, Pos, SlotCenterToCenter, extrude, fillet, Axis

MIN = (Align.MIN, Align.MIN, Align.MIN)
CENTRO_XY = (Align.CENTER, Align.CENTER, Align.MIN)

# Padrões de mesa óptica / breadboard
GRADE_METRICA = {"passo": 25.0, "rosca": "M6"}
GRADE_IMPERIAL = {"passo": 25.4, "rosca": "1/4-20"}
POSTE_MEIA_POL = 12.7          # diâmetro de poste óptico de 1/2 pol.
CAGE_30MM = {"entre_varetas": 30.0, "vareta_d": 6.0}


def bloco(x: float, y: float, z: float, canto: bool = True) -> Part:
    """Paralelepípedo apoiado em z = 0."""
    return Box(x, y, z, align=MIN if canto else CENTRO_XY)


def placa(x: float, y: float, espessura: float, raio_canto: float = 0.0, canto: bool = True) -> Part:
    """Placa apoiada em z = 0, com cantos verticais arredondados opcionais."""
    p = bloco(x, y, espessura, canto)
    if raio_canto > 0:
        r = min(raio_canto, x / 2 - 0.01, y / 2 - 0.01)
        p = fillet(p.edges().filter_by(Axis.Z), r)
    return p


def arredondar_verticais(peca: Part, raio: float) -> Part:
    """Arredonda todas as arestas verticais (paralelas a Z)."""
    return fillet(peca.edges().filter_by(Axis.Z), raio)


def rasgo(comprimento: float, largura: float, profundidade: float, angulo: float = 0.0) -> Part:
    """Rasgo oblongo (de centro a centro = comprimento), para ajuste deslizante de parafuso."""
    s = SlotCenterToCenter(comprimento, largura, rotation=angulo)
    return Pos(0, 0, -profundidade) * extrude(s, profundidade)


def grade(nx: int, ny: int, passo_x: float, passo_y: float | None = None,
          centro: tuple[float, float] = (0.0, 0.0)) -> list[tuple[float, float]]:
    """Posições (x, y) de uma grade nx × ny centrada em `centro`."""
    passo_y = passo_x if passo_y is None else passo_y
    cx, cy = centro
    x0 = cx - (nx - 1) * passo_x / 2
    y0 = cy - (ny - 1) * passo_y / 2
    return [(x0 + i * passo_x, y0 + j * passo_y) for i in range(nx) for j in range(ny)]


def em(posicoes: list[tuple[float, float]], z: float, ferramenta: Part) -> list[Part]:
    """Cópias da ferramenta em cada posição (x, y), na altura z."""
    return [ferramenta.moved(Location((x, y, z))) for x, y in posicoes]
