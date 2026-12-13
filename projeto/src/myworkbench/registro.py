"""Registro de peças: as da biblioteca (myworkbench.pecas) e as do usuário (pasta pecas_usuario/).

Uma peça do usuário é um arquivo .py que define `PECA = Peca(...)`. Os arquivos
são recarregados quando mudam, então editar o arquivo (à mão ou pela IA) reflete
na hora.
"""
from __future__ import annotations

import importlib
import importlib.util
import os
import pkgutil
import sys
from dataclasses import dataclass
from pathlib import Path

from . import pecas as _pecas_pkg
from .locais import DADOS
from .peca import Peca

RAIZ_PROJETO = DADOS          # pasta de dados: projeto/ no código-fonte, ~/MyWorkBench no executável
PASTA_USUARIO = Path(os.environ.get("MYWORKBENCH_PECAS_USUARIO", RAIZ_PROJETO / "pecas_usuario"))


@dataclass
class Entrada:
    peca: Peca
    origem: str            # "biblioteca" | "usuario"
    arquivo: Path


_cache_usuario: dict[Path, tuple[float, Peca]] = {}


def carregar_arquivo(caminho: Path) -> Peca:
    """Importa um arquivo de peça e devolve o seu PECA."""
    caminho = Path(caminho).resolve()
    nome_mod = f"myworkbench_usuario_{caminho.stem}_{abs(hash(str(caminho))) % 10**8}"
    spec = importlib.util.spec_from_file_location(nome_mod, caminho)
    if spec is None or spec.loader is None:
        raise ImportError(f"Não consegui carregar {caminho}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome_mod] = mod
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.modules.pop(nome_mod, None)
    peca = getattr(mod, "PECA", None)
    if not isinstance(peca, Peca):
        raise ImportError(f"{caminho.name} não define PECA = Peca(...)")
    return peca


def _biblioteca() -> list[Entrada]:
    saida = []
    for info in pkgutil.iter_modules(_pecas_pkg.__path__):
        mod = importlib.import_module(f"{_pecas_pkg.__name__}.{info.name}")
        peca = getattr(mod, "PECA", None)
        if isinstance(peca, Peca):
            saida.append(Entrada(peca, "biblioteca", Path(mod.__file__)))
    return saida


def _usuario() -> tuple[list[Entrada], dict[str, str]]:
    saida, falhas = [], {}
    if not PASTA_USUARIO.is_dir():
        return saida, falhas
    for arq in sorted(PASTA_USUARIO.glob("*.py")):
        if arq.name.startswith("_"):
            continue
        mtime = arq.stat().st_mtime
        em_cache = _cache_usuario.get(arq)
        try:
            if em_cache and em_cache[0] == mtime:
                peca = em_cache[1]
            else:
                peca = carregar_arquivo(arq)
                _cache_usuario[arq] = (mtime, peca)
            saida.append(Entrada(peca, "usuario", arq))
        except Exception as exc:  # um arquivo quebrado não derruba os outros
            falhas[arq.name] = f"{type(exc).__name__}: {exc}"
    return saida, falhas


def listar() -> tuple[list[Entrada], dict[str, str]]:
    usuario, falhas = _usuario()
    return _biblioteca() + usuario, falhas


def obter(peca_id: str) -> Entrada:
    entradas, _ = listar()
    for e in entradas:
        if e.peca.id == peca_id:
            return e
    raise KeyError(peca_id)
