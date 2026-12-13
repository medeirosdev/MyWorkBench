"""Peça paramétrica: parâmetros declarados, construção e checagens próprias.

Uma peça é um objeto `Peca` exposto num módulo com o nome `PECA`:

    PECA = Peca(
        id="garra_deslizante",
        nome="Garra deslizante",
        descricao="...",
        parametros=[Param("largura", "Largura", 24, min=16, max=40), ...],
        construir=construir,          # (valores, ctx) -> build123d.Part
        checar=checar,                # opcional: (valores, ctx, part) -> list[Checagem]
    )
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from .perfis import Contexto

Nivel = Literal["ok", "aviso", "erro"]


class ErroParametro(ValueError):
    """Valor de parâmetro fora do permitido."""


@dataclass
class Param:
    """Um parâmetro da peça. O painel da interface é gerado a partir disto."""

    id: str
    rotulo: str
    padrao: Any
    min: float | None = None
    max: float | None = None
    passo: float = 1
    unidade: str = "mm"
    opcoes: list[str] | None = None
    grupo: str = "Dimensões"
    ajuda: str = ""

    @property
    def tipo(self) -> str:
        if self.opcoes:
            return "escolha"
        if isinstance(self.padrao, bool):
            return "booleano"
        if isinstance(self.padrao, str):
            return "texto"
        return "numero"

    def validar(self, valor: Any) -> Any:
        if valor is None:
            return self.padrao
        if self.tipo == "escolha":
            if valor not in self.opcoes:
                raise ErroParametro(f"{self.rotulo}: '{valor}' não é uma opção ({', '.join(self.opcoes)}).")
            return valor
        if self.tipo == "booleano":
            return valor if isinstance(valor, bool) else str(valor).lower() in ("true", "1", "sim")
        if self.tipo == "texto":
            return str(valor)[:200]
        try:
            v = float(valor)
        except (TypeError, ValueError):
            raise ErroParametro(f"{self.rotulo}: '{valor}' não é um número.") from None
        if self.min is not None and v < self.min:
            raise ErroParametro(f"{self.rotulo}: {v:g} {self.unidade} é menor que o mínimo ({self.min:g}).")
        if self.max is not None and v > self.max:
            raise ErroParametro(f"{self.rotulo}: {v:g} {self.unidade} é maior que o máximo ({self.max:g}).")
        return int(v) if isinstance(self.padrao, int) and v.is_integer() else v

    def como_dict(self) -> dict:
        return {
            "id": self.id, "rotulo": self.rotulo, "tipo": self.tipo, "padrao": self.padrao,
            "min": self.min, "max": self.max, "passo": self.passo, "unidade": self.unidade,
            "opcoes": self.opcoes, "grupo": self.grupo, "ajuda": self.ajuda,
        }


@dataclass
class Checagem:
    nivel: Nivel
    texto: str

    def como_dict(self) -> dict:
        return {"nivel": self.nivel, "texto": self.texto}


def num(x: float, casas: int = 1) -> str:
    """Número com vírgula decimal: num(3.25) -> '3,2'."""
    return f"{x:.{casas}f}".replace(".", ",")


def ok(texto: str) -> Checagem:
    return Checagem("ok", texto)


def aviso(texto: str) -> Checagem:
    return Checagem("aviso", texto)


def erro(texto: str) -> Checagem:
    return Checagem("erro", texto)


@dataclass
class Peca:
    id: str
    nome: str
    construir: Callable[[dict, Contexto], Any]
    parametros: list[Param] = field(default_factory=list)
    descricao: str = ""
    projeto: str = ""
    checar: Callable[[dict, Contexto, Any], list[Checagem]] | None = None
    notas_impressao: str = ""
    orientacao_impressao: tuple[float, float, float] = (0.0, 0.0, 0.0)   # rotação em graus (x, y, z)

    def valores(self, entrada: dict | None = None) -> dict:
        """Completa com os padrões e valida. Chaves desconhecidas são erro."""
        entrada = dict(entrada or {})
        conhecidos = {p.id for p in self.parametros}
        sobra = set(entrada) - conhecidos
        if sobra:
            raise ErroParametro(f"Parâmetro desconhecido: {', '.join(sorted(sobra))}.")
        return {p.id: p.validar(entrada.get(p.id)) for p in self.parametros}

    def como_dict(self) -> dict:
        return {
            "id": self.id, "nome": self.nome, "descricao": self.descricao, "projeto": self.projeto,
            "parametros": [p.como_dict() for p in self.parametros], "notas_impressao": self.notas_impressao,
        }
