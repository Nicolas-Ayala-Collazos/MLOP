"use strict";
const $ = id => document.getElementById(id);
const ctx = $("robot").getContext("2d");
let piezas = [];
let ultimo = null;
let reproduccion = null;
let vistoFinal = false;

async function stl(url, brazo) {
  const respuesta = await fetch(url);
  if (!respuesta.ok) throw new Error("No se pudo descargar la malla.");
  const datos = new DataView(await respuesta.arrayBuffer());
  if (datos.byteLength < 84) throw new Error("STL incompleto.");
  const count = datos.getUint32(80, true);
  if (84 + 50*count !== datos.byteLength) throw new Error("STL inválido.");
  const vector = offset => [0,1,2].map(i => datos.getFloat32(offset+4*i, true));
  return Array.from({length:count}, (_, i) => {
    const a = 84+50*i;
    return {brazo, normal:vector(a), verts:[12,24,36].map(d => vector(a+d))};
  });
}
const dot = (a,b) => a.reduce((s,v,i)=>s+v*b[i],0);
function proyectar([x,y,z]) {
  return [341+2.50*(.92*x+.39*y), 370-2.50*(-.18*x+.42*y+.89*z), .37*x-.82*y+.45*z];
}
function dibujar(q, agente, detenido) {
  ctx.fillStyle = "#16283e";
  ctx.fillRect(0,0,760,465);
  ctx.strokeStyle = "#314963"; ctx.lineWidth = 1;
  for (let i=-80; i<=130; i+=15) {
    for (const [p,r] of [[[i,-66,0],[i,66,0]],[[-76,i/2,0],[130,i/2,0]]]) {
      const [x,y]=proyectar(p),[xx,yy]=proyectar(r);
      ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(xx,yy);ctx.stroke();
    }
  }
  const c=Math.cos(q),s=Math.sin(q);
  function rot([x,y,z], trasladar) {
    return [c*x-s*z,y,s*x+c*z+(trasladar?48:0)];
  }
  const luz = [-.16,-.55,.82];
  const color = detenido ? [225,134,93] : agente === 1 ? [69,202,152] : [77,161,246];
  const triangulos = piezas.map(t => {
    const puntos = t.verts.map(p=>proyectar(t.brazo?rot(p,true):p));
    const n = t.brazo?rot(t.normal,false):t.normal;
    return {puntos, visible:dot(n,[.37,-.82,.45])>0, prof:puntos.reduce((a,p)=>a+p[2],0)/3, brillo:.53+.47*Math.max(0,dot(n,luz)), color:t.brazo?color:[155,173,194]};
  }).filter(t=>t.visible).sort((a,b)=>a.prof-b.prof);
  for (const tri of triangulos) {
    const p=tri.puntos;
    ctx.fillStyle="rgb("+tri.color.map(v=>Math.round(v*tri.brillo)).join(",")+")";
    ctx.beginPath();ctx.moveTo(p[0][0],p[0][1]);ctx.lineTo(p[1][0],p[1][1]);ctx.lineTo(p[2][0],p[2][1]);ctx.closePath();ctx.fill();
    ctx.strokeStyle=ctx.fillStyle;ctx.lineWidth=.65;ctx.stroke();
  }
}
const grados = n => Number.isFinite(n) ? (n*180/Math.PI).toFixed(1)+"°" : "—";
function mostrar(s, modo) {
  if (!s) return;
  dibujar(s.posicion_rad || 0,s.turno,s.detenido);
  $("angulo").textContent=grados(s.posicion_rad);
  $("objetivo").textContent=grados(s.objetivo_rad);
  $("rust").textContent=String(s.ordenes_b_confirmadas ?? 0);
  $("ruta").textContent="Trayectoria confirmada: "+(s.traza || []).join(" → ");
  const fase=s.llego?"Meta confirmada":s.detenido?"Misión detenida":s.turno===1?"Rust tiene el turno":"Python tiene el turno";
  $("modo").textContent=modo+" · "+fase;
}
function repetir() {
  if (!ultimo?.historial?.length) return;
  reproduccion = {inicio:performance.now(), datos:ultimo.historial.slice()};
  $("vivo").disabled=false;
}
$("repetir").addEventListener("click", repetir);
$("vivo").addEventListener("click",()=>{
  reproduccion=null;
  $("vivo").disabled=true;
  mostrar(ultimo,"En vivo");
});
async function estado() {
  try {
    const res=await fetch("/api/estado");
    if (!res.ok) throw new Error();
    ultimo=await res.json();
    $("repetir").disabled=!ultimo.historial?.length;
    if (!vistoFinal && (ultimo.llego || ultimo.detenido) && ultimo.historial?.length>10) {
      vistoFinal=true;
      // Start a replay only when the visitor arrived after the mission was underway.
      if (primeraMuestra >= 2.0 || primeraMuestra === null) repetir();
    }
    if (primeraMuestra === null) primeraMuestra=ultimo.tiempo_s;
    if (!reproduccion) mostrar(ultimo,"En vivo");
  } catch {
    if (!reproduccion) $("modo").textContent="Sin señal de ROS 2. Revisa los logs de Docker.";
  } finally { setTimeout(estado,170); }
}
let primeraMuestra=null;
let anterior=0;
function animar(ahora) {
  if (reproduccion && ahora-anterior>=75) {
    anterior=ahora;
    const t=(ahora-reproduccion.inicio)/1000;
    const muestra=reproduccion.datos;
    const i=Math.min(muestra.length-1,Math.floor(t*10));
    mostrar(muestra[i],i===muestra.length-1?"Repetición terminada":"Repetición");
    if (i===muestra.length-1) reproduccion=null;
  }
  requestAnimationFrame(animar);
}
Promise.all([stl("/base.stl",false),stl("/brazo.stl",true)]).then(m=>{
  piezas=m.flat(); dibujar(0,0,false); estado(); requestAnimationFrame(animar);
}).catch(e=>{$("modo").textContent=e.message;});
