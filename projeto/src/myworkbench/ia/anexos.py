"""Documentos de referência para a IA: PDF, imagens, Word/LibreOffice e texto.

O usuário anexa um arquivo na barra da IA (ou escreve o caminho dele no pedido) e
pede para replicar a peça. A IA não recebe o caminho original: o MyWorkBench
copia, ou converte, o documento para a pasta temporária onde o CLI roda, e o CLI
só pode LER arquivos ali.

- PDF e imagens vão como estão (os dois CLIs leem os dois);
- DOCX, DOC, ODT, PPTX e RTF viram PDF pelo LibreOffice, que mantém desenhos e
  tabelas; sem LibreOffice, o DOCX vira texto + as imagens que ele contém;
- TXT, MD, CSV, DXF e SVG vão como texto.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from ..locais import DADOS, localizar

PASTA = DADOS / "anexos"
DIRETOS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif"}
ESCRITORIO = {".docx", ".doc", ".odt", ".pptx", ".ppt", ".odp", ".rtf"}
TEXTO = {".txt", ".md", ".csv", ".dxf", ".svg"}
ACEITOS = DIRETOS | ESCRITORIO | TEXTO
TAMANHO_MAX = 40 * 1024 * 1024
TEXTO_MAX = 400_000          # caracteres de um arquivo de texto que vão para a IA


class ErroAnexo(ValueError):
    pass


@dataclass
class Preparado:
    origem: str              # nome que o usuário vê
    arquivos: list[str]      # o que ficou na pasta da IA
    nota: str = ""


# ---------------------------------------------------------------- anexos enviados pela interface
def _slug(nome: str) -> str:
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:50] or "anexo"


def nome_valido(original: str) -> str:
    p = Path(original)
    ext = p.suffix.lower()
    if ext not in ACEITOS:
        raise ErroAnexo(f"{p.name}: formato não aceito. Use PDF, imagem, Word/LibreOffice ou texto "
                        f"({', '.join(sorted(e[1:] for e in ACEITOS))}).")
    return f"{_slug(p.stem)}{ext}"


def salvar(original: str, conteudo: bytes) -> str:
    """Guarda um anexo enviado pela interface em <dados>/anexos/. Devolve o nome guardado."""
    if len(conteudo) > TAMANHO_MAX:
        raise ErroAnexo("arquivo grande demais (máx. 40 MB).")
    if not conteudo:
        raise ErroAnexo("arquivo vazio.")
    nome = nome_valido(original)
    PASTA.mkdir(parents=True, exist_ok=True)
    destino = PASTA / nome
    base, ext = destino.stem, destino.suffix
    n = 2
    while destino.exists() and destino.read_bytes() != conteudo:
        destino = PASTA / f"{base}_{n}{ext}"
        n += 1
    destino.write_bytes(conteudo)
    return destino.name


def caminho_salvo(nome: str) -> Path:
    if not re.fullmatch(r"[a-z0-9_]{1,60}\.[a-z0-9]{2,5}", nome or "") or Path(nome).suffix not in ACEITOS:
        raise ErroAnexo(f"anexo inválido: {nome!r}")
    p = PASTA / nome
    if not p.is_file():
        raise ErroAnexo(f"o anexo {nome} não está mais em {PASTA}.")
    return p


# ---------------------------------------------------------------- caminhos escritos no pedido
_EXT = "|".join(sorted((e[1:] for e in ACEITOS), key=len, reverse=True))
_CAMINHO = re.compile(
    rf"""(?:"([^"\n]+?\.(?:{_EXT}))"|'([^'\n]+?\.(?:{_EXT}))'|((?:file://|~/|/)[^\n"'<>|]*?\.(?:{_EXT})))(?![a-z0-9])""",
    re.IGNORECASE)


def caminhos_no_pedido(pedido: str) -> list[Path]:
    """Arquivos que existem e foram citados no pedido: "/home/eu/desenho.pdf", '~/x.docx', file:///... .

    Aceita caminhos com espaço sem aspas (vai até a primeira extensão conhecida que existir).
    """
    achados: list[Path] = []
    for m in _CAMINHO.finditer(pedido):
        bruto = next(g for g in m.groups() if g)
        if bruto.lower().startswith("file://"):
            from urllib.parse import unquote
            bruto = unquote(bruto[7:])
        candidatos = [bruto]
        if not m.group(1) and not m.group(2):        # sem aspas: o caminho pode ter começado no meio da frase
            partes = bruto.split(" ")
            candidatos = [" ".join(partes[i:]) for i in range(len(partes))]
        for c in candidatos:
            p = Path(c).expanduser()
            if p.is_absolute() and p.is_file():
                if p not in achados:
                    achados.append(p)
                break
    return achados


