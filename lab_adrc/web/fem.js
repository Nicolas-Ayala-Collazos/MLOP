"use strict";
const solicitar = window.MLOPWeb?.solicitar ?? window.fetch.bind(window);
const $=s=>document.getElementById(s);
const etiquetas={
 gravedad:"Gravedad (m/s²)",EI:"Rigidez EI₁ (N·m²)",EI2:"Rigidez EI₂ (N·m²)",
 masa_lineal:"Masa lineal 1 (kg/m)",masa_lineal2:"Masa lineal 2 (kg/m)",
 masa_bola:"Masa bola (kg)",viscosidad:"Amort. viscoso 1",viscosidad2:"Amort. viscoso 2",
 zeta:"Fracción de amort. modal",suspension:"Resorte de giro 1 (N·m/rad)",
 suspension2:"Resorte de giro 2 (N·m/rad)",carga:"Escalón de torque (N·m)",
 instante:"Inicio de torque (s)",duracion:"Duración (s)",elementos:"Elementos por viga",paso_ms:"Paso de integración (ms)"
};
let cfg, resultado, ocupado=false;
const form=$("fem-form"),select=$("planta-fem");
function campos(){
 $("fem-campos").replaceChildren();
 for(const k of cfg.campos[select.value]){
  const [defecto,lo,hi]=cfg.rangos[k],l=document.createElement("label"),n=document.createElement("input");
  l.textContent=(k==="viscosidad" ? (select.value==="bola_viga" ? "Viscosidad rodadura (N·s/m)" : "Viscosidad base (N·m·s/rad)") :
    k==="viscosidad2" ? (select.value==="bola_viga" ? "Viscosidad del apoyo (N·m·s/rad)" : "Viscosidad bisagra (N·m·s/rad)") : etiquetas[k]);
  Object.assign(n,{type:"number",name:k,id:"p-"+k,value:defecto,min:lo,max:hi,step:k==="elementos"?1:k==="paso_ms"?.5:"any",required:true});
  l.append(n);$("fem-campos").append(l);
 }
}
async function ejecutar(){
 if(ocupado||!form.reportValidity())return;
 ocupado=true;$("fem-run").disabled=true;select.disabled=true;$("fem-estado").textContent="Resolviendo matrices y trayectoria…";
 for(const id of ["fem-csv","fem-json"])$(id).disabled=true;
 try{
  const planta=select.value,parametros=Object.fromEntries(cfg.campos[planta].map(k=>[k,$("p-"+k).valueAsNumber]));
  const res=await solicitar("/api/fem",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({planta,parametros})});
  const r=await res.json();if(!res.ok)throw Error(r.error);
  resultado=r;$("senal").replaceChildren();
  r.columnas.slice(1).forEach((k,i)=>{let a=document.createElement("option");a.textContent=k;a.value=i+1;$("senal").append(a);});
  $("fem-tiempo").max=r.muestras.length-1;$("fem-tiempo").value=0;
  const razones={completo:"Ensayo completo.",salida_de_la_zona_lineal:"El péndulo salió del rango de la aproximación lineal.",
     salida_del_riel_o_del_rango_de_pequena_flexion:"La bola salió del riel o la viga excedió el rango de pequeña deformación."};
  $("fem-estado").textContent=razones[r.estado]??r.estado;
  $("modos").textContent=r.vigas.map((v,i)=>"Viga "+(i+1)+": primer modo elástico "+v.frecuencia_hz.toFixed(3)+" Hz (aislada, sin carga externa)").join(" · ");
  $("fem-residuo").textContent="Máximo |ΔE − trabajo + disipación|: "+r.max_residuo_energia_J.toExponential(3)+" J · paso "+(r.paso_s*1000)+" ms.";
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
function figuras(i){
 const a=$("fem-modos"),c=a.getContext("2d");
 c.clearRect(0,0,a.width,a.height);
 const x0=85,l=a.width-125,espacio=a.height/resultado.vigas.length;
 c.font="13px system-ui";
 resultado.vigas.forEach((v,j)=>{
  const y=espacio*(j+.81),altura=espacio*.56;
  const xy=t=>[x0+l*t,y-altura*modo(v,t)];
  linea(c,[[x0,y],[x0+l,y]],"#72839d");
  linea(c,Array.from({length:51},(_,k)=>xy(k/50)),j?"#ffc16d":"#65dcf3",3);
  for(let k=0;k<=v.elementos;k++){const [x,z]=xy(k/v.elementos);bola(c,x,z,3);}
  c.fillStyle="#aebed5";c.fillText("Viga "+(j+1),9,y);
  c.fillText(v.frecuencia_hz.toFixed(3)+" Hz",x0+4,y-10);
 });
 const b=$("fem-energia"),d=b.getContext("2d"),m=resultado.muestras,n=resultado.columnas.length;
 d.clearRect(0,0,b.width,b.height);
 const original=m[0][n-4], ts=m.at(-1)[0];
 const series=[
  [m.map(f=>f[n-4]-original),"#65dcf3"],
  [m.map(f=>f[n-3]),"#ffc16d"],
  [m.map(f=>f[n-2]),"#edf5fa"]];
 const lim=Math.max(1e-10,...series.flatMap(([s])=>s.map(Math.abs)));
 const X=t=>100+t/Math.max(.001,ts)*(b.width-115),Y=j=>b.height/2-j/lim*b.height*.39;
 d.font="12px system-ui";d.fillStyle="#aebed5";
 for(const k of [-1,0,1]){
  const y=Y(k*lim);d.fillText(k ? (k*lim).toExponential(2):"0",10,y);
  linea(d,[[100,y],[b.width-15,y]],"#384962");
 }
 if(resultado.instante_aplicado_s<=ts){
  d.setLineDash([4,4]);
  const x=X(resultado.instante_aplicado_s);
  linea(d,[[x,16],[x,b.height-23]],"#72839d");
  d.setLineDash([]);
 }
 series.forEach(([s,color])=>linea(d,m.map((f,j)=>[X(f[0]),Y(s[j])]),color,2));
 const x=X(m[i][0]);
 linea(d,[[x,16],[x,b.height-23]],"#eef6ff");
 d.fillText("0 s",100,b.height-7);d.fillText(ts.toFixed(2)+" s",b.width-55,b.height-7);
}
function dibujar(){
 if(!resultado)return;
 const ix=+$("fem-tiempo").value,r=resultado,f=r.muestras[ix],col=+$("senal").value;
 $("fem-reloj").textContent=f[0].toFixed(2)+" s";
 const a=$("fem-dibujo"),c=a.getContext("2d"),cx=a.width*.5,cy=a.height*.52;
 c.clearRect(0,0,a.width,a.height);
 const v=r.vigas[0];figuras(ix);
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
solicitar("/api/fem/config").then(r=>{if(!r.ok)throw Error("No cargaron los parámetros");return r.json();})
 .then(r=>{cfg=r;campos();ejecutar();}).catch(e=>{$("fem-estado").textContent=e.message;});
