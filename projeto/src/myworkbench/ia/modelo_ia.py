"""AI Assist sobre o modelo: a IA devolve o histórico de operações (dados, não código).

Como o resultado é só uma lista de operações do catálogo, tudo o que a IA faz pode
ser alterado à mão depois, e validar é seguro: basta recalcular o modelo.
"""
from __future__ import annotations

import contextlib
import json
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .. import motor
from ..modelo import TIPOS
from . import anexos as docs
from .provedores import ErroIA, provedor


def schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "explicacao": {"type": "string", "description": "2 a 4 frases em português: o que mudou e por quê"},
            "modelo": {
                "type": "object",
                "properties": {
                    "nome": {"type": "string"},
                    "operacoes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "tipo": {"type": "string", "enum": list(TIPOS)},
                                "nome": {"type": "string", "description": "rótulo curto no histórico"},
                                "params": {"type": "object"},
                                "ref": {"type": "object"},
                                "ativo": {"type": "boolean"},
                            },
                            "required": ["id", "tipo", "params"],
                        },
                    },
                },
                "required": ["nome", "operacoes"],
            },
        },
        "required": ["explicacao", "modelo"],
    }


def _catalogo_texto() -> str:
    linhas = []
    for t in TIPOS.values():
        ps = []
        for p in t.params({}, []):
            if p.tipo == "escolha":
                faixa = " | ".join(p.opcoes)
            elif p.tipo == "numero":
                faixa = f"{p.min:g}..{p.max:g} {p.unidade}".strip()
            else:
                faixa = p.tipo
            ps.append(f"{p.id} ({faixa}; padrão {p.padrao!r})")
        extra = {"arestas": ' ref: {"arestas": [[x,y,z], ...]} = pontos sobre as arestas (só com selecao "Escolhidas")',
                 "faces": ' ref: {"faces": [[x,y,z], ...]} = pontos sobre as faces que ficam abertas',
                 "plano": (' ref: {"perfis": [...]} com perfis 2D fechados em (u, v) no plano do esboço, origem em (x, y, z),'
                           ' u = X local, v = Y local (sem giro, u = X e v = Y do mundo): {"tipo": "retangulo", "u", "v",'
                           ' "largura", "altura", "raio"} (centrado em u, v), {"tipo": "circulo", "u", "v", "diametro"},'
                           ' {"tipo": "poligono", "pontos": [[u, v], ...], "raio"}, {"tipo": "regular", "u", "v", "lados", "diametro"'
                           ' (pelos vértices), "giro"} (ex.: sextavado de porca), {"tipo": "oblongo", "u", "v",'
                           ' "comprimento" (centro a centro), "largura", "giro"}. Perfil dentro de perfil vira furo.'
                           ' Use para formas que as primitivas não fazem (perfis em L, U, T, chapas recortadas, peças torneadas)')}.get(t.precisa or "", "")
        linhas.append(f"- {t.id}: {t.descricao} Params: {', '.join(ps)}.{extra}")
    return "\n".join(linhas)


SISTEMA = """Você modela peças 3D no MyWorkBench editando um HISTÓRICO DE OPERAÇÕES (JSON). Cada operação é
recalculada em ordem sobre o sólido acumulado (build123d/OpenCASCADE). Saída: STEP e impressão 3D FDM.

Responda SÓ com o JSON pedido, com o modelo COMPLETO (todas as operações, não só as novas).
Não use ferramentas, a não ser a leitura dos documentos de referência quando o pedido trouxer algum.

Regras:
- milímetros, Z para cima; a mesa da impressora é z = 0;
- sólidos (caixa, cilindro, cone) têm a BASE no ponto (x, y, z) e crescem para +Z local; esfera é centrada;
- rx, ry, rz giram a peça/ferramenta (graus); para uma ferramenta entrar numa face com normal n, use
  rx = atan2(-ny, nz), ry = asin(nx) (ex.: face de cima: 0,0; face -Y: rx=90; face +X: ry=90);
- furo, rasgo e texto gravado entram para -Z local a partir de (x, y, z): ponha (x, y, z) na superfície;
- modo "Remover" subtrai, "Adicionar" une, "Interseção" intersecta;
- padrão repete uma operação anterior (params.alvo = id dela);
- esboço: desenhe o perfil 2D e extrude (distancia, sentido) ou revolva (operacao "Revolver", eixo "U" ou "V" passando pela origem do esboço, angulo 1..360);
  um esboço na mesa (x = y = z = 0, sem giro) usa u = X e v = Y; para um perfil vertical (ex.: perfil em L visto de
  lado), gire o plano: rx = 90 põe o esboço no plano XZ (u = X, v = Z) e extruda ao longo de -Y;
- mantenha os ids e a ordem das operações que não mudam; ids novos: "op" + número;
- dê nomes curtos em português no campo nome (ex.: "Base", "Furos M4", "Arredondar cantos");
- pense na impressão: paredes >= 1,6 mm, evite balanços > 45°, use filete/chanfro onde ajuda;
- operações com erro são puladas: o MyWorkBench devolve os erros para você corrigir.

Catálogo de operações:
"""


