#!/usr/bin/env bash
# Ejecuta la prueba de rendimiento cargando el .env de la raíz (Git Bash, Linux o macOS).
# Uso:  bash rendimiento/k6/ejecutar.sh [opciones de k6]      p. ej.  -e PERFIL=carga -e RPS=20
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$RAIZ"
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . <(sed -e 's/\r$//' -e '/^\s*#/d' -e '/^\s*$/d' -e 's/\s\+#.*$//' .env)
  set +a
fi
mkdir -p reportes/k6
export K6_RESUMEN="${K6_RESUMEN:-reportes/k6/resumen_$(date +%Y%m%d_%H%M%S).json}"
export K6_NO_USAGE_REPORT="${K6_NO_USAGE_REPORT:-true}"
exec "${K6_BIN:-k6}" run "$@" rendimiento/k6/registrar_consentimiento.js
