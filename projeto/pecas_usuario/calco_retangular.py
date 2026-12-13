"""Calço retangular paramétrico com dois furos passantes alinhados no eixo X.

A peça fica centrada em X e Y e apoiada em z = 0, pronta para impressão plana sem suportes.
"""
from build123d import Align, Box

from myworkbench.biblioteca import arredondar_verticais, em, furo_passante, parafuso
from myworkbench.peca import Param, Peca, aviso, erro, num, ok

_CENTRO_BASE = (Align.CENTER, Align.CENTER, Align.MIN)

PARAMETROS = [
    Param("comprimento", "Comprimento", 40, min=15, max=150),
    Param("largura", "Largura", 20, min=8, max=100),
    Param("espessura", "Espessura", 3.0, min=0.6, max=20, passo=0.2),
    Param("raio_canto", "Raio dos cantos", 0.0, min=0, max=8, passo=0.5,
          ajuda="Deixe em 0 mm para cantos vivos retangulares."),
    Param("entre_centros", "Distância entre furos", 30, min=8, max=130, grupo="Fixação"),
    Param("parafuso", "Parafuso", "M3", opcoes=["M2", "M2.5", "M3", "M4", "M5", "M6"],
          unidade="", grupo="Fixação"),
]


def construir(v, ctx):
    comp = v["comprimento"]
    larg = v["largura"]
    esp = v["espessura"]
    entre = v["entre_centros"]
    rosca = v["parafuso"]
    raio = v["raio_canto"]

    peca = Box(comp, larg, esp, align=_CENTRO_BASE)
    if 0 < raio < min(comp, larg) / 2 - 0.05:
        peca = arredondar_verticais(peca, raio)

    posicoes = [(-entre / 2, 0.0), (entre / 2, 0.0)]
    ferramenta = furo_passante(rosca, esp + 1.0)
    for furo in em(posicoes, esp, ferramenta):
        peca -= furo

    return peca


def checar(v, ctx, peca):
    comp = v["comprimento"]
    larg = v["largura"]
    esp = v["espessura"]
    entre = v["entre_centros"]
    raio = v["raio_canto"]
    p = parafuso(v["parafuso"])
    d_furo = p.passante
    imp = ctx.impressora
    res = []

    parede_x = (comp - entre) / 2 - d_furo / 2
    if parede_x <= 0:
        res.append(erro(
            f"os furos saem pelas extremidades: entre centros de {num(entre, 1)} mm "
            f"é grande demais para comprimento de {num(comp, 1)} mm."
        ))
    elif parede_x < imp.parede_minima:
        res.append(erro(
            f"parede nas extremidades com {num(parede_x, 1)} mm "
            f"(mínimo {num(imp.parede_minima, 1)} mm)."
        ))
    elif parede_x < imp.parede_recomendada:
        res.append(aviso(
            f"parede nas extremidades com {num(parede_x, 1)} mm; "
            f"o ideal é {num(imp.parede_recomendada, 1)} mm ou mais."
        ))
    else:
        res.append(ok(f"parede nas extremidades: {num(parede_x, 1)} mm."))

    parede_y = (larg - d_furo) / 2
    if parede_y <= 0:
        res.append(erro(
            f"os furos ultrapassam a largura de {num(larg, 1)} mm "
            f"(furo de {num(d_furo, 1)} mm)."
        ))
    elif parede_y < imp.parede_minima:
        res.append(erro(
            f"parede lateral com {num(parede_y, 1)} mm "
            f"(mínimo {num(imp.parede_minima, 1)} mm)."
        ))
    elif parede_y < imp.parede_recomendada:
        res.append(aviso(
            f"parede lateral com {num(parede_y, 1)} mm; "
            f"o ideal é {num(imp.parede_recomendada, 1)} mm ou mais."
        ))
    else:
        res.append(ok(f"parede lateral: {num(parede_y, 1)} mm."))

    entre_furos = entre - d_furo
    if entre_furos <= 0:
        res.append(erro(
            f"os dois furos se sobrepõem (entre centros de {num(entre, 1)} mm "
            f"para furos de {num(d_furo, 1)} mm)."
        ))
    elif entre_furos < imp.parede_minima:
        res.append(erro(
            f"material entre os furos com {num(entre_furos, 1)} mm "
            f"(mínimo {num(imp.parede_minima, 1)} mm)."
        ))
    elif entre_furos < imp.parede_recomendada:
        res.append(aviso(
            f"material entre os furos com {num(entre_furos, 1)} mm; "
            f"o ideal é {num(imp.parede_recomendada, 1)} mm ou mais."
        ))
    else:
        res.append(ok(f"material entre os furos: {num(entre_furos, 1)} mm."))

    borda_min = min((comp - entre) / 2, larg / 2)
    if borda_min < p.cabeca_d / 2:
        res.append(aviso(
            f"a cabeça do parafuso {v['parafuso']} (Ø {num(p.cabeca_d, 1)} mm) "
            f"ultrapassa a borda do calço."
        ))
    else:
        res.append(ok(
            f"apoio completo para a cabeça do parafuso {v['parafuso']} "
            f"(Ø {num(p.cabeca_d, 1)} mm)."
        ))

    if esp < 0.8:
        res.append(aviso(
            f"espessura de {num(esp, 1)} mm é muito fina; poucas camadas podem empenar."
        ))
    else:
        res.append(ok(f"espessura do calço: {num(esp, 1)} mm."))

    if raio >= min(comp, larg) / 2 - 0.05:
        res.append(erro(
            f"raio dos cantos ({num(raio, 1)} mm) deve ser menor que metade da menor dimensão "
            f"({num(min(comp, larg) / 2, 1)} mm)."
        ))

    return res


PECA = Peca(
    id="calco_retangular",
    nome="Calço retangular",
    projeto="Geral",
    descricao="Calço retangular plano com dois furos passantes simétricos para ajuste de altura ou espaçamento.",
    parametros=PARAMETROS,
    construir=construir,
    checar=checar,
    notas_impressao="Imprima deitado na mesa, sem suportes. Use 100 % de preenchimento "
                    "(ou 4 paredes com camadas sólidas) para resistir à compressão dos parafusos.",
    orientacao_impressao=(0, 0, 0),
)
