"use strict";
const solicitar = window.MLOPWeb?.solicitar ?? window.fetch.bind(window);
const $=id=>document.getElementById(id);
const etiquetas={masa:"Masa del cuerpo (kg)",lado:"Arista (m)",inercia_rueda:"Inercia rotor (kg·m²)",
 gravedad:"Gravedad (m/s²)",viscosidad:"Viscosidad del pivote",torque_max:"Torque máximo (N·m)",
 velocidad_max:"Velocidad sin carga (rad/s)",angulo_inicial:"Ángulo inicial (°)",golpe:"Impulso externo (N·m)",duracion:"Duración (s)"};
let cfg,r,ocupado=false;
function preset(p){if(!cfg||ocupado)return;for(const [k,a] of Object.entries(cfg))$("c-"+k).value=p[k]??a[0];simular();}
$("c-base").onclick=()=>preset({});
$("c-caida").onclick=()=>preset({torque_max:.005,angulo_inicial:10});
$("c-form").onsubmit=e=>{e.preventDefault();simular();};
$("c-tiempo").oninput=mostrar;$("c-traza").onchange=mostrar;
async function simular(){
 if(ocupado||!$("c-form").reportValidity())return;
 ocupado=true;$("c-run").disabled=true;$("c-csv").disabled=true;$("c-estado").textContent="Calculando…";
 try{
  const p=Object.fromEntries(Object.keys(cfg).map(k=>[k,$("c-"+k).valueAsNumber]));
  const res=await solicitar("/api/cubo",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(p)});
  const datos=await res.json();if(!res.ok)throw Error(datos.error);r=datos;
  $("c-tiempo").max=r.muestras.length-1;$("c-tiempo").value=0;
  $("c-csv").disabled=false;
  $("c-estado").textContent=(r.estado==="completo"?"Ensayo completo. ":"Perdió el equilibrio. ")+(r.limitado?"Torque condicionado por el motor. ":"Sin recorte de torque. ")+"Residuo de energía máx.: "+r.max_residuo_J.toExponential(2)+" J";
  mostrar();
 }catch(e){$("c-estado").textContent=e.message;}
 finally{$("c-run").disabled=false;ocupado=false;}
}
function linea(c,puntos,color,w=2){c.beginPath();c.strokeStyle=color;c.lineWidth=w;puntos.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));c.stroke();}
function mostrar(){
 if(!r)return;
 const v=r.muestras[+$("c-tiempo").value],t=v[0],theta=v[1]*Math.PI/180;
 $("c-reloj").textContent=t.toFixed(2)+" s · "+v[1].toFixed(2)+"°";
 const a=$("c-vista"),c=a.getContext("2d"),x=a.width/2,y=a.height-33,k=150;
 c.clearRect(0,0,a.width,a.height);
 linea(c,[[30,y],[a.width-30,y]],"#758799");
 linea(c,[[x,y],[x,y-k]],"#445973");
 const rot=([X,Y])=>[x+X*Math.cos(theta)+Y*Math.sin(theta),y+X*Math.sin(theta)-Y*Math.cos(theta)];
 linea(c,[[0,0],[-k/2,k/2],[0,k],[k/2,k/2],[0,0]].map(rot),"#65dcf3",4);
 const [wx,wy]=rot([0,k/2]);c.beginPath();c.arc(wx,wy,k*.24,0,2*Math.PI);c.lineWidth=3;c.strokeStyle="#ffc16d";c.stroke();
 c.fillStyle="#ffc16d";c.font="14px system-ui";c.fillText("Rueda: "+v[3].toFixed(1)+" rad/s",20,29);
 const g=$("c-graf"),d=g.getContext("2d"),col=+$("c-traza").value;
 d.clearRect(0,0,g.width,g.height);
 const end=r.muestras.at(-1)[0]||1,lim=Math.max(1e-12,...r.muestras.map(row=>Math.abs(row[col])));
 const X=s=>86+s/end*(g.width-106),Y=m=>g.height/2-m/lim*(g.height*.37);
 d.fillStyle="#adbeda";d.font="13px system-ui";d.fillText(lim.toPrecision(3),8,Y(lim));d.fillText("0",8,Y(0));d.fillText((-lim).toPrecision(3),8,Y(-lim));d.fillText(end.toFixed(2)+" s",g.width-65,g.height-8);
 linea(d,[[X(0),Y(0)],[X(end),Y(0)]],"#50617b");
 if(end>1)linea(d,[[X(1),15],[X(1),g.height-24]],"#ffc16d",1);
 linea(d,r.muestras.map(z=>[X(z[0]),Y(z[col])]),"#65dcf3");
 linea(d,[[X(t),15],[X(t),g.height-24]],"#f1f7ff",1);
}
$("c-csv").onclick=()=>{
 if(!r)return;
 const csv=[r.columnas.join(","),...r.muestras.map(m=>m.join(","))].join("\n");
 const url=URL.createObjectURL(new Blob([csv],{type:"text/csv"})),a=document.createElement("a");a.href=url;a.download="cubo-inercial.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
};
solicitar("/api/cubo/config").then(r=>{if(!r.ok)throw Error("No cargaron los parámetros");return r.json();}).then(r=>{
 cfg=r;
 for(const [k,[d,lo,hi]] of Object.entries(cfg)){
  const l=document.createElement("label"),n=document.createElement("input");
  l.textContent=etiquetas[k];Object.assign(n,{id:"c-"+k,type:"number",min:lo,max:hi,value:d,step:"any",required:true});
  l.append(n);$("c-campos").append(l);
 }
 simular();
}).catch(e=>{$("c-estado").textContent=e.message;});
