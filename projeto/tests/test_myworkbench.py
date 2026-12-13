import math

import pytest
from build123d import import_step
from fastapi.testclient import TestClient

from myworkbench import motor, registro
from myworkbench.exportar import exportar, malha_web
from myworkbench.ia import laco
from myworkbench.ia.provedores import RespostaIA
from myworkbench.peca import ErroParametro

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
    from myworkbench import modelos
    monkeypatch.setattr(modelos, "PASTA", tmp_path)
    c = TestClient(__import__("myworkbench.servidor", fromlist=["app"]).app)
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
        self.respostas, self.prompts, self.pastas = list(respostas), [], []

    def pedir(self, prompt, *, schema, sistema="", sessao=None, pasta=None, ler=False):
        self.prompts.append(prompt)
        self.pastas.append((sorted(p.name for p in pasta.iterdir()) if pasta else None, ler))
        return RespostaIA({"explicacao": "feito", "modelo": self.respostas.pop(0)}, "s1")


def test_ia_modelo_corrige(monkeypatch):
    from myworkbench.ia import modelo_ia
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
from myworkbench.biblioteca import furo_passante
from myworkbench.peca import Param, Peca, ok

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


# ---------------------------------------------------------------- perfis novos, furo livre, importar, malha

def test_esboco_poligono_regular_e_oblongo():
    hexa = {"tipo": "regular", "u": 0, "v": 0, "lados": 6, "diametro": 10, "giro": 0}
    r = _gerar(_op("a", "esboco", {"perfis": [hexa]}, distancia=2))
    assert r.erros == {}
    assert r.solido.volume == pytest.approx(3 * math.sqrt(3) / 2 * 25 * 2, rel=1e-6)   # hexágono circunscrito r=5
    obl = {"tipo": "oblongo", "u": 0, "v": 0, "comprimento": 20, "largura": 6, "giro": 30}
    r = _gerar(_op("a", "esboco", {"perfis": [obl]}, distancia=1))
    assert r.erros == {}
    assert r.solido.volume == pytest.approx(20 * 6 + math.pi * 9, rel=1e-6)            # 20 = entre os centros das pontas
    r = _gerar(_op("a", "esboco", {"perfis": [{**hexa, "lados": 2}]}),
               _op("b", "esboco", {"perfis": [{**obl, "largura": 0}]}))
    assert set(r.erros) == {"a", "b"}


def test_furo_diametro_livre():
    base = _op("a", "caixa", comprimento=30, largura=30, altura=10)
    r = _gerar(base, _op("b", "furo", tipo="Diâmetro livre", diametro=6, z=10))
    assert r.erros == {}
    furos = [f for f in r.solido.faces() if f.geom_type.name == "CYLINDER"]
    assert len(furos) == 1 and furos[0].radius == pytest.approx(3 + 0.20 / 2)        # PETG: metade da folga por lado, como o rasgo
    assert all(e["id"] != "rosca" for e in r.esquemas["b"])
    assert any(e["id"] == "diametro" for e in r.esquemas["b"])


@pytest.fixture
def pasta_dados(tmp_path, monkeypatch):
    from myworkbench import modelos
    monkeypatch.setattr(modelos, "PASTA", tmp_path / "modelos")
    monkeypatch.setattr(modelos, "ARQUIVOS", tmp_path / "arquivos")
    return tmp_path


def _step_caixa(tmp_path, x=10, y=20, z=5, deslocar=(100, 0, 0)):
    from build123d import Box, Pos, export_step
    caminho = tmp_path / "fonte.step"
    export_step(Pos(*deslocar) * Box(x, y, z), str(caminho))
    return caminho.read_bytes()


def test_importar_step(pasta_dados):
    from myworkbench import modelos
    nome = modelos.salvar_arquivo("Peça do Colega.STP", _step_caixa(pasta_dados))
    assert nome == "peca_do_colega.step" and modelos.listar_arquivos() == [nome]
    r = _gerar(_op("a", "importar", arquivo=nome))
    assert r.erros == {}
    bb = r.solido.bounding_box()
    assert (bb.min.Z, bb.center().X, bb.size.X) == (pytest.approx(0), pytest.approx(0), pytest.approx(10))
    bb = _gerar(_op("a", "importar", arquivo=nome, origem="Do arquivo", escala=2)).solido.bounding_box()
    assert (bb.min.X, bb.max.X) == (pytest.approx(190), pytest.approx(210))      # escala em torno da origem do arquivo
    r = _gerar(_op("a", "importar", arquivo=nome), _op("b", "furo", tipo="Diâmetro livre", diametro=3, z=5))
    assert r.erros == {} and r.solido.volume < 10 * 20 * 5
    assert set(_gerar(_op("a", "importar", arquivo="sumiu.step"),
                      _op("b", "importar", arquivo="../x.step")).erros) == {"a", "b"}


