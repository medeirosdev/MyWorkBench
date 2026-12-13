# forja (nome provisório)

Ferramenta para fazer peças, suportes e adaptadores 3D a partir de parâmetros. Gera:

- **STEP**: sólido editável em SolidWorks, Fusion, FreeCAD e Inventor;
- **3MF / STL**: para o fatiador, já na orientação de impressão e com checagens de imprimibilidade;
- **AI Assist**: você descreve a peça e o Claude CLI ou o `agy` escreve o código usando a biblioteca. A forja executa, checa e devolve os erros para a IA corrigir.

O kernel é o [build123d](https://github.com/gumyr/build123d), sobre OpenCASCADE.
O planejamento está em [../planejamento/](../planejamento/) e o sistema visual em [DESIGN.md](DESIGN.md).

## Instalar

```
uv venv -p 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

## Usar

```
.venv/bin/forja servidor                     # interface em http://127.0.0.1:8600
.venv/bin/forja listar
.venv/bin/forja check garra_deslizante -p largura=28
.venv/bin/forja build placa_breadboard -p espessura=12 --formatos step,3mf
.venv/bin/forja ia "abraçadeira de poste de 1/2 pol com aperto M4" --provedor claude
.venv/bin/forja ia "aumente a parede para 3 mm" --peca garra_deslizante --provedor agy
```

**Interface.** A tela mostra a peça, o painel de parâmetros e a barra da IA:

- os parâmetros redesenham a peça e as checagens na hora;
- **Ctrl K** abre a biblioteca;
- **Exportar** baixa STEP, 3MF ou STL;
- na barra da IA, **Editar** muda a peça aberta e **Nova** cria outra;
- duplo clique na vista reenquadra a peça.

## Peças

| Pasta | O que é |
|---|---|
| `src/forja/pecas/` | Biblioteca: garra deslizante (THMS600) e placa para breadboard |
| `pecas_usuario/` | Suas peças e as criadas pela IA; editar o arquivo atualiza a interface |

Uma peça é um arquivo `.py` que define `PECA = Peca(...)`, com:

- os parâmetros (`Param`);
- `construir(v, ctx)`, que devolve um sólido build123d;
- `checar(v, ctx, peca)`, opcional;
- a orientação de impressão.

Use [src/forja/pecas/garra_deslizante.py](src/forja/pecas/garra_deslizante.py) como modelo.

## Estrutura

```
src/forja/
  peca.py        Peca, Param, checagens (ok/aviso/erro)
  perfis.py      materiais (folgas) e impressora (perfil genérico 220 × 220 × 250 mm)
  biblioteca/    fixadores (DIN 912, ISO 4032, insertos), placas, rasgos, grades, padrões ópticos
  checagens/     mesa, balanço acima de 45°, pontes
  exportar/      STEP, 3MF, STL e a malha para a vista web
  motor.py       valida, constrói, orienta para impressão, checa
  registro.py    biblioteca + pecas_usuario/ (recarrega ao mudar)
  ia/            provedores claude/agy, contexto para a IA, laço gerar → validar → corrigir
  servidor.py    API FastAPI + interface
  web/           interface (three.js e fontes copiadas para funcionar offline)
tests/
```

## Segurança

O código das peças, inclusive o gerado pela IA, é Python executado na sua máquina. A forja valida cada rascunho
num subprocesso com tempo-limite antes de aceitá-lo. O servidor escuta só em `127.0.0.1`. A IA não grava
arquivos: os CLIs rodam numa pasta temporária vazia (o `claude` também sem ferramentas, com `--tools ""`), e quem grava é a forja.

## Testes

```
.venv/bin/python -m pytest -q
```
