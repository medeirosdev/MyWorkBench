#!/usr/bin/env bash
# Gera o executável em projeto/dist/forja/ (rode de qualquer pasta).
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python -m PyInstaller --noconfirm --clean --distpath dist --workpath build empacotar/forja.spec
echo
echo "Pronto: dist/forja/forja   (dist/forja/forja atalho  põe no menu de aplicativos)"
