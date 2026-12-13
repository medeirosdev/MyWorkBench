"""Perfis de material e de impressora.

Ainda não sabemos qual impressora será usada, então o padrão é um perfil
genérico (mesa 220 × 220 × 250 mm, bico 0,4 mm), que cobre a maioria das
impressoras FDM de mesa. Ajuste aqui quando souber a impressora real.

Folgas são por lado, para encaixes deslizantes, e são valores típicos de FDM:
calibre com um corpo de prova antes de confiar nelas.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Material:
    id: str
    nome: str
    densidade: float        # g/cm³
    folga: float            # mm por lado, encaixe deslizante
    nota: str = ""


@dataclass(frozen=True)
class Impressora:
    id: str
    nome: str
    mesa: tuple[float, float, float]   # x, y, z em mm
    bico: float = 0.4

    @property
    def parede_minima(self) -> float:
        """Duas linhas de extrusão."""
        return 2 * self.bico

    @property
    def parede_recomendada(self) -> float:
        """Quatro linhas de extrusão."""
        return 4 * self.bico


MATERIAIS: dict[str, Material] = {
    "PETG": Material("PETG", "PETG", 1.27, 0.20, "Bom para suportes de laboratório; resiste a álcool."),
    "PLA": Material("PLA", "PLA", 1.24, 0.15, "Rígido e preciso; amolece perto de 55 °C."),
    "ASA": Material("ASA", "ASA", 1.07, 0.25, "Resiste a calor e UV; encolhe mais."),
}

IMPRESSORAS: dict[str, Impressora] = {
    "generica": Impressora("generica", "Perfil genérico", (220, 220, 250), 0.4),
}


@dataclass(frozen=True)
class Contexto:
    material: Material = MATERIAIS["PETG"]
    impressora: Impressora = IMPRESSORAS["generica"]

    @classmethod
    def de(cls, material: str | None = None, impressora: str | None = None) -> "Contexto":
        m = MATERIAIS.get(material or "PETG")
        i = IMPRESSORAS.get(impressora or "generica")
        if m is None:
            raise ValueError(f"Material desconhecido: {material}")
        if i is None:
            raise ValueError(f"Impressora desconhecida: {impressora}")
        return cls(m, i)
