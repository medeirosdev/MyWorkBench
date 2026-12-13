"""Onde ficam os arquivos.

Rodando do código-fonte, os dados ficam na pasta `projeto/` (como sempre). No
executável, ficam em `~/MyWorkBench/` (modelos, peças em código, exportações), e a
configuração da janela vai para a pasta de configuração do sistema.
`MYWORKBENCH_DADOS` troca a pasta de dados nos dois casos.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

CONGELADO = bool(getattr(sys, "frozen", False))      # executável do PyInstaller
PACOTE = Path(__file__).resolve().parent


def _dados_padrao() -> Path:
    if CONGELADO:
        return Path.home() / "MyWorkBench"
    return PACOTE.parents[1]                          # projeto/


DADOS = Path(os.environ.get("MYWORKBENCH_DADOS") or _dados_padrao())


def configuracao() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "myworkbench"


def recursos() -> Path:
    """Arquivos que vão junto com o programa (ícone, exemplos)."""
    if CONGELADO:
        return Path(getattr(sys, "_MEIPASS", PACOTE.parent))
    return PACOTE.parents[1]


ANTIGO = Path.home() / "forja"        # o programa se chamava forja até dezembro de 2026


def _migrar_nome_antigo() -> None:
    """Leva ~/forja para ~/MyWorkBench e ajusta os imports das peças em código (forja.* → myworkbench.*)."""
    if not CONGELADO or os.environ.get("MYWORKBENCH_DADOS") or DADOS.exists() or not ANTIGO.is_dir():
        return
    ANTIGO.rename(DADOS)
    for arq in (DADOS / "pecas_usuario").glob("*.py"):
        texto = arq.read_text(encoding="utf-8")
        novo = re.sub(r"\bfrom forja\b", "from myworkbench", re.sub(r"\bimport forja\b", "import myworkbench", texto))
        if novo != texto:
            arq.write_text(novo, encoding="utf-8")


def preparar_dados() -> None:
    """Na primeira execução do executável, cria ~/MyWorkBench com os exemplos (ou traz os dados de ~/forja)."""
    _migrar_nome_antigo()
    if not CONGELADO or (DADOS / "modelos").exists():
        return
    exemplos = recursos() / "exemplos"
    for sub in ("modelos", "pecas_usuario"):
        destino = DADOS / sub
        destino.mkdir(parents=True, exist_ok=True)
        for arq in (exemplos / sub).glob("*"):
            if arq.is_file() and not (destino / arq.name).exists():
                shutil.copy2(arq, destino / arq.name)


# Atalhos do menu não herdam o PATH do terminal: procura também onde os CLIs costumam ficar.
_PASTAS_EXTRA = [Path.home() / ".local" / "bin", Path.home() / ".claude" / "local", Path.home() / ".npm-global" / "bin",
                 Path.home() / ".bun" / "bin", Path("/usr/local/bin"), Path("/opt/homebrew/bin"),
                 Path(os.environ.get("APPDATA", "")) / "npm"]


def localizar(executavel: str) -> str | None:
    achado = shutil.which(executavel)
    if achado:
        return achado
    caminho = os.pathsep.join(str(p) for p in _PASTAS_EXTRA if p.is_dir())
    return shutil.which(executavel, path=caminho) if caminho else None
