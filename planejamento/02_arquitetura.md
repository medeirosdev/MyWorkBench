# 02 · Arquitetura

## Kernel geométrico: build123d (OpenCASCADE)

| Opção | STEP (CAD real) | Paramétrico em Python | Montagem / juntas | Veredito |
|---|---|---|---|---|
| **build123d** (OCCT via OCP) | sim | sim, API moderna | `Joint`s nativas | **escolhido** |
| CadQuery (mesmo kernel) | sim | sim, API encadeada | `Assembly` + restrições | alternativa; compatível com OCP |
| OpenSCAD | não (só malha CSG) | linguagem própria | fraco | não serve para STEP |
| FreeCAD como biblioteca | sim | sim, mas API pesada | sim | pesado para automação |
| Kernel próprio | — | — | — | inviável e desnecessário |

O build123d exporta STEP, STL, 3MF, DXF, SVG e glTF. Tem projeção HLR (vistas 2D com linhas ocultas) e se integra ao VS Code pelo `ocp_vscode` (visualizador 3D com órbita e medição).

## Camadas

```
myworkbench/
├── pecas/        Peca: classe-base paramétrica (parâmetros tipados + validação + build() → sólido)
├── biblioteca/   blocos prontos: placa furada, rasgo, cantoneira, garra, abraçadeira de poste,
│                 alojamento de porca sextavada, inserto térmico, fixadores M2–M8, padrões ópticos
├── montagem/     Montagem: peças posicionadas por juntas, interferência, vista explodida, BOM
├── exportar/     STEP · 3MF · STL · DXF/SVG · glTF; pasta de saída organizada por peça e versão
├── checagens/    imprimibilidade: cabe na mesa, parede mínima, balanço > 45°, ponte longa, folgas
├── desenho/      pranchas 2D: vistas HLR + cotas + carimbo → SVG/PDF
└── ia/           AI Assist: adaptador para Claude CLI / agy, laço gerar → checar → corrigir
```

## Formatos de saída

| Formato | Para quê | Observação |
|---|---|---|
| **STEP** (AP214/AP242) | abrir e editar em SolidWorks, Fusion, FreeCAD, Inventor | sólido exato; o formato de troca padrão |
| **3MF** | fatiadores (PrusaSlicer, OrcaSlicer, Bambu Studio, Cura) | guarda unidade e várias peças; preferível ao STL |
| **STL** | qualquer impressora ou fatiador | universal; binário, não ASCII |
| **DXF / SVG** | corte a laser, CNC, pranchas | perfis 2D |
| **PDF** | pranchas para imprimir ou mandar | gerado das vistas HLR |
| **glTF/GLB** | visualizador web, relatório | opcional |

## Fluxo de uma peça

```
parâmetros (código ou YAML) ─► Peca.build() ─► sólido OCCT
                                              ├─► checagens (relatório ok/aviso/erro)
                                              ├─► exportar: STEP, 3MF, STL
                                              ├─► desenho: prancha PDF
                                              └─► variante _TESTE (folgas varridas, para calibrar)
```

Linha de comando prevista:

```
mwb build exemplos/garra.py --param largura=24 --perfil petg-04
mwb check exemplos/garra.py
mwb ver   exemplos/garra.py          # abre no ocp_vscode
mwb ia    "garra para prender um tubo de 12 mm num poste de 1/2 pol"
```

## AI Assist (Claude CLI / agy)

**Princípio:** a IA escreve um arquivo `.py` de peça usando a biblioteca do MyWorkBench. Ela nunca escreve geometria crua.
O MyWorkBench executa o arquivo, checa o resultado e devolve à IA os erros e os avisos.

**Laço:**

1. O MyWorkBench monta o contexto:
   - o pedido do usuário;
   - a API da biblioteca (resumo gerado automaticamente);
   - o perfil da impressora e do material;
   - exemplos.
2. Chama o provedor em modo não interativo. Os dois CLIs têm as mesmas peças:
   - Claude: `claude -p --output-format json --json-schema <schema> --model … --append-system-prompt …`
   - Antigravity: `agy -p --output-format json --json-schema <schema> --model … --mode …`
   - retomada de sessão: `claude --resume <id>` e `agy --conversation <id>`. Assim a correção continua a mesma conversa.
3. A resposta estruturada (JSON Schema) traz o código da peça, os parâmetros e uma explicação curta.
4. O MyWorkBench executa o arquivo numa pasta de trabalho isolada e roda as checagens.
5. Se houver erro de execução ou de checagem, devolve o relatório na mesma sessão (até N tentativas).
6. No fim: arquivo salvo em `pecas_do_usuario/`, prévia renderizada e diff, se for edição.

**Interface do provedor** (para trocar um pelo outro ou adicionar outros):

```python
class ProvedorIA(Protocol):
    nome: str
    def disponivel(self) -> bool: ...
    def pedir(self, prompt: str, *, schema: dict, sessao: str | None) -> RespostaIA: ...
```

**Modos:**

| Modo | Pedido de exemplo |
|---|---|
| **criar** | "faça um suporte de poste Ø12,7 com rosca M6" |
| **editar** | "aumente a parede para 3 mm e troque por inserto M3" |
| **explicar / revisar** | "esta peça imprime sem suporte?" |

**Segurança:** o código gerado roda num subprocesso, na pasta de trabalho, com tempo-limite.
Não usar `--dangerously-skip-permissions` por padrão. A IA só precisa **devolver texto**: quem grava o arquivo é o MyWorkBench.

## Interface

- **Sistema visual:** [`../projeto/DESIGN.md`](../projeto/DESIGN.md). Tela limpa: peça no centro, painel de parâmetros e barra da IA.
- **Protótipo:** [`prototipo/`](prototipo/) (canvas "forja: tela principal"). Os sliders já redesenham a peça e recalculam as checagens.
- **Implementação:** app web local. Um servidor Python (FastAPI) chama a mesma API do MyWorkBench; o front fica em three.js para a vista 3D.
  - O servidor gera a malha (glTF) a partir do sólido OCCT e devolve as checagens a cada mudança de parâmetro.
  - Os parâmetros que cada `Peca` declara geram o painel automaticamente.
- **Antes do app ficar pronto:** `ocp_vscode` (painel 3D dentro do VS Code).
