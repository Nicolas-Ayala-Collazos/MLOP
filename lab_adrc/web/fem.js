"use strict";
const $=s=>document.getElementById(s);
const etiquetas={
 gravedad:"Gravedad (m/s²)",EI:"Rigidez EI₁ (N·m²)",EI2:"Rigidez EI₂ (N·m²)",
 masa_lineal:"Masa lineal 1 (kg/m)",masa_lineal2:"Masa lineal 2 (kg/m)",
 masa_bola:"Masa bola (kg)",viscosidad:"Amort. viscoso 1",viscosidad2:"Amort. viscoso 2",
 zeta:"Fracción de amort. modal",suspension:"Resorte de giro 1 (N·m/rad)",
 suspension2:"Resorte de giro 2 (N·m/rad)",carga:"Escalón de torque (N·m)",
 instante:"Inicio de torque (s)",duracion:"Duración (s)",elementos:"Elementos por viga"
};
let cfg, resultado, ocupado=false;
const form=$("fem-form"),select=$("planta-fem");
function campos(){
 $("fem-campos").replaceChildren();
 for(const k of cfg.campos[select.value]){
  const [defecto,lo,hi]=cfg.rangos[k],l=document.createElement("label"),n=document.createElement("input");
  l.textContent=(k==="viscosidad" ? (select.value==="bola_viga" ? "Viscosidad rodadura (N·s/m)" : "Viscosidad base (N·m·s/rad)") :
    k==="viscosidad2" ? (select.value==="bola_viga" ? "Viscosidad del apoyo (N·m·s/rad)" : "Viscosidad bisagra (N·m·s/rad)") : etiquetas[k]);
  Object.assign(n,{type:"number",name:k,id:"p-"+k,value:defecto,min:lo,max:hi,step:k==="elementos"?1:"any",required:true});
  l.append(n);$("fem-campos").append(l);
 }
}
async function ejecutar(){
 if(ocupado||!form.reportValidity())return;
 ocupado=true;$("fem-run").disabled=true;select.disabled=true;$("fem-estado").textContent="Resolviendo matrices y trayectoria…";
 for(const id of ["fem-csv","fem-json"])$(id).disabled=true;
 try{
  const planta=select.value,parametros=Object.fromEntries(cfg.campos[planta].map(k=>[k,$("p-"+k).valueAsNumber]));
  const res=await fetch("/api/fem",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({planta,parametros})});
  const r=await res.json();if(!res.ok)throw Error(r.error);
  resultado=r;$("senal").replaceChildren();
  r.columnas.slice(1).forEach((k,i)=>{let a=document.createElement("option");a.textContent=k;a.value=i+1;$("senal").append(a);});
  $("fem-tiempo").max=r.muestras.length-1;$("fem-tiempo").value=0;
  const razones={completo:"Ensayo completo.",salida_de_la_zona_lineal:"El péndulo salió del rango de la aproximación lineal.",
     salida_del_riel_o_del_rango_de_pequena_flexion:"La bola salió del riel o la viga excedió el rango de pequeña deformación."};
  $("fem-estado").textContent=razones[r.estado]??r.estado;
  $("modos").textContent=r.vigas.map((v,i)=>"Viga "+(i+1)+": primer modo elástico "+v.frecuencia_hz.toFixed(3)+" Hz (aislada, sin carga externa)").join(" · ");
  for(const id of ["fem-csv","fem-json"])$(id).disabled=false;
  dibujar();
 }catch(e){$("fem-estado").textContent=e.message;} finally{ocupado=false;select.disabled=false;$("fem-run").disabled=false;}
}
form.onsubmit=e=>{e.preventDefault();ejecutar();};
select.onchange=()=>{campos();ejecutar();};
$("fem-tiempo").oninput=dibujar;
$("senal").onchange=dibujar;
function exportar(nombre,datos,tipo){
 const url=URL.createObjectURL(new Blob([datos],{type:tipo})),a=document.createElement("a");
 a.href=url;a.download=nombre;a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
}
$("fem-json").onclick=()=>{if(resultado)exportar(resultado.planta+".json",JSON.stringify(resultado,null,2),"application/json");};
$("fem-csv").onclick=()=>{if(resultado)exportar(resultado.planta+".csv",[resultado.columnas.join(","),...resultado.muestras.map(row=>row.join(","))].join("\n"),"text/csv");};
function modo(v,s){
 const i=Math.min(Math.floor(s*v.elementos),v.elementos-1),t=s*v.elementos-i,h=v.largo_m/v.elementos,q=v.modo.slice(2*i,2*i+4);
 return (1-3*t*t+2*t**3)*q[0]+h*(t-2*t*t+t**3)*q[1]+(3*t*t-2*t**3)*q[2]+h*(-t*t+t**3)*q[3];
}
function linea(c,puntos,color,width=2){
 c.beginPath();c.strokeStyle=color;c.lineWidth=width;
 puntos.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));c.stroke();
}
function bola(c,x,y,r){c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle="#ffc16d";c.fill();}
function dibujar(){
 if(!resultado)return;
 const ix=+$("fem-tiempo").value,r=resultado,f=r.muestras[ix],col=+$("senal").value;
 $("fem-reloj").textContent=f[0].toFixed(2)+" s";
 const a=$("fem-dibujo"),c=a.getContext("2d"),cx=a.width*.5,cy=a.height*.52;
 c.clearRect(0,0,a.width,a.height);
 const v=r.vigas[0];
 const escala=r.planta==="bola_viga" ? 990 : 365;
 if(r.planta==="bola_viga"){
  const [t,x,al,eta]=f,L=v.largo_m;
  const perfil=s=>[cx+escala*(s-.5)*L,cy+escala*((s-.5)*L*Math.sin(al)+eta*modo(v,s))];
  linea(c,[[cx-L*escala/2,cy],[cx+L*escala/2,cy]],"#50617b");
  linea(c,Array.from({length:41},(_,j)=>perfil(j/40)),"#65dcf3",5);
  const [bX,bY]=perfil(Math.max(0,Math.min(1,x/L)));
  bola(c,bX,bY-9,9);
 }else{
  let x=cx,y=a.height-25;
  for(let j=0;j<2;j++){
   const vj=r.vigas[j],theta=f[1+j],eta=f[3+j];
   const perfil=s=>[x+escala*(vj.largo_m*s*theta+eta*modo(vj,s)),y-escala*vj.largo_m*s];
   linea(c,Array.from({length:31},(_,i)=>perfil(i/30)),j?"#65dcf3":"#ffc16d",5);
   bola(c,x,y,5);[x,y]=perfil(1);
  }
  linea(c,[[cx,a.height-25],[cx,a.height-248]],"#50617b");
 }
 const g=$("fem-traza"),d=g.getContext("2d");d.clearRect(0,0,g.width,g.height);
 const vals=r.muestras.map(row=>row[col]),lim=Math.max(.000001,...vals.map(Math.abs));
 const X=t=>75+t/Math.max(.01,r.muestras.at(-1)[0])*(g.width-95),Y=y=>g.height/2-y/lim*(g.height*.37);
 d.fillStyle="#adbeda";d.font="12px system-ui";
 d.fillText(lim.toPrecision(4),7,Y(lim));d.fillText("0",7,Y(0));d.fillText((-lim).toPrecision(4),7,Y(-lim));
 d.fillText("0 s",75,g.height-10);d.fillText(r.muestras.at(-1)[0].toFixed(2)+" s",g.width-60,g.height-10);
 linea(d,[[75,Y(0)],[g.width-20,Y(0)]],"#50617b");
 linea(d,r.muestras.map(row=>[X(row[0]),Y(row[col])]),"#65dcf3");
 linea(d,[[X(f[0]),15],[X(f[0]),g.height-24]],"#f1f7ff");
}
fetch("/api/fem/config").then(r=>{if(!r.ok)throw Error("No cargaron los parámetros");return r.json();})
 .then(r=>{cfg=r;campos();ejecutar();}).catch(e=>{$("fem-estado").textContent=e.message;});
