# 04 · Decisões e perguntas em aberto

## Decididas

| # | Decisão | Por quê |
|---|---|---|
| D1 | Kernel: **build123d** sobre OpenCASCADE | É o único caminho sensato para gerar STEP de verdade em Python. |
| D2 | ~~Interface principal: código + parâmetros + IA~~ (substituída pela D8) | Virava um editor de modelos prontos. |
| D3 | A IA compõe **blocos da biblioteca** e não gera geometria crua | Assim o resultado é validável; foi o problema dos scripts do CNPEMIC. |
| D4 | AI Assist com o **Claude CLI e o `agy`** (Antigravity), por subprocesso em modo `-p` + JSON Schema | Os dois já estão instalados e têm o mesmo formato de chamada. |
| D5 | Nome: **MyWorkBench** (pacote `myworkbench`, comando `mwb`, dados em `~/MyWorkBench`). Até 13/12/2026 se chamava `forja`; o executável migra `~/forja` sozinho | Escolhido pelo usuário em 13/12/2026. |
| D6 | Interface com **tela limpa**: peça no centro, painel de parâmetros, barra da IA; o resto sob demanda (Ctrl K, menus). Sistema visual em [`../projeto/DESIGN.md`](../projeto/DESIGN.md) | É um pedido explícito: "bonito, moderno, intuitivo e a tela precisa ser LIMPA". |
| D7 | Commits **sem nenhuma autoria de IA** | É um pedido explícito. |
| D8 | O MyWorkBench é um **modelador com histórico de operações**: criar do zero, mudar qualquer passo, ferramentas de modificação (filete, chanfro, casca, espelhar, padrão, mover). Peças da biblioteca entram como um passo do histórico | Pedido explícito: "alterar o item, criar do zero, ter ferramentas de mudança, não ser um editor de templates". |
| D9 | Arestas e faces escolhidas são guardadas como **pontos** (meio da aresta, ponto clicado). No recálculo, vale a mais próxima até 1 mm | É simples, sobrevive a mudanças pequenas e a IA consegue escrever. O nome topológico do OCC muda a cada recálculo. |
| D10 | Na interface, a IA edita o **histórico em JSON** (dados), não código Python | É validável na hora, desfaz com Ctrl Z e não executa nada que a IA escreveu. |
| D11 | Distribuição como **executável** (PyInstaller, pasta única) com **janela própria** no motor do Chrome/Edge em modo aplicativo; dados do usuário em `~/MyWorkBench` | Pedido explícito ("vai ser um executável"). O motor do navegador garante WebGL bom em Linux e Windows sem embutir outro navegador; o Edge já vem no Windows. |

## Em aberto (preciso responder)

1. **Qual impressora e qual fatiador?** Mesa (mm), bico e material de costume (o CNPEMIC usou PETG).
2. **Que CAD as outras pessoas do CNPEM usam?** SolidWorks, Inventor ou Fusion? Isso define a versão do STEP (AP214 ou AP242) e se vale gerar DXF para a oficina.
3. **Uso só meu ou também do laboratório?** Isso decide a instalação no Windows, a licença e a interface web.
4. **Usinagem também?** Algumas peças podem ir para a oficina (alumínio). Nesse caso as pranchas com tolerâncias ganham prioridade.
5. **Git e GitHub:** versionar já desde a Fase 0?
