<p align="center">
  <img src="docs/imagens/logo.svg" width="112" alt="Logo do MyWorkBench: uma peça sobre uma bancada">
</p>

<h1 align="center">MyWorkBench</h1>

<p align="center">
  <b>Modelador de peças 3D para a bancada do laboratório.</b><br>
  Desenhe, fure, arredonde e exporte para o CAD, para a impressora 3D e para a oficina.
</p>

<p align="center">
  <a href="#o-que-ele-faz">O que ele faz</a> ·
  <a href="#instalar">Instalar</a> ·
  <a href="#como-usar">Como usar</a> ·
  <a href="#assistente-de-ia">Assistente de IA</a> ·
  <a href="#desenvolvimento">Desenvolvimento</a>
</p>

<br>

<p align="center">
  <img src="docs/imagens/tela.webp" alt="Tela principal do MyWorkBench com um suporte de sensor em L, o histórico de operações e o editor do furo M4">
</p>

<br>

O MyWorkBench é um programa para criar suportes, adaptadores, garras e outras peças funcionais. Cada passo do
modelo (uma caixa, um furo, um filete, um esboço extrudado) fica num **histórico editável**: mude a medida de
qualquer passo, desligue, reordene, e o modelo se refaz na hora. O resultado sai como **STEP** para qualquer CAD,
**3MF/STL** para o fatiador e **DXF/SVG** para corte a laser ou para imprimir em papel.

