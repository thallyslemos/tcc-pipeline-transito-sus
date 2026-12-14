#!/usr/bin/env bash
# Ciclo local de validação em camadas (IHM — Ciclo em Estrela, Nielsen e WCAG 2.2 AA).
# Uso:
#   ./scripts/validar_interface.sh               # backend + frontend + E2E completo
#   ./scripts/validar_interface.sh --evidencias  # também gera capturas determinísticas em frontend/test-results/evidencias/

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EVIDENCIAS=0
if [[ "${1:-}" == "--evidencias" ]]; then
  EVIDENCIAS=1
fi

export PATH="$HOME/.nvm/versions/node/v22.22.0/bin:$HOME/.local/bin:$PATH"

cd "$ROOT_DIR"

echo "==> [1/5] Backend: ruff lint"
uv run ruff check backend/ data-pipeline/ mcp-server/ db/ tests/

echo "==> [2/5] Backend: pytest (contratos + exportação acadêmica)"
uv run pytest tests/ -m "not requires_data and not integration" -q
uv run pytest tests/test_sim_export.py -q

echo "==> [3/5] Frontend: typecheck + testes unitários (Vitest)"
cd "$ROOT_DIR/frontend"
npx tsc --noEmit
npm test

echo "==> [4/5] Frontend: build de produção"
NEXT_PUBLIC_API_URL="${NEXT_PUBLIC_API_URL:-http://localhost:8000}" npm run build

echo "==> [5/5] Playwright E2E (jornadas SIM + matriz IHM 1440/768/320 + light/dark + Axe)"
if [[ "$EVIDENCIAS" -eq 1 ]]; then
  TCC_EVIDENCIAS_INTERFACE=1 npm run test:e2e
  echo "Evidências salvas em: $ROOT_DIR/frontend/test-results/evidencias/"
else
  npm run test:e2e
fi

echo "✅ Ciclo de validação concluído com sucesso."
