"""Linha de comando do MyWorkBench.

    myworkbench listar
    myworkbench build garra_deslizante --param largura=28 --material PETG --formatos step,3mf
    myworkbench check pecas_usuario/minha_peca.py --json
    myworkbench ia "suporte de poste de 1/2 pol com parafuso M6" --provedor claude
    myworkbench servidor
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import motor, registro
from .exportar import FORMATOS, NO_LUGAR, exportar
from .registro import RAIZ_PROJETO


def _peca(alvo: str):
    if alvo.endswith(".py") or Path(alvo).exists():
        return registro.carregar_arquivo(Path(alvo))
    return registro.obter(alvo).peca


def _params(itens: list[str]) -> dict:
    out = {}
    for item in itens or []:
        k, _, v = item.partition("=")
        if v.lower() in ("true", "false"):
            out[k] = v.lower() == "true"
        else:
            try:
                out[k] = float(v)
            except ValueError:
                out[k] = v
    return out


def cmd_listar(a):
    entradas, falhas = registro.listar()
    for e in entradas:
        print(f"{e.peca.id:28} {e.origem:10} {e.peca.nome}")
    for arq, msg in falhas.items():
        print(f"{arq:28} {'FALHOU':10} {msg}", file=sys.stderr)


def cmd_check(a):
    r = motor.gerar(_peca(a.alvo), _params(a.param), a.material)
    if a.json:
        print(json.dumps(r.resumo(), ensure_ascii=False))
        return
    x, y, z = r.dimensoes
    print(f"{r.peca.nome}: {x:.1f} × {y:.1f} × {z:.1f} mm, {r.volume_cm3:.2f} cm³, {r.massa_g:.1f} g ({r.ctx.material.id})")
    for c in r.checagens:
        print(f"  [{c.nivel:5}] {c.texto}")
    sys.exit(1 if r.erros else 0)


def cmd_build(a):
    peca = _peca(a.alvo)
    r = motor.gerar(peca, _params(a.param), a.material)
    pasta = Path(a.saida or RAIZ_PROJETO / "saida" / peca.id)
    for fmt in a.formatos.split(","):
        solido = r.solido if fmt in NO_LUGAR else r.solido_impressao
        print(exportar(solido, fmt, pasta / f"{peca.id}.{fmt}", peca.id, peca.nome))
    for c in r.checagens:
        if c.nivel != "ok":
            print(f"  [{c.nivel}] {c.texto}")


def cmd_ia(a):
    from .ia.laco import executar
    r = executar(a.pedido, a.provedor, a.peca, max_tentativas=a.tentativas)
    print(json.dumps(r.como_dict(), ensure_ascii=False, indent=2))
    sys.exit(0 if r.ok else 1)


def cmd_servidor(a):
    from .locais import preparar_dados
    preparar_dados()
    import uvicorn
    uvicorn.run("myworkbench.servidor:app", host=a.host, port=a.porta, reload=False)


def cmd_janela(a):
    from .janela import abrir
    abrir()


def cmd_atalho(a):
    from .janela import instalar_atalho
    print(f"Atalho criado: {instalar_atalho()}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="myworkbench", description="Peças 3D paramétricas: STEP, 3MF, STL. "
                                "Sem comando, abre o programa numa janela.")
    sub = p.add_subparsers(dest="cmd")

    s = sub.add_parser("janela", help="abre o programa (o mesmo que rodar sem comando)")
    s.set_defaults(f=cmd_janela)

    s = sub.add_parser("atalho", help="põe o MyWorkBench no menu de aplicativos (Linux)")
    s.set_defaults(f=cmd_atalho)

    s = sub.add_parser("listar", help="lista as peças")
    s.set_defaults(f=cmd_listar)

    for nome, f, ajuda in (("check", cmd_check, "gera e checa"), ("build", cmd_build, "gera e exporta")):
        s = sub.add_parser(nome, help=ajuda)
        s.add_argument("alvo", help="id da peça ou caminho de um .py")
        s.add_argument("--param", "-p", action="append", help="nome=valor (repetível)")
        s.add_argument("--material", default="PETG")
        s.set_defaults(f=f)
        if nome == "check":
            s.add_argument("--json", action="store_true")
        else:
            s.add_argument("--formatos", default="step,3mf,stl", help=f"vírgula: {','.join(FORMATOS)}")
            s.add_argument("--saida", help="pasta de saída (padrão: saida/<peca>/)")

    s = sub.add_parser("ia", help="cria ou edita uma peça com IA")
    s.add_argument("pedido")
    s.add_argument("--provedor", default="claude", choices=["claude", "agy"])
    s.add_argument("--peca", help="id da peça a editar (omitir para criar)")
    s.add_argument("--tentativas", type=int, default=3)
    s.set_defaults(f=cmd_ia)

    s = sub.add_parser("servidor", help="abre a interface web local")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--porta", type=int, default=8600)
    s.set_defaults(f=cmd_servidor)

    a = p.parse_args(argv)
    (a.f if a.cmd else cmd_janela)(a)


if __name__ == "__main__":
    main()