def test_arquivos_rejeitados_e_nomes_repetidos(pasta_dados):
    from myworkbench import modelos
    with pytest.raises(ValueError):
        modelos.salvar_arquivo("x.stl", b"solid x")
    with pytest.raises(ValueError):
        modelos.salvar_arquivo("x.step", b"nada a ver")
    a = _step_caixa(pasta_dados)
    b = _step_caixa(pasta_dados, x=12)
    assert modelos.salvar_arquivo("suporte_80.step", a) == "suporte_80.step"
    assert modelos.salvar_arquivo("suporte_80.step", a) == "suporte_80.step"       # mesmo conteúdo: reaproveita
    assert modelos.salvar_arquivo("suporte_80.step", b) == "suporte_80_2.step"


def test_api_miniatura_duplicar_arquivos(pasta_dados):
    import base64
    c = TestClient(__import__("myworkbench.servidor", fromlist=["app"]).app)
    mid = c.post("/api/modelos", json={"nome": "Base"}).json()["id"]
    img = "data:image/webp;base64," + base64.b64encode(b"RIFF....WEBP").decode()
    assert c.get(f"/api/modelos/{mid}/miniatura").status_code == 404
    assert c.put(f"/api/modelos/{mid}/miniatura", json={"imagem": img}).status_code == 200
    assert c.get(f"/api/modelos/{mid}/miniatura").content == b"RIFF....WEBP"
    assert c.put(f"/api/modelos/{mid}/miniatura", json={"imagem": "javascript:x"}).status_code == 422
    assert c.put("/api/modelos/nao_existe/miniatura", json={"imagem": img}).status_code == 404
    copia = c.post(f"/api/modelos/{mid}/duplicar").json()["id"]
    assert copia != mid and c.get(f"/api/modelos/{copia}").json()["nome"] == "Base (cópia)"
    assert all(m["miniatura"] for m in c.get("/api/modelos").json())
    assert c.post("/api/modelos/nao_existe/duplicar").status_code == 404
    r = c.put("/api/arquivos", params={"nome": "Garra.step"}, content=_step_caixa(pasta_dados))
    assert r.status_code == 200 and r.json()["nome"] == "garra.step"
    assert c.get("/api/arquivos").json() == ["garra.step"]
    assert c.put("/api/arquivos", params={"nome": "Garra.step"}, content=b"oi").status_code == 422
    assert c.delete(f"/api/modelos/{mid}").status_code == 200
    assert not (pasta_dados / "modelos" / f"{mid}.webp").exists()


def test_malha_web_informa_faces_e_arestas_sem_costura():
    r = _gerar(_op("a", "caixa", comprimento=30, largura=30, altura=10),
               _op("b", "furo", tipo="Diâmetro livre", diametro=6, z=10))
    m = malha_web(r.solido)
    tipos = [f["t"] for f in m["faces_info"]]
    assert tipos.count("plano") == 6 and tipos.count("cilindro") == 1
    circulos = [a for a in m["arestas_info"] if a["t"] == "círculo"]
    assert len(circulos) == 2 and all(len(a["o"]) == 3 for a in circulos)
    assert len(m["arestas_info"]) == 12 + 2                      # a costura do cilindro não aparece


def test_desenho_2d_dxf_e_svg(tmp_path):
    import ezdxf
    r = _gerar(_op("a", "caixa", comprimento=40, largura=30, altura=10),
               _op("b", "furo", tipo="Diâmetro livre", diametro=6, z=10))
    dxf = exportar(r.solido, "dxf", tmp_path / "d.dxf", "d", "Placa")
    doc = ezdxf.readfile(dxf)
    camadas = {e.dxf.layer for e in doc.modelspace()}
    assert {"VISIVEL", "OCULTO", "TEXTO"} <= camadas
    circulos = [e for e in doc.modelspace() if e.dxftype() == "CIRCLE"]
    assert len(circulos) == 1 and circulos[0].dxf.radius == pytest.approx(3.1)       # o furo, visto de cima
    textos = [e.dxf.text for e in doc.modelspace() if e.dxftype() == "TEXT"]
    assert {"Frente", "Superior", "Lateral esquerda"} <= set(textos) and any("Placa" in t for t in textos)
    xs = [p for e in doc.modelspace().query("LINE[layer=='VISIVEL']") for p in (e.dxf.start.x, e.dxf.end.x)]
    assert max(xs) - min(xs) == pytest.approx(40 + max(12, 10) + 30, abs=0.01)       # frente + folga + lateral, 1:1
    svg = exportar(r.solido, "svg", tmp_path / "d.svg", "d", "Placa").read_text()
    assert 'width="' in svg and "mm" in svg.split("viewBox")[0] and 'id="oculto"' in svg


