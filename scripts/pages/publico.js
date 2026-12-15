// Se carga solo en GitHub Pages. Las peticiones de cálculo no salen del dispositivo.
"use strict";
(() => {
  const origen = new URL("./", document.currentScript.src);
  const consultas = new Map([
    ["/api/lazos", "lazos.json"], ["/api/banco/config", "banco.json"],
    ["/api/cubo/config", "cubo.json"], ["/api/fem/config", "fem.json"]
  ]);
  let motor, inicial = true, configuracion, consecutivo = 0;
  const pendientes = new Map();
  const fallo = "No se pudo ejecutar el motor web. Revisa la conexión y vuelve a simular. También puedes descargar MLOP desde GitHub.";

  function informar(texto) {
    const aviso = document.getElementById("motor-web");
    if (aviso) {
      aviso.textContent = texto;
      aviso.hidden = !texto;
    }
  }

  function reiniciar() {
    motor?.terminate();
    motor = null;
    informar("");
    for (const tarea of pendientes.values()) {
      clearTimeout(tarea.reloj);
      tarea.rechazar(Error(fallo));
    }
    pendientes.clear();
  }

  function recibir({data}) {
    const tarea = pendientes.get(data.id);
    if (!tarea) return;
    if (data.fallo) return reiniciar();
    if (data.listo) {
      informar("Calculando el ensayo en este dispositivo…");
      return;
    }
    clearTimeout(tarea.reloj);
    pendientes.delete(data.id);
    if (!pendientes.size) informar("");
    const datos = JSON.parse(data.resultado);
    tarea.resolver({ok: !datos.error, json: async () => datos});
  }

  function calcular(ruta, cuerpo) {
    if (!motor) {
      try {
        motor = new Worker(new URL("motor.mjs", origen), {type: "module"});
      } catch {
        throw Error(fallo);
      }
      motor.onmessage = recibir;
      motor.onerror = motor.onmessageerror = reiniciar;
      informar("Iniciando Python en tu navegador. La primera descarga puede tardar unos segundos…");
    } else {
      informar("Calculando el ensayo en este dispositivo…");
    }
    return new Promise((resolver, rechazar) => {
      const id = ++consecutivo;
      pendientes.set(id, {resolver, rechazar, reloj: setTimeout(reiniciar, 120000)});
      motor.postMessage({id, ruta, cuerpo});
    });
  }

  function esEjemplo(solicitud) {
    const {planta, controlador, observador, escenario, referencia, parametros} = solicitud;
    const campos = configuracion?.plantas[planta]?.campos;
    return campos && controlador === "ADRC" && observador === "ESO" && escenario === "fallo" &&
      !referencia && !solicitud.trayectoria && Object.entries(parametros).every(([k, v]) => campos[k]?.[0] === v);
  }

  async function solicitar(ruta, opciones = {}) {
    if (consultas.has(ruta)) {
      const respuesta = await fetch(new URL(consultas.get(ruta), origen));
      if (ruta === "/api/banco/config" && respuesta.ok) configuracion = await respuesta.clone().json();
      return respuesta;
    }
    if (opciones.method !== "POST") throw Error("Solicitud de simulación incorrecta.");
    // Solo la primera vista con los valores exactos de fábrica admite una traza precalculada.
    // Cada clic en Simular ensayo, incluso sin cambios, ejecuta el modelo de Python.
    if (inicial && ruta === "/api/banco") {
      inicial = false;
      const solicitud = JSON.parse(opciones.body);
      if (esEjemplo(solicitud)) {
        try {
          const r = await fetch(new URL("ejemplo-" + solicitud.planta + ".json", origen));
          if (r.ok) {
            const datos = await r.json();
            return {ok: true, inicial: true, json: async () => datos};
          }
        } catch { /* Si falta el ejemplo, se resuelve con el motor completo. */ }
      }
    }
    return calcular(ruta, opciones.body);
  }

  window.MLOPWeb = Object.freeze({solicitar, banco: "./", lazos: "lazos.html"});
})();
