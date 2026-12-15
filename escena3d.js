/* Geometry in SI; orthographic software renderer, no remote dependencies. */
"use strict";
const Escena3D=(()=>{
 const sub=(a,b)=>a.map((v,i)=>v-b[i]), add=(a,b)=>a.map((v,i)=>v+b[i]);
 const mul=(a,k)=>a.map(v=>v*k), dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
 const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
 const unit=a=>mul(a,1/(Math.hypot(...a)||1));
 const camaras={
  iso:[45,Math.atan(1/Math.sqrt(2))*180/Math.PI],frente:[-90,0],atras:[90,0],
  izquierda:[180,0],derecha:[0,0],arriba:[-90,90],abajo:[-90,-90]};
 function base(yaw,pitch){
  const a=yaw*Math.PI/180,e=pitch*Math.PI/180;
  const hacia=[Math.cos(a)*Math.cos(e),Math.sin(a)*Math.cos(e),Math.sin(e)];
  const derecha=[-Math.sin(a),Math.cos(a),0];
  return {hacia,derecha,arriba:cross(hacia,derecha)};
 }
 function cara(f,p,c){f.push({p,c});}
 function caja(f,centro,tamano,c,trans=v=>v){
  const p=[[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]]
   .map(v=>trans(add(centro,v.map((n,i)=>n*tamano[i]/2))));
  for(const ids of [[3,2,1,0],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]])cara(f,ids.map(i=>p[i]),c);
 }
 function perfil(f,a,b,w,h,c){
  const x=unit(sub(b,a)),z=unit(cross(x,[0,1,0]));
  caja(f,[0,0,0],[Math.hypot(...sub(b,a)),w,h],c,
   ([u,v,t])=>add(mul(add(a,b),.5),add(mul(x,u),add([0,v,0],mul(z,t)))));
 }
 function tubo(f,o,r,l,c,spokes=0){
  const n=30, borde=(i,s)=>add(o,[r*Math.cos(i*2*Math.PI/n),s*l/2,r*Math.sin(i*2*Math.PI/n)]);
  for(let i=0;i<n;i++){
   cara(f,[borde(i,-1),borde(i+1,-1),borde(i+1,1),borde(i,1)],c);
   for(const s of [-1,1])cara(f,[add(o,[0,s*l/2,0]),borde(i,s),borde(i+1,s)],c);
  }
  if(spokes!==null&&Number.isFinite(spokes)){
   for(const s of [-1,1])for(let i=0;i<3;i++){
    const a=spokes+i*Math.PI*2/3;
    const b=add(o,[r*.88*Math.cos(a),s*(l/2+.00025),r*.88*Math.sin(a)]);
    cara(f,[add(o,[0,s*(l/2+.00025),0]),b,add(b,[.002,0,.001])],"#fff1c6");
   }
  }
 }
 function esfera(f,o,r,c){
  const v=(i,j)=>{const a=i*Math.PI/10,b=j*2*Math.PI/24;return add(o,[r*Math.sin(a)*Math.cos(b),r*Math.sin(a)*Math.sin(b),r*Math.cos(a)]);};
  for(let i=0;i<10;i++)for(let j=0;j<24;j++){
   const pts=[v(i,j),v(i+1,j),v(i+1,j+1),v(i,j+1)];
   if(i===0)pts.splice(3,1);
   if(i===9)pts.splice(2,1);
   cara(f,pts,c);
  }
 }
 function modo(v,s){
  const n=v.elementos,k=Math.min(n-1,Math.max(0,Math.floor(s*n))),u=s*n-k,h=v.largo_m/n;
  return dot([(1-3*u*u+2*u**3),h*(u-2*u*u+u**3),3*u*u-2*u**3,h*(-u*u+u**3)],v.modo.slice(2*k,2*k+4));
 }
 // A continuous strip of cross sections instead of disconnected short boxes.
 function viga(f,p,w,h,c){
  const pts=p.map((q,i)=>{
   const tang=unit(sub(p[Math.min(i+1,p.length-1)],p[Math.max(0,i-1)]));
   const n=mul(unit(cross(tang,[0,1,0])),h/2);
   return [add(add(q,n),[0,w/2,0]),add(sub(q,n),[0,w/2,0]),
           add(sub(q,n),[0,-w/2,0]),add(add(q,n),[0,-w/2,0])];
  });
  cara(f,pts[0],c);cara(f,pts.at(-1),c);
  for(let i=0;i<pts.length-1;i++)for(let j=0;j<4;j++){
   const k=(j+1)%4;cara(f,[pts[i][j],pts[i][k],pts[i+1][k],pts[i+1][j]],c);
  }
 }
 function escena(tipo,r,i,serie,rotor=0){
  const f=[],cian="#45cde3",metal="#526b86",ambar="#efaa56";
  if(tipo==="brazo"){
   const q=r[serie].muestras[i][1],p=[0,0,.072],l=.25;
   caja(f,[.012,0,.014],[.112,.14,.028],metal);
   for(const side of [-1,1])caja(f,[0,side*.042,.046],[.038,.015,.074],metal);
   perfil(f,p,[l*Math.cos(q),0,p[2]+l*Math.sin(q)],.045,.024,cian);
   tubo(f,p,.025,.115,ambar,null);
   if(r.parametros.carga>0)caja(f,[l*Math.cos(q),0,p[2]+l*Math.sin(q)],[.04,.064,.044],ambar);
   return {f,centro:[.09,0,.12],radio:.22,piso:0};
  }
  if(tipo==="bola"){
   const [,x,a,e]=r.muestras[i],b=r.vigas[0],L=b.largo_m;
   const p=s=>[(s-.5)*L*Math.cos(a),0,.105-(s-.5)*L*Math.sin(a)-e*modo(b,s)];
   const punto=p(Math.max(0,Math.min(1,x/L)));
   caja(f,[0,0,.012],[.20,.16,.024],metal);
   caja(f,[0,0,.050],[.036,.046,.076],metal);
   tubo(f,[0,0,.091],.015,.105,ambar,null);
   viga(f,Array.from({length:33},(_,j)=>p(j/32)),.064,.014,cian);
   esfera(f,add(punto,[0,0,.031]),.023,ambar);
   return {f,centro:[0,0,.095],radio:.24,piso:0};
  }
  if(tipo==="pendulo"){
   const row=r.muestras[i];
   let p=[0,0,.052];
   caja(f,[0,0,.013],[.20,.16,.026],metal);
   for(const s of [-1,1])caja(f,[0,.054*s,.035],[.045,.019,.049],metal);
   for(let j=0;j<2;j++){
    const b=r.vigas[j],a=row[1+j],e=row[3+j];
    const pts=Array.from({length:29},(_,k)=>{const h=b.largo_m*k/28;return add(p,[h*a+e*modo(b,k/28),0,h]);});
    tubo(f,p,.021,.134-.045*j,ambar,null);
    viga(f,pts,.047-.010*j,.022-.005*j,j?"#6bb1f3":cian);
    p=pts.at(-1);
   }
   return {f,centro:[0,0,.34],radio:.37,piso:0};
  }
  const row=r.muestras[i],a=row[1]*Math.PI/180,l=r.parametros.lado;
  const convertir=([x,y,z])=>{const ang=a+Math.PI/4,u=x-l/2,v=z-l/2;
   return [u*Math.cos(ang)+v*Math.sin(ang)+l/Math.sqrt(2)*Math.sin(a),y,-u*Math.sin(ang)+v*Math.cos(ang)+l/Math.sqrt(2)*Math.cos(a)];};
  // Open frame intentionally exposes the rotor; not a detailed mechanical CAD.
  for(const x of [0,l])for(const y of [-l/2,l/2])perfil(f,convertir([x,y,0]),convertir([x,y,l]),l*.09,l*.09,cian);
  for(const z of [0,l])for(const y of [-l/2,l/2])perfil(f,convertir([0,y,z]),convertir([l,y,z]),l*.09,l*.09,cian);
  for(const x of [0,l])for(const z of [0,l])caja(f,[x,0,z],[l*.08,l,l*.08],metal,convertir);
  const o=convertir([l/2,0,l/2]);
  tubo(f,o,l*.31,l*.17,ambar,rotor-a);
  tubo(f,o,l*.078,l*.89,metal,null);
  return {f,centro:[0,0,l*.66],radio:l*.91,piso:0};
 }
 function proyeccion(vista,w,h,centro,radio,zoom){
  const {hacia,derecha,arriba}=base(...vista),escala=Math.min(w,h)*.44/radio*zoom;
  return {
   proyectar(p){let d=sub(p,centro);return [w/2+escala*dot(d,derecha),h/2-escala*dot(d,arriba),dot(d,hacia)];},
   hacia
  };
 }
 function render(ctx,w,h,s,vista,zoom){
  const {proyectar,hacia}=proyeccion(vista,w,h,s.centro,s.radio,zoom);
  const line=(a,b,color,width=1)=>{
   ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=width;ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0],b[1]);ctx.stroke();
  };
  ctx.clearRect(0,0,w,h);ctx.fillStyle="#0d1928";ctx.fillRect(0,0,w,h);
  const r=s.radio*1.13;
  for(let i=-5;i<=5;i++){
   const d=i*r/5;
   line(proyectar([s.centro[0]-r,d,s.piso]),proyectar([s.centro[0]+r,d,s.piso]),"#233b50");
   line(proyectar([s.centro[0]+d,-r,s.piso]),proyectar([s.centro[0]+d,r,s.piso]),"#233b50");
  }
  const luz=unit([.5,-.8,1.3]);
  s.f.map(face=>{
   const p=face.p.map(proyectar),n=unit(cross(sub(face.p[1],face.p[0]),sub(face.p[2],face.p[0])));
   return {p,d:p.reduce((a,x)=>a+x[2],0)/p.length,c:face.c,b:.57+.37*Math.abs(dot(n,luz))+.06*Math.abs(dot(n,hacia))};
  }).sort((a,b)=>a.d-b.d).forEach(({p,c,b})=>{
   const rgb=c.slice(1).match(/../g).map(x=>Math.round(parseInt(x,16)*b));
   ctx.beginPath();p.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
   ctx.fillStyle="rgb("+rgb.join(",")+")";ctx.fill();ctx.strokeStyle=ctx.fillStyle;ctx.lineWidth=.6;ctx.stroke();
  });
  const {derecha,arriba}=base(...vista);
  for(const [i,c,l] of [[0,"#ff8c8c","X"],[1,"#8ce5a7","Y"],[2,"#86bbff","Z"]]){
   const p=[44+28*derecha[i],h-40-28*arriba[i]];
   line([44,h-40],p,c,2);
   if(Math.hypot(derecha[i],arriba[i])>.2){ctx.fillStyle=c;ctx.font="bold 12px sans-serif";ctx.fillText(l,p[0]+4,p[1]-3);}
  }
 }
 return {camaras,base,escena,proyeccion,render,modo};
})();
if(typeof module!=="undefined")module.exports=Escena3D;