def test_migra_dados_do_nome_antigo(tmp_path, monkeypatch):
    from myworkbench import locais
    antigo, novo = tmp_path / "forja", tmp_path / "MyWorkBench"
    (antigo / "modelos").mkdir(parents=True)
    (antigo / "modelos" / "m.json").write_text("{}")
    (antigo / "pecas_usuario").mkdir()
    (antigo / "pecas_usuario" / "p.py").write_text("from forja.peca import Peca\nimport forja.biblioteca\nx = 'forja'\n")
    monkeypatch.setattr(locais, "CONGELADO", True)
    monkeypatch.setattr(locais, "ANTIGO", antigo)
    monkeypatch.setattr(locais, "DADOS", novo)
    monkeypatch.delenv("MYWORKBENCH_DADOS", raising=False)
    locais.preparar_dados()
    assert not antigo.exists() and (novo / "modelos" / "m.json").exists()
    assert (novo / "pecas_usuario" / "p.py").read_text() == (
        "from myworkbench.peca import Peca\nimport myworkbench.biblioteca\nx = 'forja'\n")
    locais.preparar_dados()                                     # segunda vez: nada muda
    assert (novo / "modelos" / "m.json").exists()


def test_todos_os_modulos_importam():
    import importlib
    import pkgutil
    import myworkbench
    nomes = [m.name for m in pkgutil.walk_packages(myworkbench.__path__, "myworkbench.")]
    assert "myworkbench.janela" in nomes
    for nome in nomes:
        importlib.import_module(nome)          # o PyInstaller pula em silêncio um módulo que não compila


def test_atalho_no_menu(tmp_path, monkeypatch):
    import sys
    from pathlib import Path
    from myworkbench import janela
    if not sys.platform.startswith("linux"):
        pytest.skip("atalho automático só no Linux")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    desktop = Path(janela.instalar_atalho())
    texto = desktop.read_text(encoding="utf-8")
    assert desktop == tmp_path / ".local/share/applications/myworkbench.desktop"
    assert "Name=MyWorkBench\n" in texto and "StartupWMClass=myworkbench\n" in texto
    assert (tmp_path / ".local/share/icons/hicolor/256x256/apps/myworkbench.png").exists()


# ---------------------------------------------------------------- documentos de referência para a IA

