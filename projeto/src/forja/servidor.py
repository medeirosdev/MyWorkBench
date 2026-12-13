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

from . import modelos, motor, registro
from .checagens import ORIENTACOES
from .exportar import FORMATOS, exportar, malha_web
from .ia.provedores import PROVEDORES
from .modelo import catalogo
from .peca import ErroParametro
from .perfis import IMPRESSORAS, MATERIAIS

WEB = Path(__file__).parent / "web"
_occt = threading.Lock()     # OpenCASCADE não é seguro entre threads

app = FastAPI(title="forja", docs_url="/api/docs")


class PedidoModelo(BaseModel):
    modelo: dict


class PedidoExportar(PedidoModelo):
    formato: str = "step"


class PedidoNovo(BaseModel):
    nome: str = "Modelo sem nome"
    peca: str | None = None          # começa com esta peça da biblioteca


class PedidoIA(BaseModel):
    pedido: str
    provedor: str = "claude"
    modelo: dict


class PedidoIAPeca(BaseModel):
    pedido: str
    provedor: str = "claude"
    peca_id: str | None = None
    valores: dict = {}


@app.get("/api/estado")
def estado():
    entradas, falhas = registro.listar()
    return {
        "pecas": [{"id": e.peca.id, "nome": e.peca.nome, "projeto": e.peca.projeto, "descricao": e.peca.descricao,
                   "origem": e.origem} for e in entradas],
        "falhas": falhas,
        "modelos": modelos.listar(),
        "operacoes": catalogo(),
        "materiais": [{"id": m.id, "nome": m.nome, "folga": m.folga, "nota": m.nota} for m in MATERIAIS.values()],
        "orientacoes": ["Automática", *ORIENTACOES],
        "impressora": IMPRESSORAS["generica"].__dict__,
        "formatos": [{"id": k, "nome": v[0], "descricao": v[1]} for k, v in FORMATOS.items()],
        "provedores": [{"id": p.id, "nome": p.nome, "disponivel": p.disponivel()} for p in PROVEDORES.values()],
    }


# ---------------------------------------------------------------- modelo
def _gerar(doc: dict) -> motor.ResultadoGerado:
    try:
        with _occt:
            return motor.gerar_modelo(doc)
    except ErroParametro as exc:
        raise HTTPException(422, str(exc)) from None
    except Exception as exc:
        raise HTTPException(500, f"O recálculo falhou: {type(exc).__name__}: {exc}") from None


@app.post("/api/modelo/gerar")
def gerar_modelo(p: PedidoModelo):
    r = _gerar(p.modelo)
    out = r.resumo()
    with _occt:
        out["malha"] = malha_web(r.solido) if r.solido is not None else None
    return out


@app.post("/api/modelo/exportar")
def exportar_modelo(p: PedidoExportar):
    if p.formato not in FORMATOS:
        raise HTTPException(422, f"Formato desconhecido: {p.formato}")
    r = _gerar(p.modelo)
    if r.solido is None:
        raise HTTPException(422, "O modelo está vazio.")
    nome = modelos._slug(r.modelo["nome"])
    solido = r.solido if p.formato == "step" else r.solido_impressao
    with _occt:
        arq = exportar(solido, p.formato, registro.RAIZ_PROJETO / "saida" / nome / f"{nome}.{p.formato}", nome)
    return FileResponse(arq, media_type=FORMATOS[p.formato][2], filename=arq.name)


@app.get("/api/modelos")
def listar_modelos():
    return modelos.listar()


@app.post("/api/modelos")
def novo_modelo(p: PedidoNovo):
    ops = []
    nome = p.nome
    if p.peca:
        try:
            peca = registro.obter(p.peca).peca
        except KeyError:
            raise HTTPException(404, f"Peça não encontrada: {p.peca}") from None
        ops = [{"id": "op1", "tipo": "peca", "nome": peca.nome, "params": {"peca": peca.id}}]
        nome = peca.nome
    mid = modelos.novo_id(nome)
    doc = {"nome": nome, "material": "PETG", "impressao": "Automática", "operacoes": ops}
    modelos.salvar(mid, doc)
    return {"id": mid, "modelo": doc}


@app.get("/api/modelos/{mid}")
def ler_modelo(mid: str):
    try:
        return modelos.ler(mid)
    except (OSError, ValueError):
        raise HTTPException(404, f"Modelo não encontrado: {mid}") from None


@app.put("/api/modelos/{mid}")
def salvar_modelo(mid: str, p: PedidoModelo):
    try:
        modelos.salvar(mid, p.modelo)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return {"ok": True}


@app.delete("/api/modelos/{mid}")
def apagar_modelo(mid: str):
    try:
        modelos.apagar(mid)
    except (OSError, ValueError):
        raise HTTPException(404, f"Modelo não encontrado: {mid}") from None
    return {"ok": True}


# ---------------------------------------------------------------- peças da biblioteca
@app.get("/api/pecas/{peca_id}")
def peca(peca_id: str):
    try:
        e = registro.obter(peca_id)
    except KeyError:
        raise HTTPException(404, f"Peça não encontrada: {peca_id}") from None
    return {**e.peca.como_dict(), "origem": e.origem}


# ---------------------------------------------------------------- IA
@app.post("/api/ia/modelo")
def ia_modelo(p: PedidoIA):
    from .ia.modelo_ia import executar
    if not p.pedido.strip():
        raise HTTPException(422, "Pedido vazio.")
    return executar(p.pedido.strip(), p.modelo, p.provedor, trava=_occt).como_dict()


@app.post("/api/ia/peca")
def ia_peca(p: PedidoIAPeca):
    """Cria uma peça paramétrica nova (código Python) para a biblioteca do usuário."""
    from .ia.laco import executar
    if not p.pedido.strip():
        raise HTTPException(422, "Pedido vazio.")
    return executar(p.pedido.strip(), p.provedor, p.peca_id, p.valores).como_dict()


@app.get("/")
def indice():
    return FileResponse(WEB / "index.html")


@app.get("/api/ping")
def ping():
    """Usado pelo lançador para saber se já há uma forja aberta."""
    return {"forja": True}


@app.get("/favicon.ico")
def favicon():
    return FileResponse(WEB / "icone.svg", media_type="image/svg+xml")


app.mount("/", StaticFiles(directory=WEB), name="web")
