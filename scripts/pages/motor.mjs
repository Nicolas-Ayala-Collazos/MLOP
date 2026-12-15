// Este proceso usa exclusivamente el modelo y el intérprete del mismo sitio.
import {loadPyodide} from "./pyodide/pyodide.mjs";

async function iniciar() {
  const [python, fuente] = await Promise.all([
    loadPyodide({indexURL: new URL("./pyodide/", import.meta.url).href}),
    fetch("./modelo.zip").then(async r => {
      if (!r.ok) throw Error("Modelo no disponible");
      return r.arrayBuffer();
    })
  ]);
  python.unpackArchive(fuente, "zip");
  const api = python.pyimport("lab_adrc.api");
  return api.calcular_json;
}

let motor;
self.onmessage = async ({data: {id, ruta, cuerpo}}) => {
  try {
    motor ??= iniciar();
    const calcular = await motor;
    self.postMessage({id, listo: true});
    // El texto JSON se pasa como dato a una función fija. Nunca se evalúa.
    const resultado = calcular(ruta, cuerpo);
    self.postMessage({id, resultado});
  } catch (error) {
    console.error("MLOP", error);
    self.postMessage({id, fallo: true});
  }
};
