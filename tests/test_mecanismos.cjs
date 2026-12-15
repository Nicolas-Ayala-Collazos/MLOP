/* Prueba las mallas del banco con estados producidos por el integrador. */
const assert=require("node:assert/strict");
const {execFileSync}=require("node:child_process");
global.Escena3D=require("../lab_adrc/web/escena3d.js");
const {construir,dibujar}=require("../lab_adrc/web/mecanismos.js");
const datos=JSON.parse(execFileSync(process.env.PYTHON||"python",["-c",`
import json
from lab_adrc.banco import PLANTAS,simular_banco
def ejemplo(p):
    ajustes={"duracion":1.45,"instante":.3,"relevo":.7}
    if p=="brazo":
        ajustes.update(longitud=.34,objetivo=-45,fuerza_z=-.1)
    control={"brazo":"GPI","pendulo":"PID","bola":"ESTADOS","cubo":"ADRC"}[p]
    r=simular_banco({"planta":p,"parametros":ajustes,"controlador":control,
                     "observador":"Kalman","referencia":{"controlador":"ADRC"}})
    for k in [r["principal"],"base"]:
        r[k]["muestras"]=r[k]["muestras"][::10]
    return r
print(json.dumps({p:ejemplo(p) for p in PLANTAS}))
`],{encoding:"utf8"}));
global.window={devicePixelRatio:1};
let pintados=0;
function canvas(){
  const c={clientWidth:400,clientHeight:310};
  const ctx=new Proxy({
    canvas:c,
    measureText:t=>({width:t.length*6}),
    createRadialGradient:()=>({addColorStop(){}}),
    createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),
    putImageData:imagen=>{pintados=imagen.data.reduce((n,x,i)=>n+Number(i%4===3&&x>0),0);}
  },{get:(o,k)=>o[k]??(()=>{})});
  c.getContext=()=>ctx;
  return c;
}
for(const [tipo,r] of Object.entries(datos)){
  const filas=r[r.principal].muestras;
  const s=construir(r,filas[0]), f=construir(r,filas[5]);
  assert.ok(s.caras.length>200);
  assert.deepEqual(s.centro,f.centro);
  assert.equal(s.radio,f.radio);
  assert.ok(s.caras.every(c=>c.vertices.flat().every(Number.isFinite)));
  if(tipo==="brazo"){
    assert.ok(Math.abs(Math.hypot(...s.punta.map((v,i)=>v-s.accion[i]))-r.parametros.longitud)<1e-9);
    assert.ok(s.punta[2]>0);
    assert.notDeepEqual(s.punta,f.punta);
  }
  if(tipo==="pendulo"||tipo==="bola"){
    const nodos=r.modelo.vigas.reduce((n,v)=>n+v.elementos+1,0);
    assert.equal(f.nodos.length,nodos);
    assert.notDeepEqual(f.nodos,construir(r,filas[5],3).nodos);
  }
  if(tipo==="cubo"){
    assert.notDeepEqual(s.caras,f.caras);
    assert.deepEqual(f.juntas[0][0],[0,0,0]);
    const v=filas[5].slice();v[4]+=.23;
    assert.notDeepEqual(f.caras,construir(r,v).caras);
  }
  for(const vista of Object.values(Escena3D.camaras)){
    pintados=0;
    dibujar([canvas(),canvas(),canvas()],r,filas[5],{vista,zoom:1,guias:true,fuerzas:true});
    assert.ok(pintados>500,tipo+" "+vista+" sin superficies visibles");
  }
}
console.log("Banco · cuatro mecanismos, mallas y 28 proyecciones con profundidad verificadas.");
