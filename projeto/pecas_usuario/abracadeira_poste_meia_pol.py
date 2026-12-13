"""Abraçadeira para poste óptico de 1/2" (12,7 mm).

O poste fica no eixo Z, centrado na origem. Uma fenda sai do furo em +X e forma
uma orelha, que é fechada por um parafuso M4 cruzando a fenda (eixo Y): a cabeça
fica rebaixada na face -Y e a porca num alojamento sextavado na face +Y.
Do lado -X há uma aba com um furo M6 passante, perpendicular ao poste (eixo Y),
para fixar outra peça nas faces laterais planas. Imprime em pé (poste vertical).
"""
import math

from build123d import Align, Box, Cylinder, Pos, Rot

from myworkbench.biblioteca import (
    POSTE_MEIA_POL,
    alojamento_porca,
    arredondar_verticais,
    furo_cabeca,
    furo_passante,
    parafuso,
    profundidade_cabeca,
)
from myworkbench.biblioteca.fixadores import FOLGA_CABECA_D
from myworkbench.peca import Param, Peca, aviso, erro, num, ok

_MIN = (Align.MIN, Align.MIN, Align.MIN)
_BASE = (Align.CENTER, Align.CENTER, Align.MIN)

ROSCA_APERTO = "M4"
ROSCA_FIXACAO = "M6"
FOLGA_POSTE_EXTRA = 0.05   # folga extra por lado no furo do poste, além da do material
PAREDE_M4_POSTE = 2.0      # material entre o furo do M4 e o furo do poste
BORDA = 3.0                # material além da cabeça/porca na ponta da orelha
BORDA_M6 = 4.0             # material além do furo M6 na ponta da aba
RAIO_CANTO = 2.0

PARAMETROS = [
    Param("diametro_poste", "Diâmetro do poste", POSTE_MEIA_POL, min=6, max=25, passo=0.1, grupo="Poste",
          ajuda="Poste óptico de 1/2\" = 12,7 mm. O furo sai com a folga do material por lado."),
    Param("altura", "Altura", 16, min=10, max=40),
    Param("parede", "Parede em volta do poste", 5, min=3, max=10, passo=0.5),
    Param("fenda", "Largura da fenda", 2, min=1, max=4, passo=0.1, grupo="Aperto",
          ajuda="Fenda que o parafuso M4 fecha para apertar o poste."),
    Param("afastamento_m6", "Parede entre M6 e poste", 4, min=2, max=15, passo=0.5, grupo="Fixação",
          ajuda="Material entre o furo do poste e o furo M6 passante da aba."),
]


def _medidas(v, ctx):
    folga = ctx.material.folga
    d_furo = v["diametro_poste"] + 2 * (folga + FOLGA_POSTE_EXTRA)
    r = d_furo / 2
    w = d_furo + 2 * v["parede"]             # largura em Y
    p4 = parafuso(ROSCA_APERTO)
    p6 = parafuso(ROSCA_FIXACAO)
    cab_r = (p4.cabeca_d + FOLGA_CABECA_D) / 2
    porca_r = (p4.porca_s + 2 * folga) / math.sqrt(3)  # raio circunscrito do sextavado
    prof_cab = profundidade_cabeca(ROSCA_APERTO)
    prof_porca = p4.porca_m + 0.3
    x_m4 = r + PAREDE_M4_POSTE + p4.passante / 2
    x_max = x_m4 + max(cab_r, porca_r) + BORDA
    x_m6 = -(r + v["afastamento_m6"] + p6.passante / 2)
    x_min = x_m6 - p6.passante / 2 - BORDA_M6
    return dict(d_furo=d_furo, r=r, w=w, p4=p4, p6=p6, cab_r=cab_r, porca_r=porca_r,
                prof_cab=prof_cab, prof_porca=prof_porca, x_m4=x_m4, x_max=x_max,
                x_m6=x_m6, x_min=x_min)


def construir(v, ctx):
    m = _medidas(v, ctx)
    h, f, w = v["altura"], v["fenda"], m["w"]
    zc = h / 2

    corpo = Pos(m["x_min"], -w / 2, 0) * Box(m["x_max"] - m["x_min"], w, h, align=_MIN)
    corpo = arredondar_verticais(corpo, RAIO_CANTO)

    # furo do poste
    corpo -= Pos(0, 0, -1) * Cylinder(m["r"], h + 2, align=_BASE)
    # fenda de aperto, do poste até a ponta da orelha
    corpo -= Pos(0, -f / 2, -1) * Box(m["x_max"] + 1, f, h + 2, align=_MIN)

    # parafuso M4 de aperto: cabeça na face -Y (corte para +Y), porca na face +Y (corte para -Y)
    corpo -= Pos(m["x_m4"], -w / 2, zc) * Rot(90, 0, 0) * furo_cabeca(ROSCA_APERTO, w + 1)
    corpo -= Pos(m["x_m4"], w / 2, zc) * Rot(-90, 0, 0) * alojamento_porca(
        ROSCA_APERTO, folga=ctx.material.folga, profundidade=m["prof_porca"])

    # furo M6 passante, perpendicular ao poste
    corpo -= Pos(m["x_m6"], -w / 2 - 1, zc) * Rot(90, 0, 0) * furo_passante(ROSCA_FIXACAO, w + 2)
    return corpo


