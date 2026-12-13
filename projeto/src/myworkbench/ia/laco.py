"""Laço do AI Assist: pedir → gravar rascunho → validar num subprocesso → corrigir → salvar.

A validação roda `python -m myworkbench.cli check <arquivo> --json` num processo separado,
com tempo-limite, para que um código gerado com defeito (laço infinito, exceção,
import errado) não derrube o servidor. Só um rascunho aprovado vai para
pecas_usuario/, de onde o registro passa a carregá-lo.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .. import registro
from . import contexto
from .provedores import ErroIA, provedor

TEMPO_VALIDACAO = 90


@dataclass
class Tentativa:
    numero: int
    ok: bool
    problemas: str = ""


@dataclass
class ResultadoIA:
    ok: bool
    peca_id: str | None = None
    nome: str = ""
    explicacao: str = ""
    arquivo: str | None = None
    sessao: str | None = None
    tentativas: list[Tentativa] = field(default_factory=list)
    erro: str = ""

    def como_dict(self) -> dict:
        return {
            "ok": self.ok, "peca_id": self.peca_id, "nome": self.nome, "explicacao": self.explicacao,
            "arquivo": self.arquivo, "sessao": self.sessao, "erro": self.erro,
            "tentativas": [t.__dict__ for t in self.tentativas],
        }


def validar(arquivo: Path) -> tuple[bool, str, dict | None]:
    """Executa a checagem num subprocesso. Devolve (aprovado, problemas, resumo)."""
    from ..locais import CONGELADO
    # no executável, o próprio programa responde aos subcomandos da CLI
    cmd = ([sys.executable] if CONGELADO else [sys.executable, "-m", "myworkbench.cli"]) + ["check", str(arquivo), "--json"]
    raiz_src = str(Path(__file__).resolve().parents[2])
    env = {**os.environ, "PYTHONPATH": raiz_src, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    try:
        proc = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace",
                              timeout=TEMPO_VALIDACAO, env=env)
    except subprocess.TimeoutExpired:
        return False, f"A construção passou de {TEMPO_VALIDACAO} s (laço infinito ou geometria pesada demais).", None
    if proc.returncode != 0:
        return False, "O código falhou ao executar:\n" + (proc.stderr or proc.stdout).strip()[-3000:], None
    resumo = json.loads(proc.stdout)
    erros = [c["texto"] for c in resumo["checagens"] if c["nivel"] == "erro"]
    if erros:
        return False, "A peça gera, mas com os valores padrão tem erros de impressão:\n- " + "\n- ".join(erros), resumo
    return True, "", resumo


def _id_livre(pid: str, pode_sobrescrever: str | None) -> str:
    existentes = {e.peca.id: e for e in registro.listar()[0]}
    if pid not in existentes or (pid == pode_sobrescrever and existentes[pid].origem == "usuario"):
        return pid
    n = 2
    while f"{pid}_{n}" in existentes:
        n += 1
    return f"{pid}_{n}"


def executar(pedido: str, provedor_id: str = "claude", peca_id: str | None = None, valores: dict | None = None,
             max_tentativas: int = 3) -> ResultadoIA:
    prov = provedor(provedor_id)
    if peca_id:
        entrada = registro.obter(peca_id)
        prompt = contexto.pedido_editar(pedido, entrada.arquivo.read_text(encoding="utf-8"), valores or {},
                                        peca_id, entrada.origem == "biblioteca")
        sobrescrever = peca_id if entrada.origem == "usuario" else None
    else:
        prompt = contexto.pedido_criar(pedido)
        sobrescrever = None

    rascunhos = registro.PASTA_USUARIO / ".rascunhos"
    rascunhos.mkdir(parents=True, exist_ok=True)
    res = ResultadoIA(ok=False)
    sessao = None
    for n in range(1, max_tentativas + 1):
        try:
            resp = prov.pedir(prompt, schema=contexto.SCHEMA, sistema=contexto.sistema(), sessao=sessao)
        except ErroIA as exc:
            res.erro = str(exc)
            return res
        sessao = resp.sessao or sessao
        d = resp.dados
        pid = re.sub(r"[^a-z0-9_]", "_", str(d.get("id", "peca")).lower()).strip("_") or "peca"
        codigo = str(d.get("codigo", ""))
        # o id dentro do código precisa bater com o arquivo; o MyWorkBench impõe o id final
        pid_final = _id_livre(pid, sobrescrever)
        codigo = re.sub(r'(id\s*=\s*)["\'][^"\']+["\']', lambda m: f'{m.group(1)}"{pid_final}"', codigo, count=1)
        rascunho = rascunhos / f"{pid_final}.py"
        rascunho.write_text(codigo, encoding="utf-8")

        aprovado, problemas, _ = validar(rascunho)
        res.tentativas.append(Tentativa(n, aprovado, problemas))
        res.sessao, res.nome, res.explicacao = sessao, d.get("nome", ""), d.get("explicacao", "")
        if aprovado:
            destino = registro.PASTA_USUARIO / f"{pid_final}.py"
            destino.write_text(codigo, encoding="utf-8")
            rascunho.unlink(missing_ok=True)
            res.ok, res.peca_id, res.arquivo = True, pid_final, str(destino)
            return res
        prompt = contexto.pedido_corrigir(problemas)
    res.erro = f"Não ficou válida em {max_tentativas} tentativas. Último problema:\n{res.tentativas[-1].problemas}"
    return res
