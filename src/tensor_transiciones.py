"""Conditional transition tensor fitted to illustrative, fictional counts."""
import numpy as np

PERFILES = ("estable", "estres")
PREVIOS = (None, 0, 90)
SIGUIENTES = (0, 90, 180, 270)
# Each pair is (nominal continuations, stops), for one profile and previous state.
HISTORIAL_DE_JUGUETE = (((18, 2), (17, 3), (19, 1)), ((12, 8), (7, 13), (11, 9)))


def construir_tensor():
    conteos = np.asarray(HISTORIAL_DE_JUGUETE, dtype=float)
    tensor = np.zeros((len(PERFILES), len(PREVIOS), len(SIGUIENTES)))
    for estado in range(len(PREVIOS)):
        # Smooth only transitions permitted by the protocol.
        fila = conteos[:, estado, :] + 1
        normalizada = fila / fila.sum(axis=1, keepdims=True)
        tensor[:, estado, estado] = normalizada[:, 0]
        tensor[:, estado, -1] = normalizada[:, 1]
    return tensor


def predecir(tensor, perfil, anterior):
    if perfil not in PERFILES or anterior not in PREVIOS:
        raise ValueError("Perfil desconocido o estado previo terminal")
    fila = tensor[PERFILES.index(perfil), PREVIOS.index(anterior)]
    return {
        "grado_mas_probable": SIGUIENTES[int(np.argmax(fila))],
        "probabilidades": {
            str(g): float(p) for g, p in zip(SIGUIENTES, fila) if p > 0
        },
    }
