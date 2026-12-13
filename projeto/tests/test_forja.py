import math

import pytest
from build123d import import_step
from fastapi.testclient import TestClient

from forja import motor, registro
from forja.exportar import exportar, malha_web
from forja.ia import laco
from forja.ia.provedores import RespostaIA
from forja.peca import ErroParametro

BIBLIOTECA = [e.peca for e in registro.listar()[0] if e.origem == "biblioteca"]


@pytest.mark.parametrize("peca", BIBLIOTECA, ids=lambda p: p.id)
def test_peca_padrao_e_valida_e_imprimivel(peca):
    r = motor.gerar(peca)
    assert r.solido.is_valid
    assert r.volume_cm3 > 0
    assert not r.erros, [c.texto for c in r.erros]
    assert r.solido_impressao.bounding_box().min.Z == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("peca", BIBLIOTECA, ids=lambda p: p.id)
def test_step_volta_como_solido(peca, tmp_path):
    r = motor.gerar(peca)
    arq = exportar(r.solido, "step", tmp_path / "p.step", peca.id)
    lido = import_step(str(arq))
    assert lido.volume == pytest.approx(r.solido.volume, rel=1e-3)
    for fmt in ("stl", "3mf"):
        assert exportar(r.solido_impressao, fmt, tmp_path / f"p.{fmt}").stat().st_size > 1000


def test_malha_web_tem_triangulos_e_arestas():
    m = malha_web(motor.gerar(registro.obter("garra_deslizante").peca).solido)
    assert len(m["indices"]) % 3 == 0 and len(m["indices"]) > 100
    assert len(m["arestas"]) % 6 == 0 and len(m["arestas"]) > 0


def test_parametro_fora_da_faixa():
    peca = registro.obter("garra_deslizante").peca
    with pytest.raises(ErroParametro):
        motor.gerar(peca, {"largura": 500})
    with pytest.raises(ErroParametro):
        motor.gerar(peca, {"nao_existe": 1})


def test_checagem_pega_parede_fina():
    r = motor.gerar(registro.obter("garra_deslizante").peca, {"profundidade": 10, "parafuso": "M5"})
    assert any("parede" in c.texto for c in r.erros)


def test_garra_imprime_sem_balanco():
    r = motor.gerar(registro.obter("garra_deslizante").peca)
    assert not any("balanço" in c.texto for c in r.checagens if c.nivel != "ok")


def _op(id, tipo, ref=None, /, **params):
    return {"id": id, "tipo": tipo, "params": params, "ref": ref or {}}


def _gerar(*ops):
    return motor.gerar_modelo({"nome": "t", "operacoes": list(ops)})


def test_modelo_do_zero():
    r = _gerar(_op("a", "caixa", comprimento=40, largura=20, altura=10),
               _op("b", "cilindro", diametro=10, altura=15, z=10),
               _op("c", "furo", rosca="M3", tipo="Passante", x=12, z=10),
               _op("d", "filete", raio=2, selecao="Verticais"),
               _op("e", "chanfro", {"arestas": [[0, 10, 10]]}, distancia=0.5, selecao="Escolhidas"))
    assert r.erros == {}
    assert r.solido.is_valid
    x, y, z = r.resumo()["dimensoes"]
    assert (x, y, z) == (pytest.approx(40), pytest.approx(20), pytest.approx(25))
    assert r.solido.volume < 40 * 20 * 10 + 3.1416 * 25 * 15


def test_erro_fica_na_operacao():
    r = _gerar(_op("a", "caixa"), _op("b", "furo", rosca="M99", z=10),
               _op("c", "filete", {"arestas": [[500, 500, 500]]}, raio=1, selecao="Escolhidas"),
               _op("d", "cilindro", diametro=5, altura=5, z=10))
    assert set(r.erros) == {"b", "c"}
    assert r.solido is not None and r.solido.is_valid      # as outras continuam valendo
    assert r.resumo()["dimensoes"][2] == pytest.approx(15)


def test_operacao_inativa_nao_conta():
    base = _op("a", "caixa", comprimento=30, largura=30, altura=5)
    furo = {**_op("b", "cilindro", diametro=10, altura=5, modo="Remover"), "ativo": False}
    assert _gerar(base, furo).solido.volume == pytest.approx(30 * 30 * 5)


def test_padrao_linear_e_circular():
    base = _op("a", "caixa", comprimento=60, largura=60, altura=5)
    um = _gerar(base, _op("b", "cilindro", diametro=4, altura=5, x=20, modo="Remover")).solido.volume
    lin = _gerar(base, _op("b", "cilindro", diametro=4, altura=5, x=-20, modo="Remover"),
                 _op("c", "padrao", alvo="b", tipo="Linear", quantidade=3, direcao="X", passo=15)).solido.volume
    cir = _gerar(base, _op("b", "cilindro", diametro=4, altura=5, x=20, modo="Remover"),
                 _op("c", "padrao", alvo="b", tipo="Circular", quantidade=6, direcao="Z", angulo=360)).solido.volume
    furo = 60 * 60 * 5 - um
    assert 60 * 60 * 5 - lin == pytest.approx(3 * furo, rel=1e-3)
    assert 60 * 60 * 5 - cir == pytest.approx(6 * furo, rel=1e-3)


