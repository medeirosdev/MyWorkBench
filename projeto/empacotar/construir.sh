#!/usr/bin/env bash
# Gera o executável em projeto/dist/forja/ e o pacote dist/forja-linux-<arq>.tar.gz (rode de qualquer pasta).
#   ./empacotar/construir.sh             # executável + pacote
#   ./empacotar/construir.sh --sem-pacote
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python -m PyInstaller --noconfirm --clean --distpath dist --workpath build empacotar/forja.spec
echo
echo "Pronto: dist/forja/forja   (dist/forja/forja atalho  põe no menu de aplicativos)"
if [[ "${1:-}" != "--sem-pacote" ]]; then
    pacote="dist/forja-linux-$(uname -m).tar.gz"
    tar -C dist -czf "$pacote" forja
    echo "Pacote: $pacote  ($(du -h "$pacote" | cut -f1)); quem recebe extrai e roda forja/forja"
fi