@dataclass
class ResultadoIAModelo:
    ok: bool
    modelo: dict | None = None
    explicacao: str = ""
    sessao: str | None = None
    tentativas: list[dict] = field(default_factory=list)
    erro: str = ""
    anexos: list[str] = field(default_factory=list)      # documentos lidos pela IA (nomes originais)

    def como_dict(self) -> dict:
        return self.__dict__.copy()


def _problemas(r: motor.ResultadoGerado) -> str:
    linhas = []
    nomes = {o["id"]: (o.get("nome") or o["tipo"]) for o in r.modelo["operacoes"]}
    for oid, msg in r.erros.items():
        linhas.append(f"- operação {oid} ({nomes.get(oid, '?')}): {msg}")
    if r.solido is None:
        linhas.append("- o modelo não gerou nenhum sólido.")
    for c in r.checagens:
        if c.nivel == "erro":
            linhas.append(f"- impressão: {c.texto}")
    return "\n".join(linhas)


def executar(pedido: str, modelo: dict, provedor_id: str = "claude", max_tentativas: int = 3,
             trava=None, anexos: list[Path] | None = None) -> ResultadoIAModelo:
    """`trava`: lock opcional em volta do recálculo (o servidor serializa o OpenCASCADE).

    `anexos`: documentos de referência (PDF, imagem, Word...) que a IA lê para replicar a peça.
    """
    arquivos = list(anexos or [])
    if not arquivos:
        return _executar(pedido, modelo, provedor_id, max_tentativas, trava, None, [])
    with tempfile.TemporaryDirectory(prefix="myworkbench-ia-") as pasta:
        try:
            preparados = docs.preparar(arquivos, Path(pasta))
        except (docs.ErroAnexo, OSError) as exc:
            return ResultadoIAModelo(ok=False, erro=str(exc), anexos=[a.name for a in arquivos])
        return _executar(pedido, modelo, provedor_id, max_tentativas, trava, Path(pasta), preparados)


def _executar(pedido, modelo, provedor_id, max_tentativas, trava, pasta, preparados) -> ResultadoIAModelo:
    trava = trava or contextlib.nullcontext()
    prov = provedor(provedor_id)
    sistema = SISTEMA + _catalogo_texto()
    atual = json.dumps({"nome": modelo.get("nome"), "operacoes": modelo.get("operacoes", [])}, ensure_ascii=False)
    referencia = f"{docs.descrever(preparados)}\n\n" if preparados else ""
    prompt = f"{referencia}Modelo atual:\n{atual}\n\nPedido: {pedido}"
    res = ResultadoIAModelo(ok=False, anexos=[p.origem for p in preparados])
    sessao = None
    for n in range(1, max_tentativas + 1):
        try:
            resp = prov.pedir(prompt, schema=schema(), sistema=sistema, sessao=sessao, pasta=pasta, ler=bool(preparados))
        except ErroIA as exc:
            res.erro = str(exc)
            return res
        sessao = resp.sessao or sessao
        novo = dict(resp.dados.get("modelo") or {})
        novo["material"] = modelo.get("material", "PETG")
        novo["impressao"] = modelo.get("impressao", "Automática")
        try:
            with trava:
                r = motor.gerar_modelo(novo)
        except Exception as exc:     # modelo inválido: devolve o erro para a IA corrigir
            res.tentativas.append({"numero": n, "ok": False, "problemas": f"{type(exc).__name__}: {exc}"})
            res.erro = f"O modelo devolvido não pôde ser recalculado: {exc}"
            prompt = f"O modelo não pôde ser recalculado: {type(exc).__name__}: {exc}\nCorrija e devolva o modelo completo."
            continue
        problemas = _problemas(r)
        res.tentativas.append({"numero": n, "ok": not problemas, "problemas": problemas})
        res.sessao, res.explicacao, res.modelo = sessao, resp.dados.get("explicacao", ""), r.modelo
        if not problemas:
            res.ok = True
            return res
        prompt = f"O MyWorkBench recalculou o seu modelo e encontrou problemas. Corrija e devolva o modelo completo.\n{problemas}"
    res.erro = f"Ainda com problemas depois de {max_tentativas} tentativas:\n{res.tentativas[-1]['problemas']}"
    return res
