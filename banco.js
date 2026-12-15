"use strict";
const solicitar = window.MLOPWeb?.solicitar ?? window.fetch.bind(window);
const $=id=>document.getElementById(id);
const texto=(id,t)=>{$(id).textContent=t;};
function nuevo(tag,t,clase) {
  const e=document.createElement(tag);
  if(t!==undefined)e.textContent=t;
  if(clase)e.className=clase;
  return e;
}
const numero=(x,d=2)=>x==null?"—":Number(x).toLocaleString("es-CO",{minimumFractionDigits:d,maximumFractionDigits:d});
const segundos=x=>numero(x,Math.abs(Math.round(x*1000)-x*1000)>1e-7?4:
  Math.abs(Math.round(x*100)-x*100)>1e-7?3:2)+" s";
const limitar=(x,a,b)=>Math.max(a,Math.min(b,x));
const lienzos=["suelo","piezas","cotas"].map($);
const botones=[...document.querySelectorAll("[data-tipo]")];
const series=[...document.querySelectorAll("[data-serie]")];
const ganancias=["wc","wo","escala_b0","factor_i","factor_gpi"];
const ajustesControl=new Set([...ganancias,...ganancias.map(k=>k+"_b"),"q_kalman","sigma_kalman","q_modal","q_fuerza"]);
const esFEM=obs=>obs==="Kalman FEM"||obs==="Kalman FEM 2";
const esKalman=obs=>obs==="Kalman"||esFEM(obs);
const nombresControl={ADRC:"ADRC",GPI:"GPI",PID:"PID",ESTADOS:"Estados"};
const claveMedicion=()=>tipo==="bola"?"m":"rad";
let config, tipo, datos, ultimo, fijo, serie="principal", frame, indice=0, revision=0;
const ajustesPrevios={}, fijos={};
const cam={vista:[-62,22],zoom:1,guias:true,fuerzas:true,ampliar:false};
const ensayo=(rol=serie,r=datos)=>rol==="principal"?r[r.principal]:r.base;
function nombreEnsayo(rol=serie){
  const rotulo=d=>d.controlador==="ADRC"&&d.observador==="ESO"&&datos.referencia?"ADRC · ESO":d.nombre;
  const nombre=rotulo(ensayo(rol));
  if(rol!=="base")return nombre;
  if(datos!==ultimo)return nombre+" fijo";
  return nombre===rotulo(ensayo("principal"))?nombre+" (base)":nombre;
}
const filas=()=>ensayo().muestras;
const col=k=>ensayo("principal").columnas.indexOf(k);
const actual=()=>filas()[indice];
const finales={
  completo:"Horizonte completado",aislado:"Fallo sin respaldo. Ensayo detenido",
  sin_mando:"Falta de mando confirmado por ROS 2",sin_trayectoria:"Trayectoria sin confirmar por ROS 2",
  sin_confirmacion:"Sin respuesta válida del agente",sin_autorizacion:"Se detuvo el ensayo por falta de autorización",
  limite_articular:"Límite articular alcanzado",
  salida_del_riel:"La bola salió del riel",perdio_equilibrio:"El cubo perdió el equilibrio",
  salida_del_rango_de_pequena_flexion:"Se superó el rango de flexión",
  salida_de_la_zona_lineal:"El péndulo salió de la zona lineal"
};

