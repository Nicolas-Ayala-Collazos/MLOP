/* Piezas paramétricas en metros. La malla solo lee el estado del integrador. */
"use strict";
const Mecanismos = (() => {
  const {sin, cos, PI, hypot} = Math;
  const X=[1,0,0], Y=[0,1,0], Z=[0,0,1];
  const mas=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
  const por=(a,m)=>[a[0]*m,a[1]*m,a[2]*m];
  const av=(a,b,m)=>mas(a,por(b,m));
  const resta=(a,b)=>av(a,b,-1);
  const punto=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  const cruz=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const norma=v=>por(v,1/(hypot(...v)||1));
  const acero=[158,181,201], luz=[220,232,242], grafito=[69,87,110], negro=[33,46,63];
  const azul=[30,173,212], laton=[255,164,53], azul2=[66,125,213];
  // Una misma bancada y encuadre para todo el recorrido de las dos series.
  const bancadas=new WeakMap();
  function bancada(r,L){
    if(!bancadas.has(r)){
      const alturas=[...r[r.principal].muestras,...r.base.muestras].map(f=>L*sin(f[1]));
      const h=Math.max(.084,.055-Math.min(...alturas));
      const superior=h+Math.max(.04,Math.max(...alturas)+.04);
      const centro=[.36*L,0,superior*.5];
      const radio=Math.max(.59*L+.046,superior*.56);
      bancadas.set(r,{h,centro,radio});
    }
    return bancadas.get(r);
  }

  function construir(r, fila, factor=1) {
    const caras=[], juntas=[], nodos=[], guias=[], p=r.parametros;
    const eje=r.planta==="bola"?"mm":"deg";
    const objetivo=r.trayectoria?fila[r.base.columnas.indexOf("consigna_"+eje)]:(p.objetivo??0);
    let centro, radio, accion, punta, gravedad, fuerza, signo=1;
    function cara(vertices,color) {
      const [a,b,c]=vertices;
      caras.push({vertices,color,n:norma(cruz(resta(b,a),resta(c,a)))});
    }
    // Herramientas de taller: perfiles por secciones, cubos y cuerpos de revolución.
    function unir(a,b,color) {
      for (let j=0;j<a.length;j++) {
        const k=(j+1)%a.length;
        cara([a[j],a[k],b[k],b[j]],color);
      }
    }
    function seccion(o,u,v,w,h) {
      return [[-1,-1],[1,-1],[1,1],[-1,1]].map(([i,j])=>av(av(o,u,i*w/2),v,j*h/2));
    }
    function barra(a,b,w,h,color,ancho=Y) {
      const dir=norma(resta(b,a)), v=norma(cruz(dir,ancho)), u=cruz(v,dir);
      const s=seccion(a,u,v,w,h), t=seccion(b,u,v,w,h);
      unir(s,t,color); cara(s,color); cara(t,color);
    }
    function caja(o,w,d,h,color) {
      barra(av(o,X,-w/2),av(o,X,w/2),d,h,color);
    }
    function cilindro(o,r,l,color,eje=Y,n=36) {
      const u=norma(cruz(eje,Math.abs(eje[2])>.9?X:Z)), v=cruz(u,eje);
      const aro=(dir,radio)=>Array.from({length:n},(_,i)=>{
        const a=i*2*PI/n;
        return av(av(av(o,eje,dir),u,radio*cos(a)),v,radio*sin(a));
      });
      const ch=Math.min(l*.16,r*.09);
      const a=aro(-l/2,r-ch), b=aro(-l/2+ch,r), c=aro(l/2-ch,r), d=aro(l/2,r-ch);
      unir(a,b,color); unir(b,c,color); unir(c,d,color);
      cara(a,color); cara(d,color);
    }
    function rodamiento(o,r,ancho,nombre) {
      juntas.push([o,nombre]);
      cilindro(o,r,ancho,grafito);
      for (const lado of [-1,1]) {
        const costado=d=>av(o,Y,lado*(ancho/2+d*r));
        cilindro(costado(.05),r*.86,r*.13,acero);
        cilindro(costado(.13),r*.65,r*.07,negro);
        cilindro(costado(.19),r*.51,r*.13,laton);
        cilindro(costado(.28),r*.28,r*.08,grafito,Y,6);
        for(let i=0;i<6;i++) {
          const a=PI*i/3;
          cilindro(av(av(costado(.13),X,r*.75*cos(a)),Z,r*.75*sin(a)),r*.062,r*.05,negro,Y,6);
        }
      }
    }
    function soporte(w,d,h) {
      caja([0,0,.009],w,d,.018,grafito);
      caja([0,0,.019],w*.96,d*.96,.005,acero);
      for (const s of [-1,1]) {
        for (const j of [-1,1]) {
          cilindro([s*w*.4,j*d*.39,.0235],.006,.006,negro,Z,8);
        }
        caja([0,s*.045,(h+.018)/2],.054,.015,h-.018,acero);
        cilindro([0,s*.045,h],.027,.015,acero);
      }
    }
    function flexible(puntoEn,viga,w,h,color) {
      const n=viga.elementos*5;
      let previo;
      for(let i=0;i<=n;i++) {
        const s=i/n, o=puntoEn(s);
        const eje=norma(resta(puntoEn(Math.min(1,s+.0001)),puntoEn(Math.max(0,s-.0001))));
        const secc=seccion(o,Y,cruz(eje,Y),w,h);
        if(previo) unir(previo,secc,color);
        if(i===0||i===n) cara(secc,color);
        if(i%5===0) nodos.push(o);
        previo=secc;
      }
    }
    if (r.planta==="brazo") {
      const q=fila[1], L=p.longitud, eje=[cos(q),0,sin(q)], normal=cruz(eje,Y);
      const bancadaActual=bancada(r,L), h=bancadaActual.h;
      accion=[0,0,h]; punta=av(accion,eje,L);
      centro=bancadaActual.centro; radio=bancadaActual.radio;
      soporte(.17,.155,h);
      const punto=(s,dz=0,dy=0)=>av(av(av(accion,eje,s*L),normal,dz),Y,dy);
      for (const s of [-1,1]) {
        barra(punto(0,0,s*.023),punto(1,0,s*.023),.012,.045,azul);
        barra(punto(.16,0,s*.029),punto(.86,0,s*.029),.002,.019,azul2);
        barra(punto(.18,.003,s*.0302),punto(.84,.003,s*.0302),.0008,.004,luz);
      }
      for(const s of [.18,.82]) cilindro(punto(s),.009,.066,acero);
      barra(punto(.06),punto(.94),.03,.021,grafito);
      cilindro(av(accion,Y,.085),.036,.057,negro);
      for(const d of [.066,.078,.09,.102]) cilindro(av(accion,Y,d),.037,.003,grafito);
      rodamiento(accion,.033,.113,"J1");
      rodamiento(punta,.023,.065,"P");
      if(p.carga>0) {
        const tam=.025+Math.cbrt(p.carga)*.042;
        barra(av(punta,normal,-tam*.55),av(punta,normal,tam*.55),.044,tam,laton);
      }
      gravedad=punto((p.masa/2+p.carga)/(p.masa+p.carga));
      const a=objetivo*PI/180;
      guias.push([accion,av(accion,[cos(a),0,sin(a)],L)]);
      fuerza=[p.fuerza_x,0,p.fuerza_z];
    } else if(r.planta==="bola") {
      const [,x,a,e]=fila, v=r.modelo.vigas[0], L=v.largo_m;
      const viga=s=>[(s-.5)*L*cos(a),0,.116-(s-.5)*L*sin(a)-factor*e*Escena3D.modo(v,s)];
      centro=[0,0,.097]; radio=.205;
      accion=[0,0,.094]; signo=-1;
      soporte(.155,.155,.094);
      rodamiento(accion,.019,.109,"J1");
      flexible(viga,v,.064,.014,azul);
      for(const s of [-1,1]) flexible(t=>av(av(viga(t),Y,s*.025),Z,.009),v,.005,.006,acero);
      nodos.splice(v.elementos+1);
      for(let i=0;i<=40;i++) {
        const pt=av(viga(i/40),Y,-.032);
        barra(av(pt,Z,-.006),av(pt,Z,i%5?.0002:.006),.001,.0012,luz);
      }
      const sx=Math.max(0,Math.min(1,x/L));
      const tangent=norma(resta(viga(Math.min(1,sx+.001)),viga(Math.max(0,sx-.001))));
      punta=av(viga(sx),cruz(tangent,Y),.031);
      fuerza=por(tangent,p.fuerza); gravedad=punta;
      const target=viga(.5+objetivo/(1000*L));
      guias.push([target,av(target,Z,.068)]);
      let prev;
      for(let i=0;i<=20;i++) {
        const t=.001+(PI-.002)*i/20;
        const aro=Array.from({length:32},(_,j)=>{
          const a=j*PI/16;
          return av(punta,[sin(t)*cos(a),sin(t)*sin(a),cos(t)],.024);
        });
        if(prev) unir(prev,aro,laton);
        prev=aro;
      }
    } else if(r.planta==="pendulo") {
      centro=[0,0,.37]; radio=.397;
      accion=[0,0,.076]; signo=-1;
      soporte(.19,.16,.076);
      let inicio=accion;
      for(let j=0;j<2;j++) {
        const v=r.modelo.vigas[j], a=fila[1+j], e=fila[3+j];
        const curva=s=>mas(inicio,[s*v.largo_m*a+factor*e*Escena3D.modo(v,s),0,s*v.largo_m]);
        flexible(curva,v,j?.036:.052,j?.019:.026,j?azul2:azul);
        rodamiento(inicio,j?.029:.034,j?.074:.11,"J"+(j+1));
        inicio=curva(1);
        if(!j) gravedad=inicio;
      }
      punta=inicio; fuerza=[p.fuerza,0,0];
      cilindro(punta,.018,.052,laton);
      guias.push([accion,av(accion,[objetivo*PI/180,0,1],.61)]);
    } else {
      const a=fila[1], l=p.lado, giro=-fila[4]-a;
      const u=[cos(a+PI/4),0,-sin(a+PI/4)], v=cruz(u,Y);
      const o=por([sin(a),0,cos(a)],l/Math.SQRT2);
      const vert=(i,j,k)=>av(av(av(o,u,i*l/2),Y,j*l/2),v,k*l/2);
      centro=[0,0,l*.69]; radio=l*.94;
      accion=o; gravedad=o; punta=vert(-1,0,1); signo=-1;
      juntas.push([[0,0,0],"J1"],[o,"J2"]);
      for(const s of [-1,1]) for(const t of [-1,1]) {
        barra(vert(-1,s,t),vert(1,s,t),l*.073,l*.075,azul);
        barra(vert(s,t,-1),vert(s,t,1),l*.073,l*.075,azul);
        barra(vert(s,-1,t),vert(s,1,t),l*.075,l*.075,acero,u);
        for(const k of [-1,1]) cilindro(vert(s,k,t),l*.07,l*.11,grafito,Y,12);
      }
      cilindro(o,l*.39,l*.24,laton,Y,56);
      cilindro(o,l*.33,l*.255,grafito,Y,56);
      for (let j=0;j<6;j++) {
        const t=giro+j*PI/3;
        barra(o,av(o,[cos(t),0,sin(t)],l*.335),l*.275,l*.036,laton);
      }
      cilindro(o,l*.1,l*1.05,acero);
      for(const j of [-1,1]) {
        barra(vert(-1,j,0),vert(1,j,0),l*.047,l*.075,grafito);
        cilindro(av(o,Y,j*.54*l),l*.055,l*.025,negro,Y,6);
      }
      const referencia=objetivo*PI/180;
      guias.push([[0,0,0],por([sin(referencia),0,cos(referencia)],1.5*l)]);
    }
    return {caras,centro,radio,juntas,nodos,guias,accion,gravedad,punta,fuerza,signo};
  }

  // Los triángulos conservan su profundidad aun en equipos sin WebGL.
  // El búfer se limita al área ocupada por el mecanismo para evitar trabajo en el fondo.
  function raster(ctx,w,h,s,proyectar,hacia) {
    const luz=norma([-.45,-.63,1]), brillo=norma(mas(luz,hacia));
    const escala=ctx.canvas.width/w;
    let x0=w,y0=h,x1=0,y1=0;
    const caras=s.caras.map(({vertices,color,n})=>{
      const puntos=vertices.map(proyectar);
      for(const [x,y] of puntos) {
        x0=Math.min(x0,x);y0=Math.min(y0,y);x1=Math.max(x1,x);y1=Math.max(y1,y);
      }
      const normal=punto(n,hacia)<0?por(n,-1):n;
      const intensidad=.63+.47*Math.max(0,punto(normal,luz))+.05*normal[2];
      const reflejo=80*Math.pow(Math.max(0,punto(normal,brillo)),24);
      return {puntos,rgb:color.map(c=>Math.min(255,Math.round(c*intensidad+reflejo)))};
    });
    x0=Math.floor(Math.max(0,x0)*escala); y0=Math.floor(Math.max(0,y0)*escala);
    const W=Math.ceil(Math.min(w,x1)*escala)-x0,H=Math.ceil(Math.min(h,y1)*escala)-y0;
    ctx.clearRect(0,0,ctx.canvas.width,ctx.canvas.height);
    if(W<=0||H<=0)return;
    const img=ctx.createImageData(W,H), rgba=img.data;
    const depth=new Float32Array(W*H).fill(-Infinity);
    function triangulo(a,b,c,color) {
      const x=b[0]-a[0], y=b[1]-a[1], u=c[0]-a[0], v=c[1]-a[1];
      const det=x*v-y*u;
      if(Math.abs(det)<1e-7)return;
      const i0=Math.max(0,Math.ceil(Math.min(a[0],b[0],c[0])));
      const i1=Math.min(W-1,Math.floor(Math.max(a[0],b[0],c[0])));
      const j0=Math.max(0,Math.ceil(Math.min(a[1],b[1],c[1])));
      const j1=Math.min(H-1,Math.floor(Math.max(a[1],b[1],c[1])));
      for(let j=j0;j<=j1;j++)for(let i=i0;i<=i1;i++) {
        const p=((i-a[0])*v-(j-a[1])*u)/det, q=((j-a[1])*x-(i-a[0])*y)/det;
        if(p< -1e-7||q< -1e-7||p+q>1.0000001)continue;
        const z=a[2]+p*(b[2]-a[2])+q*(c[2]-a[2]), k=j*W+i;
        if(z<depth[k])continue;
        depth[k]=z;
        rgba[4*k]=color[0]; rgba[4*k+1]=color[1]; rgba[4*k+2]=color[2]; rgba[4*k+3]=255;
      }
    }
    for(const {puntos,rgb} of caras) {
      const pts=puntos.map(([x,y,z])=>[x*escala-x0-.5,y*escala-y0-.5,z]);
      for(let i=2;i<pts.length;i++)triangulo(pts[0],pts[i-1],pts[i],rgb);
    }
    ctx.putImageData(img,x0,y0);
  }

  function dibujar(lienzos,r,fila,cam) {
    const [fondo,piezas,cotas]=lienzos, w=fondo.clientWidth, h=fondo.clientHeight;
    if(!w||!h)return;
    const s=construir(r,fila,cam.ampliar?3:1);
    const {hacia,proyectar}=Escena3D.proyeccion(cam.vista,w,h,s.centro,s.radio,cam.zoom);
    const {arriba,derecha}=Escena3D.base(...cam.vista);
    for(const canvas of lienzos) {
      const dpi=Math.min(2,Math.max(canvas===piezas?1.5:1,window.devicePixelRatio||1));
      const W=Math.round(w*dpi),H=Math.round(h*dpi);
      if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H;}
    }
    const plano=fondo.getContext("2d"), ctx=cotas.getContext("2d");
    for (const c of [plano,ctx]) {
      c.setTransform(c.canvas.width/w,0,0,c.canvas.height/h,0,0);
      c.clearRect(0,0,w,h); c.lineCap="round"; c.lineJoin="round";
    }
    function linea(c,A,B,color,ancho=1) {
      c.beginPath();c.moveTo(A[0],A[1]);c.lineTo(B[0],B[1]);
      c.strokeStyle=color;c.lineWidth=ancho;c.stroke();
    }
    const paso=r.planta==="cubo"?.02:.05, D=1.6*s.radio;
    for(let i=-Math.ceil(D/paso);i<=D/paso;i++){
      const d=i*paso, col=i===0?"#3e5a73":"#263b50";
      linea(plano,proyectar([-D,d,0]),proyectar([D,d,0]),col);
      linea(plano,proyectar([d,-D,0]),proyectar([d,D,0]),col);
    }
    // Sombra de contacto en el plano de la bancada.
    const [cx,cy]=proyectar([0,0,0]);
    const rad=Math.min(w,h)*.44/s.radio*cam.zoom*(r.planta==="cubo"?r.parametros.lado*.85:.13);
    plano.save();plano.translate(cx,cy);plano.scale(1,Math.max(.04,Math.abs(hacia[2])));
    const sombra=plano.createRadialGradient(0,0,0,0,0,rad);
    sombra.addColorStop(0,"#030811bf"); sombra.addColorStop(1,"#03081100");
    plano.fillStyle=sombra;plano.fillRect(-rad,-rad,2*rad,2*rad);plano.restore();
    if(cam.guias) {
      plano.setLineDash([5,4]);
      for(const [a,b] of s.guias)linea(plano,proyectar(a),proyectar(b),r.trayectoria?"#53e9c8":"#e6f5ffa3",1.5);
      plano.setLineDash([]);
    }
    raster(piezas.getContext("2d"),w,h,s,proyectar,hacia);
    function texto(x,y,t,color) {
      ctx.font="600 11px Segoe UI, sans-serif";
      x=Math.max(7,Math.min(w-9-ctx.measureText(t).width,x));
      y=Math.max(18,Math.min(h-10,y));
      ctx.strokeStyle="#0e1b2b";ctx.lineWidth=4;ctx.strokeText(t,x,y);
      ctx.fillStyle=color;ctx.fillText(t,x,y);
    }
    function flecha(a,b,color,grosor=2) {
      const v=norma([b[0]-a[0],b[1]-a[1],0]);
      if(!hypot(v[0],v[1]))return;
      linea(ctx,a,b,color,grosor);
      for(const lado of [-1,1])linea(ctx,b,[b[0]-v[0]*7+lado*3*v[1],b[1]-v[1]*7-lado*3*v[0]],color,grosor);
    }
    if(cam.guias) {
      if(r.trayectoria){
        const [x,y]=proyectar(s.guias[0][1]);
        ctx.beginPath();ctx.arc(x,y,6,0,PI*2);
        ctx.strokeStyle="#53e9c8";ctx.lineWidth=2;ctx.stroke();
        texto(x+10,y+19,"Consigna","#7cf0d2");
      }
      for(const [q,nombre] of s.juntas) {
        const [x,y]=proyectar(q), d=nombre==="J1"?-1:1;
        const ancho=r.planta==="cubo"?Math.min(w,h)*.38:38;
        const alto=r.planta==="bola"?44:26;
        linea(ctx,[x,y],[x+ancho*d,y-alto],"#c6dae6");
        linea(ctx,[x+ancho*d,y-alto],[x+(ancho+12)*d,y-alto],"#c6dae6");
        texto(x+(ancho+(d===1?15:30))*d,y-alto+3,nombre,"#e1f3ff");
      }
      for(const p of s.nodos) {
        const [x,y]=proyectar(p);
        ctx.beginPath(); ctx.arc(x,y,3,0,PI*2);ctx.fillStyle="#13283d";ctx.fill();
        ctx.lineWidth=1.4;ctx.strokeStyle="#baf6ff";ctx.stroke();
      }
    }
    if(cam.fuerzas) {
      const vector=(a,v,label,color,longitud)=>{
        const [x,y]=proyectar(a);
        const dx=punto(derecha,v)*longitud,dy=-punto(arriba,v)*longitud;
        if(hypot(dx,dy)<3)return;
        flecha([x,y],[x+dx,y+dy],color,2.4);
        texto(x+dx+5,y+dy+4,label,color);
      };
      const g=r.parametros.gravedad;
      if(g)vector(s.gravedad,[0,0,-1],"g", "#99e795",Math.min(h*.22,g*7));
      const activa=fila[0]>=r.parametros.instante;
      if(activa && s.fuerza && hypot(...s.fuerza)) {
        const f=hypot(...s.fuerza);
        vector(s.punta,norma(s.fuerza),f.toLocaleString("es-CO",{maximumFractionDigits:3})+" N","#feab59",59);
      }
      const par=fila[r[r.principal].columnas.indexOf("externo_Nm")];
      if(par) {
        const [x,y]=proyectar(s.accion), color="#ffb660", dir=Math.sign(-par*s.signo)*(hacia[1]>0?-1:1);
        const gira=t=>[x+47*cos(t*dir),y+47*sin(t*dir)];
        if(Math.abs(hacia[1])>.1){
          for(let k=0;k<24;k++)linea(ctx,gira(.14*k),gira(.14*(k+1)),color,2);
          flecha(gira(.14*23),gira(.14*24),color);
          texto(x-61,y+dir*55,"τ ext.",color);
        }
      }
    }
    for(const [i,c,l] of [[0,"#ff8384","X"],[1,"#7de2a9","Y"],[2,"#7ab8ff","Z"]]){
      const a=[40,h-38], b=[40+26*derecha[i],h-38-26*arriba[i]];
      if(hypot(a[0]-b[0],a[1]-b[1])>7){linea(ctx,a,b,c,2);texto(b[0]+3,b[1]-2,l,c);}
    }
  }
  return {construir,dibujar};
})();
if(typeof module!=="undefined")module.exports=Mecanismos;
