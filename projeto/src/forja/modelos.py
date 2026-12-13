"""Modelos salvos em disco: <dados>/modelos/<id>.json (ver locais.py)."""
from __future__ import annotations

import json
import os
import re
import time
import unicodedata
from pathlib import Path

from .registro import RAIZ_PROJETO

PASTA = Path(os.environ.get("FORJA_MODELOS", RAIZ_PROJETO / "modelos"))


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
        itens.append({"id": arq.stem, "nome": doc.get("nome", arq.stem), "alterado": arq.stat().st_mtime,
                      "operacoes": len(doc.get("operacoes", []))})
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
    origem.replace(lixo / f"{mid}_{int(time.time())}.json")
