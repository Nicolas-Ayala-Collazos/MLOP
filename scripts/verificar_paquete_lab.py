"""Check the documented nominal rotating-bar benchmark from a JSON file."""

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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json", type=Path)
    args = parser.parse_args()
    for name, actual in verificar(json.loads(args.json.read_text(encoding="utf-8"))).items():
        print(f"{name}: {actual:.4f} mm")