def test_casca_com_face_aberta():
    r = _gerar(_op("a", "caixa", comprimento=30, largura=30, altura=20),
               _op("b", "casca", {"faces": [[0, 0, 20]]}, espessura=2))
    assert r.erros == {}
    assert r.solido.volume == pytest.approx(30 * 30 * 20 - 26 * 26 * 18, rel=0.02)


def test_espelhar_e_mover():
    r = _gerar(_op("a", "caixa", comprimento=10, largura=10, altura=10, x=10),
               _op("b", "espelhar", plano="YZ (espelha X)", manter=True),
               _op("c", "mover", dz=5))
    assert r.erros == {}
    bb = r.solido.bounding_box()
    assert (bb.min.X, bb.max.X, bb.min.Z) == (pytest.approx(-15), pytest.approx(15), pytest.approx(5))


def test_peca_da_biblioteca_como_operacao():
    garra = motor.gerar(registro.obter("garra_deslizante").peca)
    r = _gerar(_op("a", "peca", peca="garra_deslizante"))
    assert r.erros == {}
    assert r.solido.volume == pytest.approx(garra.solido.volume)
    assert any(p["id"] == "largura" for p in r.esquemas["a"])      # parâmetros da peça viram da operação


RET = {"tipo": "retangulo", "u": 0, "v": 0, "largura": 40, "altura": 30, "raio": 0}


def test_esboco_furo_e_ilha():
    perfis = [RET, {"tipo": "circulo", "u": 0, "v": 0, "diametro": 20}, {"tipo": "circulo", "u": 0, "v": 0, "diametro": 8}]
    r = _gerar(_op("a", "esboco", {"perfis": perfis}, distancia=5))
    assert r.erros == {}
    area = 40 * 30 - math.pi * 100 + math.pi * 16          # o círculo vira furo, a ilha volta a ser sólido
    assert r.solido.volume == pytest.approx(area * 5, rel=1e-6)


@pytest.mark.parametrize("sentido,zmin,zmax", [("Normal", 0, 6), ("Automático", 0, 6), ("Inverso", -6, 0), ("Simétrico", -3, 3)])
def test_esboco_sentidos(sentido, zmin, zmax):
    bb = _gerar(_op("a", "esboco", {"perfis": [RET]}, distancia=6, sentido=sentido)).solido.bounding_box()
    assert (bb.min.Z, bb.max.Z) == (pytest.approx(zmin), pytest.approx(zmax))


def test_esboco_corte_passante_numa_face():
    base = _op("a", "caixa", comprimento=40, largura=30, altura=10)
    furo = _op("b", "esboco", {"perfis": [{"tipo": "poligono", "pontos": [[-3, -3], [3, -3], [0, 4]]}]},
               distancia=0, modo="Remover", z=10)
    r = _gerar(base, furo)
    assert r.erros == {}
    assert r.solido.volume == pytest.approx(40 * 30 * 10 - 0.5 * 6 * 7 * 10, rel=1e-6)


def test_esboco_revolver_e_cantos():
    r = _gerar(_op("a", "esboco", {"perfis": [{"tipo": "retangulo", "u": 12, "v": 5, "largura": 4, "altura": 10}]},
                   operacao="Revolver", eixo="V"))
    assert r.solido.volume == pytest.approx(math.pi * (14 ** 2 - 10 ** 2) * 10, rel=1e-6)
    arred = _gerar(_op("a", "esboco", {"perfis": [{**RET, "raio": 5}]}, distancia=1)).solido.volume
    assert arred == pytest.approx(40 * 30 - (4 - math.pi) * 25, rel=1e-6)


def test_esboco_erros_e_padrao():
    r = _gerar(_op("a", "esboco", {}), _op("b", "esboco", {"perfis": [{"tipo": "poligono", "pontos": [[0, 0], [1, 1]]}]}),
               _op("c", "esboco", {"perfis": [{**RET, "raio": 20}]}), _op("d", "esboco", {"perfis": [RET]}, distancia=0))
    assert set(r.erros) == {"a", "b", "c", "d"}
    assert "perfil 1" in r.erros["b"] and "raio" in r.erros["c"]
    furo = _op("b", "esboco", {"perfis": [{"tipo": "circulo", "u": -15, "v": 0, "diametro": 4}]}, distancia=0, modo="Remover", z=10)
    r = _gerar(_op("a", "caixa", comprimento=40, largura=30, altura=10), furo,
               _op("c", "padrao", alvo="b", tipo="Linear", quantidade=4, direcao="X", passo=10))
    assert r.erros == {}
    assert r.solido.volume == pytest.approx(40 * 30 * 10 - 4 * math.pi * 4 * 10, rel=1e-6)


