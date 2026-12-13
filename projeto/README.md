# MyWorkBench: technical reference

The overview, with screenshots and install steps, is in the [main README](../README.md). This page covers what
matters to people working on the code.

A modeler for 3D parts, brackets and adapters. You start from scratch or from a library part, and every step
(box, cylinder, hole, fillet, shell, pattern...) goes into a history you can edit at any time. It produces:

- **STEP**: an editable solid for SolidWorks, Fusion, FreeCAD and Inventor;
- **3MF / STL**: for the slicer, already in print orientation and with printability checks;
- **DXF / SVG**: a 2D drawing with three views at 1:1 scale (first-angle projection), for laser cutting, CNC or printing;
- **AI Assist**: you describe the part or the change, and the Claude CLI or `agy` returns the operation history. MyWorkBench rebuilds it, checks it and sends errors back to the AI to fix.

The kernel is [build123d](https://github.com/gumyr/build123d), on top of OpenCASCADE.
Planning documents are in [../planejamento/](../planejamento/) and the design system in [DESIGN.md](DESIGN.md).
Code identifiers and the interface are in Portuguese.

## Program (executable)

```
./empacotar/construir.sh                  # builds dist/myworkbench/ (≈ 650 MB, no Python needed) and dist/myworkbench-linux-x86_64.tar.gz
dist/myworkbench/myworkbench              # opens MyWorkBench in its own window
dist/myworkbench/myworkbench atalho       # adds MyWorkBench to the applications menu, with an icon
```

The window uses the installed Chrome/Chromium/Edge engine in app mode (no tabs or address bar) with a profile of
its own. The local server stays hidden and stops when the window closes. In the executable, data lives in
`~/MyWorkBench/` (models, parts in code, exports); on first run it copies the samples from
[exemplos/](exemplos/). To build the Windows version, run `empacotar\construir.bat` on Windows (PyInstaller
cannot build an executable for a different operating system).

## Install (development)

```
uv venv -p 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

## Use

```
.venv/bin/mwb                              # opens the program in a window
.venv/bin/mwb servidor                     # server only, at http://127.0.0.1:8600 (development)
.venv/bin/mwb listar
.venv/bin/mwb check garra_deslizante -p largura=28
.venv/bin/mwb build placa_breadboard -p espessura=12 --formatos step,3mf
.venv/bin/mwb ia "1/2 in post clamp with M4 tightening screw" --provedor claude
.venv/bin/mwb ia "make the wall 3 mm thick" --peca garra_deslizante --provedor agy
```

**Interface.** The window shows the part, the tools on the left, the history with the editor on the right and the AI bar at the bottom.

| Action | How |
|---|---|
| Sketch | click the bed or a face; draw with **L** (line), **R** (rectangle), **C** (circle), **P** (regular polygon), **O** (slot); **S** selects. The grid and existing points snap the cursor; a profile inside another becomes a hole. For an exact size, type while drawing: `25` (diameter, length), `40x20` (rectangle, slot), `30@45` (line with angle) and **Enter**. **Enter** with no number finishes. Then extrude (outward, inward, symmetric, or 0 = through) or revolve |
| Box, cylinder, cone, sphere | pick the tool and click the bed or a face (the solid is created sitting on it) |
| Hole, slot, text | pick the tool and click the entry face. A hole can be for a screw (counterbore, clearance, nut trap, insert) or a plain diameter |
| Import STEP | drag a `.step` onto the view (or Ctrl K → Importar). The part from another CAD becomes a step that can be drilled, cut and filleted; it has a scale (25.4 for inches) |
| Fillet, chamfer | click the edges; **Enter** finishes. "Todas" (all) and "Verticais" (vertical) are also available |
| Shell | click the faces that stay open |
| Mirror, pattern, move | added at the end of the history; adjust in the editor |
| Edit a step | click it in the history. The eye turns it off; **Delete** removes it; **Ctrl D** duplicates; drag to reorder |
| Undo / redo | **Ctrl Z** / **Ctrl Shift Z** |
| Measure | **M**, then click two points: vertices, hole centers, edges or faces. Shows the distance and ΔX/ΔY/ΔZ; between parallel flat faces, the distance between the planes |
| Section | **C** cuts the view along an X, Y or Z plane, with a slider (view only; the part does not change) |
| X-ray | **X** makes the part translucent, to see holes and pockets inside |
| Library, models, new, duplicate | **Ctrl K** (the list shows each model's thumbnail) |
| Document for the AI | paperclip in the AI bar, drag onto the view, or the path typed in the request. PDF and images go as they are; Word/LibreOffice files become PDF (`ia/anexos.py`) |
| Shortcuts | **?** |
| Export | STEP, 3MF, STL, or a DXF/SVG drawing |

Each model is saved automatically to `modelos/<id>.json`, with its thumbnail in `<id>.webp` (in the executable,
`~/MyWorkBench/modelos/`). Imported STEP files go to `arquivos/`. Deleting moves the model to `modelos/.lixeira/`.
The `modelos/` folder is local data and is not tracked by git; the samples are in `exemplos/`.

## Library parts

Library parts are parametric models in code: they enter the history as one step, with their parameters, and you
can keep modeling on top of them.

| Folder | What it is |
|---|---|
| `src/myworkbench/pecas/` | Library: sliding clamp (THMS600) and breadboard plate |
| `pecas_usuario/` | Your parts in code and the ones `mwb ia` creates; editing the file updates the interface |

A part is a `.py` file that defines `PECA = Peca(...)`, with:

- the parameters (`Param`);
- `construir(v, ctx)`, which returns a build123d solid;
- `checar(v, ctx, peca)`, optional;
- the print orientation.

Use [src/myworkbench/pecas/garra_deslizante.py](src/myworkbench/pecas/garra_deslizante.py) as a template.

## Layout

```
src/myworkbench/
  peca.py        Peca, Param, checks (ok/warning/error)
  perfis.py      materials (clearances) and printer (generic 220 × 220 × 250 mm profile)
  biblioteca/    fasteners (DIN 912, ISO 4032, inserts), plates, slots, grids, optical patterns
  checagens/     bed size, overhangs above 45°, bridges
  exportar/      STEP, 3MF, STL, 2D drawing (DXF/SVG) and the mesh for the web view
  modelo.py      modeler operations and history rebuild (with prefix cache)
  modelos.py     saved models in modelos/*.json
  motor.py       validates, builds, orients for printing (automatic), checks
  registro.py    library + pecas_usuario/ (reloads on change)
  ia/            claude/agy providers; AI on the history (modelo_ia), on parts in code (laco), attachments (anexos)
  servidor.py    FastAPI API + interface
  janela.py      launcher: hidden server + app-mode window; menu shortcut
  locais.py      where data lives (projeto/ when running from source, ~/MyWorkBench in the executable)
  web/           interface (three.js and fonts bundled to work offline)
tests/
empacotar/       PyInstaller spec, icons, construir.sh / construir.bat
exemplos/        models and parts copied to ~/MyWorkBench on first run
```

## Security

In the interface, the AI only returns data (the history as JSON), never code. The code of parts in
`pecas_usuario/`, including what `mwb ia` generates, is Python that runs on your machine. MyWorkBench validates
each draft in a subprocess with a timeout before accepting it. The server listens on `127.0.0.1` only. The AI
does not write files: the CLIs run in an empty temporary folder (`claude` also without tools, `--tools ""`), and
MyWorkBench does the writing. When documents are attached, the CLIs get a temporary folder holding only copies
of them, with read-only access (`claude` with the Read tool only, `agy` with `--sandbox`).

## Tests

```
.venv/bin/python -m pytest -q
```
