---
version: 0.1
name: MyWorkBench
description: "Ferramenta de peças 3D com tela limpa. Fundo grafite quase preto (#0B0C0E). A peça, em cinza claro com arestas escuras, é a única coisa com luz na tela. Há um só acento, laranja-brasa (#FF7A2F), reservado para a ação principal, o foco e a IA. A interface recua; a peça fala."

colors:
  canvas: "#0B0C0E"          # fundo da página
  viewport: "#101114"        # área 3D
  surface-1: "#141518"       # painéis (parâmetros)
  surface-2: "#1B1C20"       # flutuantes: barra da IA, menus
  surface-3: "#26282D"       # item selecionado em grupo segmentado
  hairline: "#1D1F23"        # borda de painel
  hairline-2: "#25272C"      # borda de controle
  hairline-3: "#33363C"      # borda de flutuante, separadores fortes
  ink: "#F1F2F4"             # texto principal
  ink-muted: "#B4B9C2"       # rótulos
  ink-subtle: "#8A909A"      # títulos de seção, metadados (passa 4.5:1 sobre surface-1)
  accent: "#FF7A2F"          # brasa: ação primária, foco, IA
  on-accent: "#170A03"       # texto sobre o acento (branco não passa contraste)
  ok: "#4CC38A"
  warn: "#E9B949"
  error: "#FF6B6B"
  axis-x: "#F2706B"          # convenção CAD; só no gizmo de eixos
  axis-y: "#5FD08F"
  axis-z: "#6AA8FF"
  part-top: "#E4E7EB"        # faces da peça, por orientação
  part-side-a: "#BCC2CB"
  part-side-b: "#9AA1AC"
  part-edge: "#0B0C0E"
  hole: "#15171A"
  grid: "#1B1D21"
  grid-axis: "#2A2D33"

typography:
  title:    { fontFamily: Inter, fontSize: 16px, fontWeight: 600, letterSpacing: -0.2px }
  body:     { fontFamily: Inter, fontSize: 14px, fontWeight: 400, lineHeight: 1.5 }
  label:    { fontFamily: Inter, fontSize: 13px, fontWeight: 400 }
  caption:  { fontFamily: Inter, fontSize: 12px, fontWeight: 400, lineHeight: 1.5 }
  eyebrow:  { fontFamily: Inter, fontSize: 11px, fontWeight: 500, letterSpacing: 0.6px, textTransform: uppercase }
  button:   { fontFamily: Inter, fontSize: 13px, fontWeight: 500 }
  value:    { fontFamily: JetBrains Mono, fontSize: 12px, fontWeight: 400 }   # números, medidas, comandos

rounded: { xs: 4px, sm: 6px, md: 8px, lg: 12px, xl: 16px }
spacing: { xxs: 4px, xs: 8px, sm: 12px, md: 16px, lg: 24px, xl: 32px }

components:
  button-primary:   { backgroundColor: "{colors.accent}", textColor: "{colors.on-accent}", rounded: "{rounded.md}", height: 36px, padding: 0 14px }
  button-secondary: { backgroundColor: transparent, textColor: "{colors.ink-muted}", border: "1px {colors.hairline-2}", rounded: "{rounded.md}", height: 36px, padding: 0 12px }
  segmented:        { backgroundColor: "{colors.viewport}", border: "1px {colors.hairline-2}", rounded: 9px, padding: 3px, item-height: 30px, item-selected: "{colors.surface-3}" }
  panel:            { backgroundColor: "{colors.surface-1}", border: "1px {colors.hairline}", rounded: "{rounded.xl}", section-padding: 16px 18px }
  viewport:         { backgroundColor: "{colors.viewport}", border: "1px {colors.hairline}", rounded: "{rounded.xl}" }
  ai-bar:           { backgroundColor: "{colors.surface-2}", border: "1px {colors.hairline-3}", rounded: 14px, height: 52px, maxWidth: 680px }
  check-row:        { dot: 8px, typography: "{typography.label}", tag-color: "status" }
---

## Visão geral

O MyWorkBench é uma ferramenta de trabalho, não um site. A tela tem **três coisas** e nada mais:

