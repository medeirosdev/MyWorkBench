# MyWorkBench: referência técnica

A apresentação, com imagens e instalação, está no [README principal](../README.md). Aqui fica o que interessa a quem mexe no código.

Modelador de peças, suportes e adaptadores 3D. Você cria do zero ou parte de uma peça da biblioteca, e cada passo
(caixa, cilindro, furo, filete, casca, padrão...) fica num histórico que se edita a qualquer momento. Gera:

- **STEP**: sólido editável em SolidWorks, Fusion, FreeCAD e Inventor;
- **3MF / STL**: para o fatiador, já na orientação de impressão e com checagens de imprimibilidade;
- **DXF / SVG**: desenho 2D com três vistas em escala 1:1 (1º diedro), para corte a laser, CNC ou para imprimir;
- **AI Assist**: você descreve a peça ou a mudança, e o Claude CLI ou o `agy` devolve o histórico de operações. O MyWorkBench recalcula, checa e devolve os erros para a IA corrigir.

O kernel é o [build123d](https://github.com/gumyr/build123d), sobre OpenCASCADE.
O planejamento está em [../planejamento/](../planejamento/) e o sistema visual em [DESIGN.md](DESIGN.md).

## Programa (executável)

```
./empacotar/construir.sh          # gera dist/myworkbench/ (≈ 650 MB, sem precisar de Python) e dist/myworkbench-linux-x86_64.tar.gz
dist/myworkbench/myworkbench                  # abre o MyWorkBench numa janela própria
dist/myworkbench/myworkbench atalho           # põe o MyWorkBench no menu de aplicativos, com ícone
```

A janela usa o motor do Chrome/Chromium/Edge instalado, em modo aplicativo (sem abas nem barra de endereço) e
com um perfil só do MyWorkBench. O servidor local fica escondido e encerra quando a janela fecha. No executável, os
dados ficam em `~/MyWorkBench/` (modelos, peças em código, exportações); na primeira execução ele copia os exemplos de
[exemplos/](exemplos/). Para gerar a versão de Windows, rode `empacotar\construir.bat` num Windows (o
PyInstaller não gera executável para outro sistema).

## Instalar (desenvolvimento)

```
uv venv -p 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

## Usar

```
.venv/bin/mwb                              # abre o programa numa janela
.venv/bin/mwb servidor                     # só o servidor, em http://127.0.0.1:8600 (desenvolvimento)
.venv/bin/mwb listar
.venv/bin/mwb check garra_deslizante -p largura=28
.venv/bin/mwb build placa_breadboard -p espessura=12 --formatos step,3mf
.venv/bin/mwb ia "abraçadeira de poste de 1/2 pol com aperto M4" --provedor claude
.venv/bin/mwb ia "aumente a parede para 3 mm" --peca garra_deslizante --provedor agy
```

**Interface.** A tela mostra a peça, as ferramentas à esquerda, o histórico com o editor à direita e a barra da IA embaixo.

| Ação | Como |
|---|---|
| Esboço | clique na mesa ou numa face; desenhe com **L**inha, **R**etângulo, **C**írculo, **P**olígono regular, **O**blongo (**S** seleciona). A grade e os pontos atraem o cursor; perfil dentro de perfil vira furo. Para medida exata, digite durante o desenho: `25` (diâmetro, comprimento), `40x20` (retângulo, oblongo), `30@45` (linha com ângulo) e **Enter**. **Enter** sem número conclui. Depois, extrude (para fora, para dentro, simétrico, ou 0 = atravessar) ou revolva |
| Caixa, cilindro, cone, esfera | escolha a ferramenta e clique na mesa ou numa face (o sólido nasce apoiado nela) |
| Furo, rasgo, texto | escolha a ferramenta e clique na face de entrada. O furo pode ser para parafuso (rebaixado, passante, porca, inserto) ou de diâmetro livre |
| Importar STEP | arraste um `.step` para a vista (ou Ctrl K → Importar). A peça de outro CAD vira um passo, que pode ser furado, cortado e arredondado; tem escala (25,4 para polegadas) |
| Filete, chanfro | clique nas arestas; **Enter** conclui. Também dá para usar "Todas" ou "Verticais" |
| Casca | clique nas faces que ficam abertas |
| Espelhar, padrão, mover | entram no fim do histórico; ajuste no editor |
| Editar um passo | clique nele no histórico. O olho desliga o passo; **Delete** apaga; **Ctrl D** duplica; arraste para mudar a ordem |
| Desfazer / refazer | **Ctrl Z** / **Ctrl Shift Z** |
| Medir | **M**, e clique em dois pontos: vértices, centros de furo, arestas ou faces. Mostra a distância e ΔX/ΔY/ΔZ; entre faces planas paralelas, a distância entre os planos |
| Corte | **C** corta a vista num plano X, Y ou Z, com o deslizador (só a vista; a peça não muda) |
| Raio-X | **X** deixa a peça translúcida, para ver furos e alojamentos por dentro |
| Biblioteca, modelos, novo, duplicar | **Ctrl K** (a lista mostra a miniatura de cada modelo) |
| Documento para a IA | clipe na barra da IA, arrastar para a vista, ou o caminho escrito no pedido. PDF e imagens vão como estão; Word/LibreOffice viram PDF (`ia/anexos.py`) |
| Atalhos | **?** |
| Exportar | STEP, 3MF, STL, ou desenho DXF/SVG |

Cada modelo é salvo sozinho em `modelos/<id>.json`, com a miniatura em `<id>.webp` (no executável,
`~/MyWorkBench/modelos/`). Os STEP importados ficam em `arquivos/`. Apagar manda o modelo para `modelos/.lixeira/`. A pasta `modelos/` é dado local e não vai para o git; os exemplos ficam em `exemplos/`.

## Peças da biblioteca

As peças da biblioteca são modelos paramétricos em código: entram no histórico como um passo, com os seus parâmetros, e
dá para continuar modelando por cima.

| Pasta | O que é |
|---|---|
| `src/myworkbench/pecas/` | Biblioteca: garra deslizante (THMS600) e placa para breadboard |
| `pecas_usuario/` | Suas peças em código e as que o `mwb ia` criar; editar o arquivo atualiza a interface |

Uma peça é um arquivo `.py` que define `PECA = Peca(...)`, com:

- os parâmetros (`Param`);
- `construir(v, ctx)`, que devolve um sólido build123d;
- `checar(v, ctx, peca)`, opcional;
- a orientação de impressão.

Use [src/myworkbench/pecas/garra_deslizante.py](src/myworkbench/pecas/garra_deslizante.py) como modelo.

## Estrutura

```
src/myworkbench/
  peca.py        Peca, Param, checagens (ok/aviso/erro)
  perfis.py      materiais (folgas) e impressora (perfil genérico 220 × 220 × 250 mm)
  biblioteca/    fixadores (DIN 912, ISO 4032, insertos), placas, rasgos, grades, padrões ópticos
  checagens/     mesa, balanço acima de 45°, pontes
  exportar/      STEP, 3MF, STL, desenho 2D (DXF/SVG) e a malha para a vista web
  modelo.py      operações do modelador e o recálculo do histórico (com cache por prefixo)
  modelos.py     modelos salvos em modelos/*.json
  motor.py       valida, constrói, orienta para impressão (automática), checa
  registro.py    biblioteca + pecas_usuario/ (recarrega ao mudar)
  ia/            provedores claude/agy; IA sobre o histórico (modelo_ia) e sobre peças em código (laco)
  servidor.py    API FastAPI + interface
  janela.py      lançador: servidor escondido + janela em modo aplicativo; atalho no menu
  locais.py      onde ficam os dados (projeto/ no código-fonte, ~/MyWorkBench no executável)
  web/           interface (three.js e fontes copiadas para funcionar offline)
tests/
empacotar/       receita do PyInstaller, ícones, construir.sh / construir.bat
exemplos/        modelos e peças copiados para ~/MyWorkBench na primeira execução
```

## Segurança

Na interface, a IA só devolve dados (o histórico em JSON), nunca código. O código das peças em `pecas_usuario/`, inclusive o gerado por `mwb ia`, é Python executado na sua máquina. O MyWorkBench valida cada rascunho
num subprocesso com tempo-limite antes de aceitá-lo. O servidor escuta só em `127.0.0.1`. A IA não grava
arquivos: os CLIs rodam numa pasta temporária vazia (o `claude` também sem ferramentas, com `--tools ""`), e quem grava é o MyWorkBench.

## Testes

```
.venv/bin/python -m pytest -q
```
