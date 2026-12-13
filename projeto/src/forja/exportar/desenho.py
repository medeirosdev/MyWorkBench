"""Desenho técnico 2D: vistas ortográficas em 1º diedro (ABNT), escala 1:1, em mm.

    Frente        Lateral esquerda
    Superior

Arestas visíveis em linha contínua e ocultas em tracejado, cada tipo na sua
camada (no DXF: VISIVEL, OCULTO e TEXTO), para que a oficina possa desligar o
que não for cortar. O SVG sai em milímetros reais: impresso a 100 %, mede igual
à peça.
"""
from __future__ import annotations

from pathlib import Path

from build123d import Align, Compound, ExportDXF, ExportSVG, LineType, Pos, Text, Unit

#            nome          de onde se olha     para cima
VISTAS = {"frente":   ("Frente",           (0, -1, 0), (0, 0, 1)),
          "superior": ("Superior",         (0, 0, 1),  (0, 1, 0)),
          "lateral":  ("Lateral esquerda", (-1, 0, 0), (0, 0, 1))}
TEXTO_MM = 3.5          # altura do texto (ABNT: 2,5 / 3,5 / 5 mm)


def _vista(peca, direcao, cima):
    bb = peca.bounding_box()
    c = bb.center()
    longe = 10 * (bb.diagonal + 1)
    olho = (c.X + direcao[0] * longe, c.Y + direcao[1] * longe, c.Z + direcao[2] * longe)
    v = peca.drawing_view(olho, cima, (c.X, c.Y, c.Z))
    return list(v.visible), list(v.hidden)


def _caixa(arestas):
    bb = Compound(arestas).bounding_box()
    return bb.min.X, bb.max.X, bb.min.Y, bb.max.Y


def montar(peca, nome: str = "peca") -> dict:
    """Projeta as três vistas e as posiciona. Devolve as arestas por camada e os rótulos."""
    bruto = {k: _vista(peca, d, u) for k, (_, d, u) in VISTAS.items()}
    caixas = {k: _caixa(vis + oc) for k, (vis, oc) in bruto.items()}
    dx, dy, dz = peca.bounding_box().size.X, peca.bounding_box().size.Y, peca.bounding_box().size.Z
    folga = max(12.0, 0.25 * max(dx, dy, dz))

    f = caixas["frente"]
    # frente fica onde está; superior embaixo (mesmo X); lateral esquerda à direita (mesma altura)
    s, l = caixas["superior"], caixas["lateral"]
    desloc = {"frente": (0.0, 0.0),
              "superior": (0.0, f[2] - folga - s[3]),
              "lateral": (f[1] + folga - l[0], 0.0)}
    visiveis, ocultas, rotulos = [], [], []
    for k, (vis, oc) in bruto.items():
        mx, my = desloc[k]
        visiveis += [Pos(mx, my) * e for e in vis]
        ocultas += [Pos(mx, my) * e for e in oc]
        x0, x1, y0, _ = caixas[k]
        rotulos.append(((x0 + x1) / 2 + mx, y0 + my - TEXTO_MM * 2.2, VISTAS[k][0]))

    x0, _, y0, _ = _caixa(visiveis + ocultas)
    rotulos.append((x0, y0 - TEXTO_MM * 5.5,
                    f"{nome}  ·  {dx:.1f} × {dy:.1f} × {dz:.1f} mm  ·  escala 1:1  ·  1º diedro".replace(".", ",")))
    return {"visiveis": visiveis, "ocultas": ocultas, "rotulos": rotulos}


def exportar_desenho(peca, formato: str, caminho: Path, nome: str = "peca") -> Path:
    d = montar(peca, nome)
    if formato == "dxf":
        exp = ExportDXF(unit=Unit.MM)
        exp.add_layer("VISIVEL", color=7)
        exp.add_layer("OCULTO", color=8, line_type=LineType.HIDDEN)
        exp.add_layer("TEXTO", color=2)
        exp.add_shape(d["visiveis"], layer="VISIVEL")
        if d["ocultas"]:
            exp.add_shape(d["ocultas"], layer="OCULTO")
        for i, (x, y, texto) in enumerate(d["rotulos"]):
            alinhar = "BOTTOM_LEFT" if i == len(d["rotulos"]) - 1 else "MIDDLE_CENTER"
            exp._modelspace.add_text(texto, height=TEXTO_MM, dxfattribs={"layer": "TEXTO"}).set_placement(
                (x, y), align=_alinhamento(alinhar))
        exp.write(str(caminho))
    elif formato == "svg":
        exp = ExportSVG(unit=Unit.MM, margin=8, line_weight=0.35)
        exp.add_layer("visivel", line_color="#141414", line_weight=0.35)
        exp.add_layer("oculto", line_color="#6e6e6e", line_weight=0.25, line_type=LineType.ISO_DASH)
        exp.add_layer("texto", fill_color="#141414", line_color=None, line_weight=0)
        exp.add_shape(d["visiveis"], layer="visivel")
        if d["ocultas"]:
            exp.add_shape(d["ocultas"], layer="oculto")
        ultimo = len(d["rotulos"]) - 1
        for i, (x, y, texto) in enumerate(d["rotulos"]):
            al = (Align.MIN, Align.MIN) if i == ultimo else (Align.CENTER, Align.CENTER)
            exp.add_shape(Pos(x, y) * Text(texto, TEXTO_MM, align=al), layer="texto")
        exp.write(str(caminho))
    else:
        raise ValueError(f"desenho só em dxf ou svg, não {formato}")
    return caminho


def _alinhamento(nome: str):
    from ezdxf.enums import TextEntityAlignment
    return getattr(TextEntityAlignment, nome)
