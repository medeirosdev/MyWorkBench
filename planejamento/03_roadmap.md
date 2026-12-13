# 03 · Roadmap

Cada fase termina com algo que funciona e que eu uso de verdade.

## Fase 0: prova de conceito
- [x] Criar o venv (`uv`) e instalar o `build123d` (0.14); funciona no Python 3.12 desta máquina.
- [x] Refazer **uma** peça do CNPEMIC, a `garra_THMS600` (24 × 14 × 9 mm, com guia, furo M4), como peça paramétrica em build123d.
- [x] Exportar STEP, 3MF e STL (o STEP é reimportado como sólido nos testes, com o mesmo volume).
- **Critério:**
  - o STEP abre no FreeCAD como **sólido** (não malha), e dá para medir e editar;
  - o 3MF fatia no slicer sem erros.

## Fase 1: núcleo
- [x] Classe `Peca`: parâmetros tipados (`Param`), validação de limites, `construir()`, `checar()` e orientação de impressão.
- [x] Exportadores e pasta `saida/<peca>/`.
- [x] CLI `mwb listar | check | build | ia | servidor`.
- [x] Testes: peças válidas, reimportação do STEP, API e laço da IA (com provedor falso).

## Fase 2: biblioteca
- [ ] **Fixadores métricos:**
  - furo passante e escareado;
  - alojamento de cabeça (DIN 912);
  - porca sextavada embutida e canal de porca deslizante (como na placa do THMS600);
  - inserto térmico.
- [ ] **Blocos:** placa com furação em grade, rasgo oblongo, cantoneira com nervura, garra deslizante, grampo C, abraçadeira de poste.
- [ ] **Padrões de laboratório óptico:**
  - breadboard métrico M6 a 25 mm e imperial 1/4-20 a 1";
  - poste Ø12,7 mm;
  - cage de 30 mm (varetas Ø6);
  - rosca SM1 como furo de passagem.
- [x] Placa para breadboard (M6 · 25 mm e 1/4-20 · 1 pol).
- [ ] Portar as peças do CNPEMIC para a biblioteca: placa adaptadora, garra, grampo C, barra extensora, calço, suporte do puck, pegador e berço do grid.

## Fase 3: montagem
- [ ] Posicionar as peças por juntas (`RigidJoint`, `RevoluteJoint`…).
- [ ] Checar a interferência entre as peças.
- [ ] Vista explodida.
- [ ] BOM automática: peças impressas e fixadores comprados, em Markdown/CSV.

## Fase 4: impressão 3D
- [ ] Perfis de impressora (mesa, bico) e de material (PETG, PLA, ABS/ASA: folgas e paredes).
- [x] Checagens gerais: cabe na mesa, balanço acima de 45°, pontes.
- [x] Orientação de impressão por peça. A garra original imprimia com o corpo suspenso em volta da guia; agora imprime virada.
- [ ] **Checagens que faltam:**
  - parede ≥ 2 × bico, de forma geral (hoje só nas checagens de cada peça);
  - furo pequeno demais;
  - orientação sugerida automaticamente.
- [ ] Perfil da impressora real (por enquanto: genérico, 220 × 220 × 250 mm, bico 0,4).
- [ ] Gerador de **corpo de prova de folga**: varredura de furos e encaixes, que substitui as versões `_TESTE` manuais.

## Fase 5: documentação
- [x] Desenho 2D com três vistas HLR (1º diedro, 1:1), arestas ocultas tracejadas, em DXF (camadas) e SVG.
- [ ] Cotas e carimbo completo; PDF.
- [ ] Relatório `.md` por peça: imagem, parâmetros, BOM e notas de impressão. É o mesmo formato do `PROPOSTA_suporte_setup.md`, só que gerado.

## Fase 6: AI Assist
- [x] Adaptadores `claude` e `agy` com a mesma interface (`myworkbench/ia/provedores.py`).
- [x] Contexto gerado automaticamente: resumo da API da biblioteca e exemplo.
- [x] Laço gerar → executar → checar → corrigir, com N tentativas e sessão retomada.
- [x] Comando `mwb ia "<pedido>"` e barra da IA na interface, nos modos criar e editar. Falta: revisar.
- [x] Documentos de referência para a IA replicar: PDF, imagem, Word/LibreOffice (vira PDF) e texto, anexados ou pelo caminho no pedido; a IA só lê uma cópia.
- [ ] Nota: dá para antecipar uma versão simples para depois da Fase 1. A IA já ajuda mesmo com a biblioteca pequena.

## Fase 7: interface (pode começar em paralelo à Fase 2)
- [x] Sistema visual ([`../projeto/DESIGN.md`](../projeto/DESIGN.md)) e protótipo da tela principal ([`prototipo/`](prototipo/)).
- [x] Servidor local (FastAPI): `/api/estado`, `/api/pecas/{id}`, `/gerar` (malha + checagens), `/exportar`, `/api/ia`.
- [x] Front three.js seguindo o DESIGN.md: vista com órbita, painel gerado dos parâmetros, barra da IA.
- [x] Ctrl K para a biblioteca, com miniaturas dos modelos; menu Exportar (STEP, 3MF, STL, DXF, SVG). Falta: PDF.

## Fase 8: modelador (D8)
- [x] Histórico de operações recalculado em ordem, com cache por prefixo; o erro de um passo fica nele e os outros continuam.
- [x] Sólidos (caixa, cilindro, cone, esfera; adicionar, remover ou interseção), peça da biblioteca como passo.
- [x] Recursos na face clicada: furo (rebaixado, passante, porca, inserto), rasgo, texto gravado ou em relevo.
- [x] Modificar: filete e chanfro (arestas escolhidas, todas ou verticais), casca, espelhar, padrão linear/circular, mover.
- [x] Seleção na vista: ponto na mesa ou na face, face e aresta com destaque; desfazer/refazer; autosave em `modelos/`.
- [x] Orientação de impressão automática (6 opções, menor área de balanço).
- [x] IA sobre o histórico (`/api/ia/modelo`), com recálculo e correção.
- [x] Esboço 2D (linha, retângulo, círculo, cantos arredondados, furos por aninhamento) + extrusão/revolução.
- [x] Reordenar passos arrastando no histórico; duplicar passo (Ctrl D).
- [ ] Esboço: arcos no meio da linha, cotas e restrições (paralelo, igual, tangente).
- [x] Medir na vista: vértices, centros de furo, arestas e faces (com distância entre planos paralelos).
- [x] Corte da vista (X/Y/Z) e raio-X.
- [x] Esboço: polígono regular, oblongo e medidas digitadas (`25`, `40x20`, `30@45`).
- [x] Furo de diâmetro livre.
- [x] Importar STEP de outro CAD como passo do histórico (com escala e origem).
- [x] Duplicar modelo; autosave também ao trocar de modelo e ao fechar a janela; tela de atalhos (`?`).
- [ ] Exportar o histórico como FreeCAD paramétrico (.FCStd).

## Fase 9: programa instalável (D11)
- [x] `mwb` sem comando abre a janela; fechar a janela encerra o servidor; segunda abertura reaproveita o servidor.
- [x] Executável Linux com PyInstaller (`empacotar/construir.sh`), ícone, atalho no menu (`mwb atalho`).
- [x] Dados em `~/MyWorkBench` com exemplos na primeira execução; CLIs de IA achados mesmo fora do PATH do terminal.
- [ ] Gerar e testar a versão Windows (`construir.bat` num Windows) e um instalador (Inno Setup) com atalho.
- [x] Pacote tar.gz para distribuir no Linux (`construir.sh`). Falta: AppImage.

