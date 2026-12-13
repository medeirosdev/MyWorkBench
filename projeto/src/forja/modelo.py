"""Modelo = histórico de operações. É o documento que a interface edita.

    {
      "nome": "Suporte do sensor",
      "material": "PETG",
      "operacoes": [
        {"id": "op1", "tipo": "caixa", "params": {"comprimento": 40, ...}, "ativo": true},
        {"id": "op2", "tipo": "furo", "params": {"rosca": "M4", "x": 0, ...}},
        {"id": "op3", "tipo": "filete", "params": {"raio": 2, "selecao": "Escolhidas"},
         "ref": {"arestas": [[20, 10, 5], ...]}}
      ]
    }

Cada operação é recalculada em ordem sobre o sólido acumulado. Uma operação que
falha é pulada (e marcada com o erro), e as seguintes continuam.

Posição e orientação: `x, y, z` é o ponto de inserção e `rx, ry` giram o eixo +Z
da ferramenta (Rot(rx, ry, rz)). Ao clicar numa face, a interface preenche esses
valores a partir do ponto e da normal (ver `angulos_da_normal`). Ferramentas de corte
(furo, rasgo, texto gravado) avançam para -Z local, ou seja, para dentro da face.

Esboço: `ref.perfis` é uma lista de perfis 2D fechados no plano do esboço (u, v em mm,
origem no ponto de inserção, plano girado por rx, ry, rz):
    {"tipo": "retangulo", "u": 0, "v": 0, "largura": 20, "altura": 10, "raio": 0}
    {"tipo": "circulo", "u": 0, "v": 0, "diametro": 8}
    {"tipo": "poligono", "pontos": [[0, 0], [20, 0], [0, 15]], "raio": 0}
    {"tipo": "regular", "u": 0, "v": 0, "lados": 6, "diametro": 8, "giro": 0}       (diâmetro pelos vértices)
    {"tipo": "oblongo", "u": 0, "v": 0, "comprimento": 12, "largura": 4, "giro": 0}  (centro a centro)
Perfil dentro de perfil vira furo (par/ímpar). O perfil é extrudado ou revolvido.

Referências a arestas e faces (filete, chanfro, casca) são guardadas como pontos.
No recálculo, vale a aresta ou face mais próxima de cada ponto, o que resiste a
mudanças de parâmetros que não mexem naquela região.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Callable

from build123d import (Align, Axis, Box, Circle, Cone, Cylinder, Plane, Polygon, Pos, Rectangle, RectangleRounded,
                       RegularPolygon, Rot,
                       Sphere, SlotCenterToCenter, Text, Vector, chamfer, extrude, fillet, import_step, mirror, offset,
                       revolve, scale)

from . import registro
from .biblioteca import furo_cabeca, furo_inserto, furo_passante, alojamento_porca, PARAFUSOS
from .peca import ErroParametro, Param
from .perfis import Contexto

BASE = (Align.CENTER, Align.CENTER, Align.MIN)
MODOS = ["Adicionar", "Remover", "Interseção"]
TOL_REF = 1.0         # mm: distância máxima para reencontrar uma aresta/face escolhida
COMPRIMENTO_PASSANTE = 1000.0


class ErroOperacao(RuntimeError):
    pass


def angulos_da_normal(n) -> tuple[float, float]:
    """(rx, ry) em graus tais que Rot(rx, ry, 0) leva +Z para a normal n."""
    nx, ny, nz = n
    ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    return math.degrees(math.atan2(-ny, nz)), math.degrees(math.asin(max(-1.0, min(1.0, nx))))


# ---------------------------------------------------------------- parâmetros comuns
def _posicao(z_padrao: float = 0.0) -> list[Param]:
    g = "Posição"
    return [Param("x", "X", 0.0, min=-2000, max=2000, passo=0.1, grupo=g),
            Param("y", "Y", 0.0, min=-2000, max=2000, passo=0.1, grupo=g),
            Param("z", "Z", z_padrao, min=-2000, max=2000, passo=0.1, grupo=g),
            Param("rx", "Giro X", 0.0, min=-360, max=360, passo=1, unidade="°", grupo=g),
            Param("ry", "Giro Y", 0.0, min=-360, max=360, passo=1, unidade="°", grupo=g),
            Param("rz", "Giro Z", 0.0, min=-360, max=360, passo=1, unidade="°", grupo=g)]


def _modo(padrao: str = "Adicionar") -> Param:
    return Param("modo", "Modo", padrao, opcoes=MODOS, unidade="", grupo="Operação")


def _colocar(ferramenta, v):
    return Pos(v["x"], v["y"], v["z"]) * (Rot(v["rx"], v["ry"], v["rz"]) * ferramenta)


def combinar(solido, ferramenta, modo: str):
    if solido is None:
        if modo == "Adicionar":
            return ferramenta
        raise ErroOperacao("não há sólido antes desta operação para remover ou intersectar.")
    if modo == "Adicionar":
        return solido + ferramenta
    if modo == "Remover":
        return solido - ferramenta
    return solido & ferramenta


# ---------------------------------------------------------------- tipos de operação
@dataclass
class TipoOp:
    id: str
    nome: str
    grupo: str                     # Esboço | Sólidos | Recursos | Modificar
    icone: str
    descricao: str
    params: Callable[[dict, list], list[Param]]
    ferramenta: Callable | None = None     # (v, ref, ctx) -> (sólido, modo): para padrão
    aplicar: Callable | None = None        # (solido, v, ref, ctx, modelo) -> sólido
    precisa: str | None = None             # None | "face" | "arestas" | "faces" | "plano"

    def como_dict(self) -> dict:
        return {"id": self.id, "nome": self.nome, "grupo": self.grupo, "icone": self.icone,
                "descricao": self.descricao, "precisa": self.precisa,
                "params": [p.como_dict() for p in self.params({}, [])]}


TIPOS: dict[str, TipoOp] = {}


def tipo(t: TipoOp) -> TipoOp:
    TIPOS[t.id] = t
    return t


# Sólidos ---------------------------------------------------------------------
tipo(TipoOp("caixa", "Caixa", "Sólidos", "caixa", "Bloco com a base no ponto de inserção.",
            lambda v, ops: [Param("comprimento", "Comprimento", 40, min=0.1, max=2000, passo=0.1),
                            Param("largura", "Largura", 20, min=0.1, max=2000, passo=0.1),
                            Param("altura", "Altura", 10, min=0.1, max=2000, passo=0.1),
                            _modo(), *_posicao()],
            ferramenta=lambda v, ref, ctx: (_colocar(Box(v["comprimento"], v["largura"], v["altura"], align=BASE), v),
                                            v["modo"])))

tipo(TipoOp("cilindro", "Cilindro", "Sólidos", "cilindro", "Cilindro com a base no ponto de inserção.",
            lambda v, ops: [Param("diametro", "Diâmetro", 20, min=0.1, max=2000, passo=0.1),
                            Param("altura", "Altura", 10, min=0.1, max=2000, passo=0.1),
                            _modo(), *_posicao()],
            ferramenta=lambda v, ref, ctx: (_colocar(Cylinder(v["diametro"] / 2, v["altura"], align=BASE), v), v["modo"])))

tipo(TipoOp("cone", "Cone", "Sólidos", "cone", "Tronco de cone com a base no ponto de inserção.",
            lambda v, ops: [Param("diametro_base", "Diâmetro da base", 20, min=0, max=2000, passo=0.1),
                            Param("diametro_topo", "Diâmetro do topo", 10, min=0, max=2000, passo=0.1),
                            Param("altura", "Altura", 15, min=0.1, max=2000, passo=0.1),
                            _modo(), *_posicao()],
            ferramenta=lambda v, ref, ctx: (_colocar(Cone(v["diametro_base"] / 2, v["diametro_topo"] / 2, v["altura"],
                                                          align=BASE), v), v["modo"])))

tipo(TipoOp("esfera", "Esfera", "Sólidos", "esfera", "Esfera centrada no ponto de inserção.",
            lambda v, ops: [Param("diametro", "Diâmetro", 20, min=0.1, max=2000, passo=0.1), _modo(), *_posicao()],
            ferramenta=lambda v, ref, ctx: (_colocar(Sphere(v["diametro"] / 2), v), v["modo"])))


# Esboço ----------------------------------------------------------------------
TIPOS_PERFIL = ("retangulo", "circulo", "poligono", "regular", "oblongo")
MAX_PERFIS, MAX_PONTOS = 200, 1000


def _num(d: dict, k: str, padrao=None, positivo=False) -> float:
    x = d.get(k, padrao)
    try:
        x = float(str(x).replace(",", ".")) if x is not None else None
    except ValueError:
        x = None
    if x is None or not math.isfinite(x) or (positivo and x <= 0):
        raise ErroOperacao(f"valor inválido em {k}: {d.get(k)!r}")
    return x


def _face_perfil(pf: dict):
    t = pf.get("tipo")
    raio = _num(pf, "raio", 0)
    if t == "retangulo":
        w, h = _num(pf, "largura", positivo=True), _num(pf, "altura", positivo=True)
        if raio > 0:
            if raio >= min(w, h) / 2:
                raise ErroOperacao("o raio dos cantos precisa ser menor que metade do lado menor.")
            f = RectangleRounded(w, h, raio)
        else:
            f = Rectangle(w, h)
        return Pos(_num(pf, "u", 0), _num(pf, "v", 0)) * f
    if t == "circulo":
        return Pos(_num(pf, "u", 0), _num(pf, "v", 0)) * Circle(_num(pf, "diametro", positivo=True) / 2)
    if t == "regular":
        lados = int(round(_num(pf, "lados", 6)))
        if not 3 <= lados <= 64:
            raise ErroOperacao("o polígono regular precisa ter de 3 a 64 lados.")
        f = RegularPolygon(_num(pf, "diametro", positivo=True) / 2, lados, rotation=_num(pf, "giro", 0), align=None)
        return Pos(_num(pf, "u", 0), _num(pf, "v", 0)) * f
    if t == "oblongo":
        comp, larg = _num(pf, "comprimento", 0), _num(pf, "largura", positivo=True)
        if comp < 0:
            raise ErroOperacao("o comprimento do oblongo não pode ser negativo.")
        f = (SlotCenterToCenter(comp, larg, rotation=_num(pf, "giro", 0)) if comp > 1e-9
             else Circle(larg / 2))
        return Pos(_num(pf, "u", 0), _num(pf, "v", 0)) * f
    if t == "poligono":
        pts = []
        for q in pf.get("pontos") or []:
            if not isinstance(q, (list, tuple)) or len(q) < 2:
                raise ErroOperacao("cada ponto do polígono é [u, v].")
            uv = (_num({"u": q[0]}, "u"), _num({"v": q[1]}, "v"))
            if not pts or math.dist(uv, pts[-1]) > 1e-6:
                pts.append(uv)
        if len(pts) > 1 and math.dist(pts[0], pts[-1]) < 1e-6:
            pts.pop()
        if len(pts) < 3:
            raise ErroOperacao("o polígono precisa de pelo menos 3 pontos diferentes.")
        if len(pts) > MAX_PONTOS:
            raise ErroOperacao(f"polígono com pontos demais (máx. {MAX_PONTOS}).")
        f = Polygon(*pts, align=None)
        if raio > 0:
            try:
                f = fillet(f.vertices(), raio)
            except Exception:
                raise ErroOperacao("o raio dos cantos é grande demais para este polígono.") from None
        return f
    raise ErroOperacao(f"tipo de perfil desconhecido: {t!r} (use {', '.join(TIPOS_PERFIL)}).")


def _ponto_interno(face) -> tuple[float, float, float]:
    vs, ts = face.tessellate(0.05)
    a, b, c = (vs[i] for i in ts[0])
    return ((a.X + b.X + c.X) / 3, (a.Y + b.Y + c.Y) / 3, 0.0)


def perfil_esboco(perfis: list):
    """Junta os perfis numa região 2D (plano XY local). Um perfil contido num número
    ímpar de outros vira furo, como em todo CAD."""
    if not isinstance(perfis, list) or not perfis:
        raise ErroOperacao("o esboço ainda não tem nenhum perfil: desenhe um retângulo, círculo ou polígono.")
    if len(perfis) > MAX_PERFIS:
        raise ErroOperacao(f"perfis demais (máx. {MAX_PERFIS}).")
    faces = []
    for i, pf in enumerate(perfis, 1):
        if not isinstance(pf, dict):
            raise ErroOperacao(f"perfil {i}: formato inválido.")
        try:
            faces.append(_face_perfil(pf).faces()[0])
        except ErroOperacao as exc:
            raise ErroOperacao(f"perfil {i}: {exc}") from None
        except Exception as exc:
            raise ErroOperacao(f"perfil {i}: não consegui fechar o contorno ({type(exc).__name__}).") from None
    internos = [_ponto_interno(f) for f in faces]
    profundidade = []
    for i, f in enumerate(faces):
        profundidade.append(sum(1 for j, g in enumerate(faces)
                                if j != i and g.area > f.area and g.is_inside(internos[i])))
    regiao = None
    for i in sorted(range(len(faces)), key=lambda k: (profundidade[k], -faces[k].area)):
        if profundidade[i] % 2 == 0:
            regiao = faces[i] if regiao is None else regiao + faces[i]
        elif regiao is not None:
            regiao = regiao - faces[i]
    if regiao is None or regiao.area < 1e-9:
        raise ErroOperacao("os perfis não formam nenhuma região fechada.")
    return regiao


SENTIDOS = ["Automático", "Normal", "Inverso", "Simétrico"]


def _params_esboco(v, ops):
    g = "Esboço"
    lista = [Param("operacao", "Operação", "Extrudar", opcoes=["Extrudar", "Revolver"], unidade="", grupo=g)]
    if v.get("operacao") == "Revolver":
        lista += [Param("eixo", "Eixo", "V", opcoes=["U", "V"], unidade="", grupo=g,
                        ajuda="Eixo do esboço que passa pela origem: U é o horizontal, V o vertical."),
                  Param("angulo", "Ângulo", 360, min=1, max=360, passo=1, unidade="°", grupo=g)]
    else:
        lista += [Param("distancia", "Distância", 10, min=0, max=2000, passo=0.5, grupo=g,
                        ajuda="0 atravessa a peça inteira (só para remover)."),
                  Param("sentido", "Sentido", "Automático", opcoes=SENTIDOS, unidade="", grupo=g,
                        ajuda="Automático: para fora ao adicionar, para dentro ao remover.")]
    return lista + [_modo(), *_posicao()]


def _ferramenta_esboco(v, ref, ctx):
    regiao = perfil_esboco((ref or {}).get("perfis"))
    modo = v["modo"]
    if v["operacao"] == "Revolver":
        solido = revolve(regiao, axis=Axis.X if v["eixo"] == "U" else Axis.Y, revolution_arc=v["angulo"])
    else:
        d = v["distancia"]
        sentido = v["sentido"]
        if d <= 0:
            if modo != "Remover":
                raise ErroOperacao("a distância precisa ser maior que zero (0 só vale para atravessar ao remover).")
            d, sentido = COMPRIMENTO_PASSANTE, "Simétrico"
        if sentido == "Automático":
            sentido = "Inverso" if modo == "Remover" else "Normal"
        if sentido == "Simétrico":
            solido = extrude(regiao, amount=d / 2, both=True)
        else:
            solido = extrude(regiao, amount=d, dir=(0, 0, 1 if sentido == "Normal" else -1))
    return _colocar(solido, v), modo


tipo(TipoOp("esboco", "Esboço", "Esboço", "esboco",
            "Desenhe perfis num plano (mesa ou face) e extrude ou revolva.",
            _params_esboco, ferramenta=_ferramenta_esboco, precisa="plano"))


def _params_peca(v, ops):
    entradas = registro.listar()[0]
    ids = [e.peca.id for e in entradas]
    pid = v.get("peca") if v.get("peca") in ids else (ids[0] if ids else "")
    lista = [Param("peca", "Peça", pid, opcoes=ids or [""], unidade="", grupo="Peça")]
    if pid:
        for p in registro.obter(pid).peca.parametros:
            q = copy.copy(p)
            q.grupo = f"Peça · {p.grupo}"
            lista.append(q)
    return lista + [_modo(), *_posicao()]


def _ferramenta_peca(v, ref, ctx):
    peca = registro.obter(v["peca"]).peca
    valores = {p.id: v[p.id] for p in peca.parametros if p.id in v}
    solido = peca.construir(peca.valores(valores), ctx)
    return _colocar(getattr(solido, "part", solido), v), v["modo"]


tipo(TipoOp("peca", "Peça da biblioteca", "Sólidos", "peca",
            "Uma peça paramétrica da biblioteca, que pode ser alterada pelas operações seguintes.",
            _params_peca, ferramenta=_ferramenta_peca))

# Importar STEP -----------------------------------------------------------------
_importados: "OrderedDict[tuple, object]" = OrderedDict()


def _ler_step(nome: str):
    from . import modelos
    try:
        caminho = modelos.caminho_arquivo(nome)
    except ValueError as exc:
        raise ErroOperacao(str(exc)) from None
    if not caminho.is_file():
        raise ErroOperacao(f"o arquivo {nome} não está mais em {modelos.ARQUIVOS}.")
    chave = (str(caminho), caminho.stat().st_mtime)
    if chave not in _importados:
        forma = import_step(str(caminho))
        solidos = forma.solids()
        if not solidos:
            raise ErroOperacao("o STEP não tem nenhum sólido fechado (só superfícies ou arames).")
        _importados[chave] = forma if len(solidos) > 1 else solidos[0]
        if len(_importados) > 8:
            _importados.popitem(last=False)
    return _importados[chave]


def _params_importar(v, ops):
    from . import modelos
    nomes = modelos.listar_arquivos()
    atual = v.get("arquivo") if v.get("arquivo") in nomes else (nomes[-1] if nomes else "")
    return [Param("arquivo", "Arquivo", atual, opcoes=nomes or [""], unidade="", grupo="Importar",
                  ajuda="Arraste um .step para a vista para importar outro."),
            Param("escala", "Escala", 1.0, min=0.001, max=1000, passo=0.01, unidade="×", grupo="Importar",
                  ajuda="Use 25,4 se o arquivo estiver em polegadas."),
            Param("origem", "Origem", "Centro na mesa", opcoes=["Centro na mesa", "Do arquivo"], unidade="",
                  grupo="Importar"),
            _modo(), *_posicao()]


def _ferramenta_importar(v, ref, ctx):
    if not v["arquivo"]:
        raise ErroOperacao("nenhum arquivo STEP importado ainda: arraste um .step para a vista.")
    forma = _ler_step(v["arquivo"])
    if abs(v["escala"] - 1) > 1e-12:
        k = v["escala"]
        antes = forma.bounding_box().min
        forma = scale(forma, k)
        depois = forma.bounding_box().min          # escala em torno da origem do arquivo
        forma = Pos(antes.X * k - depois.X, antes.Y * k - depois.Y, antes.Z * k - depois.Z) * forma
    if v["origem"] == "Centro na mesa":
        bb = forma.bounding_box()
        forma = Pos(-bb.center().X, -bb.center().Y, -bb.min.Z) * forma
    return _colocar(forma, v), v["modo"]


tipo(TipoOp("importar", "Importar STEP", "Sólidos", "importar",
            "Uma peça de outro CAD (STEP), que pode ser furada, cortada e arredondada pelas operações seguintes.",
            _params_importar, ferramenta=_ferramenta_importar))

# Recursos ---------------------------------------------------------------------
TIPOS_FURO = ["Cabeça rebaixada", "Passante", "Porca", "Inserto", "Diâmetro livre"]


def _ferramenta_furo(v, ref, ctx):
    comp = v["profundidade"] if v["profundidade"] > 0 else COMPRIMENTO_PASSANTE
    t = v["tipo"]
    if t == "Cabeça rebaixada":
        f = furo_cabeca(v["rosca"], comp, ctx.material.folga / 2)
    elif t == "Passante":
        f = furo_passante(v["rosca"], comp, ctx.material.folga / 2)
    elif t == "Porca":
        f = alojamento_porca(v["rosca"], ctx.material.folga) + furo_passante(v["rosca"], comp, ctx.material.folga / 2)
    elif t == "Diâmetro livre":
        f = Cylinder(v["diametro"] / 2 + ctx.material.folga / 2, comp, align=(Align.CENTER, Align.CENTER, Align.MAX))
    else:
        f = furo_inserto(v["rosca"])
    return _colocar(f, v), "Remover"


def _params_furo(v, ops):
    livre = v.get("tipo") == "Diâmetro livre"
    lista = [Param("tipo", "Tipo", "Cabeça rebaixada", opcoes=TIPOS_FURO, unidade="", grupo="Furo")]
    if livre:
        lista.append(Param("diametro", "Diâmetro", 5, min=0.2, max=500, passo=0.1, grupo="Furo",
                           ajuda="Medida nominal; a folga do material é somada."))
    else:
        lista.append(Param("rosca", "Rosca", "M4", opcoes=list(PARAFUSOS), unidade="", grupo="Furo"))
    return lista + [Param("profundidade", "Profundidade", 0.0, min=0, max=2000, passo=0.5, grupo="Furo",
                          ajuda="0 = atravessa a peça."), *_posicao()]


tipo(TipoOp("furo", "Furo", "Recursos", "furo",
            "Furo para parafuso, porca, inserto ou de diâmetro livre, entrando pela face clicada.",
            _params_furo, ferramenta=_ferramenta_furo, precisa="face"))


def _ferramenta_rasgo(v, ref, ctx):
    s = SlotCenterToCenter(v["comprimento"], v["largura"] + 2 * ctx.material.folga / 2)
    return _colocar(Pos(0, 0, -v["profundidade"]) * extrude(s, v["profundidade"] + 0.01), v), "Remover"


tipo(TipoOp("rasgo", "Rasgo", "Recursos", "rasgo", "Rasgo oblongo, para ajuste deslizante.",
            lambda v, ops: [Param("comprimento", "Curso", 12, min=0.1, max=2000, passo=0.5, grupo="Rasgo",
                                  ajuda="Distância entre os centros das pontas."),
                            Param("largura", "Largura", 4.5, min=0.5, max=200, passo=0.1, grupo="Rasgo"),
                            Param("profundidade", "Profundidade", 5, min=0.1, max=2000, passo=0.5, grupo="Rasgo"),
                            *_posicao()],
            ferramenta=_ferramenta_rasgo, precisa="face"))


def _ferramenta_texto(v, ref, ctx):
    if not v["texto"].strip():
        raise ErroOperacao("texto vazio.")
    t = Text(v["texto"], font_size=v["tamanho"])
    if v["estilo"] == "Gravado":
        return _colocar(Pos(0, 0, -v["profundidade"]) * extrude(t, v["profundidade"] + 0.01), v), "Remover"
    return _colocar(extrude(t, v["profundidade"]), v), "Adicionar"


tipo(TipoOp("texto", "Texto", "Recursos", "texto", "Texto gravado ou em relevo na face clicada.",
            lambda v, ops: [Param("texto", "Texto", "forja", unidade="", grupo="Texto"),
                            Param("tamanho", "Altura das letras", 6, min=1, max=200, passo=0.5, grupo="Texto"),
                            Param("profundidade", "Profundidade", 0.6, min=0.1, max=50, passo=0.1, grupo="Texto"),
                            Param("estilo", "Estilo", "Gravado", opcoes=["Gravado", "Relevo"], unidade="", grupo="Texto"),
                            *_posicao()],
            ferramenta=_ferramenta_texto, precisa="face"))

# Modificar --------------------------------------------------------------------
SELECAO = ["Escolhidas", "Todas", "Verticais"]


def _arestas(solido, v, ref):
    if v["selecao"] == "Todas":
        return solido.edges()
    if v["selecao"] == "Verticais":
        return solido.edges().filter_by(Axis.Z)
    pontos = ref.get("arestas") or []
    if not pontos:
        raise ErroOperacao("nenhuma aresta escolhida: clique nas arestas na vista.")
    todas = solido.edges()
    escolhidas = []
    for p in pontos:
        alvo = Vector(*p)
        e = min(todas, key=lambda a: a.distance_to(alvo))
        if e.distance_to(alvo) > TOL_REF:
            raise ErroOperacao("uma aresta escolhida não existe mais (o modelo mudou antes desta operação).")
        if all(not e.is_same(x) for x in escolhidas):
            escolhidas.append(e)
    return escolhidas


def _aplicar_arredondar(fn, nome_medida):
    def aplicar(solido, v, ref, ctx, ops):
        if solido is None:
            raise ErroOperacao("não há sólido para modificar.")
        arestas = _arestas(solido, v, ref)
        try:
            return fn(arestas, v[nome_medida])
        except Exception:
            raise ErroOperacao(f"não coube {nome_medida} de {v[nome_medida]:g} mm nessas arestas; tente um valor menor.") from None
    return aplicar


tipo(TipoOp("filete", "Filete", "Modificar", "filete", "Arredonda arestas.",
            lambda v, ops: [Param("raio", "Raio", 2, min=0.05, max=500, passo=0.1, grupo="Filete"),
                            Param("selecao", "Arestas", "Escolhidas", opcoes=SELECAO, unidade="", grupo="Filete")],
            aplicar=_aplicar_arredondar(fillet, "raio"), precisa="arestas"))

tipo(TipoOp("chanfro", "Chanfro", "Modificar", "chanfro", "Chanfra arestas.",
            lambda v, ops: [Param("distancia", "Distância", 1, min=0.05, max=500, passo=0.1, grupo="Chanfro"),
                            Param("selecao", "Arestas", "Escolhidas", opcoes=SELECAO, unidade="", grupo="Chanfro")],
            aplicar=_aplicar_arredondar(chamfer, "distancia"), precisa="arestas"))


def _aplicar_casca(solido, v, ref, ctx, ops):
    if solido is None:
        raise ErroOperacao("não há sólido para esvaziar.")
    abertas = []
    for p in ref.get("faces") or []:
        alvo = Vector(*p)
        f = min(solido.faces(), key=lambda a: a.distance_to(alvo))
        if f.distance_to(alvo) > TOL_REF:
            raise ErroOperacao("uma face escolhida não existe mais.")
        abertas.append(f)
    try:
        return offset(solido, amount=-v["espessura"], openings=abertas)
    except Exception:
        raise ErroOperacao(f"não consegui esvaziar com parede de {v['espessura']:g} mm.") from None


tipo(TipoOp("casca", "Casca", "Modificar", "casca", "Esvazia a peça deixando paredes; as faces clicadas ficam abertas.",
            lambda v, ops: [Param("espessura", "Parede", 2, min=0.2, max=100, passo=0.1, grupo="Casca")],
            aplicar=_aplicar_casca, precisa="faces"))

PLANOS = {"YZ (espelha X)": Plane.YZ, "XZ (espelha Y)": Plane.XZ, "XY (espelha Z)": Plane.XY}


def _aplicar_espelhar(solido, v, ref, ctx, ops):
    if solido is None:
        raise ErroOperacao("não há sólido para espelhar.")
    plano = PLANOS[v["plano"]].offset(v["deslocamento"])
    copia = mirror(solido, about=plano)
    return solido + copia if v["manter"] else copia


tipo(TipoOp("espelhar", "Espelhar", "Modificar", "espelhar", "Espelha a peça em um plano.",
            lambda v, ops: [Param("plano", "Plano", "YZ (espelha X)", opcoes=list(PLANOS), unidade="", grupo="Espelhar"),
                            Param("deslocamento", "Deslocamento do plano", 0.0, min=-2000, max=2000, passo=0.5, grupo="Espelhar"),
                            Param("manter", "Manter o original", True, unidade="", grupo="Espelhar")],
            aplicar=_aplicar_espelhar))


def _alvos(ops):
    return [o["id"] for o in ops if o.get("tipo") in TIPOS and TIPOS[o["tipo"]].ferramenta]


def _params_padrao(v, ops):
    alvos = _alvos(ops) or [""]
    return [Param("alvo", "Repetir", v.get("alvo") if v.get("alvo") in alvos else alvos[-1], opcoes=alvos, unidade="",
                  grupo="Padrão", ajuda="Operação a repetir (o nome aparece no histórico)."),
            Param("tipo", "Tipo", "Linear", opcoes=["Linear", "Circular"], unidade="", grupo="Padrão"),
            Param("quantidade", "Quantidade", 3, min=2, max=200, grupo="Padrão", unidade=""),
            Param("direcao", "Direção / eixo", "X", opcoes=["X", "Y", "Z"], unidade="", grupo="Padrão"),
            Param("passo", "Passo", 10, min=-2000, max=2000, passo=0.5, grupo="Padrão", ajuda="Só no linear."),
            Param("angulo", "Ângulo total", 360, min=-360, max=360, unidade="°", grupo="Padrão", ajuda="Só no circular."),
            Param("cx", "Centro X", 0.0, min=-2000, max=2000, passo=0.5, grupo="Padrão"),
            Param("cy", "Centro Y", 0.0, min=-2000, max=2000, passo=0.5, grupo="Padrão")]


def _aplicar_padrao(solido, v, ref, ctx, ops):
    alvo = next((o for o in ops if o["id"] == v["alvo"]), None)
    if alvo is None:
        raise ErroOperacao("escolha a operação a repetir.")
    ta = TIPOS[alvo["tipo"]]
    va = validar_params(alvo, ops)
    ferramenta, modo = ta.ferramenta(va, alvo.get("ref") or {}, ctx)
    n = int(v["quantidade"])
    eixo = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[v["direcao"]]
    copias = []
    for i in range(1, n):
        if v["tipo"] == "Linear":
            d = v["passo"] * i
            copias.append(Pos(eixo[0] * d, eixo[1] * d, eixo[2] * d) * ferramenta)
        else:
            passo = v["angulo"] / n if abs(abs(v["angulo"]) - 360) < 1e-9 else v["angulo"] / (n - 1)
            giro = Rot(*(passo * i * c for c in eixo))
            copias.append(Pos(v["cx"], v["cy"], 0) * (giro * (Pos(-v["cx"], -v["cy"], 0) * ferramenta)))
    for c in copias:
        solido = combinar(solido, c, modo)
    return solido


tipo(TipoOp("padrao", "Padrão", "Modificar", "padrao", "Repete uma operação em linha ou em círculo.",
            _params_padrao, aplicar=_aplicar_padrao))


def _aplicar_mover(solido, v, ref, ctx, ops):
    if solido is None:
        raise ErroOperacao("não há sólido para mover.")
    return Pos(v["dx"], v["dy"], v["dz"]) * (Rot(v["rx"], v["ry"], v["rz"]) * solido)


tipo(TipoOp("mover", "Mover", "Modificar", "mover", "Move e gira tudo o que veio antes.",
            lambda v, ops: [Param("dx", "Mover X", 0.0, min=-2000, max=2000, passo=0.5, grupo="Mover"),
                            Param("dy", "Mover Y", 0.0, min=-2000, max=2000, passo=0.5, grupo="Mover"),
                            Param("dz", "Mover Z", 0.0, min=-2000, max=2000, passo=0.5, grupo="Mover"),
                            Param("rx", "Giro X", 0.0, min=-360, max=360, unidade="°", grupo="Mover"),
                            Param("ry", "Giro Y", 0.0, min=-360, max=360, unidade="°", grupo="Mover"),
                            Param("rz", "Giro Z", 0.0, min=-360, max=360, unidade="°", grupo="Mover")],
            aplicar=_aplicar_mover))


# ---------------------------------------------------------------- validação e recálculo
def esquema(op: dict, ops: list) -> list[Param]:
    t = TIPOS.get(op.get("tipo"))
    if t is None:
        raise ErroParametro(f"tipo de operação desconhecido: {op.get('tipo')}")
    return t.params(op.get("params") or {}, ops)


def validar_params(op: dict, ops: list) -> dict:
    """Completa com os padrões, descarta chaves desconhecidas e valida faixas."""
    entrada = op.get("params") or {}
    return {p.id: p.validar(entrada.get(p.id)) for p in esquema(op, ops)}


@dataclass
class ResultadoModelo:
    solido: object | None
    modelo: dict
    erros: dict[str, str] = field(default_factory=dict)
    esquemas: dict[str, list[dict]] = field(default_factory=dict)


def normalizar(modelo: dict) -> dict:
    m = {"nome": modelo.get("nome") or "Sem nome", "material": modelo.get("material") or "PETG",
         "impressao": modelo.get("impressao") or "Automática", "operacoes": []}
    vistos = set()
    for i, op in enumerate(modelo.get("operacoes") or []):
        oid = str(op.get("id") or f"op{i + 1}")
        while oid in vistos:
            oid += "_"
        vistos.add(oid)
        m["operacoes"].append({"id": oid, "tipo": op.get("tipo"), "nome": op.get("nome") or "",
                               "params": dict(op.get("params") or {}), "ref": dict(op.get("ref") or {}),
                               "ativo": op.get("ativo", True) is not False})
    return m


_cache: "OrderedDict[str, tuple]" = OrderedDict()
CACHE_MAX = 256


def _chave_op(op: dict) -> str:
    extra = ""
    if op.get("tipo") == "importar":
        try:
            from . import modelos
            extra = str(modelos.caminho_arquivo(op["params"].get("arquivo", "")).stat().st_mtime)
        except Exception:
            extra = "?"
    if op.get("tipo") == "peca":
        try:
            extra = str(registro.obter(op["params"].get("peca", "")).arquivo.stat().st_mtime)
        except Exception:
            extra = "?"
    return json.dumps([op["tipo"], op["params"], op["ref"], op["ativo"], extra], sort_keys=True, default=str)


def construir(modelo: dict, ctx: Contexto | None = None) -> ResultadoModelo:
    """Recalcula o histórico. Guarda em cache o estado depois de cada prefixo: mudar a
    operação k não refaz as anteriores."""
    m = normalizar(modelo)
    ctx = ctx or Contexto.de(m["material"])
    res = ResultadoModelo(None, m)
    ops = m["operacoes"]
    solido = None
    h = hashlib.sha1(ctx.material.id.encode())
    for i, op in enumerate(ops):
        h.update(_chave_op(op).encode())
        chave = h.hexdigest()
        if chave in _cache:
            _cache.move_to_end(chave)
            solido, erro, sch, params = _cache[chave]
            res.esquemas[op["id"]] = sch
            op["params"] = params
            if erro:
                res.erros[op["id"]] = erro
            continue
        erro, sch = None, []
        anteriores = ops[:i]
        try:
            sch = [p.como_dict() for p in esquema(op, anteriores)]
            v = validar_params(op, anteriores)
            op["params"] = v
        except ErroParametro as exc:
            erro = str(exc)
        if erro is None and op["ativo"]:
            t = TIPOS[op["tipo"]]
            try:
                if t.aplicar:
                    novo = t.aplicar(solido, v, op["ref"], ctx, anteriores)
                else:
                    ferramenta, modo = t.ferramenta(v, op["ref"], ctx)
                    novo = combinar(solido, ferramenta, modo)
                if novo is None or not getattr(novo, "volume", 0) > 1e-9:
                    raise ErroOperacao("o resultado ficou vazio.")
                solido = novo
            except ErroOperacao as exc:
                erro = str(exc)
            except Exception as exc:
                erro = f"falhou: {type(exc).__name__}: {exc}"
        res.esquemas[op["id"]] = sch
        if erro:
            res.erros[op["id"]] = erro
        _cache[chave] = (solido, erro, sch, op["params"])
        if len(_cache) > CACHE_MAX:
            _cache.popitem(last=False)
    res.solido = solido
    return res


def catalogo() -> list[dict]:
    return [t.como_dict() for t in TIPOS.values()]