function mensaje(t,error=false){
  texto("mensaje",t);$("mensaje").classList.toggle("error",error);
}
function metodos(){return config.plantas[tipo].metodos;}
function elegirObservador(preferido){
  const selector=$("observador"), opciones=metodos()[$("controlador").value];
  selector.replaceChildren(...opciones.map(o=>new Option(o,o)));
  if(opciones.includes(preferido))selector.value=preferido;
}
function opcionesMetodos(prev){
  const control=$("controlador"), ref=$("referencia"), planta=config.plantas[tipo];
  control.replaceChildren(...Object.keys(metodos()).map(k=>new Option(nombresControl[k],k)));
  if(Object.hasOwn(metodos(),prev.controlador))control.value=prev.controlador;
  elegirObservador(prev.observador);
  ref.replaceChildren(new Option("Clásico · "+planta.comparador,""));
  for(const [k,observadores] of Object.entries(metodos())){
    const grupo=nuevo("optgroup");grupo.label=nombresControl[k];
    for(const o of observadores)grupo.append(new Option(nombresControl[k]+" · "+o,k+"/"+o));
    ref.append(grupo);
  }
  if(prev.referencia)ref.value=prev.referencia.controlador+"/"+prev.referencia.observador;
  if(ref.selectedIndex===-1)ref.selectedIndex=0;
  $("metodos").disabled=false;
}
function referencia(){
  const [controlador,observador]=$("referencia").value.split("/");
  return controlador?{controlador,observador}:null;
}
function usoObservador(controlador,observador){
  if(controlador==="GPI")return "GPI usa la medición y una reconstrucción integral. "+observador+" estima en paralelo"+
    (esFEM(observador)?observador==="Kalman FEM"?" con un ángulo medido.":" con dos ángulos medidos.":".");
  if(controlador==="ADRC"&&observador==="ESO"&&tipo==="bola")return "ADRC usa la posición medida y la velocidad de un sensor auxiliar. El ESO estima la perturbación.";
  if(tipo==="pendulo"){
    if(esFEM(observador))return (observador==="Kalman FEM 2"?"Dos sensores de ángulo permiten estimar el par y la fuerza en punta. ":
      "Kalman FEM estima ocho estados mecánicos y un par efectivo con un solo sensor. ")+
      (controlador==="ADRC"?"El lazo usa el ángulo medido, la velocidad proyectada y la perturbación estimada.":
      "El lazo usa el ángulo medido y la velocidad proyectada.");
    const nombre=nombresControl[controlador]||"El comparador clásico";
    const estima=controlador==="ADRC"?"la velocidad y la perturbación":"la velocidad";
    return nombre+" usa la posición medida. "+observador+" estima "+estima+" para el control.";
  }
  if(controlador==="ADRC")return observador+" estima la posición, la velocidad y la perturbación para el control.";
  return controlador in nombresControl?observador+" estima la posición y la velocidad para el control.":
    "El comparador clásico usa medición directa y un ESO de diagnóstico.";
}
function opcionesFormulario(){
  const hayFallo=$("escenario").value!=="normal";
  const aceptaB=$("escenario").value==="fallo";
  const perfil=$("perfil");
  const controlador=$("controlador").value, observador=$("observador").value;
  const ref=referencia();
  const auto=Recorridos.asistido();
  $("selector-control").hidden=$("selector-obs").hidden=auto;
  $("controlador").disabled=$("observador").disabled=auto;
  if($("p-objetivo")){
    const label=$("p-objetivo").labels[0];
    label.firstChild.textContent=Recorridos.activo()?"Posición inicial":config.plantas[tipo].campos.objetivo[4];
  }
  const controles=auto?["GPI","PID"]:[controlador,ref?.controlador];
  const observadores=[auto?"ESO":observador,ref?.observador??"ESO"];
  const visible={factor_i:controles.includes("PID"),factor_gpi:controles.includes("GPI"),
    wo:observadores.some(o=>o==="ESO"||o==="Luenberger"),
    q_kalman:observadores.includes("Kalman"),sigma_kalman:observadores.some(esKalman)};
  if(tipo==="pendulo"){
    visible.q_modal=observadores.some(esFEM);
    visible.q_fuerza=observadores.includes("Kalman FEM 2");
  }
  texto("uso-observador",auto?"El agente elige antes del ensayo. A y B conservan la misma ley.":usoObservador(controlador,observador));
  $("grupo-Relevo").hidden=!hayFallo;
  $("p-relevo").disabled=!hayFallo;
  perfil.parentElement.hidden=!aceptaB;
  const mostrar=(k,si)=>{
    const control=$("p-"+k);
    control.disabled=!si;
    control.parentElement.hidden=!si;
  };
  for(const [k,si] of Object.entries(visible))mostrar(k,si);
  for(const k of ganancias)mostrar(k+"_b",aceptaB&&perfil.checked&&visible[k]!==false);
}
function formulario(prev={}) {
  const cont=$("campos");
  cont.replaceChildren();
  const grupos=["Cuerpo","Articulaciones","Flexión","Ensayo","Control","Sensor","Relevo"];
  const nombres={Cuerpo:"Propiedades físicas",Articulaciones:"Articulaciones y fricción",
    Flexión:"Flexión y malla FEM",Ensayo:"Cargas y tiempo",Control:"Ganancias de control",Sensor:"Sensor y filtro Kalman",Relevo:"Relevo y perfil de B"};
  const campos=config.plantas[tipo].campos;
  opcionesMetodos(prev);
  $("escenario").value=prev.escenario||"fallo";
  for(const grupo of grupos){
    const lista=Object.entries(campos).filter(([,c])=>c[6]===grupo);
    if(!lista.length)continue;
    const panel=nuevo("details");
    panel.id="grupo-"+grupo;
    panel.open=grupo==="Cuerpo"||(grupo==="Articulaciones"&&innerHeight>860&&innerWidth>760);
    panel.append(nuevo("summary",nombres[grupo]));
    if(grupo==="Ensayo")panel.append(nuevo("p",tipo==="cubo"?"Golpe de 100 ms.":"Las cargas se mantienen hasta el final.","ayuda"));
    if(grupo==="Flexión")panel.append(nuevo("p","Un modo de flexión por viga. EI combina material y sección.","ayuda"));
    if(grupo==="Sensor")panel.append(nuevo("p","Usa la misma semilla para reproducir el ruido en ambos ensayos. A y B comparten estos ajustes.","ayuda"));
    for(const [k,[valor,min,max,paso,rotulo,unidad]] of lista){
      const div=nuevo("div",undefined,"campo");
      const label=nuevo("label",rotulo);
      if(unidad)label.append(nuevo("small",unidad));
      const control=nuevo(k==="paso_ms"?"select":"input");
      control.id=label.htmlFor="p-"+k;
      control.name=k;
      if(k==="paso_ms"){
        for(const n of [.5,1])control.add(new Option(numero(n,1),n));
      }else{
        control.type="number";control.min=min;control.max=max;
        control.step=(["elementos","semilla"].includes(k)?1:"any");
        control.addEventListener("keydown",ev=>{
          if(!["ArrowUp","ArrowDown"].includes(ev.key))return;
          ev.preventDefault();
          control.value=+limitar(+control.value+(ev.key==="ArrowUp"?paso:-paso),min,max).toPrecision(14);
          control.dispatchEvent(new Event("input",{bubbles:true}));
        });
      }
      control.value=prev.valores?.[k]??valor;
      control.required=true;
      control.title=rotulo+" · "+min+" a "+max+" "+unidad;
      div.append(label,control);panel.append(div);
      if(k==="relevo"){
        const check=nuevo("input"), label=nuevo("label","Ajustar B por separado","campo perfil-b");
        check.id="perfil";check.type="checkbox";check.checked=prev.perfil||false;
        check.oninput=()=>{
          if(check.checked&&!check.dataset.ajustado){
            for(const k of ganancias)$("p-"+k+"_b").value=$("p-"+k).value;
            check.dataset.ajustado="true";
          }
        };
        if(prev.ajustado)check.dataset.ajustado="true";
        label.prepend(check);panel.append(label);
      }
    }
    cont.append(panel);
  }
  Recorridos.preparar(tipo,config.plantas[tipo],prev);
  opcionesFormulario();$("parametros").scrollTop=0;
}
function leer(){
  const parametros={};
  for(const [k,v] of new FormData($("ajustes")))parametros[k]=Number(v);
  const ref=referencia();
  const manual=Recorridos.asistido()?{}:{controlador:$("controlador").value,observador:$("observador").value};
  return {planta:tipo,escenario:$("escenario").value,parametros,...manual,
    ...Recorridos.leer(),...(ref?{referencia:ref}:{})};
}
function simulando(valor){
  $("simular").disabled=valor;
  texto("simular",valor?"Calculando…":"Simular ensayo");
  $("ajustes").setAttribute("aria-busy",String(valor));
}
function elegir(planta,restaurar=false){
  if(tipo&&!restaurar)ajustesPrevios[tipo]={...leer(),perfil:$("perfil").checked,
    ajustado:$("perfil").dataset.ajustado,variable:$("variable").value,
    valores:Object.fromEntries([...$("campos").querySelectorAll("[name]")].map(c=>[c.name,c.value]))};
  tipo=planta;
  $("ver-lazos").href=(window.MLOPWeb?.lazos ?? "/lazos")+"?planta="+encodeURIComponent(tipo);
  if(restaurar){delete ajustesPrevios[tipo];delete fijos[tipo];}
  fijo=fijos[tipo]??null;
  $("aviso-fijo").hidden=true;
  texto("fijar","Fijar ensayo");
  formulario(ajustesPrevios[tipo]);
  botones.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.tipo===tipo)));
  history.replaceState(null,"","?planta="+tipo);
  $("ampliar").checked=cam.ampliar=false;
  $("modo-flex").hidden=!["bola","pendulo"].includes(tipo);
  serie="principal";
  $("camara").value="libre";
  cam.vista=[-62,22];cam.zoom=1;
  simular(true);
}
function distintos(a,b,soloGanancias){
  return Object.keys(a).some(k=>ajustesControl.has(k)===soloGanancias&&a[k]!==b[k]);
}
// El enlace describe el último ensayo calculado. El JSON incluye también la curva fijada.
function enlaceEnsayo(){
  const q=new URLSearchParams({planta:tipo});
  if(ultimo.escenario!=="fallo")q.set("escenario",ultimo.escenario);
  Recorridos.agregarEnlace(q,ultimo);
  if(!ultimo.estrategia){
    if(ultimo.controlador!=="ADRC")q.set("controlador",ultimo.controlador);
    if(ultimo.observador!==metodos()[ultimo.controlador][0])q.set("observador",ultimo.observador);
  }
  if(ultimo.referencia)q.set("referencia",ultimo.referencia.controlador+"/"+ultimo.referencia.observador);
  const p=ultimo.parametros;
  for(const [k,[defecto]] of Object.entries(config.plantas[tipo].campos)){
    const base=k.endsWith("_b")?p[k.slice(0,-2)]:defecto;
    if(p[k]!==base)q.set(k,p[k]);
  }
  const v=$("variable");
  if(v.selectedIndex>0)q.set("senal",v.value);
  history.replaceState(null,"","?"+q);
}
function recuperarEnlace(planta,q){
  const {campos,metodos}=config.plantas[planta], valores={};
  const controlador=q.get("controlador")||"ADRC", observador=q.get("observador");
  if(!Object.hasOwn(metodos,controlador)||(observador&&!metodos[controlador].includes(observador)))return null;
  const escenario=q.get("escenario")||"fallo";
  if(!["fallo","normal","aislado"].includes(escenario))return null;
  const [c,o]=(q.get("referencia")||"").split("/");
  if(c&&(!Object.hasOwn(metodos,c)||!metodos[c].includes(o)))return null;
  for(const [k,[,min,max]] of Object.entries(campos)){
    if(!q.has(k))continue;
    const v=Number(q.get(k));
    if(!q.get(k).trim()||!Number.isFinite(v)||v<min||v>max)return null;
    if(["elementos","semilla"].includes(k)&&!Number.isInteger(v))return null;
    if(k==="paso_ms"&&![.5,1].includes(v))return null;
    valores[k]=v;
  }
  const perfil=ganancias.some(k=>q.has(k+"_b"));
  if(perfil)for(const k of ganancias)valores[k+"_b"]??=valores[k]??campos[k][0];
  const ruta=Recorridos.delEnlace(q,config.plantas[planta],valores);
  if(!ruta)return null;
  return {controlador,observador,escenario,referencia:c?{controlador:c,observador:o}:null,
    valores,perfil,ajustado:perfil,variable:q.get("senal"),...ruta};
}
function comparar(t,previo=$("variable").value){
  if(!ultimo)return;
  const cambiaFisica=fijo&&(fijo.planta!==ultimo.planta||fijo.escenario!==ultimo.escenario||
    ensayo("principal",fijo).plan!==ensayo("principal",ultimo).plan||
    distintos(fijo.parametros,ultimo.parametros,false));
  if(cambiaFisica){fijo=null;delete fijos[tipo];}
  const guardado=fijo&&ensayo("principal",fijo);
  const compara=guardado&&(guardado.controlador!==ultimo.controlador||guardado.observador!==ultimo.observador||
    distintos(fijo.parametros,ultimo.parametros,true));
  datos=compara?{...ultimo,base:guardado,comparador:guardado.nombre,parametros_base:fijo.parametros,
    referencia:{controlador:guardado.controlador,observador:guardado.observador}}:ultimo;
  texto("fijar",fijo?"Soltar referencia":"Fijar ensayo");
  $("fijar").setAttribute("aria-pressed",String(!!fijo));
  $("aviso-fijo").hidden=!fijo&&!cambiaFisica;
  if(cambiaFisica)texto("aviso-fijo","Cambió el ensayo. Se aplica el comparador seleccionado.");
  if(guardado){
    texto("aviso-fijo",compara?"La línea discontinua muestra el ensayo fijado de "+guardado.nombre+".":
      guardado.nombre+" guardado. Cambia las ganancias, el controlador o el observador y vuelve a simular.");
  }
  for(const rol of ["principal","base"]){
    const nombre=nombreEnsayo(rol);
    for(const prefijo of ["col-","nombre-","estimacion-"])texto(prefijo+rol,nombre);
    const boton=series.find(b=>b.dataset.serie===rol);
    boton.textContent=nombre;boton.title=nombre;
  }
  opcionesFormulario();variables(previo);
  $("viaje").hidden=!datos.trayectoria;
  if(datos.trayectoria){
    const ia=datos.agente_ia;
    const origen=ia?(ia.pruebas?"Comparación IA":"Predicción IA"):"Trayectoria";
    texto("viaje",origen+" → "+nombresControl[datos.principal]+" · "+datos.observador+"   ↗");
  }
  $("fijar").disabled=!fijo&&ensayo("principal").estado!=="completo";
  metricas();cambiarSerie(serie,t);
}
$("fijar").onclick=()=>{
  if(!datos)return;
  const t=actual()[0];
  fijo=fijo?null:ultimo;
  if(fijo){
    fijos[tipo]=fijo;
    $("grupo-Control").open=true;
    $("grupo-Control").scrollIntoView({block:"nearest"});
  }else delete fijos[tipo];
  serie="principal";comparar(t);
};
async function simular(desdePlanta=false){
  parar();
  const turno=++revision, solicitud=leer();
  const nueva=!datos||datos.planta!==tipo;
  const cambioRuta=JSON.stringify(solicitud.trayectoria)!==JSON.stringify(ultimo?.trayectoria);
  if(nueva) {
    datos=ultimo=null;
    for(const id of ["curva","par","suelo","piezas","cotas"]){
      const c=$(id);c.width=c.width;
    }
    for(const id of ["lecturas","eventos","metricas","resultado","fase","turno","escala","advertencia","estado-curva"])texto(id,"");
    for(const id of ["estimacion","inspeccion","estado-curva"])$(id).hidden=true;
    $("viaje").hidden=$("nombre-plan").hidden=true;
    for(const id of ["exportar","play","ver-eventos"])$(id).disabled=true;
  }
  simulando(true);
  $("fijar").disabled=true;
  mensaje(solicitud.estrategia==="comparar"?"Evaluando las cuatro leyes y simulando la selección…":
    solicitud.trayectoria&&config.ros2?"Esperando mandos por ROS 2…":"Integrando ambas respuestas…");
  try {
    const respuesta=await solicitar("/api/banco",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(solicitud)});
    const r=await respuesta.json();
    if(turno!==revision)return;
    if(!respuesta.ok)throw new Error(r.error||"Revisa la configuración.");
    ultimo=r;
    for(const id of ["exportar","play","ver-eventos"])$(id).disabled=false;
    texto("hito-carga","Carga "+segundos(r.parametros.instante));
    $("hito-fallo").hidden=r.escenario==="normal";
    texto("hito-fallo","Fallo "+segundos(r.parametros.relevo));
    const vigas=r.modelo.vigas;
    texto("escala",vigas?"FEM · "+vigas.map(v=>numero(v.frecuencia_hz,2)).join(" / ")+" Hz":tipo==="cubo"?"Rueda de reacción":"Articulación rotativa");
    comparar(0,desdePlanta?ajustesPrevios[tipo]?.variable??"":cambioRuta?"":$("variable").value);
    enlaceEnsayo();
    mensaje(JSON.stringify(solicitud)===JSON.stringify(leer())?
      respuesta.inicial?"Ejemplo inicial · Pulsa Simular ensayo para recalcular.":
      "Paso de control de "+numero(r.parametros.paso_ms,1)+" ms · "+filas().length+" muestras en pantalla":
      "Hay cambios sin simular.");
  }catch(e){
    if(turno===revision)mensaje(e.message+(datos?" Se conserva el ensayo anterior.":""),true);
  }finally{
    if(turno===revision){
      simulando(false);
      $("fijar").disabled=!ultimo||ensayo("principal",ultimo).estado!=="completo"&&!fijo;
    }
  }
}

