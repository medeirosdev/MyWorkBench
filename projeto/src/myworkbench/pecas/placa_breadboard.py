"""Placa adaptadora para breadboard / mesa óptica.

Placa com furo central de passagem óptica e uma grade de furos com rebaixo para
a cabeça do parafuso, no passo da mesa (25 mm M6 ou 1 pol. 1/4-20). Furos que
batem no furo central são omitidos.
"""
import math

from build123d import Cylinder, Pos

from myworkbench.biblioteca import GRADE_IMPERIAL, GRADE_METRICA, furo_cabeca, furo_passante, parafuso, placa, profundidade_cabeca
from myworkbench.biblioteca.fixadores import FOLGA_CABECA_D
from myworkbench.peca import Param, Peca, aviso, erro, num, ok

GRADES = {"M6 · 25 mm": GRADE_METRICA, "1/4-20 · 1 pol": GRADE_IMPERIAL}

PARAMETROS = [
    Param("comprimento", "Comprimento", 150, min=50, max=300),
    Param("largura", "Largura", 100, min=50, max=200),
    Param("espessura", "Espessura", 10, min=4, max=20),
    Param("raio_canto", "Raio dos cantos", 6, min=0, max=20),
    Param("furo_central", "Furo central", 40, min=0, max=80, ajuda="0 para não ter furo central."),
    Param("grade", "Grade da mesa", "M6 · 25 mm", opcoes=list(GRADES), unidade="", grupo="Fixação"),
    Param("rebaixo", "Cabeça rebaixada", True, unidade="", grupo="Fixação"),
    Param("margem", "Margem dos furos", 12.5, min=6, max=40, passo=0.5, grupo="Fixação",
          ajuda="Distância mínima do centro do furo até a borda."),
]


def posicoes(v):
    g = GRADES[v["grade"]]
    passo, rosca = g["passo"], g["rosca"]
    L, W, m = v["comprimento"], v["largura"], v["margem"]
    nx = int(math.floor((L - 2 * m) / passo + 1e-9)) + 1
    ny = int(math.floor((W - 2 * m) / passo + 1e-9)) + 1
    if nx < 1 or ny < 1:
        return [], rosca
    p = parafuso(rosca)
    raio_livre = v["furo_central"] / 2 + (p.cabeca_d + FOLGA_CABECA_D) / 2 + 2
    pts = []
    for i in range(nx):
        for j in range(ny):
            x = L / 2 + (i - (nx - 1) / 2) * passo
            y = W / 2 + (j - (ny - 1) / 2) * passo
            if v["furo_central"] > 0 and math.hypot(x - L / 2, y - W / 2) < raio_livre:
                continue
            pts.append((x, y))
    return pts, rosca


def construir(v, ctx):
    L, W, T = v["comprimento"], v["largura"], v["espessura"]
    peca = placa(L, W, T, v["raio_canto"])
    if v["furo_central"] > 0:
        peca -= Pos(L / 2, W / 2, T / 2) * Cylinder(v["furo_central"] / 2, T + 2)
    pts, rosca = posicoes(v)
    ferramenta = furo_cabeca(rosca, T + 1) if v["rebaixo"] else furo_passante(rosca, T + 1)
    furos = [Pos(x, y, T) * ferramenta for x, y in pts]
    if furos:
        peca -= furos
    return peca


def checar(v, ctx, peca):
    res = []
    pts, rosca = posicoes(v)
    if not pts:
        res.append(erro("nenhum furo de fixação cabe na placa: aumente a placa ou reduza a margem."))
    else:
        res.append(ok(f"{len(pts)} furos {rosca} no passo da mesa."))
    if v["rebaixo"]:
        sob = v["espessura"] - profundidade_cabeca(rosca)
        if sob < 1.5:
            res.append(erro(f"rebaixo da cabeça deixa {num(sob, 1)} mm de placa: aumente a espessura ou desligue o rebaixo."))
        elif sob < 3:
            res.append(aviso(f"só {num(sob, 1)} mm de placa sob a cabeça do parafuso; o ideal é 3 ou mais."))
        else:
            res.append(ok(f"{num(sob, 1)} mm de placa sob a cabeça do parafuso."))
    return res


PECA = Peca(
    id="placa_breadboard",
    nome="Placa para breadboard",
    projeto="Biblioteca",
    descricao="Placa adaptadora com furo óptico central e furação no passo da mesa óptica.",
    parametros=PARAMETROS,
    construir=construir,
    checar=checar,
    notas_impressao="Imprima deitada, face de cima para cima. 4 paredes, 30 % gyroid.",
)