# ---------------------------------------------------------------- preparação na pasta da IA
def preparar(arquivos: list[Path], pasta: Path) -> list[Preparado]:
    """Copia ou converte cada documento para `pasta` (a pasta onde o CLI roda)."""
    feitos: list[Preparado] = []
    usados: set[str] = set()
    for i, arq in enumerate(arquivos, 1):
        ext = arq.suffix.lower()
        if ext not in ACEITOS:
            raise ErroAnexo(f"{arq.name}: formato não aceito.")
        if arq.stat().st_size > TAMANHO_MAX:
            raise ErroAnexo(f"{arq.name}: grande demais (máx. 40 MB).")
        base = _slug(arq.stem)
        if base in usados:
            base = f"{base}_{i}"
        usados.add(base)
        if ext in DIRETOS:
            shutil.copy2(arq, pasta / f"{base}{ext}")
            feitos.append(Preparado(arq.name, [f"{base}{ext}"]))
        elif ext in TEXTO:
            texto = arq.read_text(encoding="utf-8", errors="replace")
            nota = ""
            if len(texto) > TEXTO_MAX:
                texto, nota = texto[:TEXTO_MAX], "arquivo cortado no começo (grande demais)"
            (pasta / f"{base}.txt").write_text(texto, encoding="utf-8")
            feitos.append(Preparado(arq.name, [f"{base}.txt"], nota))
        else:
            pdf = _para_pdf(arq, pasta / f"{base}.pdf")
            if pdf:
                feitos.append(Preparado(arq.name, [pdf.name], "convertido para PDF"))
            elif ext == ".docx":
                feitos.append(_docx_sem_libreoffice(arq, pasta, base))
            else:
                raise ErroAnexo(f"{arq.name}: para ler {ext} é preciso o LibreOffice instalado; "
                                "ou exporte o documento como PDF.")
    return feitos


def _para_pdf(arq: Path, destino: Path) -> Path | None:
    """Converte pelo LibreOffice. O LibreOffice em snap não enxerga /tmp: tenta também uma pasta em ~."""
    soffice = localizar("soffice") or localizar("libreoffice")
    if not soffice:
        return None
    for base in (None, Path.home()):
        try:
            with tempfile.TemporaryDirectory(prefix="MyWorkBench-conversao-", dir=base) as tmp:
                origem = Path(tmp) / f"documento{arq.suffix.lower()}"
                shutil.copy2(arq, origem)
                subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(origem)],
                               capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
                saida = Path(tmp) / "documento.pdf"
                if saida.is_file() and saida.stat().st_size > 0:
                    shutil.copy2(saida, destino)
                    return destino
        except (OSError, subprocess.SubprocessError):
            continue
    return None


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _docx_sem_libreoffice(arq: Path, pasta: Path, base: str) -> Preparado:
    try:
        z = zipfile.ZipFile(arq)
        corpo = ElementTree.fromstring(z.read("word/document.xml")).find(f"{_W}body")
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
        raise ErroAnexo(f"{arq.name}: não consegui abrir o documento Word.") from None
    linhas: list[str] = []
    for bloco in corpo if corpo is not None else []:
        if bloco.tag == f"{_W}p":
            linhas.append("".join(t.text or "" for t in bloco.iter(f"{_W}t")))
        elif bloco.tag == f"{_W}tbl":
            for tr in bloco.iter(f"{_W}tr"):
                celulas = ["".join(t.text or "" for t in tc.iter(f"{_W}t")).strip() for tc in tr.iter(f"{_W}tc")]
                linhas.append(" | ".join(celulas))
            linhas.append("")
    arquivos = [f"{base}.txt"]
    (pasta / arquivos[0]).write_text("\n".join(linhas).strip() + "\n", encoding="utf-8")
    ignoradas = 0
    for n, info in enumerate(i for i in z.infolist() if i.filename.startswith("word/media/")):
        ext = Path(info.filename).suffix.lower()
        if ext in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
            nome = f"{base}_imagem_{n + 1}{ext}"
            (pasta / nome).write_bytes(z.read(info))
            arquivos.append(nome)
        else:
            ignoradas += 1
    nota = "texto e imagens do Word" + (f"; {ignoradas} desenho(s) em formato vetorial não lido(s)" if ignoradas else "")
    return Preparado(arq.name, arquivos, nota)


def descrever(preparados: list[Preparado]) -> str:
    """Trecho do prompt que apresenta os documentos à IA."""
    linhas = ["Documentos de referência, na pasta atual (leia todos com a ferramenta Read ANTES de modelar):"]
    for p in preparados:
        extra = f" ({p.nota})" if p.nota else ""
        linhas.append(f"- {p.origem}{extra}: {', '.join(p.arquivos)}")
    linhas.append(
        "Replique a peça do documento com as medidas dele, na mesma unidade (mm; converta polegadas). "
        "Quando faltar uma medida, estime pela proporção do desenho e diga na explicação quais medidas estimou. "
        "Se o documento tiver várias peças, faça a que o pedido indicar (ou a principal) e diga quais ficaram de fora.")
    return "\n".join(linhas)
