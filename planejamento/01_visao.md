# 01 · Visão

## O problema

No CNPEMIC as peças foram feitas pedindo ao Claude para gerar tudo do zero, em scripts soltos:

- `SuporteProjeto/gerar_esboco_tecnico.py` (2062 linhas): suporte do puck do THMS600, pegador, berço do grid e pranchas 1–7.
- `SuporteSetup/gerar_suporte_setup.py` (745 linhas): placa adaptadora, garras, grampo C, barra extensora e calço.

Como foi feito:

| O que foi feito à mão | Consequência |
|---|---|
| Triângulos montados com numpy (`revolve_profile_to_tris`, `extrude_polygon_to_tris`, `_box3`, `_cyl`) | Só existe **malha**. Não há sólido de verdade. |
| STL ASCII escrito direto (`write_ascii_stl`) | Abre no fatiador, mas **não é editável em CAD** (SolidWorks, Fusion e FreeCAD veem só triângulos). Não há STEP. |
| Renderizador z-buffer próprio no matplotlib | Funciona, mas foi reinventado. Não tem órbita nem medição. |
| Pranchas com cotas desenhadas à mão no matplotlib | Cada vista é recalculada à mão e pode divergir do 3D. |
| Furos, rasgos e alojamentos de porca reescritos a cada peça | Não há biblioteca: a próxima peça começa do zero de novo. |
| Tudo num script por projeto, parâmetros num `PARAMS = {...}` | Bom instinto (é paramétrico), mas não é reaproveitável. |

**O que valeu e deve virar recurso da ferramenta:**

- os parâmetros num único lugar;
- a versão `_TESTE` para calibrar a impressão;
- as pranchas numeradas;
- as notas de orientação e material de impressão;
- a lista de peças com parafusos e porcas;
- a vista explodida e a vista de montagem.

## O que a ferramenta deve ser

Uma ferramenta própria para **montar peças, suportes e montagens 3D** a partir de blocos prontos e parâmetros. Ela deve gerar:

- **CAD de verdade:** STEP com sólido B-rep, que abre editável em qualquer CAD;
- **arquivos de impressão 3D:** 3MF e STL, já com as checagens de imprimibilidade;
- **documentação:** pranchas 2D com cotas, tiradas do próprio sólido, e lista de materiais (BOM);
- **AI Assist:** descreve-se a peça em linguagem natural e o Claude CLI ou o `agy` (Antigravity) escreve o código da peça. A ferramenta gera a peça, checa e devolve os erros para a IA corrigir.

A IA **compõe blocos validados** e não gera triângulos. É essa a diferença em relação ao que foi feito no CNPEMIC.

## Fora do escopo (pelo menos no começo)

- **Escrever um kernel geométrico próprio.** Usamos o OpenCASCADE, o mesmo do FreeCAD.
- **Ser um CAD interativo de mouse,** como Fusion ou SolidWorks. A interface principal é código, parâmetros e IA, com um visualizador.
- **Simulação mecânica (FEA).** Talvez depois, via exportação.

## Para quem

Primeiro para mim, no laboratório: suportes de estágio, adaptadores ópticos, garras, berços e calços.
Depois, talvez para colegas do CNPEM. Isso afeta a instalação (Windows?) e a licença.
