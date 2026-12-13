"""Checagens de imprimibilidade que valem para qualquer peça.

As checagens próprias de cada peça (parede em volta de um furo etc.) ficam na
função `checar` da peça e são somadas a estas.
"""
from __future__ import annotations

import math

from build123d import GeomType

from ..peca import Checagem, aviso, erro, num, ok
from ..perfis import Contexto

ANGULO_BALANCO = 45.0          # graus a partir da vertical
AREA_BALANCO_AVISO = 4.0       # mm²: abaixo disto, ignorado (pontas de furos, chanfros)
PONTE_MAX = 10.0               # mm: ponte (face plana para baixo) mais longa que isto é aviso


def dimensoes(peca) -> tuple[float, float, float]:
    bb = peca.bounding_box()
    return (bb.size.X, bb.size.Y, bb.size.Z)


def checar_geral(peca, ctx: Contexto) -> list[Checagem]:
    res: list[Checagem] = []
    if not peca.is_valid:
        res.append(erro("o sólido gerado não é válido (geometria quebrada)."))
        return res
    if len(peca.solids()) > 1:
        res.append(aviso(f"a peça tem {len(peca.solids())} sólidos separados."))

    x, y, z = dimensoes(peca)
    mx, my, mz = ctx.impressora.mesa
    cabe = (x <= mx and y <= my) or (y <= mx and x <= my)
    rot = f"{ctx.impressora.nome.lower()} {mx:g} × {my:g} × {mz:g} mm"
    if not cabe or z > mz:
        res.append(erro(f"não cabe na mesa ({rot})."))
    else:
        res.append(ok(f"cabe na mesa ({rot})."))

    area, ponte = balancos(peca)
    if area > AREA_BALANCO_AVISO:
        res.append(aviso(f"{area:.0f} mm² de balanço acima de {ANGULO_BALANCO:g}°: pode precisar de suporte "
                         "ou de outra orientação."))
    else:
        res.append(ok("sem balanços: imprime sem suporte nesta orientação."))
    if ponte > PONTE_MAX:
        res.append(aviso(f"ponte de {num(ponte)} mm sem apoio (acima de {PONTE_MAX:g} mm pode ceder)."))
    elif ponte > 0:
        res.append(ok(f"pontes curtas, até {num(ponte)} mm."))
    return res


def balancos(peca) -> tuple[float, float]:
    """(área de balanço inclinado em mm², maior vão de ponte em mm), fora da mesa.

    Ponte = face plana virada para baixo: a impressora estende o filamento por cima
    do vão. Balanço = face inclinada mais que o limite, que precisaria de suporte.
    """
    z_mesa = peca.bounding_box().min.Z
    limite = -math.sin(math.radians(ANGULO_BALANCO))
    area, ponte = 0.0, 0.0
    for face in peca.faces():
        bb = face.bounding_box()
        if bb.max.Z <= z_mesa + 0.05:
            continue                                   # apoiada na mesa
        if face.geom_type == GeomType.PLANE:
            n = face.normal_at()
            if n.Z < -0.999:
                ponte = max(ponte, min(bb.size.X, bb.size.Y))
                continue
            if n.Z >= limite:
                continue
        verts, tris = face.tessellate(0.05, 0.3)
        for a, b, c in tris:
            pa, pb, pc = verts[a], verts[b], verts[c]
            nv = (pb - pa).cross(pc - pa)
            a2 = nv.length
            if a2 > 1e-12 and nv.Z / a2 < limite and max(pa.Z, pb.Z, pc.Z) > z_mesa + 0.05:
                area += a2 / 2
    return area, ponte
