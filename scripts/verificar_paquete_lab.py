"""Check documented lab benchmarks from JSON files (standard library only)."""

import argparse
import json
import math
from pathlib import Path


def verificar(report):
    """Return verified tip RMS values or raise ValueError for a regression."""
    resultados = {}
    for name, expected in (("PD_base", 16.23), ("realimentacion_modal", 9.40)):
        actual = report["controles"][name]["rms_error_punta_en_giro_mm"]
        if not math.isclose(actual, expected, rel_tol=0, abs_tol=0.02):
            raise ValueError(f"{name}: expected {expected} mm, got {actual} mm")
        resultados[name] = actual
    return resultados


def verificar_voladizo(report):
    """Check all 12 FEM cases and return the fine-mesh frequencies."""
    if report["version_esquema"] != 3:
        raise ValueError("Expected cantilever report schema 3")
    filas = report["resultados"]
    casos = {(f["elementos"], f["masa_punta_kg"]): f for f in filas}
    esperados = {(n, m) for n in (2, 4, 8, 16) for m in (0., .04, .08)}
    if len(filas) != 12 or set(casos) != esperados:
        raise ValueError("Expected 12 distinct mesh/load combinations")
    resultados = {}
    for carga, ref in ((0., 6.85434804), (.04, 4.48096344), (.08, 3.56722561)):
        for n in (2, 4, 8, 16):
            f = casos[n, carga]
            exacta = f["frecuencia_analitica_hz"]
            fem = f["frecuencia_fem_hz"]
            uno = f["frecuencia_un_modo_hz"]
            dos = f["frecuencia_dos_modos_hz"]
            if not all(math.isfinite(x) and x > 0 for x in (exacta, fem, uno, dos)):
                raise ValueError(f"Invalid frequencies: {n}, {carga}")
            if not math.isclose(exacta, ref, abs_tol=1e-6, rel_tol=0):
                raise ValueError(f"Unexpected analytical reference: {n}, {carga}")
            if not math.isclose(f["flecha_estatica_mm"], 1.82857143, abs_tol=1e-6, rel_tol=0):
                raise ValueError(f"Unexpected static deflection: {n}, {carga}")
            if not 0 <= f["residuo_relativo"] < 1e-7:
                raise ValueError(f"Invalid eigenproblem residual: {n}, {carga}")
            if carga and not fem <= dos < uno:
                raise ValueError(f"Two-mode reduction did not improve: {n}, {carga}")
            if not carga and not math.isclose(dos, fem, abs_tol=1e-6, rel_tol=0):
                raise ValueError(f"Unloaded two-mode mismatch: {n}")
            if n == 16:
                if abs(fem/ref - 1) >= 1e-5 or (dos/fem - 1) >= .0013:
                    raise ValueError(f"Fine-mesh frequency regression: {carga}")
                resultados[carga] = fem
    return resultados


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json", type=Path)
    parser.add_argument("--voladizo", action="store_true", help="Check the fixed cantilever instead of the rotating bar")
    args = parser.parse_args()
    report = json.loads(args.json.read_text(encoding="utf-8"))
    if args.voladizo:
        for carga, actual in verificar_voladizo(report).items():
            print(f"{carga * 1000:.0f} g: {actual:.6f} Hz")
    else:
        for name, actual in verificar(report).items():
            print(f"{name}: {actual:.4f} mm")
