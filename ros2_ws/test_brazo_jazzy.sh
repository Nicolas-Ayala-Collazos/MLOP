#!/usr/bin/env bash
# Built & sourced Jazzy overlay expected. Uses only local simulated topics.
set -euo pipefail
bin=./examples/ros2/rust_relevo/target/debug/mlop-ros2-relevo
tmp=$(mktemp -d)
robot= backup= watcher=
cleanup() {
  for pid in "$watcher" "$robot" "$backup"; do
    if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; fi
  done
}
trap cleanup EXIT
for caso in fallo aislado; do
  id=abcd1234
  if [[ $caso == aislado ]]; then id=abcd1235; fi
  out="$tmp/$caso.json"
  "$bin" "$id" >"$tmp/$caso.rust.log" 2>&1 & backup=$!
  ros2 launch mlop_brazo brazo.launch.py "mision:=$id" "escenario:=$caso" "resumen:=$out" >"$tmp/$caso.ros.log" 2>&1 & robot=$!
  timeout 25s ros2 topic echo /tf --once >"$tmp/$caso.tf" 2>&1 & watcher=$!
  ok=0
  for _ in {1..100}; do
    if test -s "$out" && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["llego"] if sys.argv[2]=="fallo" else d["detenido"]' "$out" "$caso" 2>/dev/null; then
      ok=1; break
    fi
    sleep .2
  done
  if [[ $ok == 0 ]] || ! wait "$backup" || ! wait "$watcher"; then
    cat "$tmp/$caso."* || true
    exit 1
  fi
  cat "$out" "$tmp/$caso.rust.log"
  grep -q 'child_frame_id: brazo_link' "$tmp/$caso.tf"
  python3 - "$out" "$caso" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    d = json.load(f)
if sys.argv[2] == "fallo":
    assert d["traza"] == ["inicio", "cruce", "desvio", "meta"] and d["ordenes_b_confirmadas"] == 2
    assert abs(d["posicion_rad"] - 1.05) < .03
else:
    assert d["traza"] == ["inicio", "cruce"] and d["ordenes_b_confirmadas"] == 0
PY
  cleanup
  wait "$robot" || true
  robot= backup= watcher=
done
