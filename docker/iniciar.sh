#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/jazzy/setup.bash
source /ws/install/setup.bash
escenario=${MLOP_ESCENARIO:-fallo}
case "$escenario" in fallo|normal|aislado) ;; *) printf 'MLOP_ESCENARIO inválido\n' >&2; exit 2;; esac
mision=abcd1234
backup= robot= web=
limpiar() {
  for pid in "$web" "$robot" "$backup"; do
    if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; fi
  done
}
trap limpiar EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
rm -f /run/mlop/estado.json /run/mlop/estado.json.tmp
mlop-ros2-relevo "$mision" & backup=$!
ros2 launch mlop_brazo brazo.launch.py "mision:=$mision" "escenario:=$escenario" resumen:=/run/mlop/estado.json & robot=$!
python3 /demo/visor.py & web=$!
wait -n "$robot" "$web"
