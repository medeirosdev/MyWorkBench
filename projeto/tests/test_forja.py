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


def test_api():
    c = TestClient(__import__("forja.servidor", fromlist=["app"]).app)
    est = c.get("/api/estado").json()
    assert {"garra_deslizante", "placa_breadboard"} <= {p["id"] for p in est["pecas"]}
    r = c.post("/api/pecas/garra_deslizante/gerar", json={"valores": {"largura": 30}, "material": "PLA"})
    assert r.status_code == 200 and r.json()["dimensoes"][1] == pytest.approx(30)
    assert c.post("/api/pecas/garra_deslizante/gerar", json={"valores": {"largura": 999}}).status_code == 422
    r = c.post("/api/pecas/garra_deslizante/exportar", json={"formato": "step"})
    assert r.status_code == 200 and b"ISO-10303-21" in r.content[:200]
    assert c.get("/api/pecas/nao_existe").status_code == 404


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
