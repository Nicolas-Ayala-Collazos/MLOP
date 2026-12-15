"""Reproduce the rigid SI arm benchmark; output versioned JSON on stdout."""
import argparse
import cmath
import json

from lab_adrc.modelo import Parametros, linealizar_lazo_abierto, simular

CASOS = {
    "nominal": {},
    # The nominal gravity bias is ~0.573 Nm and the limit can hold it.
    # The sustained negative disturbance then exercises the effort limit.
    "torque_limitado": {"limite": 0.65},
}


def benchmark():
    casos = []
    for nombre, cambios in CASOS.items():
        resultado = simular(cambios)
        p = resultado["parametros"]
        controles = {}
        for control in ("PD", "ADRC"):
            datos = resultado[control]
            controles[control] = {
                "pico_error_deg": datos["pico_deg"],
                "recuperacion_s": datos["recuperacion_s"],
                "saturacion_pct": datos["saturacion_pct"],
            }
        lazo = linealizar_lazo_abierto(Parametros.validar(cambios))
        j, b, k = lazo["transferencia"]["denominador"]
        raiz = cmath.sqrt(b*b-4*j*k)
        polos = [(-b+signo*raiz)/(2*j) for signo in (1, -1)]
        lazo["modos"] = [
            dict(polo_s_inv=[polo.real, polo.imag],
                 vector=[[1., 0.], [polo.real, polo.imag]])
            for polo in polos
        ]
        casos.append({"caso": nombre, "parametros": p, "dt_s": resultado["dt"],
                      "controles": controles, "lazo_abierto_local": lazo})
    return {"version_esquema": 1, "planta": "brazo_rigido_si",
            "ensayo": "perturbacion_con_referencia_fija", "casos": casos}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(benchmark(), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
