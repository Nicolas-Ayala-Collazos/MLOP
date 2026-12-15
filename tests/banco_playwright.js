// Ejecutar con playwright-cli run-code --filename=tests/banco_playwright.js
// Requiere el servicio local de MLOP en 127.0.0.1:8081.
async function verificarBanco(page) {
  const errores = [];
  const registrar = e => errores.push(e.message);
  const exigir = (condicion, texto) => { if (!condicion) throw new Error(texto); };
  const porId = id => page.locator("#" + id);
  const comprobar = async accion => {
    const espera = page.waitForResponse(r => r.url().endsWith("/api/banco") &&
      r.request().method() === "POST", {timeout: 45000});
    await accion();
    const respuesta = await espera;
    exigir(respuesta.ok(), "Error de la API del banco");
    await page.waitForFunction(() => document.querySelector("#ajustes").getAttribute("aria-busy") === "false");
    const datos = await respuesta.json();
    exigir(datos[datos.principal].estado === "completo", "Ensayo incompleto");
    return datos;
  };
  const abrir = consulta => comprobar(() => page.goto("http://127.0.0.1:8081/banco?" + consulta));
  const original = page.viewportSize();
  page.on("pageerror", registrar);
  try {
    await page.setViewportSize({width: 1440, height: 900});
    const inicial = await abrir("planta=brazo&observador=Kalman&referencia=ADRC/ESO&ruido=0.02&senal=residuos");
    exigir(await porId("variable").inputValue() === "residuos", "No se restauró la señal");
    exigir(await porId("banda-kalman").isVisible(), "Falta la banda del filtro");
    await porId("incertidumbre").uncheck();
    await porId("fijar").click();
    await porId("controlador").selectOption("ESTADOS");
    await porId("observador").selectOption("Luenberger");
    await comprobar(() => porId("simular").click());
    exigir((await porId("nombre-base").innerText()).includes("Kalman fijo"), "Falta la referencia fijada");
    exigir(await porId("banda-kalman").isHidden(), "Luenberger no ofrece una covarianza");
    await page.locator("[data-serie=base]").click();
    exigir(await porId("banda-kalman").isVisible(), "La banda debe seguir a la serie activa");
    await porId("fijar").click();
    const dual = await abrir("planta=pendulo&controlador=GPI&observador=Kalman%20FEM%202&referencia=GPI/Kalman%20FEM&ruido=0.02&fuerza=0.02&senal=flexion1");
    exigir(dual.GPI.metricas.rms === dual.base.metricas.rms, "GPI cambió con el observador de diagnóstico");
    await page.locator("#eventos button").filter({hasText:"Agente B"}).click();
    exigir(await porId("turno").innerText() === "Agente B", "No se alcanzó el relevo");
    await page.locator("#inspeccion .ver-modelo").click();
    exigir((await porId("modelo-titulo").innerText()).includes("10 estados"), "Modelo dual incompleto");
    await page.keyboard.press("Escape");
    await porId("variable").selectOption("fuerzaPunta");
    await page.locator("[data-serie=base]").click();
    exigir(await porId("estado-curva").isVisible(), "Falta aviso al seleccionar la serie de un sensor");
    await page.locator("[data-serie=principal]").click();
    exigir(await porId("estado-curva").isHidden(), "El filtro de dos sensores debe estimar la fuerza");
    for (const width of [1440, 1024, 768, 390, 320]) {
      await page.setViewportSize({width, height: 850});
      exigir(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        "Desbordamiento horizontal a " + width + " px");
    }
    for (const [planta, ley] of [["bola","PID"],["cubo","ADRC"]]) {
      const r = await abrir("planta=" + planta + "&controlador=" + ley + "&observador=Kalman&ruido=0.02");
      exigir(r[ley].muestras.at(-1).at(-1) === "B", "Relevo incompleto en " + planta);
    }
    await porId("ayuda").click();
    const ruta = await porId("ver-lazos").getAttribute("href");
    exigir(ruta === "/lazos?planta=cubo", "La guía debe conservar la planta seleccionada");
    await page.goto("http://127.0.0.1:8081" + ruta);
    await porId("panel-planta").waitFor({state:"visible"});
    exigir((await porId("nombre-planta").innerText()).includes("Cubo"), "Falta el cubo en la guía");
    await page.locator("[data-planta=cubo]").press("ArrowRight");
    exigir((await porId("nombre-planta").innerText()).includes("Brazo"), "Navegación de la guía");
    await porId("tiempo").press("End");
    exigir((await porId("lectura-adrc").innerText()).startsWith("0,02049"), "Escalón del brazo");
    await porId("frecuencia").press("Home");
    await porId("volver-wc").click();
    exigir(await porId("lectura-frecuencia").innerText() === "6 rad/s", "Frecuencia de diseño");
    for (const planta of ["brazo","bola","pendulo","cubo"]) {
      await page.locator("[data-planta=" + planta + "]").click();
      for (const funcion of ["P","L","Tr","Td"]) {
        await porId("funcion").selectOption(funcion);
        exigir(await porId("ley").isDisabled() === (funcion === "P"), "Selector de ley");
        if (funcion !== "P") await porId("ley").selectOption("adrc");
        const coef = await porId("coeficientes").textContent();
        exigir(coef.includes("den = [") && !/NaN|undefined/.test(coef), "Coeficientes de " + planta);
      }
      exigir(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        "Desbordamiento de la guía en " + planta);
    }
    exigir(!errores.length, errores.join("\n"));
    return {plantas: 4, brazo: inicial.ADRC.metricas.rms, pendulo: dual.GPI.metricas.rms, errores};
  } finally {
    page.off("pageerror", registrar);
    if (original) await page.setViewportSize(original);
  }
}