1. **A peça**, no centro, ocupando quase tudo. É a protagonista: é a única área com luz (faces claras sobre fundo grafite).
2. **O painel de parâmetros** à direita. Mostra só os parâmetros da peça aberta, agrupados (Dimensões · Fixação e material · Impressão 3D).
3. **A barra da IA**, flutuando embaixo e no centro. É uma linha só: pedido, provedor (Claude | agy) e enviar.

O resto (biblioteca, pranchas, exportação, histórico) aparece **só quando é chamado**: atalho Ctrl K, menu ou botão. Nunca fica fixo na tela.

## Princípios

- **Tela limpa é regra, não estética.** Antes de pôr um elemento fixo na tela, a pergunta é: "o usuário olha para isto a cada minuto?". Se não, vai para um menu, para o Ctrl K ou para um painel que só abre quando chamado.
- **Um acento só.** O laranja-brasa marca a ação primária (Exportar, Enviar), o foco do teclado e o ícone da IA. Não é usado como fundo de seção nem como decoração.
- **Status tem cor e palavra.** Ok, aviso e erro sempre vêm com a palavra ("Aviso"), não só com o ponto colorido. Verde, âmbar e vermelho também diferem em luminosidade.
- **Números em mono.** Medidas, volumes e comandos ficam em JetBrains Mono. Textos ficam em Inter.
- **Profundidade por camadas, não por sombra.** A hierarquia vem da sequência canvas → viewport → surface-1 → surface-2, com bordas finas. Sombra só nos flutuantes (barra da IA, menus).
- **Mudança ao vivo.** Arrastar um parâmetro redesenha a peça e as checagens na hora. Não existe botão "Aplicar".
- **A IA mostra o que vai fazer.** Antes de rodar, a barra mostra o comando (`claude -p …` / `agy -p …`). Depois mostra o diff da peça.

## Layout

```
┌ MyWorkBench / Projeto / Peça ───────────── Biblioteca ⌃K · Pranchas · [Exportar ▾] ┐
│ ┌ vista ───────────────────────────────────────────┐ ┌ Parâmetros ─────────┐ │
│ │ [Iso|Frente|Topo|Lado]                     xyz   │ │ Dimensões           │ │
│ │ 24 × 14 × 12 mm                                  │ │  ─●──────  24 mm    │ │
│ │                    ▣ peça                        │ │ Fixação e material  │ │
│ │                                                  │ │ Impressão 3D  ● ok  │ │
│ │        ┌ ✦ Descreva a peça…   [Claude|agy] ↑ ┐    │ │                     │ │
│ └──────────────────────────────────────────────────┘ └─────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────┘
```

- Barra do topo com 52 px. Margem externa de 12 px. Viewport e painel com 16 px de raio e 12 px de espaço entre eles.
- Painel com cerca de 300 px. Em tela estreita, ele vai para baixo da vista.
- Sobreposições na vista: botões de vista no canto superior esquerdo, gizmo de eixos no superior direito, barra da IA embaixo no centro. Os cantos inferiores ficam livres.

## Faça

- Comece pelo protótipo `../planejamento/prototipo/` (canvas "forja: tela principal", feito quando o programa ainda se chamava forja).
- Mostre na tela só os parâmetros que a peça declara. A peça define a UI.
- Sliders para faixas contínuas. Grupo segmentado para 2 a 4 opções (M3 · M4 · M5). Select para listas.
- Rótulos em português e curtos. Unidade sempre junto do valor ("24 mm").

## Não faça

- Barras laterais fixas de ferramentas, árvores de features abertas ou abas sem necessidade.
- Gradientes, brilhos, emojis ou cartões com borda colorida à esquerda.
- Segunda cor de acento. As cores dos eixos aparecem só no gizmo.
- Texto branco sobre o laranja (falha no contraste). Use `on-accent`.
- Modais para coisas simples. Prefira um flutuante ancorado (como o menu Exportar).

## Origem

Linguagem própria. Tem duas influências do acervo `/media/medeiros/HD 1TB1/DesignMD/awesome-design-md`:

- a escala de superfícies escuras com bordas finas e um acento único (análise do Linear);
- a interface que recua para o produto ser o protagonista (análise da Apple).

Não copia a marca, as cores ou as fontes de nenhuma delas.
