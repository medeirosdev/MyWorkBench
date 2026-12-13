"""Abre o MyWorkBench como programa: servidor local escondido + janela própria.

A janela é o motor do Chrome/Edge/Chromium em modo aplicativo (sem abas nem barra de
endereço), com um perfil só do MyWorkBench. Fechar a janela encerra o servidor. Abrir de
novo com o MyWorkBench já aberto só abre outra janela no mesmo servidor.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from .locais import CONGELADO, configuracao, preparar_dados, recursos

NAVEGADORES_LINUX = ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "microsoft-edge",
                     "microsoft-edge-stable", "brave-browser", "vivaldi"]


def achar_navegador() -> str | None:
    escolhido = os.environ.get("MYWORKBENCH_NAVEGADOR")
    if escolhido:
        return escolhido
    if sys.platform == "win32":
        bases = [os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        for base in filter(None, bases):
            for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
                        r"Chromium\Application\chrome.exe"):
                if Path(base, rel).is_file():
                    return str(Path(base, rel))
        return None
    if sys.platform == "darwin":
        for app in ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser"):
            p = Path(f"/Applications/{app}.app/Contents/MacOS/{app}")
            if p.is_file():
                return str(p)
        return None
    for nome in NAVEGADORES_LINUX:
        achado = shutil.which(nome)
        if achado:
            return achado
    return None


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _viva(porta: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/ping", timeout=1.5) as r:
            return json.load(r).get("myworkbench") is True
    except (OSError, ValueError):
        return False


def _abrir_janela(nav: str | None, url: str, perfil: Path) -> subprocess.Popen | None:
    if not nav:
        webbrowser.open(url)
        return None
    args = [nav, f"--app={url}", f"--user-data-dir={perfil}", "--class=myworkbench", "--window-size=1440,900",
            "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"]
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)


def abrir() -> None:
    preparar_dados()
    conf = configuracao()
    conf.mkdir(parents=True, exist_ok=True)
    instancia = conf / "instancia.json"
    perfil = conf / "janela"
    nav = achar_navegador()

    # já aberta? só mais uma janela no mesmo servidor
    try:
        porta = json.loads(instancia.read_text())["porta"]
        if _viva(porta):
            _abrir_janela(nav, f"http://127.0.0.1:{porta}/", perfil)
            return
    except (OSError, ValueError, KeyError, TypeError):
        pass

    import uvicorn
    from .servidor import app

    porta = _porta_livre()
    servidor = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=porta, log_level="warning"))
    fio = threading.Thread(target=servidor.run, daemon=True)
    fio.start()
    t0 = time.monotonic()
    while not servidor.started:
        if not fio.is_alive() or time.monotonic() - t0 > 60:
            raise SystemExit("myworkbench: o servidor local não subiu.")
        time.sleep(0.05)
    instancia.write_text(json.dumps({"porta": porta, "pid": os.getpid()}))
    url = f"http://127.0.0.1:{porta}/"
    try:
        proc = _abrir_janela(nav, url, perfil)
        if proc is None:
            print(f"MyWorkBench aberto no navegador em {url} (Ctrl+C encerra).")
            fio.join()
        else:
            proc.wait()          # o processo do navegador vive enquanto houver janela do MyWorkBench
    except KeyboardInterrupt:
        pass
    finally:
        servidor.should_exit = True
        fio.join(timeout=5)
        try:
            if json.loads(instancia.read_text()).get("pid") == os.getpid():
                instancia.unlink()
        except (OSError, ValueError):
            pass


# ---------------------------------------------------------------- atalho no menu
def _comando_proprio() -> str:
    if CONGELADO:
        return sys.executable
    achado = shutil.which("myworkbench")
    return str(Path(achado or sys.argv[0]).resolve())


def instalar_atalho() -> str:
    """Põe o MyWorkBench no menu de aplicativos (Linux). Devolve onde gravou."""
    if not sys.platform.startswith("linux"):
        raise SystemExit("myworkbench: o atalho automático por enquanto é só para Linux.")
    icones = recursos() / ("empacotar" if not CONGELADO else "")
    origem = icones / "myworkbench-256.png"
    destino_icone = Path.home() / ".local/share/icons/hicolor/256x256/apps/myworkbench.png"
    destino_icone.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origem, destino_icone)
    desktop = Path.home() / ".local/share/applications/myworkbench.desktop"
    desktop.parent.mkdir(parents=True, exist_ok=True)
    desktop.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=MyWorkBench\n"
        "GenericName=Modelador 3D\n"
        "Comment=Peças 3D paramétricas: STEP para CAD, 3MF/STL para impressão\n"
        f'Exec="{_comando_proprio()}"\n'
        f"Icon={destino_icone}\n"
        "Terminal=false\n"
        "Categories=Graphics;3DGraphics;Engineering;\n"
        "StartupWMClass=myworkbench\n", encoding="utf-8")
    desktop.chmod(0o755)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(desktop.parent)], capture_output=True)
    return str(desktop)
