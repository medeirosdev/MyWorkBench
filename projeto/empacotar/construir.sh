#!/usr/bin/env bash
# Gera o executável em projeto/dist/myworkbench/ e o pacote dist/myworkbench-linux-<arq>.tar.gz (rode de qualquer pasta).
#   ./empacotar/construir.sh             # executável + pacote
#   ./empacotar/construir.sh --sem-pacote
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python -m compileall -q src/myworkbench     # erro de sintaxe para aqui (o PyInstaller pularia o módulo calado)
.venv/bin/python -m PyInstaller --noconfirm --clean --distpath dist --workpath build empacotar/myworkbench.spec
echo
echo "Pronto: dist/myworkbench/myworkbench   (dist/myworkbench/myworkbench atalho  põe no menu de aplicativos)"
if [[ "${1:-}" != "--sem-pacote" ]]; then
    pacote="dist/myworkbench-linux-$(uname -m).tar.gz"
    tar -C dist -czf "$pacote" myworkbench
    echo "Pacote: $pacote  ($(du -h "$pacote" | cut -f1)); quem recebe extrai e roda myworkbench/myworkbench"
fi
