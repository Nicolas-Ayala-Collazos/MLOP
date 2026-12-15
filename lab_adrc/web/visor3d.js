"use strict";
const solicitar = window.MLOPWeb?.solicitar ?? window.fetch.bind(window);
const $=id=>document.getElementById(id);
const presets={
 brazo:{titulo:"Brazo rígido",alterno:"Torque limitado",ruta:"/api/simular",datos:{limite:.25,carga:.25,perturbacion:-.35}},
 bola:{titulo:"Bola sobre viga flexible",alterno:"Viga más rígida",ruta:"/api/fem",planta:"bola_viga",datos:{EI:.70}},
 pendulo:{titulo:"Péndulo doble invertido",alterno:"Sin resortes en las articulaciones",ruta:"/api/fem",planta:"pendulo_doble",datos:{suspension:0,suspension2:0}},
 cubo:{titulo:"Cubo con rueda de reacción",alterno:"Torque insuficiente",ruta:"/api/cubo",datos:{torque_max:.005,angulo_inicial:10}}
};
const planta=$("planta-3d"),ensayo=$("escenario-3d"),serie=$("serie-3d"),canvas=$("escena-3d"),tiempo=$("tiempo-3d"),play=$("play-3d");
const botones=[...document.querySelectorAll("[data-vista]")];
let datos=null,tipo,camara=Escena3D.camaras.iso.slice(),modo="iso",req=0,cuadro=0,drag=null,rotor=[];
const query=new URLSearchParams(location.search).get("planta");
if(Object.hasOwn(presets,query))planta.value=query;
function filas(){return tipo==="brazo"?datos[serie.value].muestras:datos.muestras;}
function num(x,n=2){return Number(x).toFixed(n).replace(".",",");}
function render(){
 if(!datos)return;
 const i=Math.max(0,Math.min(+tiempo.value,filas().length-1)),r=filas()[i];
 const s=Escena3D.escena(tipo,datos,i,serie.value,rotor[i]??0);
 Escena3D.render(canvas.getContext("2d"),canvas.width,canvas.height,s,camara,+$("zoom-3d").value);
 $("reloj-3d").textContent=num(r[0])+" s";
 $("detalle-3d").textContent=tipo==="brazo"?serie.value+" · ángulo "+num(r[1]*180/Math.PI,1)+"° · torque aplicado "+num(r[4],3)+" N·m":
 tipo==="bola"?"Bola "+num(r[1]*100,1)+" cm sobre el riel · flecha central "+num(r[3]*1000,1)+" mm":
 tipo==="pendulo"?"Eslabones "+num(r[1]*180/Math.PI,1)+"° y "+num(r[2]*180/Math.PI,1)+"° · flechas "+num(r[3]*1000,1)+" y "+num(r[4]*1000,1)+" mm":
 "Cubo "+num(r[1],1)+"° · velocidad de rueda "+num(r[3],1)+" rad/s";
}
function marcar(){for(const b of botones)b.setAttribute("aria-pressed",String(b.dataset.vista===modo));}
for(const b of botones)b.onclick=()=>{modo=b.dataset.vista;camara=Escena3D.camaras[modo].slice();marcar();render();};
function parar(){cancelAnimationFrame(cuadro);cuadro=0;play.textContent="Reproducir";}
async function cargar(){
 parar();const s=++req,eleccion=planta.value,p=presets[eleccion];
 if(!p)return;
 ensayo.options[1].textContent=p.alterno;
 $("control-3d").hidden=eleccion!=="brazo";
 $("estado-3d").textContent="Calculando ensayo…";play.disabled=true;
 try{
  const parametros=ensayo.value==="alterno"?p.datos:{};
  const payload=p.planta?{planta:p.planta,parametros}:parametros;
  const res=await solicitar(p.ruta,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const r=await res.json();if(s!==req)return;
  if(!res.ok)throw Error(r.error);
  datos=r;tipo=eleccion;rotor=[];
  if(tipo==="cubo"){
   let a=0;const m=r.muestras;
   rotor=m.map((z,i)=>i?(a+=(z[0]-m[i-1][0])*(z[3]+m[i-1][3])/2):0);
  }
  tiempo.max=filas().length-1;tiempo.value=0;play.disabled=false;
  $("titulo-3d").textContent=p.titulo;
  $("estado-3d").textContent=r.estado&&r.estado!=="completo"?"El ensayo se detuvo al salir del dominio del modelo.":"Ensayo listo.";
  history.replaceState(null,"","?planta="+tipo);
  render();
 }catch(e){if(s===req)$("estado-3d").textContent=e.message;}
}
$("ajustes-3d").onsubmit=e=>e.preventDefault();
planta.onchange=()=>{ensayo.value="base";cargar();};ensayo.onchange=cargar;
serie.onchange=render;tiempo.oninput=()=>{parar();render();};$("zoom-3d").oninput=render;
play.onclick=()=>{
 if(!datos)return;if(cuadro){parar();return;}
 const m=filas();let i=+tiempo.value,ini;if(i>=m.length-1)i=0;
 const t0=m[i][0];play.textContent="Pausar";
 const frame=ms=>{
  ini??=ms;const t=t0+(ms-ini)/1000;
  while(i<m.length-1&&m[i+1][0]<=t)i++;
  tiempo.value=i;render();if(i<m.length-1)cuadro=requestAnimationFrame(frame);else parar();
 };
 cuadro=requestAnimationFrame(frame);
};
canvas.onpointerdown=e=>{drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId);};
canvas.onpointermove=e=>{
 if(!drag)return;
 camara=[camara[0]+(e.clientX-drag[0])*.4,Math.max(-89.9,Math.min(89.9,camara[1]+(e.clientY-drag[1])*.35))];
 drag=[e.clientX,e.clientY];modo="libre";marcar();render();
};
canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=()=>{drag=null;};
marcar();cargar();
