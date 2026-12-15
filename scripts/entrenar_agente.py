"""Regenera la memoria k-NN del banco con casos sintéticos y evalúa casos reservados.

python -m scripts.entrenar_agente --procesos 3 --salida reports/experiencia.json
python -m scripts.entrenar_agente --ensayo brazo.json cubo.json --salida reports/mia.json
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
import json
from pathlib import Path
from random import Random

from lab_adrc.agente_estrategia import (ATRIBUTOS, K, LEYES, MODELO, contrastar, describir,
                                        leer_modelo, predecir)
from lab_adrc.banco import PLANTAS, _validar, campos
from lab_adrc.trayectorias import ejemplos

SEMILLA = 20261215
N_ENTRENA = 96
N_VALIDA = 24


def caso(tipo, i, semilla=SEMILLA):
    rng = Random(semilla+1000*list(PLANTAS).index(tipo)+i)
    eje = campos(tipo)
    forma = ("puntos", "rampa", "onda")[i % 3]
    d = ejemplos(tipo)[forma]
    factor = rng.choice((-1, 1))*rng.uniform(.3, 1.3)
    if forma == "onda":
        d.update(amplitud=round(d["amplitud"]*abs(factor), 4), ciclos=rng.choice((1, 2)))
    else:
        centro = d["puntos"][0][1]
        for par in d["puntos"]:
            par[1] = round(centro + factor*(par[1]-centro), 4)

    def valor(k, amp):
        x, bajo, alto = eje[k][:3]
        return round(max(bajo, min(alto, x*rng.uniform(1-amp, 1+amp))), 5)

    ajustes = dict(semilla=semilla+i, gravedad=valor("gravedad", .22),
                   wc=valor("wc", .32), wo=valor("wo", .29),
                   factor_gpi=round(rng.uniform(.5, 3.75), 4), factor_i=valor("factor_i", .8),
                   limite=valor("limite", .15), escala_b0=valor("escala_b0", .18),
                   ruido=rng.choice([0., .1, .5, 1.])*(1. if tipo == "bola" else .2),
                   perturbacion=round(eje["perturbacion"][0]*rng.choice((-1., 0., .5, 1.)), 5))
    if i % 2:
        # En la mitad de cada partición varían también la mecánica y el relevo.
        for nombre, amplitud in (("masa", .2), ("masa_lineal", .2), ("masa_lineal2", .2),
                                 ("masa_bola", .2), ("viscosidad", .7), ("friccion", .7),
                                 ("viscosidad2", .7), ("friccion2", .7), ("EI", .25), ("EI2", .25)):
            if nombre in eje:
                ajustes[nombre] = valor(nombre, amplitud)
        ajustes.update(relevo=round(rng.uniform(1.2, 2.8), 3), wc_b=valor("wc", .3))
    return dict(planta=tipo, trayectoria=d, parametros=ajustes)


def simular(par):
    tipo, i = par
    _, escenario, p, _, _, plan = _validar(caso(tipo, i))
    mejor, pruebas = contrastar(tipo, escenario, p, plan)
    x = [round(v, 8) for v in describir(tipo, p, plan, escenario)]
    return tipo, i, x, mejor, pruebas


def entrenar(procesos):
    memoria = {k: [] for k in PLANTAS}
    reservados = {k: [] for k in PLANTAS}
    casos = [(tipo, i) for i in range(N_ENTRENA+N_VALIDA) for tipo in PLANTAS]
    with (nullcontext() if procesos == 1 else ProcessPoolExecutor(max_workers=procesos)) as pool:
        resultados = map(simular, casos) if pool is None else pool.map(simular, casos)
        for j, (tipo, i, x, ley, pruebas) in enumerate(resultados, 1):
            if not ley:
                print("Sin candidato completo", tipo, i)
                continue
            if i < N_ENTRENA:
                memoria[tipo].append([x, ley])
            else:
                reservados[tipo].append((i, x, ley, pruebas))
            if j % 16 == 0:
                print(f"{j}/{len(casos)} escenarios simulados", flush=True)

    evaluacion = {}
    for tipo in PLANTAS:
        aciertos = Counter()
        mayoria = Counter(ley for _, ley in memoria[tipo]).most_common(1)[0][0]
        for i, x, ley, pruebas in reservados[tipo]:
            pred = predecir(tipo, x, memoria)["prediccion"]
            aciertos["knn"] += int(pred == ley)
            aciertos["mayoria"] += int(mayoria == ley)
            aciertos["adrc"] += int(ley == "ADRC")
            aciertos["interrumpidos"] += int(next(p for p in pruebas if p["ley"] == pred)["estado"] != "completo")
            print(tipo, i, "predicción", pred, "menor RMS", ley)
        evaluacion[tipo] = dict(casos=len(reservados[tipo]), ley_mayoritaria=mayoria, **aciertos)
    print(json.dumps(evaluacion, ensure_ascii=False, indent=2))
    return dict(semilla=SEMILLA, k=K, atributos=ATRIBUTOS, leyes=LEYES, observador="ESO",
                escenarios_entrenamiento=N_ENTRENA, escenarios_validacion=N_VALIDA,
                ejemplos=memoria, validacion=evaluacion)


def ampliar(archivos, base=MODELO):
    """Reproduce los ajustes exportados. La ley y las métricas se calculan de nuevo."""
    datos = leer_modelo(base)
    # La validación de la memoria original no mide el rendimiento de la ampliada.
    if "validacion" in datos:
        datos["validacion_inicial"] = datos.pop("validacion")
    for archivo in archivos:
        fuente = json.loads(Path(archivo).read_text(encoding="utf-8-sig"))
        claves = ("planta", "escenario", "parametros", "trayectoria")
        if (not isinstance(fuente, dict) or any(k not in fuente for k in claves)
                or fuente["escenario"] == "aislado" or not fuente["trayectoria"]):
            raise ValueError(f"{archivo} requiere el JSON de un recorrido sin aislamiento")
        tipo, escenario, p, _, _, plan = _validar({k: fuente[k] for k in claves})
        x = [round(v, 8) for v in describir(tipo, p, plan, escenario)]
        memoria = datos["ejemplos"][tipo]
        if any(x == v for v, _ in memoria):
            print(tipo, "ya hay un ejemplo con los mismos atributos")
            continue
        ley, pruebas = contrastar(tipo, escenario, p, plan)
        if not ley:
            raise ValueError(f"Ninguna ley completó el recorrido de {archivo}")
        memoria.append([x, ley])
        rms = next(f["rms"] for f in pruebas if f["ley"] == ley)
        print(tipo, "ejemplo", len(memoria), "ley", ley, "RMS", rms)
    return datos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--procesos", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--ensayo", nargs="+", type=Path,
                        help="Amplía la memoria con uno o varios JSON del banco")
    parser.add_argument("--base", type=Path, help="Memoria inicial para --ensayo")
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args()
    if args.salida.exists():
        parser.error("Elige un archivo de salida nuevo")
    if args.base and not args.ensayo:
        parser.error("--base requiere --ensayo")
    try:
        datos = (ampliar(args.ensayo, args.base or MODELO) if args.ensayo
                 else entrenar(args.procesos))
    except (ValueError, OSError, OverflowError) as error:
        parser.error(str(error))
    args.salida.parent.mkdir(exist_ok=True, parents=True)
    with args.salida.open("x", encoding="utf-8", newline="\n") as f:
        # Una línea por ejemplo mantiene legibles los cambios entre entrenamientos.
        cuerpo = json.dumps(datos, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
        f.write(cuerpo.replace('],[[', '],\n[[').replace(',"validacion":', ',\n"validacion":') + "\n")


if __name__ == "__main__":
    main()