const señalesFEM={
  angulo2:["Segundo ángulo","theta2_rad","z_theta2_rad",180/Math.PI,"°"],
  flexion1:["Flexión 1","flecha1_m","z_flecha1_m",1000,"mm"],
  flexion2:["Flexión 2","flecha2_m","z_flecha2_m",1000,"mm"],
  carga:["Par en el eje","externo_Nm","z_par_Nm",1,"N·m"],
  fuerzaPunta:["Fuerza en punta","fuerza_punta_N","z_fuerza_N",1,"N"]
};
const hayFEM=()=>["principal","base"].some(rol=>esFEM(ensayo(rol).observador));
const hayDual=()=>["principal","base"].some(rol=>ensayo(rol).observador==="Kalman FEM 2");
function variables(previo){
  const m=claveMedicion();
  const seguimiento={
    salida_deg:"Consigna y posición (°)",salida_mm:"Consigna y posición (mm)",
    vel_consigna_deg_s:"Velocidad deseada (°/s)",vel_consigna_mm_s:"Velocidad deseada (mm/s)",
    acel_consigna_deg_s2:"Aceleración deseada (°/s²)",acel_consigna_mm_s2:"Aceleración deseada (mm/s²)",
    error_deg:"Error angular (°)",error_mm:"Error de posición (mm)",
    angulo_rad:"Ángulo (rad)",velocidad_rad_s:"Velocidad (rad/s)",posicion_m:"Posición (m)",
    inclinacion_rad:"Inclinación (rad)",flecha_centro_m:"Flecha central (m)",velocidad_m_s:"Velocidad (m/s)",
    velocidad_viga_rad_s:"Velocidad del eje (rad/s)",velocidad_flecha_m_s:"Velocidad de flexión (m/s)",
    theta1_rad:"Ángulo 1 (rad)",theta2_rad:"Ángulo 2 (rad)",flecha1_m:"Flecha 1 (m)",flecha2_m:"Flecha 2 (m)",
    vel1_rad_s:"Velocidad 1 (rad/s)",vel2_rad_s:"Velocidad 2 (rad/s)",
    vel_flecha1_m_s:"Flexión 1 (m/s)",vel_flecha2_m_s:"Flexión 2 (m/s)",
    vel_cubo_rad_s:"Velocidad del cubo (rad/s)",vel_rel_rueda_rad_s:"Velocidad de rueda (rad/s)",
    giro_rel_rueda_rad:"Giro de rueda (rad)",pedido_Nm:"Par solicitado (N·m)",externo_Nm:"Par externo (N·m)"
  };
  const estimadas={
    inspeccion:"Real, medida y estimada ("+m+")",
    residuos:"Error del sensor y del observador ("+datos.unidad+")",
    ["medida_"+m]:"Medición ("+m+")",["z1_"+m]:"Posición estimada ("+m+")",
    ["error_estimacion_"+m]:"Error de posición estimada ("+m+")",
    ["z2_"+m+"_s"]:"Velocidad estimada ("+m+"/s)",["error_velocidad_"+m+"_s"]:"Error de velocidad estimada ("+m+"/s)",
    ["z3_"+m+"_s2"]:"Perturbación estimada ("+m+"/s²)",
    ["innovacion_"+m]:"Innovación ("+m+")",["sigma_"+m]:"Desviación estimada σ ("+m+")",
    nis:"Innovación normalizada al cuadrado (NIS)",
    ["integral_"+m+"_s"]:"Integral del controlador ("+m+"·s)",
    ["memoria_gpi_"+m+"_s2"]:"Memoria de GPI ("+m+"/s²)"
  };
  const energia={
    energia_J:"Energía mecánica (J)",trabajo_J:"Trabajo (J)",disipacion_J:"Disipación (J)",residuo_J:"Residuo del balance (J)"
  };
  const v=$("variable");v.replaceChildren();
  const grupos=[["Respuesta física",seguimiento],["Estimación y control",estimadas]];
  if(hayFEM()){
    const opciones=Object.fromEntries(Object.entries(señalesFEM).map(([k,[nombre,,,,u]])=>[k,nombre+" · real y estimación ("+u+")"]));
    if(hayDual()){
      opciones.medida2_rad="Medición del segundo ángulo (rad)";
      opciones.innovacion2_rad="Innovación del segundo ángulo (rad)";
    }else delete opciones.fuerzaPunta;
    grupos.push(["Estados de Kalman FEM",{...opciones,vel_proyectada_rad_s:"Velocidad proyectada (rad/s)",
      z_vel2_rad_s:"Velocidad 2 estimada (rad/s)",z_vel_flecha1_m_s:"Velocidad de flexión 1 estimada (m/s)",
      z_vel_flecha2_m_s:"Velocidad de flexión 2 estimada (m/s)"}]);
  }
  grupos.push(["Energía",energia]);
  for(const [nombre,opciones] of grupos){
    const grupo=nuevo("optgroup");grupo.label=nombre;
    for(const [k,titulo] of Object.entries(opciones))if(esInspeccion(k)||col(k)>=0)grupo.append(new Option(titulo,k));
    v.append(grupo);
  }
  if([...v.options].some(o=>o.value===previo))v.value=previo;
}
function tablaMetricas(id,indicadores,seccion="metricas"){
  const cuerpo=$(id);cuerpo.replaceChildren();
  for(const [k,label,u,d] of indicadores){
    const tr=nuevo("tr"), titulo=nuevo("th",label);
    titulo.scope="row";tr.append(titulo);
    for(const rol of ["principal","base"]){
      const v=ensayo(rol)[seccion][k];
      const valor=v>0&&v<.5*10**(-d)?"<"+numero(10**(-d),d):numero(v,d);
      tr.append(nuevo("td",v==null?"—":valor+(u?" "+u:"")));
    }
    cuerpo.append(tr);
  }
}
function metricas(){
  texto("titulo-metricas",datos.trayectoria?"Seguimiento del recorrido":"Tras la perturbación");
  if(datos.trayectoria)tablaMetricas("metricas",[["rms","Error RMS",datos.unidad,3],
    ["pico","Pico",datos.unidad,3],["iae","Error acumulado",datos.unidad+"·s",3],
    ["error_final","Error final",datos.unidad,3],["saturacion_pct","Limitación","%",2],
    ["esfuerzo_rms_Nm","Par RMS","N·m",3]],"seguimiento");
  else tablaMetricas("metricas",[["pico","Pico",datos.unidad,2],["rms","Error RMS",datos.unidad,2],
    ["recuperacion_s","Recuperación","s",3],["saturacion_pct","Limitación","%",2],
    ["esfuerzo_rms_Nm","Par RMS","N·m",3]]);
  const precision=[["rms_sensor","RMS del sensor",datos.unidad,3],
    ["rmse_posicion","RMSE de posición",datos.unidad,3],
    ["rmse_velocidad","RMSE de velocidad",datos.unidad+"/s",3]];
  if(["principal","base"].some(r=>esKalman(ensayo(r).observador))){
    precision.push(["cobertura_2sigma_pct","Cobertura de ±2σ","%",1],["nis_medio","NIS medio","",2]);
  }
  if(hayFEM())precision.push(["rmse_theta2_deg","RMSE de ángulo 2","°",3],
    ["rmse_flecha1_mm","RMSE de flexión 1","mm",3],["rmse_flecha2_mm","RMSE de flexión 2","mm",3],
    ["rmse_par_Nm","RMSE de par externo","N·m",4]);
  if(hayDual())precision.push(["rmse_fuerza_N","RMSE de fuerza","N",4],
    ["rms_sensor2_deg","RMS del sensor 2","°",3]);
  tablaMetricas("metricas-estimacion",precision);
  $("estimacion").hidden=false;
  texto("ventana-estimacion","Cada intervalo empieza con la carga y termina al concluir el ensayo correspondiente."+
    (hayDual()?" El NIS de Kalman FEM 2 incluye dos sensores. Su referencia ideal es 2 y la de un sensor es 1.":""));
  const cortes=["principal","base"].filter(k=>ensayo(k).estado!=="completo");
  $("advertencia").classList.toggle("error",!!cortes.length);
  texto("advertencia",cortes.length?
    "Ventanas parciales. "+cortes.map(k=>nombreEnsayo(k)+" hasta "+segundos(ensayo(k).muestras.at(-1)[0])).join(" · "):
    datos.trayectoria?"Desde 0 s. El error es la posición real menos la consigna.":"Banda de recuperación ±1 "+datos.unidad+" durante al menos 100 ms.");
}
function cambiarSerie(nombre,t){
  parar();serie=nombre;
  series.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.serie===serie)));
  if(!datos)return;
  $("tiempo").max=filas().length-1;
  $("play").disabled=filas().length<2;
  texto("fin",segundos(filas().at(-1)[0]));
  const d=ensayo(), tFin=d.muestras.at(-1)[0];
  const hitos=d.eventos.filter(e=>e.fase==="confirmado"||e.fase==="final").map(e=>
    [e.t_s,e.fase==="confirmado"?"Agente "+e.agente:e.grado===180?"Fin":"Parada"]);
  if(datos.parametros.instante<tFin)hitos.push([datos.parametros.instante,tipo==="cubo"?"Golpe":"Carga"]);
  $("eventos").replaceChildren();
  for(const [tiempo,etiqueta] of hitos.sort((a,b)=>a[0]-b[0])){
    const b=nuevo("button",etiqueta);
    b.append(nuevo("span",segundos(tiempo))); b.dataset.t=tiempo;
    b.onclick=()=>{parar();buscar(tiempo);};
    $("eventos").append(b);
  }
  $("resultado").classList.toggle("error",d.estado!=="completo");
  texto("resultado",(finales[d.estado]||d.estado)+" · "+(d.subpasos>1?d.subpasos+" subpasos · ":"")+
    "Residuo máximo "+d.metricas.max_residuo_J.toExponential(1).replace(".",",")+" J");
  buscar(t);
}
function mostrarRegistro(){
  const d=ensayo(), cont=$("lista");cont.replaceChildren();
  texto("mision",datos.transporte+" · "+nombreEnsayo()+" · "+d.eventos[0].mision);
  for(const e of d.eventos){
    const b=nuevo("button",segundos(e.t_s)+" · "+e.grado+"° · "+e.agente+" · rev. "+e.revision+" — "+e.detalle+
      (e.consigna==null?"":" · Consigna "+numero(e.consigna,3)+" "+datos.unidad));
    b.onclick=()=>{$("registro").close();parar();buscar(e.t_s);};
    cont.append(b);
  }
  $("registro").showModal();
}

