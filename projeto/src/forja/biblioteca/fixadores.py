"""Fixadores: tabelas de parafusos e porcas e as ferramentas de corte para eles.

Convenção das ferramentas: cada função devolve um sólido para SUBTRAIR da peça.
A origem fica no centro da face de entrada, e o sólido avança para -Z
(para baixo). Posicione com `.moved(Location((x, y, z_topo)))` ou `Pos(x, y, z) * ferramenta`.

    peca -= Pos(12, 7, 12) * furo_cabeca("M4", comprimento=12)

Valores nominais (ISO 4762 / DIN 912, ISO 4032, ISO 273 médio). As folgas de
impressão são somadas aqui; ajuste-as com o parâmetro `folga`.
"""
from __future__ import annotations

from dataclasses import dataclass

from build123d import Align, Cylinder, Part, Pos, RegularPolygon, extrude

ALINHA_TOPO = (Align.CENTER, Align.CENTER, Align.MAX)


@dataclass(frozen=True)
class Parafuso:
    rosca: str
    d: float              # diâmetro nominal
    passante: float       # furo passante (ISO 273, médio)
    cabeca_d: float       # diâmetro da cabeça cilíndrica (DIN 912)
    cabeca_h: float       # altura da cabeça
    porca_s: float        # porca sextavada: medida entre faces (ISO 4032)
    porca_m: float        # porca sextavada: altura
    inserto_d: float      # inserto térmico: furo típico (confirme com o fabricante)
    inserto_h: float      # inserto térmico: profundidade típica


PARAFUSOS: dict[str, Parafuso] = {
    "M2":     Parafuso("M2",     2.0, 2.4, 3.8, 2.0, 4.0, 1.6, 3.2, 4.0),
    "M2.5":   Parafuso("M2.5",   2.5, 2.9, 4.5, 2.5, 5.0, 2.0, 3.6, 4.5),
    "M3":     Parafuso("M3",     3.0, 3.4, 5.5, 3.0, 5.5, 2.4, 4.0, 5.7),
    "M4":     Parafuso("M4",     4.0, 4.5, 7.0, 4.0, 7.0, 3.2, 5.6, 8.1),
    "M5":     Parafuso("M5",     5.0, 5.5, 8.5, 5.0, 8.0, 4.7, 6.4, 9.5),
    "M6":     Parafuso("M6",     6.0, 6.6, 10.0, 6.0, 10.0, 5.2, 8.0, 12.7),
    "M8":     Parafuso("M8",     8.0, 9.0, 13.0, 8.0, 13.0, 6.8, 9.7, 12.7),
    # Imperial, comum em mesas ópticas americanas (breadboard 1 pol.)
    "1/4-20": Parafuso("1/4-20", 6.35, 6.75, 9.53, 6.35, 11.11, 5.56, 8.0, 12.7),
}

FOLGA_CABECA_D = 0.5     # mm a mais no diâmetro do alojamento da cabeça
FOLGA_CABECA_H = 0.4     # mm a mais na profundidade (cabeça fica rebaixada)


def parafuso(rosca: str) -> Parafuso:
    try:
        return PARAFUSOS[rosca]
    except KeyError:
        raise ValueError(f"Rosca desconhecida: {rosca}. Opções: {', '.join(PARAFUSOS)}") from None


def furo_passante(rosca: str, comprimento: float, folga: float = 0.0) -> Part:
    """Furo passante para o parafuso."""
    p = parafuso(rosca)
    return Cylinder((p.passante + folga) / 2, comprimento, align=ALINHA_TOPO)


def furo_cabeca(rosca: str, comprimento: float, folga: float = 0.0) -> Part:
    """Furo passante com alojamento para a cabeça cilíndrica (DIN 912), cabeça rebaixada."""
    p = parafuso(rosca)
    prof = p.cabeca_h + FOLGA_CABECA_H
    cabeca = Cylinder((p.cabeca_d + FOLGA_CABECA_D + folga) / 2, prof, align=ALINHA_TOPO)
    return cabeca + furo_passante(rosca, comprimento, folga)


def profundidade_cabeca(rosca: str) -> float:
    return parafuso(rosca).cabeca_h + FOLGA_CABECA_H


def alojamento_porca(rosca: str, folga: float = 0.2, profundidade: float | None = None) -> Part:
    """Alojamento sextavado para porca ISO 4032 (a porca entra por cima)."""
    p = parafuso(rosca)
    s = p.porca_s + 2 * folga
    h = profundidade if profundidade is not None else p.porca_m + 0.3
    hexagono = RegularPolygon(s / 2, 6, major_radius=False)
    return Pos(0, 0, -h) * extrude(hexagono, h)


def furo_inserto(rosca: str) -> Part:
    """Furo para inserto térmico roscado (valores típicos)."""
    p = parafuso(rosca)
    return Cylinder(p.inserto_d / 2, p.inserto_h + 0.5, align=ALINHA_TOPO)