def _parede(res, nome, valor, imp):
    if valor < imp.parede_minima:
        res.append(erro(f"{nome} com {num(valor, 1)} mm (mínimo {num(imp.parede_minima, 1)})."))
    elif valor < imp.parede_recomendada:
        res.append(aviso(f"{nome} com {num(valor, 1)} mm; o ideal é {num(imp.parede_recomendada, 1)} ou mais."))
    else:
        res.append(ok(f"{nome}: {num(valor, 1)} mm."))


def checar(v, ctx, peca):
    m = _medidas(v, ctx)
    imp = ctx.impressora
    h, f, w, r = v["altura"], v["fenda"], m["w"], m["r"]
    res = []

    _parede(res, "parede em volta do poste", v["parede"], imp)
    _parede(res, "parede entre o furo M6 e o poste", v["afastamento_m6"], imp)

    # material acima e abaixo dos furos horizontais
    maior_r = max(m["cab_r"], m["porca_r"], m["p6"].passante / 2)
    _parede(res, "material acima/abaixo da cabeça, porca e furo M6", h / 2 - maior_r, imp)

    # rebaixo da cabeça não pode invadir o furo do poste
    px = max(m["x_m4"] - m["cab_r"], 0.0)
    py = w / 2 - m["prof_cab"]
    folga_cab = math.hypot(px, py) - r
    if folga_cab < 0.8:
        res.append(erro(f"o rebaixo da cabeça do M4 fica a {num(folga_cab, 1)} mm do furo do poste; aumente a parede."))
    else:
        res.append(ok(f"rebaixo da cabeça do M4 a {num(folga_cab, 1)} mm do furo do poste."))

    # material entre cabeça/porca e a fenda (é o que aperta)
    sob_cab = w / 2 - m["prof_cab"] - f / 2
    sob_porca = w / 2 - m["prof_porca"] - f / 2
    menor = min(sob_cab, sob_porca)
    if menor < 2:
        res.append(erro(f"só {num(menor, 1)} mm entre a cabeça/porca do M4 e a fenda; aumente a parede."))
    elif menor < 3:
        res.append(aviso(f"{num(menor, 1)} mm entre a cabeça/porca do M4 e a fenda; o ideal é 3 ou mais."))
    else:
        res.append(ok(f"{num(menor, 1)} mm de material sob a cabeça e sob a porca do M4."))

    # fenda
    if f < 1.2:
        res.append(aviso(f"fenda de {num(f, 1)} mm: pode fechar com o excesso de material da impressão."))
    else:
        res.append(ok(f"fenda de {num(f, 1)} mm; furo do poste com {num(m['d_furo'], 2)} mm "
                      f"(folga de {num(ctx.material.folga, 2)} mm por lado no {ctx.material.nome})."))

    # comprimento do parafuso M4
    util = w - m["prof_cab"]
    minimo = w - m["prof_cab"] - m["prof_porca"] + m["p4"].porca_m
    padroes = [8, 10, 12, 14, 16, 20, 25, 30, 35, 40]
    cabe = [c for c in padroes if minimo <= c <= util]
    if cabe:
        res.append(ok(f"parafuso de aperto: M4 × {cabe[-1]} DIN 912 com porca."))
    else:
        res.append(aviso(f"nenhum M4 padrão entre {num(minimo, 1)} e {num(util, 1)} mm; ajuste a parede."))
    return res


PECA = Peca(
    id="abracadeira_poste_meia_pol",
    nome="Abraçadeira de poste 1/2\"",
    projeto="Mecânica óptica",
    descricao="Abraçadeira para poste óptico de 1/2\" (12,7 mm), com aperto por fenda e parafuso M4 e um "
              "furo M6 passante perpendicular ao poste para fixar outra peça.",
    parametros=PARAMETROS,
    construir=construir,
    checar=checar,
    notas_impressao="Imprima em pé, com o furo do poste na vertical: assim não precisa de suporte. "
                    "A porca M4 entra pela lateral. Use 4 paredes e 40 % de gyroid; PETG ou ASA "
                    "aguentam melhor o aperto repetido.",
    orientacao_impressao=(0, 0, 0),
)
