"""Servidor local da interface: API JSON + arquivos estáticos (myworkbench/web/).

    myworkbench servidor            # http://127.0.0.1:8600

Só escuta em 127.0.0.1 por padrão: o servidor executa código de peças do
usuário (inclusive as geradas pela IA), então não deve ficar exposto na rede.
"""
from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import modelos, motor, registro
from .checagens import ORIENTACOES
from .exportar import FORMATOS, NO_LUGAR, exportar, malha_web
from .ia.provedores import PROVEDORES
from .modelo import catalogo
from .peca import ErroParametro
from .perfis import IMPRESSORAS, MATERIAIS

WEB = Path(__file__).parent / "web"
_occt = threading.Lock()     # OpenCASCADE não é seguro entre threads

app = FastAPI(title="MyWorkBench", docs_url="/api/docs")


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
    anexos: list[str] = []          # nomes devolvidos por PUT /api/anexos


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
        "formatos": [{"id": k, "nome": v[0], "descricao": v[1], "grupo": v[3]} for k, v in FORMATOS.items()],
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
    solido = r.solido if p.formato in NO_LUGAR else r.solido_impressao
    with _occt:
        arq = exportar(solido, p.formato, registro.RAIZ_PROJETO / "saida" / nome / f"{nome}.{p.formato}", nome,
                       r.modelo["nome"])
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
class PedidoMiniatura(BaseModel):
    imagem: str


@app.put("/api/modelos/{mid}/miniatura")
def salvar_miniatura(mid: str, p: PedidoMiniatura):
    try:
        modelos.salvar_miniatura(mid, p.imagem)
    except FileNotFoundError:
        raise HTTPException(404, "Modelo não encontrado.") from None
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from None
    return {"ok": True}


@app.get("/api/modelos/{mid}/miniatura")
def ler_miniatura(mid: str):
    try:
        arq = modelos.miniatura(mid)
    except ValueError:
        raise HTTPException(404) from None
    if not arq.exists():
        raise HTTPException(404)
    return FileResponse(arq, media_type="image/webp", headers={"Cache-Control": "no-cache"})


@app.post("/api/modelos/{mid}/duplicar")
def duplicar_modelo(mid: str):
    try:
        return {"id": modelos.duplicar(mid)}
    except (OSError, ValueError):
        raise HTTPException(404, "Modelo não encontrado.") from None


@app.get("/api/arquivos")
def listar_arquivos():
    return modelos.listar_arquivos()


@app.put("/api/arquivos")
async def enviar_arquivo(nome: str, request: Request):
    """Recebe um STEP (corpo cru) para a operação Importar. Devolve o nome guardado."""
    corpo = await request.body()
    try:
        return {"nome": modelos.salvar_arquivo(nome, corpo)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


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
    from .ia import anexos
    if not p.pedido.strip():
        raise HTTPException(422, "Pedido vazio.")
    try:
        arquivos = [anexos.caminho_salvo(n) for n in p.anexos]
    except anexos.ErroAnexo as exc:
        raise HTTPException(422, str(exc)) from None
    arquivos += [c for c in anexos.caminhos_no_pedido(p.pedido) if c not in arquivos]   # "replique /home/eu/x.pdf"
    return executar(p.pedido.strip(), p.modelo, p.provedor, trava=_occt, anexos=arquivos).como_dict()


@app.put("/api/anexos")
async def enviar_anexo(nome: str, request: Request):
    """Documento de referência para a IA (PDF, imagem, Word...), corpo cru. Devolve o nome guardado."""
    from .ia import anexos
    corpo = await request.body()
    try:
        return {"nome": anexos.salvar(nome, corpo), "original": nome}
    except anexos.ErroAnexo as exc:
        raise HTTPException(422, str(exc)) from None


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
    """Usado pelo lançador para saber se já há um MyWorkBench aberto."""
    return {"myworkbench": True}


@app.get("/favicon.ico")
def favicon():
    return FileResponse(WEB / "icone.svg", media_type="image/svg+xml")


app.mount("/", StaticFiles(directory=WEB), name="web")
