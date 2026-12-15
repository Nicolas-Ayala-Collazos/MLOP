"use strict";
// Editor del perfil y explicación de los mensajes. El cálculo físico se hace en Python.
const Recorridos = (() => {
  const el = id => document.getElementById(id);
  const svg = "http://www.w3.org/2000/svg";
  const numero = (x,n=2) => x==null?"—":x.toLocaleString("es-CO",{maximumFractionDigits:n});
  const vista = el("trayectoria"), estrategia = el("estrategia");
  let ficha, unidad, planta, plan, personalizado;
  const duracion = () => Number(el("p-duracion").value) || 4;
  const paso = () => Number(el("p-paso_ms").value)/1000;
  const activo = () => vista.value !== "fija";
  const asistido = () => activo() && estrategia.value !== "manual";
  function ejemplo(tipo, cfg=ficha, tiempo=duracion(), h=paso()) {
    const original = cfg.trayectorias[tipo];
    if(!original) return null;
    if(!original.puntos) return {...original};
    return {tipo,puntos:original.puntos.map(([t,v])=>[+((Math.round(t*tiempo/(4*h)))*h).toFixed(7),v])};
  }
  function posicion(perfil,t,T) {
    if(perfil.tipo==="onda"){
      const fase=2*Math.PI*t/T;
      return perfil.centro+perfil.amplitud*Math.sin(perfil.ciclos*fase)*Math.sin(fase/2)**2;
    }
    const puntos=perfil.puntos;
    for(let i=1;i<puntos.length;i++){
      const [a,x]=puntos[i-1], [b,y]=puntos[i];
      if(t<=b){
        const u=(t-a)/(b-a);
        return x+(y-x)*u**3*(10-15*u+6*u*u);
      }
    }
    return puntos.at(-1)[1];
  }
  function forma(tag,atributos,contenido){
    const n=document.createElementNS(svg,tag);
    for(const [k,v] of Object.entries(atributos)) n.setAttribute(k,v);
    if(contenido!==undefined) n.textContent=contenido;
    return n;
  }
  function dibujar(id,perfil,grande=false) {
    const T=duracion(), graf=el(id);
    graf.replaceChildren();
    if(!perfil) return;
    const serie=Array.from({length:241},(_,i)=>[i*T/240,posicion(perfil,i*T/240,T)]);
    const valores=serie.map(p=>p[1]);
    const puntos=perfil.puntos||[];
    valores.push(...puntos.map(p=>p[1]));
    const max=Math.max(...valores),min=Math.min(...valores);
    const izq=grande?58:6,der=grande?481:234,arriba=grande?17:6,abajo=grande?135:42;
    const X=t=>izq+(der-izq)*t/T, Y=q=>max===min?(arriba+abajo)/2:abajo-(q-min)/(max-min)*(abajo-arriba);
    if(grande){
      for(let i=0;i<=4;i++){
        const x=X(T*i/4);
        graf.append(forma("line",{x1:x,y1:arriba,x2:x,y2:abajo,stroke:"#e0e9ec"}),
          forma("text",{x,y:157,"text-anchor":"middle"},numero(T*i/4,3)+" s"));
      }
      for(const v of new Set([min,(max+min)/2,max])){
        const y=Y(v);
        graf.append(forma("line",{x1:izq,y1:y,x2:der,y2:y,stroke:"#dce7ed"}),
          forma("text",{x:50,y:y+4,"text-anchor":"end"},numero(v,3)));
      }
    }
    graf.append(forma("polyline",{points:serie.map(([t,y])=>X(t)+","+Y(y)).join(" "),
      fill:"none",stroke:"#067d68","stroke-width":grande?2.8:2.2,"stroke-linejoin":"round"}));
    for(const [t,q] of puntos) graf.append(forma("circle",{cx:X(t),cy:Y(q),r:grande?4.5:3.2,
      fill:"white",stroke:"#087961","stroke-width":2}));
  }
  function presentar() {
    el("perfil-trayectoria").hidden=!activo();
    if(!activo())return;
    dibujar("mini-plan",plan);
    const titulo=plan.puntos?plan.puntos.length+" puntos":plan.ciclos+(plan.ciclos===1?" ciclo":" ciclos");
    el("detalle-plan").textContent=titulo+" · "+unidad+" · "+numero(duracion(),4)+" s";
    el("explicacion-plan").textContent=asistido()?
      estrategia.value==="ia"?"El agente propone una ley con ESO a partir de ensayos cercanos.":
        "Se compara el error RMS de las cuatro leyes con ESO en la misma trayectoria.":
      planta==="cubo"?"Una inclinación sostenida puede saturar la rueda.":"La consigna verde indica el objetivo en cada instante.";
  }
  function preparar(tipo,cfg,prev) {
    planta=tipo; ficha=cfg; unidad=tipo==="bola"?"mm":"°";
    plan=prev.trayectoria||null;
    vista.disabled=false;
    vista.value=plan?.tipo||"fija";
    estrategia.value=prev.estrategia||"manual";
    personalizado=Boolean(plan);
    presentar();
  }
  function leer() {
    if(!activo())return {};
    return {trayectoria:plan,...(asistido()?{estrategia:estrategia.value}:{})};
  }
  function agregarEnlace(q,r) {
    const tr=r.trayectoria;
    if(!tr) return;
    q.set("trayectoria",tr.tipo);
    if(tr.puntos)q.set("puntos",tr.puntos.map(p=>p.join(":")).join(","));
    else for(const k of ["centro","amplitud","ciclos"])q.set(k,tr[k]);
    if(r.estrategia)q.set("estrategia",r.estrategia);
  }
  function delEnlace(q,cfg,p) {
    const tipo=q.get("trayectoria")||"fija", modo=q.get("estrategia")||"manual";
    if(!["ia","comparar","manual"].includes(modo))return null;
    if(tipo==="fija")return modo==="manual"&&!q.has("puntos")?{}:null;
    if(!Object.hasOwn(cfg.trayectorias,tipo))return null;
    const tr=ejemplo(tipo,cfg,p.duracion??4,(p.paso_ms??1)/1000);
    if(tr.puntos&&q.has("puntos")){
      const pares=q.get("puntos").split(",");
      if(pares.length>cfg.max_puntos||pares.length<2)return null;
      tr.puntos=pares.map(par=>par.split(":").map(s=>s.trim()?Number(s):NaN));
      if(tr.puntos.some(par=>par.length!==2||!par.every(Number.isFinite)))return null;
    }
    if(tipo==="onda")for(const k of ["centro","amplitud","ciclos"])if(q.has(k)){
      const s=q.get(k);if(!s.trim()||!Number.isFinite(+s))return null;
      tr[k]=+s;
    }
    return {trayectoria:tr,estrategia:modo};
  }
  function pares(texto) {
    const lineas=texto.trim().split(/\r?\n/).map(l=>l.trim()).filter(Boolean);
    if(/^(t_s|tiempo|time)\b/i.test(lineas[0]||"")){
      const cabecera=lineas.shift().split(/[;,\t]/);
      const incompatible=planta==="bola"?"consigna_deg":"consigna_mm";
      if(cabecera.length!==2||cabecera[1].trim().toLowerCase()===incompatible)
        throw Error("La cabecera del CSV no coincide con el eje de la planta.");
    }
    const rampa=vista.value==="rampa";
    if(rampa&&lineas.length!==2)throw Error("La rampa necesita dos puntos, el inicio y el destino.");
    if(lineas.length<2||lineas.length>ficha.max_puntos)throw Error("Usa entre 2 y "+ficha.max_puntos+" puntos.");
    let previo=-1;
    return lineas.map((linea,i)=>{
      const textos=/[;\t]/.test(linea)?linea.split(/[;\t]/).map(x=>x.replace(",", ".")):
        linea.includes(",")?linea.split(","):linea.split(/\s+/);
      if(textos.length!==2||textos.some(s=>!s.trim()||!Number.isFinite(Number(s))))throw Error("Revisa el punto "+(i+1)+". Debe tener dos números.");
      const [t,q]=textos.map(Number);
      if(i===0&&t!==0)throw Error("El primer tiempo debe ser 0 s.");
      if(t<=previo||t>duracion())throw Error("Usa tiempos crecientes hasta "+numero(duracion(),4)+" s.");
      if(Math.abs(t/paso()-Math.round(t/paso()))>1e-7)throw Error("El tiempo del punto "+(i+1)+" debe coincidir con el paso de cálculo.");
      if(q<ficha.limites[0]||q>ficha.limites[1])throw Error("La posición del punto "+(i+1)+" está fuera del rango de la planta.");
      previo=t;
      return [t,q];
    });
  }
  function borrador(){
    const tipo=vista.value;
    if(tipo!=="onda")return {tipo,puntos:pares(el("pares").value)};
    const [centro,amplitud,ciclos]=["centro","amplitud","ciclos"].map(k=>el(k+"-onda").valueAsNumber);
    if(!Number.isFinite(centro)||!(amplitud>0)||!Number.isInteger(ciclos)||ciclos<1||ciclos>4)
      throw Error("Escribe un centro, una amplitud positiva y de 1 a 4 ciclos enteros.");
    if(centro-amplitud<ficha.limites[0]||centro+amplitud>ficha.limites[1])
      throw Error("Centro y amplitud exceden el rango de esta planta.");
    return {tipo,centro,amplitud,ciclos};
  }
  function validar(){
    const aviso=el("aviso-plan");
    try{
      const d=borrador();
      dibujar("previa-plan",d,true);
      aviso.classList.remove("error");
      aviso.textContent=d.tipo==="onda"?"La onda arranca y termina en reposo. La envolvente suaviza ambos extremos.":
        d.puntos.at(-1)[0]<duracion()?"La última posición se mantiene hasta el final.":"En cada punto, velocidad y aceleración de referencia son cero.";
      el("guardar-plan").disabled=false;
      return d;
    }catch(e){
      aviso.classList.add("error");aviso.textContent=e.message;
      el("previa-plan").replaceChildren();el("guardar-plan").disabled=true;
      return null;
    }
  }
  function cargar(d) {
    const onda=d.tipo==="onda";
    el("editor-onda").hidden=!onda;el("editor-puntos").hidden=onda;
    if(onda)for(const k of ["centro","amplitud","ciclos"])el(k+"-onda").value=d[k];
    else el("pares").value=d.puntos.map(([t,v])=>t+", "+v).join("\n");
    validar();
  }
  vista.addEventListener("input",()=>{
    plan=ejemplo(vista.value);personalizado=false;presentar();
  });
  estrategia.addEventListener("input",presentar);
  el("campos").addEventListener("input",e=>{
    if(activo()&&["p-duracion","p-paso_ms"].includes(e.target.id)){
      if(!personalizado)plan=ejemplo(vista.value);
      presentar();
    }
  });
  el("editar-plan").onclick=()=>{
    el("titulo-editor").textContent=vista.selectedOptions[0].text+" · "+ficha.nombre;
    el("unidad-plan").textContent="De "+ficha.limites[0]+" a "+ficha.limites[1]+" "+unidad+
      (planta==="bola"?" desde el centro de la viga":"")+" en "+numero(duracion(),4)+" s.";
    el("formato-pares").textContent="Una fila por punto. Tiempo en s y posición en "+unidad+". Separa con coma, tabulación o punto y coma. Para decimales con coma usa punto y coma entre columnas.";
    cargar(plan);el("editor-plan").showModal();el("editor-plan").scrollTop=0;
  };
  el("editor-plan").addEventListener("input",e=>{if(e.target.id!=="archivo-plan")validar();});
  el("ejemplo-plan").onclick=()=>cargar(ejemplo(vista.value));
  el("leer-csv").onclick=()=>el("archivo-plan").click();
  el("archivo-plan").onchange=async e=>{
    const archivo=e.target.files[0];e.target.value="";
    if(!archivo)return;
    try{
      if(archivo.size>16384)throw Error("El CSV debe ocupar hasta 16 KiB.");
      el("pares").value=await archivo.text();
      validar();
    }catch(error){
      el("aviso-plan").textContent=error.message;el("aviso-plan").classList.add("error");
      el("guardar-plan").disabled=true;
    }
  };
  el("guardar-plan").onclick=()=>{
    const d=validar();
    if(!d)return;
    plan=d;personalizado=true;presentar();el("editor-plan").close();
    el("ajustes").dispatchEvent(new Event("input",{bubbles:true}));
  };
  return {preparar,leer,activo,asistido,agregarEnlace,delEnlace};
})();

