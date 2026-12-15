// Abrir primero la raíz del sitio generado en un navegador de Playwright.
// playwright-cli run-code --filename=tests/pages_playwright.js
async function verificarPages(page) {
  const raiz = new URL("./", page.url()).href;
  const errores = [], resumen = [], descargas = [];
  const exigir = (condicion, mensaje) => { if (!condicion) throw Error(mensaje); };
  const id = nombre => page.locator("#" + nombre);
  const registrar = e => errores.push(e.message);
  const comprobarPeticion = req => {
    if (req.method() !== "GET" || (/^https?:/.test(req.url()) && !req.url().startsWith(raiz))) {
      errores.push(req.method() + " " + req.url());
    }
  };
  const comprobarRespuesta = r => { if (r.status() >= 400) errores.push(r.status() + " " + r.url()); };
  const tamano = page.viewportSize();
  const abrir = ruta => page.goto(raiz + ruta, {waitUntil: "domcontentloaded", timeout: 60000});
  const esperar = async () => {
    await page.waitForFunction(() => document.getElementById("ajustes")?.getAttribute("aria-busy") === "false",
      null, {timeout: 90000});
    exigir(await id("exportar").isEnabled(), "Falta el resultado: " + await id("mensaje").innerText());
    const r = await page.evaluate(() => ({
      planta: datos.planta, ley: datos.principal, obs: datos.observador, agente: datos[datos.principal].muestras.at(-1).at(-1),
      rms: datos[datos.principal].metricas.rms, gravedad: datos.parametros.gravedad, base: datos.base.metricas.rms
    }));
    exigir(Number.isFinite(r.rms) && r.agente === "B", "Ensayo o relevo incompleto en " + r.planta);
    return r;
  };
  page.on("pageerror", registrar);
  page.on("request", comprobarPeticion);
  page.on("response", comprobarRespuesta);
  try {
    await page.setViewportSize({width:1440, height:900});
    await abrir("");
    const ejemplo = await esperar();
    exigir(ejemplo.planta === "brazo" && (await id("mensaje").innerText()).includes("Ejemplo inicial"), "Falta el inicio rápido");
    await id("p-gravedad").fill("6.2");
    await id("simular").click();
    const brazo = await esperar();
    exigir(brazo.gravedad === 6.2 && Math.abs(brazo.rms - 2.9519085464203543) < 1e-8, "Diferencia con Python");
    exigir(page.url().startsWith(raiz + "?") && page.url().includes("gravedad=6.2"), "Enlace fuera del proyecto");
    await page.reload();
    exigir(Math.abs((await esperar()).rms - brazo.rms) < 1e-10, "El enlace no reproduce el ensayo");
    resumen.push(brazo);
    for (const [planta, ley] of [["bola","PID"],["cubo","ADRC"]]) {
      await page.locator("[data-tipo=" + planta + "]").click();
      await esperar();
      await id("controlador").selectOption(ley);
      await id("observador").selectOption("Kalman");
      await id("simular").click();
      const r = await esperar();
      exigir(r.planta === planta && r.ley === ley && r.obs === "Kalman", "Método incorrecto");
      resumen.push(r);
    }
    await abrir("?planta=pendulo&controlador=GPI&observador=Kalman%20FEM%202&referencia=GPI/Kalman%20FEM&ruido=0.02&fuerza=0.02&senal=flexion1");
    const dual = await esperar();
    exigir(dual.planta === "pendulo" && dual.obs === "Kalman FEM 2" && dual.rms === dual.base, "Comparación con dos sensores");
    resumen.push(dual);
    await page.locator("#eventos button").filter({hasText:"Agente B"}).click();
    exigir(await id("turno").innerText() === "Agente B", "No se mostró el relevo");
    for (const tipo of ["csv","json","imagen"]) {
      await id("exportar").click();
      const archivo = page.waitForEvent("download", {timeout:10000});
      await id(tipo).click();
      const descarga = await archivo;
      exigir(!(await descarga.failure()), "Descarga fallida");
      descargas.push(descarga.suggestedFilename());
    }
    for (const width of [1280,1024,768,390,320]) {
      await page.setViewportSize({width, height:800});
      exigir(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "Desbordamiento en " + width);
    }
    await id("ayuda").click();
    const curva = await id("ver-lazos").getAttribute("href");
    exigir(curva === "lazos.html?planta=pendulo", "Enlace a lazos incorrecto");
    await abrir(curva);
    await id("panel-planta").waitFor({state:"visible"});
    exigir(await id("ir-banco").getAttribute("href") === "./?planta=pendulo", "Enlace de vuelta al banco");
    for (const [ruta, boton] of [["adrc.html","csv"], ["fem.html","fem-csv"], ["cubo.html","c-csv"], ["visor3d.html?planta=bola","play-3d"]]) {
      await abrir(ruta);
      await page.waitForFunction(b => !document.getElementById(b)?.disabled, boton, {timeout:90000});
      exigir(await id(boton).isEnabled(), "Vista sin cálculo " + ruta);
    }
    exigir(errores.length === 0, JSON.stringify(errores));
    return {raiz, resumen, descargas, errores};
  } finally {
    if (tamano) await page.setViewportSize(tamano);
    page.off("pageerror", registrar);
    page.off("request", comprobarPeticion);
    page.off("response", comprobarRespuesta);
  }
}
