"""Provedores de IA por linha de comando: Claude Code (`claude`) e Antigravity (`agy`).

Os dois rodam em modo não interativo (-p) com saída JSON validada por JSON Schema,
e os dois retomam a conversa, o que permite mandar os erros de volta para correção
na mesma sessão. O MyWorkBench nunca deixa a IA gravar arquivos: ela só devolve texto.
Com documentos de referência (ia/anexos.py), o CLI roda na pasta onde eles foram
copiados e ganha só a leitura: o Claude com a ferramenta Read e nada mais; o agy
em sandbox.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from ..locais import localizar


class ErroIA(RuntimeError):
    pass


@dataclass
class RespostaIA:
    dados: dict
    sessao: str | None
    bruto: dict = field(default_factory=dict)


class Provedor:
    id = ""
    nome = ""
    executavel = ""
    tempo_limite = 600

    def disponivel(self) -> bool:
        return localizar(self.executavel) is not None

    def comando(self, prompt: str, schema: dict, sistema: str, sessao: str | None, ler: bool = False) -> list[str]:
        raise NotImplementedError

    def interpretar(self, saida: dict) -> RespostaIA:
        raise NotImplementedError

    def pedir(self, prompt: str, *, schema: dict, sistema: str = "", sessao: str | None = None,
              pasta: Path | None = None, ler: bool = False) -> RespostaIA:
        """`pasta`: onde o CLI roda (vazia, se não vier); `ler`: deixa a IA ler os arquivos dessa pasta."""
        if not self.disponivel():
            raise ErroIA(f"{self.nome}: o comando `{self.executavel}` não foi encontrado no PATH.")
        cmd = self.comando(prompt, schema, sistema, sessao, ler)
        cmd[0] = localizar(self.executavel) or cmd[0]
        with tempfile.TemporaryDirectory(prefix="myworkbench-ia-") as vazia:
            try:
                proc = subprocess.run(cmd, cwd=pasta or vazia, capture_output=True, encoding="utf-8", errors="replace",
                                      timeout=self.tempo_limite, stdin=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                raise ErroIA(f"{self.nome}: sem resposta em {self.tempo_limite} s.") from None
        try:
            saida = json.loads(proc.stdout)
        except json.JSONDecodeError:
            msg = (proc.stderr or proc.stdout).strip()[-800:]
            raise ErroIA(f"{self.nome}: resposta não é JSON (código {proc.returncode}). {msg}") from None
        return self.interpretar(saida)


class Claude(Provedor):
    id, nome, executavel = "claude", "Claude", "claude"
    modelo: str | None = None

    def comando(self, prompt, schema, sistema, sessao, ler=False):
        ferramentas = ["--tools", "Read", "--allowedTools", "Read"] if ler else ["--tools", ""]
        cmd = [self.executavel, "-p", prompt, "--output-format", "json",
               "--json-schema", json.dumps(schema, ensure_ascii=False), *ferramentas]
        if sistema and not sessao:
            cmd += ["--append-system-prompt", sistema]
        if sessao:
            cmd += ["--resume", sessao]
        if self.modelo:
            cmd += ["--model", self.modelo]
        return cmd

    def interpretar(self, saida):
        if saida.get("is_error") or "structured_output" not in saida:
            raise ErroIA(f"Claude: {saida.get('result') or saida.get('api_error') or 'erro sem mensagem'}")
        return RespostaIA(saida["structured_output"], saida.get("session_id"), saida)


class Agy(Provedor):
    id, nome, executavel = "agy", "agy (Antigravity)", "agy"
    modelo: str | None = None

    def comando(self, prompt, schema, sistema, sessao, ler=False):
        texto = f"{sistema}\n\n---\n\n{prompt}" if sistema and not sessao else prompt
        cmd = [self.executavel, "-p", texto, "--output-format", "json",
               "--json-schema", json.dumps(schema, ensure_ascii=False)]
        if ler:
            cmd.append("--sandbox")
        if sessao:
            cmd += ["--conversation", sessao]
        if self.modelo:
            cmd += ["--model", self.modelo]
        return cmd

    def interpretar(self, saida):
        if saida.get("status") != "SUCCESS" or "structured_output" not in saida:
            raise ErroIA(f"agy: {saida.get('status')} {saida.get('response') or saida.get('error') or ''}".strip())
        return RespostaIA(saida["structured_output"], saida.get("conversation_id"), saida)


PROVEDORES: dict[str, Provedor] = {p.id: p for p in (Claude(), Agy())}


def provedor(pid: str) -> Provedor:
    try:
        return PROVEDORES[pid]
    except KeyError:
        raise ErroIA(f"Provedor desconhecido: {pid}. Opções: {', '.join(PROVEDORES)}") from None
