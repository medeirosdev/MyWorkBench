<p align="center">
  <img src="docs/imagens/logo.svg" width="112" alt="MyWorkBench logo: a part on a workbench">
</p>

<h1 align="center">MyWorkBench</h1>

<p align="center">
  <b>A 3D part modeler for the lab bench.</b><br>
  Sketch, drill, fillet and export to CAD, to the 3D printer and to the machine shop.
</p>

<p align="center">
  <a href="#what-it-does">What it does</a> ·
  <a href="#install">Install</a> ·
  <a href="#how-to-use">How to use</a> ·
  <a href="#ai-assistant">AI assistant</a> ·
  <a href="#development">Development</a>
</p>

<br>

<p align="center">
  <img src="docs/imagens/tela.webp" alt="MyWorkBench main window with an L-shaped sensor bracket, the operation history and the editor for an M4 hole">
</p>

<br>

MyWorkBench is a program for making brackets, adapters, clamps and other functional parts. Every step of the
model (a box, a hole, a fillet, an extruded sketch) lives in an **editable history**: change any step's
dimensions, turn it off or reorder it, and the model rebuilds instantly. The result comes out as **STEP** for any
CAD package, **3MF/STL** for the slicer and **DXF/SVG** for laser cutting or printing on paper.

Everything runs on your machine, with no account and no internet connection. The geometry core is
[build123d](https://github.com/gumyr/build123d), on top of OpenCASCADE, the same kernel used by professional CAD
software. That is why the exported STEP is a real solid that opens as an editable body in SolidWorks, Fusion,
Inventor or FreeCAD.

> The interface is in Brazilian Portuguese.

<br>

## What it does

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/imagens/esboco.webp" alt="Sketch on a face of the part with a hexagon, a circle, a rectangle and a slot being drawn with a typed dimension">
      <p><b>2D sketch on any face</b><br>
      Line, rectangle, circle, regular polygon and slot, with the grid and existing points snapping the cursor.
      Type the dimension while drawing (<code>25</code>, <code>40x20</code>, <code>30@45</code>). Then extrude
      outward, inward or through, or revolve around an axis.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/imagens/medir.webp" alt="Measure tool showing 30 mm between the centers of two holes">
      <p><b>Measure</b><br>
      Click two points: corners, hole centers, edges or faces. You get the distance and the X, Y and Z offsets.
      Between parallel flat faces, it measures the distance between the planes.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/imagens/corte.webp" alt="Section view through the counterbored hole and the rib">
      <p><b>Section</b><br>
      Slice the view along an X, Y or Z plane with a slider to check walls, counterbores and nut pockets.
      The cut face is shown in color; the part itself does not change.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/imagens/raiox.webp" alt="Translucent X-ray view of the part showing the holes inside">
      <p><b>X-ray</b><br>
      Makes the part translucent, so you can see holes, slots and cavities through the material.</p>
    </td>
  </tr>
</table>

### Modeling tools

| Group | Tools |
|---|---|
| **Solids** | Box, cylinder, cone, sphere, extruded or revolved sketch, library part, imported STEP. Each one can add, subtract or intersect |
| **Features** | Metric screw hole (counterbore, clearance, nut trap, heat-set insert) or plain diameter; slot; engraved or embossed text. They go in through the face you click |
| **Modify** | Fillet and chamfer (on the clicked edges, on all edges or on vertical edges only), shell, mirror, linear and circular pattern, move |
| **History** | Edit any step, turn it off, delete, duplicate, drag to reorder, undo and redo |

Print clearances (PETG, PLA, ASA) are applied to holes and fits automatically. Before exporting, the program
checks that the part fits on the bed, looks for overhangs steeper than 45° and long bridges, and picks the print
orientation that needs the least support.

### Library and import

<p align="center">
  <img src="docs/imagens/biblioteca.webp" alt="Library opened with Ctrl K, showing actions and the list of models with thumbnails">
</p>

**Ctrl K** opens the library: your models with thumbnails, ready-made parts (sliding clamp, optical breadboard
plate) and the program's actions. To work on a part made in another CAD package, **drag the `.step` file onto the
view**: it becomes a step in the history and can be drilled, cut and filleted like any other.

### 2D drawing

<p align="center">
  <img src="docs/imagens/desenho.webp" width="560" alt="Technical drawing with the front, left side and top views of the bracket, in first-angle projection">
</p>

The **Export** menu also produces the part's technical drawing: three views at 1:1 scale, in first-angle
projection, with hidden edges dashed. The **DXF** puts visible lines, hidden lines and text on separate layers, for
the laser cutter or the CNC. The **SVG** is in real millimeters: printed at 100 %, a ruler matches the part.

### Output formats

| Format | Use |
|---|---|
| **STEP** | Editable solid for SolidWorks, Fusion, Inventor, FreeCAD |
| **3MF** | Slicer, with units and already in print orientation |
| **STL** | Any 3D printer |
| **DXF** | Three 1:1 views on layers, for laser cutting and CNC |
| **SVG** | Three 1:1 views, for printing or documentation |

<br>

## Install

MyWorkBench installs as a regular desktop program, with an icon in the applications menu and its own window. It
needs **Linux x86_64** and **Google Chrome, Chromium or Microsoft Edge**: the window uses the browser engine in
app mode, with no tabs or address bar.

**1. Build the program** (once; needs Python 3.12 and [uv](https://docs.astral.sh/uv/)):

```bash
git clone https://github.com/medeirosdev/MyWorkBench.git
cd MyWorkBench/projeto
uv venv -p 3.12 .venv
uv pip install --python .venv/bin/python -e ".[empacotar]"
./empacotar/construir.sh
```

This produces `dist/myworkbench/` and the package `dist/myworkbench-linux-x86_64.tar.gz` (about 160 MB, fully
self-contained: whoever receives it does not need Python).

**2. Install it in your home folder and add the menu shortcut:**

```bash
mkdir -p ~/.local/opt
tar -xzf dist/myworkbench-linux-x86_64.tar.gz -C ~/.local/opt
~/.local/opt/myworkbench/myworkbench atalho
```

Done: look for **MyWorkBench** in the applications menu. To also start it from the terminal with `mwb`:

```bash
mkdir -p ~/.local/bin && ln -sf ~/.local/opt/myworkbench/myworkbench ~/.local/bin/mwb
```

**Update:** build the package again and repeat only the `tar` line. **Uninstall:**

```bash
rm -rf ~/.local/opt/myworkbench ~/.local/share/applications/myworkbench.desktop \
       ~/.local/share/icons/hicolor/256x256/apps/myworkbench.png ~/.local/bin/mwb
```

Your models live in `~/MyWorkBench/` and none of these commands delete them.

> **Windows:** run `empacotar\construir.bat` on a Windows machine to build `dist\myworkbench\myworkbench.exe`.
> PyInstaller cannot build an executable for a different operating system.

<br>

## How to use

The window has three areas: the 3D view with the tools on the left, the history with the step editor on the
right, and the AI bar at the bottom.

1. **Pick a tool** on the left and click the bed or a face of the part. Solids are created sitting on the clicked
   face; holes, slots and text go in through it.
2. **Adjust the dimensions** in the right panel. Every change rebuilds the model and is saved automatically.
3. **Go back to any step** by clicking it in the history. The eye icon turns a step off; dragging reorders it.
4. **Export** with the orange button at the top.

### Shortcuts

| Action | Key |
|---|---|
| Library, models, import | <kbd>Ctrl</kbd> <kbd>K</kbd> |
| Undo / redo | <kbd>Ctrl</kbd> <kbd>Z</kbd> / <kbd>Ctrl</kbd> <kbd>Shift</kbd> <kbd>Z</kbd> |
| Duplicate / delete step | <kbd>Ctrl</kbd> <kbd>D</kbd> / <kbd>Delete</kbd> |
| Measure · section · X-ray | <kbd>M</kbd> · <kbd>C</kbd> · <kbd>X</kbd> |
| Sketch: line · rectangle · circle | <kbd>L</kbd> · <kbd>R</kbd> · <kbd>C</kbd> |
| Sketch: regular polygon · slot · select | <kbd>P</kbd> · <kbd>O</kbd> · <kbd>S</kbd> |
| Exact dimension in a sketch | type `25`, `40x20` or `30@45` and <kbd>Enter</kbd> |
| Finish / cancel | <kbd>Enter</kbd> / <kbd>Esc</kbd> |
| Orbit · pan · zoom | left button · right button · wheel |
| Fit view | double-click the view |
| Shortcut list | <kbd>?</kbd> |

<br>

## AI assistant

Describe the part or the change in the bottom bar and choose **Claude** or **agy**:

> *L bracket 50 × 40 mm, 5 mm wall, two counterbored M4 holes in the base and an adjustment slot in the wall*

The AI returns the operation history, never code. MyWorkBench rebuilds the model, checks every step and sends
any errors back to the AI to fix before showing the result. Whatever the AI does stays in the history like any
other step, so you can adjust it by hand.

### Replicate a part from a document

<p align="center">
  <img src="docs/imagens/ia-documento.webp" width="560" alt="AI bar with a PDF and a Word document attached and a request to replicate the part">
</p>

Attach the drawing, photo or specification of a part and ask for a replica. To attach, use the **paperclip** in
the AI bar, drag the file onto the view, or **type the path** in the request:

> *replicate the part in /home/me/Downloads/supplier bracket.pdf, with the wall 2 mm taller*

| Document | How the AI receives it |
|---|---|
| PDF, PNG, JPG, WebP | As is: the AI reads the drawing and the dimensions |
| DOCX, DOC, ODT, PPTX, RTF | Converted to PDF by LibreOffice, keeping drawings and tables. Without LibreOffice, a DOCX is sent as text and images |
| TXT, MD, CSV, DXF, SVG | As text |

The AI uses the dimensions in the document. Missing ones are estimated from the drawing's proportions, and the
explanation says which were estimated. The AI only gets a copy of the file in a temporary folder, with read
permission and nothing else.

To use it, install and log in to at least one of the two CLIs:
[Claude Code](https://docs.anthropic.com/en/docs/claude-code/overview) (`claude`) or the Antigravity CLI (`agy`).
The program finds them on its own, even when started from the menu.

<br>

## Command line

The same program works in the terminal, to generate parts in batch or from scripts:

```bash
mwb                                   # open the window
mwb listar                            # list library parts and your own
mwb check garra_deslizante -p largura=28
mwb build placa_breadboard -p espessura=12 --formatos step,3mf,dxf
mwb ia "1/2 in post clamp with M4 tightening screw" --provedor claude
mwb servidor --porta 8600             # server only, for development
```

<br>

## Where files are stored

| Folder | Contents |
|---|---|
| `~/MyWorkBench/modelos/` | Your models (`.json`) and their thumbnails. Deleted models go to `modelos/.lixeira/` |
| `~/MyWorkBench/arquivos/` | Imported STEP files |
| `~/MyWorkBench/anexos/` | Documents attached for the AI |
| `~/MyWorkBench/pecas_usuario/` | Parametric parts in Python, yours or created by the AI |
| `~/MyWorkBench/saida/` | Exports |

The `MYWORKBENCH_DADOS` environment variable changes this folder. Data from the previous version (`~/forja`) is
moved to `~/MyWorkBench` automatically the first time the program starts.

<br>

## Development

```bash
cd projeto
uv venv -p 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/mwb                         # run from source (data in projeto/)
.venv/bin/python -m pytest -q         # tests
```

| Where | What |
|---|---|
| [`projeto/src/myworkbench/`](projeto/src/myworkbench/) | Core: modeler operations, engine, print checks, exporters, AI and local server |
| [`projeto/src/myworkbench/web/`](projeto/src/myworkbench/web/) | three.js interface, with no build step and no external runtime dependencies |
| [`projeto/README.md`](projeto/README.md) | Technical reference: layout, parts in code, security |
| [`projeto/DESIGN.md`](projeto/DESIGN.md) | Interface design system |
| [`planejamento/`](planejamento/) | Vision, architecture, roadmap and decisions (in Portuguese) |

The server listens on `127.0.0.1` only. The AI does not write files: the CLIs run in an empty temporary folder,
and MyWorkBench writes the result after validating it.
