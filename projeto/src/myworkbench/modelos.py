"""Modelos salvos em disco: <dados>/modelos/<id>.json (ver locais.py)."""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import time
import unicodedata
from pathlib import Path

from .registro import RAIZ_PROJETO

PASTA = Path(os.environ.get("MYWORKBENCH_MODELOS", RAIZ_PROJETO / "modelos"))


def _slug(nome: str) -> str:
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:40] or "modelo"


def _caminho(mid: str) -> Path:
    if not re.fullmatch(r"[a-z0-9_]{1,60}", mid):
        raise ValueError(f"id de modelo inválido: {mid}")
    return PASTA / f"{mid}.json"


def novo_id(nome: str) -> str:
    base, n = _slug(nome), 1
    mid = base
    while _caminho(mid).exists():
        n += 1
        mid = f"{base}_{n}"
    return mid


def listar() -> list[dict]:
    if not PASTA.is_dir():
        return []
    itens = []
    for arq in PASTA.glob("*.json"):
        try:
            doc = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        mini = arq.with_suffix(".webp")
        itens.append({"id": arq.stem, "nome": doc.get("nome", arq.stem), "alterado": arq.stat().st_mtime,
                      "operacoes": len(doc.get("operacoes", [])),
                      "miniatura": int(mini.stat().st_mtime) if mini.exists() else None})
    return sorted(itens, key=lambda i: -i["alterado"])


def ler(mid: str) -> dict:
    return json.loads(_caminho(mid).read_text(encoding="utf-8"))


def salvar(mid: str, doc: dict) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    tmp = _caminho(mid).with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(_caminho(mid))


def apagar(mid: str) -> None:
    """Move para modelos/.lixeira/ em vez de apagar de vez."""
    origem = _caminho(mid)
    lixo = PASTA / ".lixeira"
    lixo.mkdir(parents=True, exist_ok=True)
    marca = int(time.time())
    origem.replace(lixo / f"{mid}_{marca}.json")
    mini = origem.with_suffix(".webp")
    if mini.exists():
        mini.replace(lixo / f"{mid}_{marca}.webp")


def duplicar(mid: str) -> str:
    doc = ler(mid)
    doc["nome"] = f"{doc.get('nome') or 'Modelo'} (cópia)"
    novo = novo_id(doc["nome"])
    salvar(novo, doc)
    mini = _caminho(mid).with_suffix(".webp")
    if mini.exists():
        shutil.copy2(mini, _caminho(novo).with_suffix(".webp"))
    return novo


MINIATURA_MAX = 400_000


def salvar_miniatura(mid: str, imagem_data_url: str) -> None:
    cabeca, _, dados = imagem_data_url.partition(",")
    if not cabeca.startswith("data:image/") or ";base64" not in cabeca:
        raise ValueError("miniatura inválida")
    bruto = base64.b64decode(dados, validate=True)
    if len(bruto) > MINIATURA_MAX:
        raise ValueError("miniatura grande demais")
    if not _caminho(mid).exists():
        raise FileNotFoundError(mid)
    _caminho(mid).with_suffix(".webp").write_bytes(bruto)


def miniatura(mid: str) -> Path:
    return _caminho(mid).with_suffix(".webp")


# ---------------------------------------------------------------- arquivos importados (STEP)
ARQUIVOS = PASTA.parent / "arquivos"
EXTENSOES_IMPORTAVEIS = (".step", ".stp")
ARQUIVO_MAX = 200 * 1024 * 1024


def nome_arquivo(original: str) -> str:
    base, _, ext = original.rpartition(".")
    ext = "." + ext.lower()
    if ext not in EXTENSOES_IMPORTAVEIS:
        raise ValueError("só arquivos STEP (.step, .stp) podem ser importados.")
    return f"{_slug(base or 'peca')}{'.step' if ext == '.stp' else ext}"


def salvar_arquivo(original: str, conteudo: bytes) -> str:
    if len(conteudo) > ARQUIVO_MAX:
        raise ValueError("arquivo grande demais (máx. 200 MB).")
    if b"ISO-10303-21" not in conteudo[:4096]:
        raise ValueError("isto não parece um arquivo STEP (falta o cabeçalho ISO-10303-21).")
    nome = nome_arquivo(original)
    ARQUIVOS.mkdir(parents=True, exist_ok=True)
    destino = ARQUIVOS / nome
    base, ext = destino.stem[:56], destino.suffix
    n = 2
    while destino.exists() and destino.read_bytes() != conteudo:     # mesmo nome, conteúdo diferente
        destino = ARQUIVOS / f"{base}_{n}{ext}"
        n += 1
    destino.write_bytes(conteudo)
    return destino.name


def listar_arquivos() -> list[str]:
    if not ARQUIVOS.is_dir():
        return []
    return sorted(a.name for a in ARQUIVOS.iterdir() if a.suffix.lower() in EXTENSOES_IMPORTAVEIS)


def caminho_arquivo(nome: str) -> Path:
    if not re.fullmatch(r"[a-z0-9_]{1,60}\.(step|stp)", nome or ""):
        raise ValueError(f"nome de arquivo inválido: {nome!r}")
    return ARQUIVOS / nome