def test_api(tmp_path, monkeypatch):
    from forja import modelos
    monkeypatch.setattr(modelos, "PASTA", tmp_path)
    c = TestClient(__import__("forja.servidor", fromlist=["app"]).app)
    est = c.get("/api/estado").json()
    assert {"garra_deslizante", "placa_breadboard"} <= {p["id"] for p in est["pecas"]}
    assert {"caixa", "furo", "filete", "casca", "padrao"} <= {o["id"] for o in est["operacoes"]}
    mid = c.post("/api/modelos", json={"nome": "Meu suporte"}).json()["id"]
    doc = {"nome": "Meu suporte", "operacoes": [_op("a", "caixa"), _op("b", "furo", z=10)]}
    assert c.put(f"/api/modelos/{mid}", json={"modelo": doc}).status_code == 200
    assert c.get(f"/api/modelos/{mid}").json()["operacoes"][1]["tipo"] == "furo"
    assert [m["id"] for m in c.get("/api/modelos").json()] == [mid]
    r = c.post("/api/modelo/gerar", json={"modelo": doc}).json()
    assert r["erros"] == {} and r["malha"]["indices"] and r["dimensoes"] == [40, 20, 10]
    r = c.post("/api/modelo/exportar", json={"modelo": doc, "formato": "step"})
    assert r.status_code == 200 and b"ISO-10303-21" in r.content[:200]
    vazio = c.post("/api/modelo/gerar", json={"modelo": {"operacoes": []}}).json()
    assert vazio["malha"] is None
    assert c.post("/api/modelo/exportar", json={"modelo": {"operacoes": []}, "formato": "stl"}).status_code == 422
    assert c.post("/api/modelos", json={"nome": "x", "peca": "garra_deslizante"}).json()["modelo"]["operacoes"][0]["tipo"] == "peca"
    assert c.delete(f"/api/modelos/{mid}").status_code == 200
    assert c.get(f"/api/modelos/{mid}").status_code == 404
    assert c.get("/api/pecas/nao_existe").status_code == 404


class FalsoModelo:
    def __init__(self, respostas):
        self.respostas, self.prompts = list(respostas), []

    def pedir(self, prompt, *, schema, sistema="", sessao=None):
        self.prompts.append(prompt)
        return RespostaIA({"explicacao": "feito", "modelo": self.respostas.pop(0)}, "s1")


def test_ia_modelo_corrige(monkeypatch):
    from forja.ia import modelo_ia
    ruim = {"nome": "Calço", "operacoes": [_op("op1", "caixa"), _op("op2", "furo", rosca="M99", z=10)]}
    bom = {"nome": "Calço", "operacoes": [_op("op1", "caixa"), _op("op2", "furo", rosca="M3", z=10)]}
    falso = FalsoModelo([ruim, bom])
    monkeypatch.setattr(modelo_ia, "provedor", lambda _id: falso)
    r = modelo_ia.executar("um calço com furo", {"nome": "x", "operacoes": []})
    assert r.ok, r.erro
    assert [t["ok"] for t in r.tentativas] == [False, True]
    assert "op2" in falso.prompts[1]
    assert r.modelo["operacoes"][1]["params"]["rosca"] == "M3"


CODIGO_BOM = '''
from build123d import Align, Box, Pos
from forja.biblioteca import furo_passante
from forja.peca import Param, Peca, ok

def construir(v, ctx):
    p = Box(v["lado"], v["lado"], 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return p - Pos(0, 0, 5) * furo_passante("M3", 6)

PECA = Peca(id="qualquer", nome="Calço", parametros=[Param("lado", "Lado", 20, min=10, max=50)],
            construir=construir, checar=lambda v, ctx, p: [ok("teste")])
'''


class Falso:
    """Provedor de teste: devolve as respostas da lista, uma por chamada."""
    def __init__(self, codigos):
        self.codigos, self.prompts = list(codigos), []

    def pedir(self, prompt, *, schema, sistema="", sessao=None):
        self.prompts.append(prompt)
        return RespostaIA({"id": "calco_teste", "nome": "Calço", "explicacao": "ok", "codigo": self.codigos.pop(0)}, "s1")


def test_laco_ia_corrige_e_salva(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "PASTA_USUARIO", tmp_path)
    falso = Falso(["isto não é python (", CODIGO_BOM])
    monkeypatch.setattr(laco, "provedor", lambda _id: falso)
    r = laco.executar("um calço quadrado com furo M3")
    assert r.ok, r.erro
    assert [t.ok for t in r.tentativas] == [False, True]
    assert "falhou ao executar" in falso.prompts[1]
    assert (tmp_path / "calco_teste.py").exists()
    assert registro.obter("calco_teste").origem == "usuario"


def test_laco_ia_desiste(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "PASTA_USUARIO", tmp_path)
    monkeypatch.setattr(laco, "provedor", lambda _id: Falso(["raise SystemExit(3)"] * 2))
    r = laco.executar("x", max_tentativas=2)
    assert not r.ok and len(r.tentativas) == 2
    assert not list(tmp_path.glob("*.py"))
