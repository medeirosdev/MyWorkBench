"""O que a IA recebe: regras, referência da biblioteca (gerada do código) e um exemplo."""
from __future__ import annotations

import inspect
from pathlib import Path

from .. import biblioteca
from ..perfis import MATERIAIS

SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "string", "pattern": "^[a-z][a-z0-9_]{2,40}$",
               "description": "identificador snake_case da peça"},
        "nome": {"type": "string", "description": "nome curto em português"},
        "explicacao": {"type": "string", "description": "2 a 4 frases em português: o que foi feito e decisões"},
        "codigo": {"type": "string", "description": "o arquivo .py completo da peça"},
    },
    "required": ["id", "nome", "explicacao", "codigo"],
    "additionalProperties": False,
}

REGRAS = """Você escreve peças para o MyWorkBench, uma ferramenta de peças 3D paramétricas em Python
sobre build123d (OpenCASCADE). A saída vira STEP (CAD) e 3MF/STL (impressão 3D FDM).

Responda SÓ com o JSON pedido. Não use ferramentas e não grave arquivos: o MyWorkBench grava,
executa e checa o seu código, e devolve os erros para você corrigir.

O campo `codigo` é um arquivo Python completo que:
- define no nível do módulo `PECA = Peca(...)` (de myworkbench.peca);
- importa só de build123d, math e myworkbench (myworkbench.peca, myworkbench.biblioteca);
- usa milímetros, Z para cima, e deixa a peça apoiada em z >= 0;
- usa a biblioteca para fixadores (furos, rebaixos, porcas, insertos) em vez de medidas inventadas;
- declara parâmetros com Param(...), com min/max realistas e rótulos curtos em português;
- tem `construir(v, ctx)` que devolve um sólido build123d (modo algébrico: Box, Cylinder, Pos, +, -);
- tem `checar(v, ctx, peca)` com checagens próprias (paredes finas, material sob cabeças, encaixes),
  usando ok()/aviso()/erro() e num() para números com vírgula;
- escolhe `orientacao_impressao` (graus x, y, z) para imprimir sem suporte quando possível;
- escreve `notas_impressao` curtas.
`ctx.material.folga` é a folga por lado para encaixes; `ctx.impressora.parede_minima` e
`parede_recomendada` são as paredes. As checagens gerais (mesa, balanço, ponte) o MyWorkBench já faz.
Textos, nomes e comentários em português do Brasil."""


def referencia_biblioteca() -> str:
    linhas = ["Referência de myworkbench.biblioteca:"]
    for nome in biblioteca.__all__:
        obj = getattr(biblioteca, nome)
        if inspect.isfunction(obj):
            doc = (inspect.getdoc(obj) or "").split("\n")[0]
            linhas.append(f"- {nome}{inspect.signature(obj)}: {doc}")
        elif isinstance(obj, dict) and nome == "PARAFUSOS":
            linhas.append(f"- PARAFUSOS: roscas {', '.join(obj)} (campos: d, passante, cabeca_d, cabeca_h, "
                          "porca_s, porca_m, inserto_d, inserto_h)")
        elif not inspect.isclass(obj):
            linhas.append(f"- {nome} = {obj!r}")
    linhas.append("Convenção das ferramentas de corte: origem no centro da face de entrada, corte para -Z; "
                  "posicione com Pos(x, y, z_topo) * ferramenta e subtraia.")
    linhas.append(f"Materiais: {', '.join(f'{m.id} (folga {m.folga} mm)' for m in MATERIAIS.values())}.")
    return "\n".join(linhas)


def exemplo() -> str:
    from ..pecas import garra_deslizante
    return Path(garra_deslizante.__file__).read_text(encoding="utf-8")


def sistema() -> str:
    return f"{REGRAS}\n\n{referencia_biblioteca()}\n\nExemplo completo (myworkbench/pecas/garra_deslizante.py):\n```python\n{exemplo()}\n```"


def pedido_criar(texto: str) -> str:
    return f"Crie uma peça nova.\n\nPedido: {texto}"


def pedido_editar(texto: str, codigo: str, valores: dict, peca_id: str, da_biblioteca: bool) -> str:
    regra_id = (f"Use um id NOVO (a peça `{peca_id}` é da biblioteca e não é sobrescrita)."
                if da_biblioteca else f"Mantenha o id `{peca_id}`.")
    return (f"Edite esta peça. Devolva o arquivo completo revisado. {regra_id}\n\n"
            f"Valores atuais na tela: {valores}\n\nPedido: {texto}\n\nArquivo atual:\n```python\n{codigo}\n```")


def pedido_corrigir(problemas: str) -> str:
    return ("O MyWorkBench executou o seu código e encontrou problemas. Corrija e devolva o arquivo completo.\n\n"
            f"{problemas}")