Tudo roda na sua máquina, sem conta nem internet. O núcleo geométrico é o
[build123d](https://github.com/gumyr/build123d), sobre o OpenCASCADE, o mesmo kernel de CADs profissionais.
Por isso o STEP exportado é um sólido de verdade, que abre editável no SolidWorks, Fusion, Inventor ou FreeCAD.

<br>

## O que ele faz

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/imagens/esboco.webp" alt="Esboço numa face da peça com hexágono, círculo, retângulo e um oblongo sendo desenhado com a medida digitada">
      <p><b>Esboço 2D em qualquer face</b><br>
      Linha, retângulo, círculo, polígono regular e oblongo, com a grade e os pontos atraindo o cursor. Digite a
      medida enquanto desenha (<code>25</code>, <code>40x20</code>, <code>30@45</code>). Depois, extrude para fora,
      para dentro ou atravessando, ou revolva em torno de um eixo.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/imagens/medir.webp" alt="Ferramenta de medir mostrando 30 mm entre os centros de dois furos">
      <p><b>Medir</b><br>
      Clique em dois pontos: cantos, centros de furo, arestas ou faces. Aparecem a distância e os deslocamentos
      em X, Y e Z. Entre faces planas paralelas, mede a distância entre os planos.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/imagens/corte.webp" alt="Vista em corte passando pelo furo rebaixado e pela nervura">
      <p><b>Corte</b><br>
      Fatie a vista num plano X, Y ou Z com um deslizador para conferir paredes, rebaixos e alojamentos de porca.
      A face cortada aparece em cor; a peça em si não muda.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/imagens/raiox.webp" alt="Peça translúcida em raio-X mostrando os furos por dentro">
      <p><b>Raio-X</b><br>
      Deixa a peça translúcida, para ver furos, rasgos e cavidades através do material.</p>
    </td>
  </tr>
</table>

### Ferramentas de modelagem

| Grupo | Ferramentas |
|---|---|
| **Sólidos** | Caixa, cilindro, cone, esfera, esboço extrudado ou revolvido, peça da biblioteca, STEP importado. Cada um pode adicionar, remover ou fazer interseção |
| **Recursos** | Furo para parafuso métrico (cabeça rebaixada, passante, porca, inserto) ou de diâmetro livre; rasgo oblongo; texto gravado ou em relevo. Entram pela face clicada |
| **Modificar** | Filete e chanfro (nas arestas clicadas, em todas ou só nas verticais), casca, espelhar, padrão linear e circular, mover |
| **Histórico** | Editar qualquer passo, desligar, apagar, duplicar, arrastar para mudar a ordem, desfazer e refazer |

As folgas de impressão (PETG, PLA, ASA) já entram nos furos e encaixes. Antes de exportar, o programa confere
se a peça cabe na mesa, se tem balanços acima de 45° e pontes longas, e escolhe sozinho a orientação de
impressão com menos suporte.

### Biblioteca e importação

<p align="center">
  <img src="docs/imagens/biblioteca.webp" alt="Biblioteca aberta com Ctrl K, com ações e a lista de modelos com miniaturas">
</p>

**Ctrl K** abre a biblioteca: seus modelos com miniatura, peças prontas (garra deslizante, placa para breadboard
óptica) e as ações do programa. Para trabalhar sobre uma peça feita em outro CAD, **arraste o arquivo `.step`
para a vista**: ela entra no histórico e pode ser furada, cortada e arredondada como qualquer outra.

### Desenho 2D

<p align="center">
  <img src="docs/imagens/desenho.webp" width="560" alt="Desenho técnico com as vistas frontal, lateral esquerda e superior do suporte, em 1º diedro">
</p>

O menu **Exportar** também gera o desenho técnico da peça: três vistas em escala 1:1, no 1º diedro (padrão ABNT),
com as arestas ocultas tracejadas. O **DXF** separa visível, oculto e texto em camadas, para a cortadora a laser
ou a CNC. O **SVG** sai em milímetros reais: impresso a 100 %, a régua confere com a peça.

### Formatos de saída

| Formato | Para quê |
|---|---|
| **STEP** | Sólido editável em SolidWorks, Fusion, Inventor, FreeCAD |
| **3MF** | Fatiador, com unidades e já na orientação de impressão |
| **STL** | Qualquer impressora 3D |
| **DXF** | Três vistas 1:1 em camadas, para corte a laser e CNC |
| **SVG** | Três vistas 1:1, para imprimir ou documentar |

<br>

## Instalar

O MyWorkBench vira um programa comum, com ícone no menu de aplicativos e janela própria. Precisa de **Linux
x86_64** e do **Google Chrome, Chromium ou Microsoft Edge** instalado: a janela usa o motor do navegador em modo
aplicativo, sem abas nem barra de endereço.

**1. Gerar o programa** (uma vez; precisa do Python 3.12 e do [uv](https://docs.astral.sh/uv/)):

```bash
git clone https://github.com/medeirosdev/MyWorkBench.git
cd MyWorkBench/projeto
uv venv -p 3.12 .venv
uv pip install --python .venv/bin/python -e ".[empacotar]"
./empacotar/construir.sh
```

O resultado é `dist/myworkbench/` e o pacote `dist/myworkbench-linux-x86_64.tar.gz` (cerca de 160 MB, com
tudo dentro: quem recebe não precisa de Python).

**2. Instalar na sua pasta pessoal e criar o atalho no menu:**

```bash
mkdir -p ~/.local/opt
tar -xzf dist/myworkbench-linux-x86_64.tar.gz -C ~/.local/opt
~/.local/opt/myworkbench/myworkbench atalho
```

Pronto: procure **MyWorkBench** no menu de aplicativos. Para abrir também pelo terminal com `mwb`:

```bash
mkdir -p ~/.local/bin && ln -sf ~/.local/opt/myworkbench/myworkbench ~/.local/bin/mwb
```

**Atualizar:** gere o pacote de novo e repita só a linha do `tar`. **Desinstalar:**

```bash
rm -rf ~/.local/opt/myworkbench ~/.local/share/applications/myworkbench.desktop \
       ~/.local/share/icons/hicolor/256x256/apps/myworkbench.png ~/.local/bin/mwb
```

Seus modelos ficam em `~/MyWorkBench/` e não são apagados por nenhum desses comandos.

> **Windows:** rode `empacotar\construir.bat` num Windows para gerar `dist\myworkbench\myworkbench.exe`.
> O PyInstaller não gera executável para outro sistema.

<br>

## Como usar

A tela tem três partes: a vista 3D com as ferramentas à esquerda, o histórico com o editor do passo à direita e
a barra da IA embaixo.

1. **Escolha uma ferramenta** à esquerda e clique na mesa ou numa face da peça. Sólidos nascem apoiados na face
   clicada; furos, rasgos e textos entram por ela.
2. **Ajuste as medidas** no painel da direita. Cada alteração refaz o modelo e é salva sozinha.
3. **Volte a qualquer passo** clicando nele no histórico. O olho desliga o passo; arrastar muda a ordem.
4. **Exporte** pelo botão laranja no alto.

### Atalhos

| Ação | Tecla |
|---|---|
| Biblioteca, modelos, importar | <kbd>Ctrl</kbd> <kbd>K</kbd> |
| Desfazer / refazer | <kbd>Ctrl</kbd> <kbd>Z</kbd> / <kbd>Ctrl</kbd> <kbd>Shift</kbd> <kbd>Z</kbd> |
| Duplicar / apagar o passo | <kbd>Ctrl</kbd> <kbd>D</kbd> / <kbd>Delete</kbd> |
| Medir · corte · raio-X | <kbd>M</kbd> · <kbd>C</kbd> · <kbd>X</kbd> |
| Esboço: linha · retângulo · círculo | <kbd>L</kbd> · <kbd>R</kbd> · <kbd>C</kbd> |
| Esboço: polígono regular · oblongo · selecionar | <kbd>P</kbd> · <kbd>O</kbd> · <kbd>S</kbd> |
| Medida exata no esboço | digite `25`, `40x20` ou `30@45` e <kbd>Enter</kbd> |
| Concluir / cancelar | <kbd>Enter</kbd> / <kbd>Esc</kbd> |
| Girar · mover · zoom | botão esquerdo · direito · roda |
| Reenquadrar | duplo clique na vista |
| Lista de atalhos | <kbd>?</kbd> |

<br>

## Assistente de IA

Descreva a peça ou a mudança na barra de baixo, em português, e escolha **Claude** ou **agy**:

> *suporte em L de 50 × 40 mm, parede de 5 mm, dois furos M4 rebaixados na base e um rasgo de ajuste na parede*

A IA devolve o histórico de operações, nunca código. O MyWorkBench recalcula o modelo, confere cada passo e
devolve os erros para a IA corrigir antes de mostrar o resultado. O que ela fizer fica no histórico como qualquer
outro passo, para você ajustar à mão.

### Replicar uma peça de um documento

<p align="center">
  <img src="docs/imagens/ia-documento.webp" width="560" alt="Barra da IA com um PDF e um documento Word anexados e o pedido para replicar a peça">
</p>

Anexe o desenho, a foto ou a especificação da peça e peça para replicar. Para anexar, use o **clipe** na barra da
IA, arraste o arquivo para a vista, ou **escreva o caminho** no pedido:

> *replique a peça de /home/eu/Downloads/suporte do fornecedor.pdf, com a parede 2 mm mais alta*

| Documento | Como a IA recebe |
|---|---|
| PDF, PNG, JPG, WebP | Como está: a IA lê o desenho e as cotas |
| DOCX, DOC, ODT, PPTX, RTF | Convertido para PDF pelo LibreOffice, com desenhos e tabelas. Sem LibreOffice, o DOCX vai como texto e imagens |
| TXT, MD, CSV, DXF, SVG | Como texto |

A IA replica com as medidas do documento. As que faltarem, ela estima pela proporção do desenho e diz quais
estimou na explicação. Ela recebe só uma cópia do arquivo numa pasta temporária, com permissão de leitura e mais
nada.

Para usar, instale e faça login em pelo menos um dos dois CLIs:
[Claude Code](https://docs.anthropic.com/en/docs/claude-code/overview) (`claude`) ou o Antigravity CLI (`agy`). O programa os
encontra sozinho, mesmo aberto pelo menu.

<br>

## Linha de comando

O mesmo programa funciona no terminal, para gerar peças em lote ou por script:

```bash
mwb                                   # abre a janela
mwb listar                            # peças da biblioteca e as suas
mwb check garra_deslizante -p largura=28
mwb build placa_breadboard -p espessura=12 --formatos step,3mf,dxf
mwb ia "abraçadeira de poste de 1/2 pol com aperto M4" --provedor claude
mwb servidor --porta 8600             # só o servidor, para desenvolvimento
```

<br>

## Onde ficam os arquivos

| Pasta | Conteúdo |
|---|---|
| `~/MyWorkBench/modelos/` | Seus modelos (`.json`) e as miniaturas. Apagar manda para `modelos/.lixeira/` |
| `~/MyWorkBench/arquivos/` | Os STEP importados |
| `~/MyWorkBench/anexos/` | Documentos anexados para a IA |
| `~/MyWorkBench/pecas_usuario/` | Peças paramétricas em Python, suas ou criadas pela IA |
| `~/MyWorkBench/saida/` | Exportações |

A variável `MYWORKBENCH_DADOS` troca essa pasta. Quem usava a versão anterior (`~/forja`) tem os dados levados
para `~/MyWorkBench` automaticamente na primeira abertura.

<br>

## Desenvolvimento

```bash
cd projeto
uv venv -p 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/mwb                         # roda do código-fonte (dados em projeto/)
.venv/bin/python -m pytest -q         # testes
```

| Onde | O quê |
|---|---|
| [`projeto/src/myworkbench/`](projeto/src/myworkbench/) | Núcleo: operações do modelador, motor, checagens de impressão, exportadores, IA e servidor local |
| [`projeto/src/myworkbench/web/`](projeto/src/myworkbench/web/) | Interface em three.js, sem etapa de build e sem dependências externas em tempo de execução |
| [`projeto/README.md`](projeto/README.md) | Referência técnica: estrutura, peças em código, segurança |
| [`projeto/DESIGN.md`](projeto/DESIGN.md) | Sistema visual da interface |
| [`planejamento/`](planejamento/) | Visão, arquitetura, roadmap e decisões |

O servidor escuta só em `127.0.0.1`. A IA não grava arquivos: os CLIs rodam numa pasta temporária vazia, e quem
grava é o MyWorkBench, depois de validar o resultado.