const margen=54;
const esInspeccion=k=>k==="inspeccion"||k==="residuos"||Object.hasOwn(señalesFEM,k);
function extremo(id){
  return Math.max(.01,id==="curva"&&esInspeccion($("variable").value)?filas().at(-1)[0]:
    Math.max(ensayo("base").muestras.at(-1)[0],ensayo("principal").muestras.at(-1)[0]));
}
function curvasEstimacion(origen){
  const interna=señalesFEM[$("variable").value];
  if(interna){
    const [,real,estimada,factor]=interna;
    const i=col(real), j=col(estimada);
    const mostrarSensor=$("variable").value==="angulo2"&&ensayo().observador==="Kalman FEM 2";
    const segundo=col("medida2_rad");
    const muestras=origen.map(f=>[f[0],f[i]*factor,f[j]==null?null:f[j]*factor,mostrarSensor?f[segundo]*factor:null]);
    const lista=[{nombre:"Valor real",muestras,j:1,color:"#243c54",trazo:[]}];
    if(mostrarSensor)lista.push({nombre:"Medición 2",muestras,j:3,color:"#a65315",trazo:[2,4]});
    lista.push({nombre:"Estimación",muestras,j:2,color:"#0768bc",trazo:[6,3]});
    return lista;
  }
  const m=claveMedicion(), errores=$("variable").value==="residuos";
  const sensor=col("medida_"+m), estimada=col("z1_"+m), sigma=col("sigma_"+m);
  const factor=errores?(tipo==="bola"?1000:180/Math.PI):1;
  const muestras=origen.map(f=>{
    const ref=errores?f[1]:0;
    return [f[0],f[1]-ref,(f[sensor]-ref)*factor,(f[estimada]-ref)*factor,f[sigma]==null?null:f[sigma]*factor];
  });
  return [
    {nombre:errores?"Sin error":"Estado real",muestras,j:1,color:"#243c54",trazo:[]},
    {nombre:errores?"Error del sensor":"Medición",muestras,j:2,color:"#a65315",trazo:[2,4]},
    {nombre:errores?"Error de estimación":"Estimación",muestras,j:3,color:"#0768bc",trazo:[6,3]}
  ];
}
function inspeccionar(){
  const variable=$("variable").value, activo=esInspeccion(variable);
  $("inspeccion").hidden=!activo;
  if(!activo)return;
  const d=ensayo(), fila=actual(), interna=señalesFEM[variable];
  const m=interna?interna[4]:variable==="residuos"?datos.unidad:claveMedicion();
  const banda=esKalman(d.observador)&&!interna;
  $("banda-kalman").hidden=!banda;
  const ayuda=interna&&d.observador==="Kalman FEM 2"?"Se usan dos ángulos medidos de forma independiente para estimar las cargas.":
    variable==="fuerzaPunta"?"Selecciona la serie con Kalman FEM 2 para estimar la fuerza en punta.":
    interna&&!esFEM(d.observador)?"Selecciona la serie con Kalman FEM sobre la escena.":
    interna?"El filtro usa un único ángulo. Una fuerza en la punta puede confundirse con el par del eje.":
    usoObservador(serie==="base"&&!datos.referencia?"CLASICO":d.controlador,d.observador);
  texto("inspeccion-ensayo",nombreEnsayo()+" en "+segundos(fila[0])+". "+
    ayuda);
  const lecturas=curvasEstimacion([fila]);
  const valores=lecturas[0].muestras[0];
  if(banda&&$("incertidumbre").checked){
    lecturas.push({nombre:"Banda ±2σ",j:4,color:"#80bcf6",banda:true});
  }
  $("inspeccion-lecturas").replaceChildren(...lecturas.map(({nombre,j,color,trazo,banda})=>{
    const grupo=nuevo("div"), valor=valores[j], etiqueta=nuevo("dt",nombre,"linea");
    etiqueta.style.setProperty("--trazo",color);
    if(trazo?.length)etiqueta.classList.add("discontinua");
    if(banda)etiqueta.classList.add("banda");
    grupo.append(etiqueta,nuevo("dd",Number.isFinite(valor)?(banda?"±":"")+numero(banda?2*valor:valor,m==="m"?6:5)+" "+m:"—"));
    return grupo;
  }));
}
function cifraModelo(x){
  if(!Number.isFinite(x))return "—";
  if(x===0)return "0";
  if(Math.abs(x)<.001||Math.abs(x)>=1000)return x.toExponential(3).replace(".",",");
  return Number(x.toPrecision(5)).toString().replace(".",",");
}
function matriz(clave,titulo,valores){
  const ficha=nuevo("div"), tabla=nuevo("table");
  tabla.setAttribute("aria-label",titulo);
  const filas=Array.isArray(valores[0])?valores:clave==="H"?[valores]:valores.map(v=>[v]);
  if(filas[0].length>3){
    ficha.classList.add("ancha");ficha.tabIndex=0;
  }
  for(const fila of filas){
    const tr=nuevo("tr");
    for(const v of fila)tr.append(nuevo("td",cifraModelo(v)));
    tabla.append(tr);
  }
  ficha.append(nuevo("h3",clave+" · "+titulo),tabla);
  return ficha;
}
function mostrarModelo(){
  if(!datos)return;
  parar();
  const d=ensayo(), info=d.estimacion, fila=actual(), m=claveMedicion();
  const modal=esFEM(d.observador), dual=d.observador==="Kalman FEM 2";
  $("modelo-observador").classList.toggle("modal-fem",modal);
  texto("modelo-titulo",d.observador+" · "+info.orden+" estados");
  texto("modelo-resumen",config.plantas[tipo].nombre+" · "+nombreEnsayo()+" en "+segundos(fila[0])+
    ". "+usoObservador(d.controlador,d.observador));
  const estados=[["Posición","z1_"+m,m],["Velocidad","z2_"+m+"_s",m+"/s"],
    ["Perturbación total","z3_"+m+"_s2",m+"/s²"]].slice(0,info.orden);
  if(modal)estados.splice(0,estados.length,["Ángulo 1","z1_rad","rad"],["Ángulo 2","z_theta2_rad","rad"],
    ["Flexión 1","z_flecha1_m","m"],["Flexión 2","z_flecha2_m","m"],
    ["Velocidad 1","z2_rad_s","rad/s"],["Velocidad 2","z_vel2_rad_s","rad/s"],
    ["Vel. de flexión 1","z_vel_flecha1_m_s","m/s"],["Vel. de flexión 2","z_vel_flecha2_m_s","m/s"],
    ["Par efectivo","z_par_Nm","N·m"],["Vel. proyectada","vel_proyectada_rad_s","rad/s"]);
  estados.push(["Innovación","innovacion_"+m,m]);
  if(dual)estados.push(["Fuerza en punta","z_fuerza_N","N"],["Innovación 2","innovacion2_rad","rad"]);
  $("modelo-estados").replaceChildren(...estados.map(([nombre,c,u])=>{
    const caja=nuevo("div",nombre);caja.append(nuevo("strong",cifraModelo(fila[col(c)])+" "+u));return caja;
  }));
  const momentos=info.instante==="previo"?"previa a usar la medida":"posterior a la corrección";
  texto("modelo-detalle","Estimación "+momentos+". Las matrices en SI corresponden al final del ensayo en "+
    segundos(d.muestras.at(-1)[0])+" con paso de "+numero(datos.parametros.paso_ms,1)+" ms.");
  const etiquetas={F:"Transición",B:modal?"Entrada de par":"Entrada de aceleración",C:"Corrección de bisagra",H:"Medición",L:"Ganancia continua",
    K:"Ganancia de corrección",P:"Covarianza posterior",Q:"Covarianza de proceso",R:"Varianza del sensor",S:"Varianza de la innovación"};
  const matrices=Object.entries(etiquetas).filter(([k])=>info[k]!=null);
  $("matrices").replaceChildren(...matrices.map(([k,t])=>matriz(k,t,Array.isArray(info[k])?info[k]:[info[k]])));
  const nota={ESO:"La corrección con L se multiplica por el paso de cálculo. El ESO estima la aceleración que queda después del mando nominal.",
    Kalman:"El residuo de aceleración se estima junto con la velocidad. P cuantifica la incertidumbre del modelo. La banda ±2σ usa la raíz de la primera entrada diagonal de P.",
    Luenberger:"La ganancia K usa dos polos iguales dados por exp(−ωo·Δt). La aceleración incluye el término conocido de la planta."};
  texto("modelo-nota",modal?"F usa las matrices de masa, rigidez y amortiguamiento. La velocidad proyectada se filtra con una constante de 30 ms. "+
    (dual?"Los dos ángulos se miden con el mismo nivel de ruido y secuencias independientes. El modelo estima por separado el par en el eje y la fuerza en punta.":
    "El único sensor mide el ángulo 1. Las estimaciones de flexión y par pueden tener sesgo si hay fuerzas en la punta."):
    nota[d.observador]+" El modelo reducido observa la salida controlada. Los otros estados mecánicos se consultan en la simulación.");
  $("modelo-observador").showModal();
  $("modelo-observador").scrollTop=0;
}
function grafica(id,k){
  const canvas=$(id), ctx=canvas.getContext("2d"), w=canvas.clientWidth,h=canvas.clientHeight;
  if(w<80||h<65)return;
  const dpr=Math.min(2,devicePixelRatio||1), W=Math.round(w*dpr),H=Math.round(h*dpr);
  if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H;}
  ctx.setTransform(W/w,0,0,H/h,0,0);ctx.clearRect(0,0,w,h);
  const j=col(k), tmax=extremo(id), superponer=esInspeccion(k);
  const titulo=id==="par"?"Par aplicado (N·m)":$("variable").selectedOptions[0].text;
  const curvas=superponer?curvasEstimacion(filas()):[
    {nombre:nombreEnsayo("base"),muestras:ensayo("base").muestras,j,color:"#bd620e",trazo:[5,3]},
    {nombre:nombreEnsayo("principal"),muestras:ensayo("principal").muestras,j,color:"#086cc4",trazo:[]}
  ];
  const conPlan=k.startsWith("salida_");
  if(id==="curva")$("nombre-plan").hidden=!conPlan;
  if(conPlan){
    const trazas=[ensayo("principal").muestras,ensayo("base").muestras];
    const muestras=trazas[0].at(-1)[0]>=trazas[1].at(-1)[0]?trazas[0]:trazas[1];
    curvas.push({nombre:"Consigna",muestras,j:col(k.replace("salida_","consigna_")),color:"#03816a",trazo:[3,3]});
  }
  const disponibles=curvas.filter(c=>c.muestras.some(f=>Number.isFinite(f[c.j])));
  if(id==="curva"){
    const estado=$("estado-curva"), ausentes=curvas.filter(c=>!disponibles.includes(c));
    estado.hidden=!ausentes.length;
    estado.classList.toggle("parcial",disponibles.length>0);
    if(ausentes.length)texto("estado-curva",disponibles.length?"Sin datos de "+ausentes.map(c=>c.nombre).join(" y "):
      "Esta señal no tiene datos para los ensayos seleccionados.");
  }
  if(!disponibles.length){
    const estado=titulo+" · Sin datos";
    canvas.setAttribute("aria-label",estado);canvas.title=estado;
    return;
  }
  const valores=disponibles.flatMap(c=>c.muestras.map(f=>f[c.j]).filter(Number.isFinite));
  const banda=superponer&&!señalesFEM[k]&&esKalman(ensayo().observador)&&$("incertidumbre").checked?
    bandaEstimacion(curvas[2].muestras):[];
  for(const tramo of banda)for(const [,min,max] of tramo)valores.push(min,max);
  let bajo=Math.min(...valores),alto=Math.max(...valores);
  if(k.startsWith("error_")){bajo=Math.min(0,bajo);alto=Math.max(0,alto);}
  if(alto-bajo<1e-14 && k!=="residuo_J"){bajo-=.01;alto+=.01;}
  const divisiones=limitar(Math.floor((h-36)/18),2,5);
  const paso=(alto-bajo||1)/divisiones;
  const potencia=10**Math.floor(Math.log10(paso));
  const salto=[1,1.5,2,2.5,3,4,5,6,8,10].find(x=>x*potencia>=paso)*potencia||10*potencia;
  bajo=Math.floor(bajo/salto)*salto;alto=Math.ceil(alto/salto)*salto;
  if(alto===bajo)alto=bajo+salto;
  const X=t=>margen+(w-margen-14)*t/tmax;
  const Y=x=>h-23-(h-36)*(x-bajo)/(alto-bajo);
  function linea(x,y,x2,y2,color,guion=[],grosor=1){
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x2,y2);
    ctx.setLineDash(guion);ctx.strokeStyle=color;ctx.lineWidth=grosor;ctx.stroke();
  }
  ctx.font="11px Segoe UI, sans-serif";ctx.fillStyle="#506479";ctx.textAlign="right";
  const etiqueta=v=>Math.abs(v)<Math.abs(salto)*1e-8?"0":Math.abs(v)<.001||Math.abs(v)>9999?
    v.toExponential(1).replace(".",","):Number(v.toPrecision(4)).toString().replace(".",",");
  const totalLineas=Math.round((alto-bajo)/salto);
  const cadaRotulo=Math.max(1,Math.ceil(totalLineas*14/(h-36)));
  for(let i=0;i<=totalLineas;i++){
    const x=bajo+i*salto;
    linea(X(0),Y(x),X(tmax),Y(x),Math.abs(x)<salto/100?"#a4b7cb":"#dfe7ee");
    if(i%cadaRotulo===0)ctx.fillText(etiqueta(x),margen-7,Y(x)+4,margen-9);
  }
  ctx.textAlign="center";
  for(let i=0;i<=4;i++){
    const t=tmax*i/4;
    ctx.fillText(Number(t.toPrecision(3)).toString().replace(".",","),X(t),h-5,34);
  }
  const {instante,relevo}=datos.parametros;
  if(instante<=tmax)linea(X(instante),12,X(instante),h-22,"#a76520",[4,4],1.3);
  if(datos.escenario!=="normal"&&relevo<=tmax)linea(X(relevo),12,X(relevo),h-22,"#9355bd",[4,4],1.3);
  ctx.fillStyle="#2176c928";
  for(const tramo of banda){
    ctx.beginPath();
    for(const [t,,max] of tramo)ctx.lineTo(X(t),Y(max));
    for(const [t,min] of [...tramo].reverse())ctx.lineTo(X(t),Y(min));
    ctx.closePath();ctx.fill();
  }
  const tiempo=actual()[0];
  linea(X(tiempo),8,X(tiempo),h-22,"#37516a");
  for(const {muestras,j,color,trazo} of disponibles){
    ctx.beginPath();ctx.strokeStyle=color;ctx.setLineDash(trazo);
    ctx.lineWidth=2;ctx.lineJoin="round";
    let continua=false;
    for(const f of muestras){
      if(!Number.isFinite(f[j])){continua=false;continue;}
      if(continua)ctx.lineTo(X(f[0]),Y(f[j]));
      else ctx.moveTo(X(f[0]),Y(f[j]));
      continua=true;
    }
    ctx.stroke();
    const f=muestras.find(x=>x[0]===tiempo);
    if(Number.isFinite(f?.[j])){
      ctx.beginPath();ctx.arc(X(tiempo),Y(f[j]),3.6,0,2*Math.PI);
      ctx.fillStyle=color;ctx.fill();ctx.setLineDash([]);ctx.lineWidth=1.2;ctx.strokeStyle="white";ctx.stroke();
    }
  }
  const resumen=titulo+" · "+segundos(tiempo)+" · "+curvas.map(({nombre,muestras,j})=>{
    const f=muestras.find(a=>a[0]===tiempo);
    const valor=Number.isFinite(f?.[j])?etiqueta(f[j]):"sin dato";
    return nombre+" "+valor;
  }).join(" · ");
  canvas.setAttribute("aria-label",resumen);canvas.title=resumen;
}
function bandaEstimacion(muestras){
  const tramos=[];
  let tramo=[];
  for(const fila of muestras){
    const x=fila[3], s=fila[4];
    if(Number.isFinite(x)&&Number.isFinite(s))tramo.push([fila[0],x-2*s,x+2*s]);
    else if(tramo.length){tramos.push(tramo);tramo=[];}
  }
  if(tramo.length)tramos.push(tramo);
  return tramos;
}
function dibujar(){
  if(!datos)return;
  Mecanismos.dibujar(lienzos,datos,actual(),cam);
}
function actualizar(i){
  if(!datos)return;
  indice=limitar(i,0,filas().length-1);
  const fila=actual(),t=fila[0],agente=fila.at(-1),p=datos.parametros;
  $("tiempo").value=indice;
  texto("reloj",segundos(t));
  $("tiempo").setAttribute("aria-valuetext",segundos(t));
  texto("turno",agente?"Agente "+agente:"Detenido");$("turno").classList.toggle("parado",!agente);
  texto("fase",!agente?"":t<p.instante?"Antes de la carga":
    datos.planta==="cubo"?(t<p.instante+.1?"Golpe":"Después del golpe"):"Carga aplicada");
  const hitos=[...$("eventos").children], ultimo=hitos.filter(b=>+b.dataset.t<=t).at(-1);
  for(const b of hitos)b.classList.toggle("actual",b===ultimo);
  let principal=tipo==="bola"?["Posición",(fila[1]-.2)*1000,"mm",2]:
    [tipo==="pendulo"?"Ángulo de base":"Ángulo",fila[1]*180/Math.PI,"°",2];
  const medidas=[principal,["Error",fila[col(datos.unidad==="mm"?"error_mm":"error_deg")],datos.unidad,2],
    ["Par aplicado",fila[col("aplicado_Nm")],"N·m",3]];
  if(datos.trayectoria){
    const sufijo=tipo==="bola"?"mm":"deg";
    principal[1]=fila[col("salida_"+sufijo)];
    medidas.splice(1,0,["Consigna",fila[col("consigna_"+sufijo)],datos.unidad,2]);
  }
  $("lecturas").classList.toggle("con-plan",!!datos.trayectoria);
  if($("lecturas").children.length!==medidas.length){
    $("lecturas").replaceChildren();
    for(let j=0;j<medidas.length;j++){const d=nuevo("div");d.append(nuevo("span"),nuevo("strong"));$("lecturas").append(d);}
  }
  medidas.forEach(([label,x,u,n],i)=>{
    const d=$("lecturas").children[i];
    d.firstChild.textContent=label;
    d.lastChild.replaceChildren(numero(Math.abs(x)<.5*10**(-n)?0:x,n),nuevo("small"," "+u));
  });
  dibujar();inspeccionar();grafica("curva",$("variable").value);grafica("par","aplicado_Nm");
}
function buscar(t){
  const a=filas();
  let lo=0,hi=a.length-1;
  while(lo<hi){
    const m=(lo+hi)>>1;
    if(a[m][0]<t)lo=m+1;else hi=m;
  }
  actualizar(lo>0&&t-a[lo-1][0]<a[lo][0]-t?lo-1:lo);
}
function parar(){
  cancelAnimationFrame(frame);frame=0;
  texto("play","▶");$("play").title="Reproducir";$("play").setAttribute("aria-label","Reproducir");
}
function reproducir(){
  if(frame)return parar();
  if(!datos)return;
  if(indice===filas().length-1)actualizar(0);
  texto("play","Ⅱ");$("play").title="Pausar";$("play").setAttribute("aria-label","Pausar");
  let previo=performance.now(), t=actual()[0];
  function avanzar(ahora){
    t+=(ahora-previo)*Number($("velocidad").value)/1000;previo=ahora;
    const a=filas();let i=indice;
    while(i<a.length-1&&a[i+1][0]<=t)i++;
    if(i!==indice)actualizar(i);
    if(i===a.length-1)return parar();
    frame=requestAnimationFrame(avanzar);
  }
  frame=requestAnimationFrame(avanzar);
}

