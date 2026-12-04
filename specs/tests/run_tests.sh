#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

detect_browser() {
    if [[ -n "${SELENIUM_BROWSER:-}" ]]; then
        echo "$SELENIUM_BROWSER"
    elif command -v firefox >/dev/null && command -v geckodriver >/dev/null; then
        echo firefox
    elif command -v google-chrome >/dev/null || command -v chromium >/dev/null ||
         command -v chromium-browser >/dev/null || [[ -n "${SELENIUM_CHROME_BINARY:-}" ]]; then
        echo chrome
    else
        echo firefox
    fi
}

usage() {
    cat <<'HELP'
Uso: ./specs/tests/run_tests.sh [opções] [-- argumentos_unittest...]

  -b, --browser <firefox|chrome>  Navegador (padrão: autodetectado)
  -u, --url <url>                 URL da aplicação (padrão: http://localhost:8000)
  -t, --timeout <segundos>        Espera Selenium (padrão: 10)
  -p, --pattern <padrão>          Descoberta em specs/tests (padrão: test_*.py)
      --headed                   Abre o navegador com interface gráfica
      --headless                 Executa sem janela (padrão)
  -h, --help                     Exibe esta ajuda

Exemplos:
  ./specs/tests/run_tests.sh --browser chrome --headed
  ./specs/tests/run_tests.sh -- -k test_fp
  ./specs/tests/run_tests.sh -- specs/tests/test_UCS009_restricao_do_cadastro_de_fatura_ao_perfil_tesoureiro.py
HELP
}

BROWSER="$(detect_browser)"
BASE_URL="${APP_BASE_URL:-http://localhost:8000}"
HEADLESS="${SELENIUM_HEADLESS:-true}"
TIMEOUT="${SELENIUM_TIMEOUT:-10}"
PATTERN='test_*.py'
EXTRA_ARGS=()
while (( $# )); do
    case "$1" in
        -b|--browser|-u|--url|-t|--timeout|-p|--pattern)
            [[ $# -ge 2 && -n "$2" && "$2" != -* ]] || { echo "Argumento ausente para $1" >&2; exit 2; }
            case "$1" in
                -b|--browser) BROWSER="$2" ;;
                -u|--url) BASE_URL="$2" ;;
                -t|--timeout) TIMEOUT="$2" ;;
                -p|--pattern) PATTERN="$2" ;;
            esac
            shift 2 ;;
        --headed) HEADLESS=false; shift ;;
        --headless) HEADLESS=true; shift ;;
        -h|--help) usage; exit 0 ;;
        --) shift; EXTRA_ARGS+=("$@"); break ;;
        *) EXTRA_ARGS+=("$1"); shift ;;
    esac
done

[[ "$BROWSER" == firefox || "$BROWSER" == chrome ]] || { echo 'Use firefox ou chrome.' >&2; exit 2; }
[[ "$TIMEOUT" =~ ^[1-9][0-9]*$ ]] || { echo 'Timeout deve ser um inteiro positivo.' >&2; exit 2; }
export SELENIUM_BROWSER="$BROWSER" APP_BASE_URL="$BASE_URL"
export SELENIUM_HEADLESS="$HEADLESS" SELENIUM_TIMEOUT="$TIMEOUT"

if command -v uv >/dev/null; then
    PYTHON_RUNNER=(uv run python)
elif [[ -x "$REPO_ROOT/.venv/bin/python" ]]; then
    PYTHON_RUNNER=("$REPO_ROOT/.venv/bin/python")
else
    PYTHON_RUNNER=(python3)
fi

cd "$REPO_ROOT"
printf 'Executando testes funcionais com %s (headless=%s, timeout=%ss) em %s\n' "$BROWSER" "$HEADLESS" "$TIMEOUT" "$BASE_URL"
if (( ${#EXTRA_ARGS[@]} )) && [[ "${EXTRA_ARGS[0]}" != -* ]]; then
    exec "${PYTHON_RUNNER[@]}" -m unittest -v "${EXTRA_ARGS[@]}"
fi
TEST_FILES=()
while IFS= read -r file; do
    TEST_FILES+=("$file")
done < <(find specs/tests -type f -name "$PATTERN" | sort)
(( ${#TEST_FILES[@]} )) || { echo "Nenhum teste corresponde a '$PATTERN'." >&2; exit 1; }
exec "${PYTHON_RUNNER[@]}" -m unittest -v "${EXTRA_ARGS[@]}" "${TEST_FILES[@]}"