// El diálogo lee la traza calculada. Los cambios del formulario solo cuentan al simular.
function mostrarFlujo(r, serie, indice, actualizar) {
  const id=k=>document.getElementById(k);
  const escribir=(k,t)=>{id(k).textContent=t;};
  const etiqueta=(tag,t)=>{const e=document.createElement(tag);e.textContent=t;return e;};
  const cifra=(x,n=3)=>x==null?"—":x.toLocaleString("es-CO",{maximumFractionDigits:n});
  const activo=!!r?.trayectoria, dds=serie?.dds;
  const ia=r?.agente_ia;
  const unidad=r?.unidad, eje=unidad==="mm"?"mm":"deg";
  const conROS=r?.transporte==="ROS 2";
  const nombre=ley=>ley==="ESTADOS"?"Estados":ley;
  const destino=conROS?(activo?"ROS 2 Jazzy intercambia la trayectoria, la medición y el mando por DDS.":
    "ROS 2 Jazzy está activo para el relevo. Elige una trayectoria para transmitir también las mediciones y los mandos."):
    "Este ensayo corre en el dispositivo. Abre Mensajes y ejecución local para copiar el comando de ROS 2 Jazzy.";
  escribir("descripcion-flujo","ROS 2 comunica el planificador, la planta y los agentes. El controlador calcula el esfuerzo que corrige el error. "+destino);
  function presentar(i){
    const fila=serie.muestras[i];
    const medida=k=>fila[serie.columnas.indexOf(k)];
    const referencia=activo?medida("consigna_"+eje):r.parametros.objetivo??0;
    const error=medida("error_"+eje), turno=fila.at(-1);
    const salida=activo?medida("salida_"+eje):referencia+error;
    const sensor=eje==="mm"?medida("medida_m")*1000-r.modelo.vigas[0].largo_m*500:
      medida("medida_rad")*180/Math.PI;
    const nodos=[
      ["1 · Planificador",cifra(referencia)+" "+unidad,activo?"Consigna en movimiento":"Consigna fija"],
      ["2 · Estrategia",ia?nombre(ia.eleccion):"Manual",ia?"Elección del ensayo principal":"Elección del usuario"],
      ["3 · Control",serie.nombre,turno?"Agente "+turno+" pide "+cifra(medida("pedido_Nm"),4)+" N·m":"Sin autoridad activa"],
      ["4 · Planta",cifra(salida)+" "+unidad,"Par aplicado de "+cifra(medida("aplicado_Nm"),4)+" N·m"]
    ];
    id("ciclo").replaceChildren(...nodos.map(([nombre,valor,info])=>{
      const grupo=etiqueta("div","");
      grupo.append(etiqueta("small",nombre),etiqueta("strong",valor),etiqueta("span",info));
      return grupo;
    }));
    escribir("instante-flujo",cifra(fila[0],4)+" s");
    id("paso-flujo").setAttribute("aria-valuetext",cifra(fila[0],4)+" s");
    escribir("retorno-flujo","↩ Sensor → control · "+cifra(sensor,4)+" "+unidad+
      " · Error real "+cifra(error,4)+" "+unidad);
  }
  for(const k of ["reloj-flujo","ciclo","retorno-flujo"])id(k).hidden=!serie;
  if(serie){
    const barra=id("paso-flujo");
    barra.max=serie.muestras.length-1;barra.value=indice;
    barra.oninput=()=>{actualizar(+barra.value);presentar(+barra.value);};
    const relevo=serie.muestras.findIndex(f=>f.at(-1)==="B");
    id("relevo-flujo").hidden=relevo<0;
    id("relevo-flujo").onclick=()=>{barra.value=relevo;barra.oninput();};
    presentar(indice);
  }
  let retorno=serie?.controlador==="GPI"?"GPI reconstruye la velocidad. "+serie.observador+" acompaña la medición como diagnóstico. ":
    "La medición vuelve al observador y al control en cada paso. ";
  if(serie)retorno+="Paso de "+cifra(r.parametros.paso_ms)+" ms. ";
  if(dds)retorno+=dds.puntos+" puntos recibidos, "+dds.mandos_aceptados+" mandos aceptados y "+
    dds.salidas_publicadas+" estados publicados. ";
  if(serie?.seguimiento){
    const tramos=Object.entries(serie.seguimiento.agentes).map(([agente,m])=>agente+" desde "+
      cifra(m.inicio_s,4)+" s con RMS de "+cifra(m.rms)+" "+unidad);
    if(tramos.length)retorno+=tramos.join(". ")+". ";
  }
  if(r?.escenario==="aislado")retorno+="El aislamiento detiene la simulación sin entregar el turno a B.";
  else if(r?.escenario==="normal")retorno+="A conserva el turno durante la misión.";
  else retorno+="B conserva el recorrido y las memorias al asumir el turno.";
  escribir("datos-flujo",retorno);
  id("decision-ia").hidden=!ia;
  if(ia){
    const pred=nombre(ia.prediccion), ley=nombre(ia.eleccion);
    const conclusion=ia.respaldo?"La predicción no completó el ensayo previo. El respaldo eligió "+ley+".":
      ia.pruebas?"La prueba de las cuatro leyes eligió "+ley+" por el menor error RMS entre los recorridos completos.":
      ia.comprobacion?"La comprobación previa terminó el recorrido. Se ejecutó "+ley+".":
      "Se solicitó una parada por aislamiento. El agente no comprueba un recorrido completo.";
    escribir("explicacion-ia","Los "+ia.k+" vecinos más próximos entre "+ia.entrenamiento+
      " ejemplos de esta planta propusieron "+pred+". "+conclusion);
    escribir("unidad-ia","Error RMS ("+unidad+")");
    const medidas=ia.pruebas??(ia.comprobacion?[ia.comprobacion]:[]);
    id("tabla-ia").replaceChildren(...Object.entries(ia.peso).map(([ley,peso])=>{
      const prueba=medidas.find(f=>f.ley===ley);
      const tr=etiqueta("tr","");
      if(ley===ia.eleccion)tr.className="elegida";
      const leyenda=nombre(ley)+(ley===ia.eleccion?" ✓":"");
      const estado=prueba&&prueba.estado!=="completo"?"Interrumpido":cifra(prueba?.rms);
      tr.append(etiqueta("th",leyenda),etiqueta("td",cifra(peso*100,1)+" %"),
        etiqueta("td",estado),etiqueta("td",cifra(prueba?.par_rms_Nm,4)),
        etiqueta("td",cifra(prueba?.saturacion_pct,2)));
      return tr;
    }));
    escribir("nota-ia","El voto mide el peso relativo de los vecinos. "+
      "Los valores de la tabla son simulaciones previas sin DDS. Una raya indica que esa ley no se probó. "+
      "✓ identifica la elección para el ensayo principal. "+
      (ia.personalizado?"Usaste una memoria personalizada. Para repetirlo necesitas cargarla también en el destino.":""));
  }
  const topicos=[["estado → orden","A y B solicitan el turno. Se comprueban misión, revisión, objetivo y agente."]];
  if(activo){
    topicos.push(["trayectoria","JointTrajectory · tiempos, posiciones, velocidades y aceleraciones."],
      ["medicion → mando","Medición y estimación de la muestra actual. El control devuelve el par solicitado."],
      ["salida","JointState · posición y velocidad simuladas en radianes o metros."]);
    if(ia)topicos.push(["consulta_ia → propuesta_ia","Descripción del ensayo y predicción antes de empezar."]);
  }
  id("lista-topicos").replaceChildren(etiqueta("p","Tópicos bajo /mlop_sim/banco/"),...topicos.map(([nombre,t])=>{
    const p=etiqueta("p","");p.append(etiqueta("code",nombre),document.createTextNode(" "+t));return p;
  }));
  id("ejecutar-ros").hidden=!r;
  if(r){
    const parametros=new URLSearchParams(location.search);
    parametros.delete("senal");
    id("comando-ros").value="docker compose --profile ros2 run --rm banco-ros2 python3 -B -m lab_adrc.ros_banco ensayo "+
      "--enlace '?"+parametros.toString()+"' --resumen";
    escribir("copiar-ros","Copiar comando");
    id("copiar-ros").onclick=async()=>{
      const campo=id("comando-ros");
      try{
        await navigator.clipboard.writeText(campo.value);
        escribir("copiar-ros","Copiado");
      }catch{
        campo.focus();campo.select();escribir("copiar-ros","Texto seleccionado");
      }
    };
  }
  id("flujo").showModal();id("flujo").scrollTop=0;
}