function zoom(factor){cam.zoom=limitar(cam.zoom*factor,.45,3);dibujar();}
function orbitar(x,y){
  $("camara").value="libre";cam.vista=[cam.vista[0]+x,limitar(cam.vista[1]+y,-90,90)];dibujar();
}
function vistaInicial(){
  cam.vista=Escena3D.camaras[$("camara").value]||[-62,22];cam.zoom=1;dibujar();
}
const vista=$("vista");
let arrastre;
vista.onpointerdown=e=>{
  if(e.target.closest("button"))return;
  vista.setPointerCapture(e.pointerId);arrastre=[e.clientX,e.clientY];
};
vista.onpointermove=e=>{
  if(!arrastre||!vista.hasPointerCapture(e.pointerId))return;
  orbitar((arrastre[0]-e.clientX)*.5,(e.clientY-arrastre[1])*.5);arrastre=[e.clientX,e.clientY];
};
vista.onlostpointercapture=()=>{arrastre=null;};
vista.addEventListener("wheel",e=>{e.preventDefault();zoom(e.deltaY<0?1.1:1/1.1);},{passive:false});
vista.onkeydown=e=>{
  const delta={ArrowLeft:[-5,0],ArrowRight:[5,0],ArrowUp:[0,5],ArrowDown:[0,-5]}[e.key];
  if(delta){e.preventDefault();orbitar(...delta);}
  else if(e.key==="+"||e.key==="-")zoom(e.key==="+"?1.1:1/1.1);
};
$("camara").onchange=vistaInicial;
$("centrar").onclick=()=>{$("camara").value="libre";vistaInicial();};
$("acercar").onclick=()=>zoom(1.2);
$("alejar").onclick=()=>zoom(1/1.2);
for(const id of ["guias","ampliar","fuerzas"])$(id).onchange=()=>{cam[id]=$(id).checked;dibujar();};
for(const id of ["curva","par"])$(id).onclick=e=>{
  if(!datos)return;
  parar();buscar(extremo(id)*(e.offsetX-margen)/($(id).clientWidth-margen-14));
};

