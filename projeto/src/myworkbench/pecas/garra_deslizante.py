"""Garra deslizante, portada do suporte do THMS600 (CNPEMIC/SuporteSetup).

A face de contato fica em x = 0 (voltada para -x) e o parafuso vai atrás dela.
Por baixo, uma guia corre dentro do rasgo da placa. Imprime virada (face de cima na mesa).
"""
from build123d import Align, Axis, Box, Pos, chamfer, fillet

from myworkbench.biblioteca import furo_cabeca, parafuso, profundidade_cabeca
from myworkbench.biblioteca.fixadores import FOLGA_CABECA_D
from myworkbench.peca import Param, Peca, aviso, erro, num, ok

_MIN = (Align.MIN, Align.MIN, Align.MIN)

PARAMETROS = [
    Param("largura", "Largura da face", 24, min=16, max=40),
    Param("profundidade", "Profundidade", 14, min=10, max=24),
    Param("altura", "Altura do corpo", 9, min=6, max=16),
    Param("parafuso", "Parafuso", "M4", opcoes=["M3", "M4", "M5"], unidade="", grupo="Fixação"),
    Param("rasgo", "Largura do rasgo da placa", 4.4, min=3, max=8, passo=0.1, grupo="Fixação",
          ajuda="Parafuso DIN 912. A guia sai com a largura do rasgo menos a folga do material dos dois lados."),
    Param("altura_guia", "Altura da guia", 1.2, min=0.8, max=3, passo=0.1, grupo="Fixação"),
]


def _medidas(v, ctx):
    gw = v["rasgo"] - 2 * ctx.material.folga
    p = parafuso(v["parafuso"])
    cab_d = p.cabeca_d + FOLGA_CABECA_D
    return gw, p, cab_d, v["profundidade"] / 2


def construir(v, ctx):
    w, d, h, kh = v["largura"], v["profundidade"], v["altura"], v["altura_guia"]
    gw, _, _, x_paraf = _medidas(v, ctx)

    corpo = Pos(0, -w / 2, kh) * Box(d, w, h, align=_MIN)
    corpo = fillet(corpo.edges().filter_by(Axis.Z).group_by(Axis.X)[-1], 1.5)
    borda_contato = corpo.edges().filter_by(Axis.Y).group_by(Axis.X)[0].group_by(Axis.Z)[0]
    corpo = chamfer(borda_contato, 0.8)

    guia = Pos(1.5, -gw / 2, 0) * Box(d - 3, gw, kh, align=_MIN)
    peca = corpo + guia
    peca -= Pos(x_paraf, 0, kh + h) * furo_cabeca(v["parafuso"], kh + h + 1)
    return peca


def checar(v, ctx, peca):
    w, d, h = v["largura"], v["profundidade"], v["altura"]
    gw, p, cab_d, x_paraf = _medidas(v, ctx)
    imp = ctx.impressora
    res = []

    parede = min(x_paraf - cab_d / 2, d - x_paraf - cab_d / 2, w / 2 - cab_d / 2)
    if parede < imp.parede_minima:
        res.append(erro(f"parede em volta da cabeça do parafuso com {num(parede, 1)} mm (mínimo {num(imp.parede_minima, 1)})."))
    elif parede < imp.parede_recomendada:
        res.append(aviso(f"parede em volta da cabeça com {num(parede, 1)} mm; o ideal é {num(imp.parede_recomendada, 1)} ou mais."))
    else:
        res.append(ok(f"parede em volta da cabeça: {num(parede, 1)} mm."))

    sob = h - profundidade_cabeca(v["parafuso"])
    if sob < 2:
        res.append(aviso(f"só {num(sob, 1)} mm de material sob a cabeça do parafuso; o ideal é 2 ou mais."))
    else:
        res.append(ok(f"{num(sob, 1)} mm de material sob a cabeça do parafuso."))

    if gw < 1.2:
        res.append(erro(f"guia com {num(gw, 2)} mm de largura: fina demais para imprimir."))
    else:
        res.append(ok(f"guia de {num(gw, 2)} mm para o rasgo de {num(v['rasgo'], 1)} mm "
                      f"(folga de {num(ctx.material.folga, 2)} mm por lado no {ctx.material.nome})."))
    return res


PECA = Peca(
    id="garra_deslizante",
    nome="Garra deslizante",
    projeto="Suporte THMS600",
    descricao="Prende o corpo do estágio na placa adaptadora; corre no rasgo da placa e trava com parafuso e porca.",
    parametros=PARAMETROS,
    construir=construir,
    checar=checar,
    notas_impressao="Imprima virada, com a face de cima na mesa: assim o corpo não fica suspenso em volta da guia. "
                    "4 paredes, 40 % gyroid.",
    orientacao_impressao=(180, 0, 0),
)
