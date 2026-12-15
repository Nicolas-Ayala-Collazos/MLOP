"use strict";
const solicitar = window.MLOPWeb?.solicitar ?? window.fetch.bind(window);
const $=id=>document.getElementById(id);
const campos={
 carga:["Carga (kg)",.12,0,.5,.01],viscosidad:["Viscosidad (N·m·s/rad)",.04,0,.15,.005],
 gravedad:["Gravedad (m/s²)",9.81,0,15,.01],objetivo:["Ángulo objetivo (°)",30,-60,60,1],
 perturbacion:["Escalón externo (N·m)",-.18,-1,1,.01],instante:["Inicio de carga (s)",2,0,9,.1],
 duracion:["Duración (s)",6,2,10,.1],limite:["Límite de torque (N·m)",1.5,.1,3,.05],
 wc:["Banda del control (rad/s)",5,1,10,.1],wo:["Banda del observador (rad/s)",20,5,50,.1],
 escala_b0:["Factor de ganancia b₀",1,.5,2,.05]
};
const colores={PD:"#ffc16d",ADRC:"#65dcf3"};
let datos, cuadro=0;
for(const [i,[key,[titulo,v,min,max,step]]] of Object.entries(campos).entries()){
 const l=document.createElement("label"), n=document.createElement("input");
 n.id=key; n.name=key;n.type="number";n.required=true;
 Object.assign(n,{value:v,min,max,step});l.textContent=titulo;l.append(n);$(i<7?"planta":"control").append(l);
}
function preset(valores){if($("simular").disabled)return;for(const [k,d] of Object.entries(campos)) $(k).value=valores[k]??d[1];ejecutar();}
$("base").onclick=()=>preset({});
$("pesado").onclick=()=>preset({carga:.35,perturbacion:-.4,gravedad:9.81});
$("tope").onclick=()=>preset({limite:.25,carga:.25,perturbacion:-.35});
$("parametros").onsubmit=e=>{e.preventDefault();ejecutar();};
async function ejecutar(){
 if($("simular").disabled || !$("parametros").reportValidity()) return;
 parar();$("simular").disabled=true;$("estado").textContent="Calculando…";
 try{
  const valores=Object.fromEntries(Object.keys(campos).map(k=>[k,$(k).valueAsNumber]));
  const r=await solicitar("/api/simular",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(valores)});
  const a=await r.json();if(!r.ok)throw Error(a.error);
  datos=a;$("tiempo").max=a.ADRC.muestras.length-1;
  $("tiempo").value=a.ADRC.muestras.findIndex(m=>m[0]>=a.parametros.instante);
  $("csv").disabled=false;mostrar();
  $("estado").textContent="Ensayo listo. Cambia un parámetro y vuelve a simular para comparar.";
 }catch(e){$("estado").textContent=e.message;}
 finally{$("simular").disabled=false;}
}
function canvas(id){const o=$(id),c=o.getContext("2d");c.clearRect(0,0,o.width,o.height);return [c,o.width,o.height];}
function linea(c,x,y,x2,y2,color,w=1){c.beginPath();c.strokeStyle=color;c.lineWidth=w;c.moveTo(x,y);c.lineTo(x2,y2);c.stroke();}
function bola(c,x,y,r,color){c.beginPath();c.fillStyle=color;c.arc(x,y,r,0,Math.PI*2);c.fill();}
function pintura(i){
 const [c,w,h]=canvas("brazo"),x=w*.43,y=h*.57,l=Math.min(w,h)*.35;
 for(let yy=25;yy<h;yy+=24)linea(c,0,yy,w,yy,"#213246");
 for(let xx=20;xx<w;xx+=24)linea(c,xx,0,xx,h,"#213246");
 linea(c,x,y,x+l,y,"#677687");bola(c,x,y,12,"#d3e1f0");
 for(const serie of ["PD","ADRC"]){
  const q=datos[serie].muestras[i][1],px=x+l*Math.cos(q),py=y-l*Math.sin(q);
  linea(c,x,y,px,py,colores[serie],serie==="PD"?9:4);if(datos.parametros.carga>0)bola(c,px,py,4+12*datos.parametros.carga,colores[serie]);
 }
 c.fillStyle="#b0c7df";c.font="14px system-ui";c.fillText("Vista lateral · carga sintética en la punta",18,25);
}
function grafica(id,col,factor,i,ref){
 const [c,w,h]=canvas(id),x0=60,y0=17,dx=w-x0-18,dy=h-y0-31,fin=datos.parametros.duracion;
 const ys=Object.keys(colores).flatMap(s=>datos[s].muestras.map(m=>m[col]*factor));
 if(ref!==undefined)ys.push(ref);else ys.push(0);
 const lo=Math.min(...ys),hi=Math.max(...ys),pad=Math.max((hi-lo)*.12,col===1?.25:.02);
 const min=lo-pad,max=hi+pad,X=t=>x0+dx*t/fin,Y=v=>y0+dy*(max-v)/(max-min);
 c.font="12px system-ui";c.fillStyle="#abc0d9";
 for(let j=0;j<=4;j++){
  const yy=y0+j*dy/4,xx=x0+j*dx/4;
  linea(c,x0,yy,x0+dx,yy,"#314159");
  c.fillText((max-(max-min)*j/4).toFixed(col===1?1:2),6,yy+4);
  c.fillText((fin*j/4).toFixed(1)+" s",xx-12,h-8);
 }
 c.setLineDash([5,5]);linea(c,X(datos.parametros.instante),y0,X(datos.parametros.instante),y0+dy,"#95abc1");
 if(ref!==undefined)linea(c,x0,Y(ref),x0+dx,Y(ref),"#95abc1");
 c.setLineDash([]);
 for(const [s,color] of Object.entries(colores)){
  c.beginPath();c.strokeStyle=color;c.lineWidth=2;
  datos[s].muestras.forEach((m,k)=>{const xx=X(m[0]),yy=Y(m[col]*factor);if(k)c.lineTo(xx,yy);else c.moveTo(xx,yy);});c.stroke();
 }
 const t=datos.ADRC.muestras[i][0];linea(c,X(t),y0,X(t),y0+dy,"#eef7ff");
}
function reproducir(i){
 const t=datos.ADRC.muestras[i][0];$("reloj").textContent=t.toFixed(2)+" s";
 pintura(i);grafica("angulo",1,180/Math.PI,i,datos.parametros.objetivo);grafica("torque",4,1,i);
}
function mostrar(){
 const t=document.createElement("table");
 const fila=(tag,vs)=>{const f=t.insertRow();vs.forEach(v=>{let c=document.createElement(tag);c.textContent=v;f.append(c);});};
 fila("th",["Control","Pico de error","Recuperación","Saturación"]);
 for(const s of Object.keys(colores)){
  const a=datos[s];fila("td",[s,a.pico_deg.toFixed(2)+"°",a.recuperacion_s===null?"No se estabilizó":a.recuperacion_s.toFixed(2)+" s",a.saturacion_pct.toFixed(1)+" %"]);
 }
 $("metricas").replaceChildren(t);reproducir(+$("tiempo").value);
}
$("tiempo").oninput=()=>{parar();if(datos)reproducir(+$("tiempo").value);};
function parar(){cancelAnimationFrame(cuadro);cuadro=0;$("animar").textContent="Reproducir";}
$("animar").onclick=()=>{
 if(!datos)return;
 if(cuadro){parar();return;}
 let inicio, i=+$("tiempo").value,n=datos.ADRC.muestras.length-1;
 if(i===n)i=0;
 const desde=datos.ADRC.muestras[i][0];
 $("animar").textContent="Pausar";
 function frame(ms){inicio??=ms;const t=desde+(ms-inicio)/1000;
  while(i<n&&datos.ADRC.muestras[i+1][0]<=t)i++;
  $("tiempo").value=i;reproducir(i);
  if(i<n)cuadro=requestAnimationFrame(frame);else parar();
 }
 cuadro=requestAnimationFrame(frame);
};
$("csv").onclick=()=>{
 if(!datos)return;
 let csv=["control,"+datos.columnas.join(",")];
 for(const s of Object.keys(colores))for(const m of datos[s].muestras)csv.push([s,...m].join(","));
 const url=URL.createObjectURL(new Blob([csv.join("\n")+"\n"],{type:"text/csv"})),a=document.createElement("a");
 a.href=url;a.download="mlop-adrc.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
};
ejecutar();
