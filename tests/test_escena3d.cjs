const assert=require("node:assert/strict");
const E=require("../lab_adrc/web/escena3d.js");
const {execFileSync}=require("node:child_process");
const datos=JSON.parse(execFileSync(process.env.PYTHON||"python",["-c",`
import json
from lab_adrc.modelo import simular
from lab_adrc.plantas_fem import simular_fem
from lab_adrc.cubo import simular_cubo
print(json.dumps(dict(brazo=simular({}),bola=simular_fem("bola_viga",{}),pendulo=simular_fem("pendulo_doble",{}),cubo=simular_cubo({}))))
`],{encoding:"utf8"}));
const d=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
for(const vista of Object.values(E.camaras)){
 const v=E.base(...vista),w=[v.hacia,v.derecha,v.arriba];
 for(let i=0;i<3;i++)for(let j=0;j<3;j++)assert.ok(Math.abs(d(w[i],w[j])-(i===j?1:0))<1e-12);
}
const camArr=E.proyeccion(E.camaras.arriba,600,440,[0,0,0],1,1),camAba=E.proyeccion(E.camaras.abajo,600,440,[0,0,0],1,1);
assert.ok(camArr.proyectar([0,0,1])[2]>0);
assert.ok(camAba.proyectar([0,0,1])[2]<0);
const camIso=E.proyeccion(E.camaras.iso,600,440,[0,0,0],1,1);
const [cx,cy]=camIso.proyectar([0,0,0]);
const dist=[0,1,2].map(i=>{const u=[0,0,0];u[i]=1;const [x,y]=camIso.proyectar(u);return Math.hypot(x-cx,y-cy);});
assert.ok(Math.max(...dist)-Math.min(...dist)<1e-10);
let marcas=0;
const ctx=new Proxy({}, {get:(o,k)=>o[k]??(()=>{marcas++;})});
for(const [tipo,r] of Object.entries(datos)){
 const n=(tipo==="brazo"?r.ADRC:r).muestras.length;
 const inicial=E.escena(tipo,r,0,"ADRC"),final=E.escena(tipo,r,Math.floor(n*.81),"ADRC",1);
 assert.notDeepEqual(inicial.f,final.f,tipo);
 assert.ok(final.f.length>=20);
 for(const vista of Object.values(E.camaras)){
  const proj=E.proyeccion(vista,600,440,final.centro,final.radio,1);
  for(const face of final.f)for(const p of face.p)assert.ok(proj.proyectar(p).every(Number.isFinite));
  const antes=marcas;E.render(ctx,600,440,final,vista,1);assert.ok(marcas>antes);
 }
}
console.log("4 plantas × 7 cámaras: proyección y render verificados; isométrica con escala uniforme.");
