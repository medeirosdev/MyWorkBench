# -*- mode: python ; coding: utf-8 -*-
# Receita do PyInstaller para o executável do MyWorkBench. Use ./construir.sh (ou construir.bat no Windows).
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

AQUI = Path(SPECPATH)
PROJETO = AQUI.parent

datas, binaries, hidden = [], [], []
for pacote in ("build123d", "OCP", "ocp_gordon", "ocpsvg", "lib3mf", "ezdxf"):
    d, b, h = collect_all(pacote)
    datas += d
    binaries += b
    hidden += h
hidden = [m for m in hidden if "jupyter" not in m]
hidden += collect_submodules("uvicorn") + collect_submodules("myworkbench")

datas += [
    (str(PROJETO / "src/myworkbench/web"), "myworkbench/web"),
    (str(AQUI / "myworkbench-256.png"), "."),
    (str(AQUI / "myworkbench.ico"), "."),
]
for sub in ("modelos", "pecas_usuario"):          # exemplos copiados para ~/MyWorkBench na primeira execução
    for arq in sorted((PROJETO / "exemplos" / sub).glob("*")):
        if arq.is_file():
            datas.append((str(arq), f"exemplos/{sub}"))

a = Analysis(
    [str(AQUI / "myworkbench_main.py")],
    pathex=[str(PROJETO / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    excludes=["pytest", "_pytest", "tkinter", "matplotlib", "build123d.jupyter_tools"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="myworkbench",
    icon=str(AQUI / "myworkbench.ico"),
    console=sys.platform != "win32",     # no Windows, sem janela de terminal
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="myworkbench", upx=False)
