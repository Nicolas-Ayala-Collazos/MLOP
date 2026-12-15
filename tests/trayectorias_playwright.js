// playwright-cli run-code --filename=tests/trayectorias_playwright.js
// Abrir primero /banco en Python o ROS 2, o la portada en la edición estática.
async function verificarTrayectorias(page) {
  const pagina = new URL(page.url());
  const raiz = pagina.origin + pagina.pathname;
  const id = nombre => page.locator("#" + nombre);
  const exigir = (v, mensaje) => { if (!v) throw Error(mensaje); };
  const original = page.viewportSize(), resultados = [], errores = [];
  const registrar = err => errores.push(err.message);
  const red = r => { if (r.status() >= 400) errores.push(r.status() + " " + r.url()); };
  const esperar = async () => {
    await page.waitForFunction(() => document.getElementById("ajustes")?.getAttribute("aria-busy") === "false",
      null, {timeout: 110000});
    exigir(!await id("mensaje").evaluate(el => el.classList.contains("error")), await id("mensaje").innerText());
    return page.evaluate(() => {
      const serie = datos[datos.principal];
      return {planta:datos.planta,ley:datos.principal,estrategia:datos.estrategia,observador:datos.observador,
        plan:serie.plan,transporte:datos.transporte,perfil:datos.trayectoria?.tipo,
        rms:serie.seguimiento?.rms,agente:serie.muestras.at(-1).at(-1),dds:serie.dds?.mandos_aceptados,
        inicio:serie.muestras[0].at(-4),fin:serie.muestras.at(-1).at(-4),estado:serie.estado};
    });
  };
  async function abrir(q) {
    await page.goto(raiz + "?" + q, {waitUntil:"domcontentloaded",timeout:60000});
    return esperar();
  }
  async function simular() {
    await id("simular").click();
    return esperar();
  }
  page.on("pageerror",registrar);page.on("response",red);
  try {
    await page.setViewportSize({width:1440,height:900});
    const brazo = await abrir("planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC/ESO");
    exigir(brazo.ley==="GPI" && Math.abs(brazo.rms-1.8439604408)<1e-7, "RMS de GPI o ley no reproducible");
    exigir(brazo.transporte!=="ROS 2" || brazo.dds===4001, "No se confirmaron los mandos de ROS 2");
    exigir((await id("curva").getAttribute("aria-label")).includes("Consigna"), "Falta la referencia");
    exigir(await id("nombre-plan").isVisible(), "La leyenda no identifica la consigna");
    await page.locator("#eventos button").filter({hasText:"Agente B"}).click();
    exigir(await id("turno").innerText()==="Agente B", "Relevo visible");
    await id("viaje").click();
    await id("paso-flujo").press("Home");
    exigir((await id("ciclo").innerText()).includes("Agente A"),"Inicio del inspector");
    await id("relevo-flujo").click();
    exigir((await id("ciclo").innerText()).includes("Agente B") && await id("instante-flujo").innerText()==="2 s","Relevo del inspector");
    exigir(await page.locator("#tabla-ia tr").count()===4, "Faltan candidatos");
    exigir((await page.locator("#tabla-ia .elegida").innerText()).includes("GPI"), "Selección discrepante");
    exigir(await page.locator("#tabla-ia .elegida td").count()===4,"Faltan las métricas del agente");
    await id("topicos").locator("summary").click();
    exigir((await id("lista-topicos").innerText()).includes("JointTrajectory"), "Sin plan ROS");
    const comando=await id("comando-ros").inputValue();
    exigir(comando.includes("--enlace '?planta=brazo") && comando.includes("estrategia=comparar") &&
      comando.includes("referencia=ADRC%2FESO") && comando.includes("puntos=0%3A30"),"Comando de reproducción incorrecto");
    for(const w of [1280,1024,760,390,320]){
      await page.setViewportSize({width:w,height:800});
      exigir(await page.evaluate(() => document.documentElement.scrollWidth<=innerWidth &&
        document.querySelector("#flujo").scrollWidth<=document.querySelector("#flujo").clientWidth+1),
        "Desbordamiento de la vista de agentes en "+w);
    }
    await page.keyboard.press("Escape");
    await id("fijar").click();
    await id("editar-plan").click();
    await id("pares").fill("0,30\n1,35\n1,40");
    exigir(await id("guardar-plan").isDisabled(),"Tiempo repetido aceptado");
    await id("pares").fill("t_s;consigna_deg\n0;30\n1,2;35,5\n3;31");
    exigir(await id("guardar-plan").isEnabled(),"No permite CSV con decimal español");
    await id("guardar-plan").click();
    await id("estrategia").selectOption("manual");
    await id("controlador").selectOption("PID");
    await id("observador").selectOption("Kalman");
    const personalizado = await simular();
    exigir(personalizado.plan!==brazo.plan && Math.abs(personalizado.fin-31)<1e-8,"No se aplicó el plan");
    exigir(await id("fijar").getAttribute("aria-pressed")==="false","Comparación fijada entre planes diferentes");
    await id("exportar").click();
    const archivo = page.waitForEvent("download");
    await id("csv-puntos").click();
    const csv = await archivo;
    exigir(!(await csv.failure()) && csv.suggestedFilename().endsWith("puntos.csv"), "Descarga de puntos");
    await page.reload();
    const replica = await esperar();
    exigir(replica.plan===personalizado.plan && replica.rms===personalizado.rms,"El enlace no repite la serie");
    await page.setViewportSize({width:1280,height:800});
    resultados.push(brazo,personalizado);
    for(const [planta,perfil,estrategia] of [["bola","rampa","ia"],["pendulo","onda","manual"],["cubo","puntos","manual"]]){
      const r = await abrir("planta="+planta+"&trayectoria="+perfil+"&estrategia="+estrategia);
      exigir(r.planta===planta && r.perfil===perfil && r.agente==="B" && Number.isFinite(r.rms),"Fallo en "+planta);
      exigir(await id("variable").inputValue()==="salida_"+(planta==="bola"?"mm":"deg"),"Señal de seguimiento");
      resultados.push(r);
    }
    await id("trayectoria").selectOption("fija");
    const fijo = await simular();
    exigir(!fijo.plan && await id("nombre-plan").isHidden(),"Vuelta a consigna fija");
    exigir(errores.length===0,errores.join("\n"));
    return {resultados,errores};
  } finally {
    if(original)await page.setViewportSize(original);
    page.off("pageerror",registrar);page.off("response",red);
  }
}
