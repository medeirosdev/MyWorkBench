"""Servidor local da interface: API JSON + arquivos estáticos (forja/web/).

    forja servidor            # http://127.0.0.1:8600

Só escuta em 127.0.0.1 por padrão: o servidor executa código de peças do
usuário (inclusive as geradas pela IA), então não deve ficar exposto na rede.
"""
from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import motor, registro
from .exportar import FORMATOS, exportar, malha_web
from .ia.provedores import PROVEDORES
from .peca import ErroParametro
from .perfis import IMPRESSORAS, MATERIAIS

WEB = Path(__file__).parent / "web"
_occt = threading.Lock()     # OpenCASCADE não é seguro entre threads

app = FastAPI(title="forja", docs_url="/api/docs")


class Pedido(BaseModel):
    valores: dict = {}
    material: str = "PETG"


class PedidoExportar(Pedido):
    formato: str = "step"


class PedidoIA(BaseModel):
    pedido: str
    provedor: str = "claude"
    peca_id: str | None = None
    valores: dict = {}


def _entrada(peca_id: str):
    try:
        return registro.obter(peca_id)
    except KeyError:
        raise HTTPException(404, f"Peça não encontrada: {peca_id}") from None


def _gerar(peca_id: str, p: Pedido):
    e = _entrada(peca_id)
    try:
        with _occt:
            return e, motor.gerar(e.peca, p.valores, p.material)
    except ErroParametro as exc:
        raise HTTPException(422, str(exc)) from None
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, f"A construção falhou: {type(exc).__name__}: {exc}") from None


@app.get("/api/estado")
def estado():
    entradas, falhas = registro.listar()
    return {
        "pecas": [{"id": e.peca.id, "nome": e.peca.nome, "projeto": e.peca.projeto, "descricao": e.peca.descricao,
                   "origem": e.origem} for e in entradas],
        "falhas": falhas,
        "materiais": [{"id": m.id, "nome": m.nome, "folga": m.folga, "nota": m.nota} for m in MATERIAIS.values()],
        "impressora": IMPRESSORAS["generica"].__dict__,
        "formatos": [{"id": k, "nome": v[0], "descricao": v[1]} for k, v in FORMATOS.items()],
        "provedores": [{"id": p.id, "nome": p.nome, "disponivel": p.disponivel()} for p in PROVEDORES.values()],
    }


@app.get("/api/pecas/{peca_id}")
def peca(peca_id: str):
    e = _entrada(peca_id)
    return {**e.peca.como_dict(), "origem": e.origem}


@app.post("/api/pecas/{peca_id}/gerar")
def gerar(peca_id: str, p: Pedido):
    _, r = _gerar(peca_id, p)
    with _occt:
        malha = malha_web(r.solido)
    return {**r.resumo(), "malha": malha}


@app.post("/api/pecas/{peca_id}/exportar")
def exportar_peca(peca_id: str, p: PedidoExportar):
    if p.formato not in FORMATOS:
        raise HTTPException(422, f"Formato desconhecido: {p.formato}")
    e, r = _gerar(peca_id, p)
    pasta = registro.RAIZ_PROJETO / "saida" / e.peca.id
    solido = r.solido if p.formato == "step" else r.solido_impressao
    with _occt:
        arq = exportar(solido, p.formato, pasta / f"{e.peca.id}.{p.formato}", e.peca.id)
    return FileResponse(arq, media_type=FORMATOS[p.formato][2], filename=arq.name)


@app.post("/api/ia")
def ia(p: PedidoIA):
    from .ia.laco import executar
    if not p.pedido.strip():
        raise HTTPException(422, "Pedido vazio.")
    return executar(p.pedido.strip(), p.provedor, p.peca_id, p.valores).como_dict()


@app.get("/")
def indice():
    return FileResponse(WEB / "index.html")


@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)


app.mount("/", StaticFiles(directory=WEB), name="web")
