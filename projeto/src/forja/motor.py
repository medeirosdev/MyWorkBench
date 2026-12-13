"""Gera uma peça: valida parâmetros, constrói o sólido, roda as checagens e mede."""
from __future__ import annotations

from dataclasses import dataclass, field

from build123d import Pos, Rot

from .checagens import checar_geral, dimensoes
from .peca import Checagem, Peca, erro
from .perfis import Contexto


@dataclass
class Resultado:
    peca: Peca
    valores: dict
    ctx: Contexto
    solido: object
    solido_impressao: object
    checagens: list[Checagem] = field(default_factory=list)

    @property
    def dimensoes(self) -> tuple[float, float, float]:
        return dimensoes(self.solido)

    @property
    def volume_cm3(self) -> float:
        return self.solido.volume / 1000.0

    @property
    def massa_g(self) -> float:
        return self.volume_cm3 * self.ctx.material.densidade

    @property
    def erros(self) -> list[Checagem]:
        return [c for c in self.checagens if c.nivel == "erro"]

    def resumo(self) -> dict:
        x, y, z = self.dimensoes
        return {
            "peca": self.peca.id, "valores": self.valores, "material": self.ctx.material.id,
            "dimensoes": [round(x, 2), round(y, 2), round(z, 2)],
            "volume_cm3": round(self.volume_cm3, 3), "massa_g": round(self.massa_g, 2),
            "checagens": [c.como_dict() for c in self.checagens],
        }


def gerar(peca: Peca, valores: dict | None = None, material: str | None = None,
          impressora: str | None = None) -> Resultado:
    ctx = Contexto.de(material, impressora)
    v = peca.valores(valores)
    solido = peca.construir(v, ctx)
    if hasattr(solido, "part"):            # aceita um BuildPart (modo builder)
        solido = solido.part
    if solido is None or not hasattr(solido, "volume"):
        raise TypeError(f"construir() de {peca.id} não devolveu um sólido build123d.")
    impressao = na_mesa(solido, peca.orientacao_impressao)
    checks = checar_geral(impressao, ctx)
    if peca.checar:
        try:
            checks = list(peca.checar(v, ctx, solido)) + checks
        except Exception as exc:
            checks.insert(0, erro(f"a checagem da peça falhou: {type(exc).__name__}: {exc}"))
    return Resultado(peca, v, ctx, solido, impressao, checks)


def na_mesa(solido, rotacao=(0.0, 0.0, 0.0)):
    """Gira para a orientação de impressão e apoia em z = 0, centrado em x/y."""
    if any(rotacao):
        solido = Rot(*rotacao) * solido
    bb = solido.bounding_box()
    return Pos(-bb.center().X, -bb.center().Y, -bb.min.Z) * solido


# ---------------------------------------------------------------- modelos (histórico de operações)
@dataclass
class ResultadoGerado:
    modelo: dict
    solido: object | None
    solido_impressao: object | None
    orientacao: str
    erros: dict
    esquemas: dict
    checagens: list[Checagem]
    ctx: Contexto

    def resumo(self) -> dict:
        out = {"modelo": self.modelo, "erros": self.erros, "esquemas": self.esquemas, "orientacao": self.orientacao,
               "checagens": [c.como_dict() for c in self.checagens], "material": self.ctx.material.id}
        if self.solido is not None:
            x, y, z = dimensoes(self.solido)
            vol = self.solido.volume / 1000.0
            out.update(dimensoes=[round(x, 2), round(y, 2), round(z, 2)], volume_cm3=round(vol, 3),
                       massa_g=round(vol * self.ctx.material.densidade, 2))
        return out


def gerar_modelo(modelo_doc: dict) -> ResultadoGerado:
    from .checagens import ORIENTACOES, melhor_orientacao
    from .modelo import construir

    r = construir(modelo_doc)
    m = r.modelo
    ctx = Contexto.de(m["material"])
    if r.solido is None:
        return ResultadoGerado(m, None, None, "", r.erros, r.esquemas, [], ctx)
    if m["impressao"] in ORIENTACOES:
        nome, rot = m["impressao"], ORIENTACOES[m["impressao"]]
    else:
        nome, rot = melhor_orientacao(r.solido)
    impressao = na_mesa(r.solido, rot)
    checks = checar_geral(impressao, ctx)
    return ResultadoGerado(m, r.solido, impressao, nome, r.erros, r.esquemas, checks, ctx)