function guardar(blob,extension){
  const a=nuevo("a");a.href=URL.createObjectURL(blob);
  a.download="mlop-"+datos.planta+"-"+datos.escenario+"."+extension;
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500);
  $("archivos").close();
}
$("exportar").onclick=()=>{
  $("csv-puntos").hidden=!datos.trayectoria?.puntos;
  parar();texto("descripcion-exportar",config.plantas[datos.planta].nombre+" · "+datos.transporte+
    " · "+nombreEnsayo()+" en "+segundos(actual()[0])+". El CSV y el JSON incluyen "+
    nombreEnsayo("principal")+" y "+nombreEnsayo("base")+". "+
    (datos===ultimo?"Puedes copiar la dirección del navegador para repetir el cálculo.":
    "El enlace del navegador reproduce el cálculo original. Guarda el JSON para conservar la referencia fijada."));
  $("archivos").showModal();
};
$("csv").onclick=()=>{
  const lineas=[["control",...ensayo("principal").columnas].join(",")];
  for(const rol of ["principal","base"]){
    const nombre=nombreEnsayo(rol);
    for(const fila of ensayo(rol).muestras)lineas.push([nombre,...fila].join(","));
  }
  guardar(new Blob([lineas.join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8"}),"csv");
};
$("json").onclick=()=>guardar(new Blob([JSON.stringify(datos,null,2)],{type:"application/json"}),"json");
$("csv-puntos").onclick=()=>{
  const lineas=[datos.unidad==="mm"?"t_s,consigna_mm":"t_s,consigna_deg",
    ...datos.trayectoria.puntos.map(par=>par.join(","))];
  guardar(new Blob([lineas.join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8"}),"puntos.csv");
};
$("imagen").onclick=()=>{
  const c=nuevo("canvas");c.width=vista.clientWidth*2;c.height=vista.clientHeight*2+100;
  const ctx=c.getContext("2d");ctx.fillStyle="#101f30";ctx.fillRect(0,0,c.width,c.height);
  for(const capa of lienzos)ctx.drawImage(capa,0,0,c.width,c.height-100);
  ctx.fillStyle="#f1f6ff";ctx.font="600 25px Segoe UI, sans-serif";
  ctx.fillText("MLOP  /  "+config.plantas[tipo].nombre+"  ·  "+nombreEnsayo()+"  ·  "+segundos(actual()[0]),24,c.height-56,c.width-48);
  ctx.font="22px Segoe UI, sans-serif";
  ctx.fillText($("turno").textContent+"  ·  "+$("fase").textContent+(cam.ampliar?"  ·  Flexión ×3":"")+"  ·  g = "+numero(datos.parametros.gravedad)+" m/s²",24,c.height-22,c.width-48);
  c.toBlob(blob=>guardar(blob,"png"));
};
$("ver-eventos").onclick=mostrarRegistro;
$("ver-flujo").onclick=$("viaje").onclick=()=>{
  parar();
  mostrarFlujo(datos,datos?ensayo():null,indice,actualizar);
};
for(const b of document.querySelectorAll(".ver-modelo"))b.onclick=mostrarModelo;
$("ayuda").onclick=()=>$("guia").showModal();
$("play").onclick=reproducir;
$("tiempo").oninput=e=>{parar();actualizar(+e.target.value);};
function actualizarCurva(){
  if(datos){inspeccionar();grafica("curva",$("variable").value);}
}
$("variable").onchange=()=>{actualizarCurva();if(ultimo)enlaceEnsayo();};
$("incertidumbre").onchange=actualizarCurva;
$("controlador").oninput=()=>elegirObservador($("observador").value);
$("ajustes").onsubmit=e=>{e.preventDefault();if(config)simular();};
$("ajustes").oninput=()=>{if(config){opcionesFormulario();mensaje("Hay cambios sin simular.");}};
$("ajustes").addEventListener("invalid",e=>{const seccion=e.target.closest("details");if(seccion)seccion.open=true;},true);
$("restaurar").onclick=()=>{if(config)elegir(tipo,true);};
for(const b of botones)b.onclick=()=>{if(config&&tipo!==b.dataset.tipo)elegir(b.dataset.tipo);};
for(const b of series)b.onclick=()=>{if(datos)cambiarSerie(b.dataset.serie,actual()[0]);};
const observador=new ResizeObserver(()=>{if(datos)actualizar(indice);});
for(const id of ["vista","graficas"])observador.observe($(id));
async function iniciar(){
  const r=await solicitar("/api/banco/config");
  if(!r.ok)throw new Error();
  config=await r.json();texto("transporte",config.ros2?"ROS 2":window.MLOPWeb?"Web":"Local");
  const q=new URLSearchParams(location.search), inicial=q.get("planta");
  const planta=Object.hasOwn(config.plantas,inicial)?inicial:"brazo";
  const prev=recuperarEnlace(planta,q);
  if(prev)ajustesPrevios[planta]=prev;
  elegir(planta);
  if(!prev)texto("uso-observador","Enlace con datos inválidos. Se cargaron los valores iniciales.");
}
iniciar().catch(()=>mensaje("No se pudo iniciar el banco. Recarga la página.",true));