def _docx(caminho, paragrafos, tabela=(), imagem=b""):
    import zipfile
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    corpo = "".join(f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>" for t in paragrafos)
    if tabela:
        linhas = "".join("<w:tr>" + "".join(f"<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>" for c in l) + "</w:tr>"
                         for l in tabela)
        corpo += f"<w:tbl>{linhas}</w:tbl>"
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr("word/document.xml", f"<w:document {w}><w:body>{corpo}</w:body></w:document>")
        if imagem:
            z.writestr("word/media/image1.png", imagem)
            z.writestr("word/media/image2.emf", b"emf")
    return caminho


def test_caminhos_citados_no_pedido(tmp_path):
    from myworkbench.ia.anexos import caminhos_no_pedido
    pasta = tmp_path / "Meus Desenhos"
    pasta.mkdir()
    pdf = pasta / "suporte final.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    img = tmp_path / "foto.JPG"
    img.write_bytes(b"x")
    assert caminhos_no_pedido(f"replique a peça de {pdf} em PETG") == [pdf]           # com espaço e sem aspas
    assert caminhos_no_pedido(f'use "{pdf}" e \'{img}\'') == [pdf, img]
    assert caminhos_no_pedido(f"veja file://{str(pdf).replace(' ', '%20')}") == [pdf]
    assert caminhos_no_pedido("placa 40/20 mm, ver /nao/existe.pdf e x.pdf") == []


def test_anexos_salvar_e_preparar(tmp_path, monkeypatch):
    from myworkbench.ia import anexos
    monkeypatch.setattr(anexos, "PASTA", tmp_path / "anexos")
    monkeypatch.setattr(anexos, "localizar", lambda _: None)          # sem LibreOffice: Word vira texto + imagens
    with pytest.raises(anexos.ErroAnexo):
        anexos.salvar("planilha.xlsx", b"x")
    with pytest.raises(anexos.ErroAnexo):
        anexos.salvar("vazio.pdf", b"")
    assert anexos.salvar("Desenho Técnico.PDF", b"%PDF-1") == "desenho_tecnico.pdf"
    assert anexos.salvar("Desenho Técnico.pdf", b"%PDF-2") == "desenho_tecnico_2.pdf"
    with pytest.raises(anexos.ErroAnexo):
        anexos.caminho_salvo("../../etc/passwd")
    word = _docx(tmp_path / "Pedido.docx", ["Placa 80 x 40 x 5 mm", "Quatro furos M4"], [["Furo", "X", "Y"], ["1", "10", "10"]],
                 imagem=b"\x89PNG")
    nota = tmp_path / "nota.md"
    nota.write_text("espessura 5 mm")
    destino = tmp_path / "ia"
    destino.mkdir()
    feitos = anexos.preparar([anexos.caminho_salvo("desenho_tecnico.pdf"), word, nota], destino)
    assert [f.arquivos for f in feitos] == [["desenho_tecnico.pdf"], ["pedido.txt", "pedido_imagem_1.png"], ["nota.txt"]]
    texto = (destino / "pedido.txt").read_text(encoding="utf-8")
    assert "Placa 80 x 40 x 5 mm" in texto and "Furo | X | Y" in texto
    assert "vetorial" in feitos[1].nota
    odt = word.with_suffix(".odt")
    odt.write_bytes(b"x")
    with pytest.raises(anexos.ErroAnexo, match="LibreOffice"):          # sem LibreOffice, só o Word tem plano B
        anexos.preparar([odt], destino)
    prompt = anexos.descrever(feitos)
    assert "Read" in prompt and "Pedido.docx" in prompt and "pedido_imagem_1.png" in prompt


def test_ia_le_documento(tmp_path, monkeypatch):
    from myworkbench.ia import modelo_ia
    pdf = tmp_path / "Peça do fornecedor.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    bom = {"nome": "Peça", "operacoes": [_op("op1", "caixa", comprimento=80, largura=40, altura=5)]}
    falso = FalsoModelo([bom])
    monkeypatch.setattr(modelo_ia, "provedor", lambda _id: falso)
    r = modelo_ia.executar("replique a peça", {"nome": "x", "operacoes": []}, anexos=[pdf])
    assert r.ok and r.anexos == ["Peça do fornecedor.pdf"]
    assert falso.pastas == [(["peca_do_fornecedor.pdf"], True)]          # a IA roda na pasta com a cópia e só lê
    assert "Documentos de referência" in falso.prompts[0]
    falso = FalsoModelo([bom])
    monkeypatch.setattr(modelo_ia, "provedor", lambda _id: falso)
    assert modelo_ia.executar("uma placa", {"nome": "x", "operacoes": []}).ok
    assert falso.pastas == [(None, False)]                                # sem documento: pasta vazia, sem ferramentas


def test_api_anexo_e_caminho_no_pedido(tmp_path, monkeypatch):
    from myworkbench.ia import anexos, modelo_ia
    monkeypatch.setattr(anexos, "PASTA", tmp_path / "anexos")
    c = TestClient(__import__("myworkbench.servidor", fromlist=["app"]).app)
    r = c.put("/api/anexos", params={"nome": "Croqui.png"}, content=b"\x89PNG...")
    assert r.status_code == 200 and r.json()["nome"] == "croqui.png"
    assert c.put("/api/anexos", params={"nome": "x.exe"}, content=b"MZ").status_code == 422
    outro = tmp_path / "Pasta X" / "medidas.txt"
    outro.parent.mkdir()
    outro.write_text("placa 30 x 30")
    bom = {"nome": "Placa", "operacoes": [_op("op1", "caixa", comprimento=30, largura=30, altura=3)]}
    falso = FalsoModelo([bom])
    monkeypatch.setattr(modelo_ia, "provedor", lambda _id: falso)
    r = c.post("/api/ia/modelo", json={"pedido": f"faça como em {outro}", "modelo": {"operacoes": []}, "anexos": ["croqui.png"]})
    assert r.status_code == 200 and r.json()["ok"]
    assert r.json()["anexos"] == ["croqui.png", "medidas.txt"]
    assert falso.pastas == [(["croqui.png", "medidas.txt"], True)]
    assert c.post("/api/ia/modelo", json={"pedido": "x", "modelo": {}, "anexos": ["../segredo.pdf"]}).status_code == 422
