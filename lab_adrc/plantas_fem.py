"""Two synthetic FE-reduced plants, with configurable physics and no I/O to hardware."""
import argparse
import csv
import json
from math import isfinite, sqrt
from pathlib import Path
from typing import NamedTuple

from .fem import Viga, ceros, exterior, mv, producto, resolver

AJUSTES = {
    "gravedad": (9.81,0,15), "EI": (0.35,.08,2.5),
    "EI2": (.24,.08,2.5), "masa_lineal": (.8,.25,2),
    "masa_lineal2": (.6,.25,2), "masa_bola": (.08,.015,.25),
    "viscosidad": (.04,0,.4), "viscosidad2": (.04,0,.4),
    "zeta": (.035,0,.25), "suspension": (1.8,0,10),
    "suspension2": (.9,0,10), "carga": (.008,-.10,.10),
    "instante": (.5,0,4.9), "duracion": (3.,.15,5),
    "elementos": (6,2,10), "paso_ms": (1.,.5,1.)
}
CAMPOS = {
    "bola_viga": ("gravedad","EI","masa_lineal","masa_bola","viscosidad","viscosidad2",
                  "zeta","suspension","carga","instante","duracion","elementos","paso_ms"),
    "pendulo_doble": ("gravedad","EI","EI2","masa_lineal","masa_lineal2","viscosidad",
                      "viscosidad2","zeta","suspension","suspension2","carga","instante","duracion","elementos","paso_ms")
}


def validar(tipo, datos):
    if tipo not in CAMPOS or not isinstance(datos,dict) or datos.keys()-set(CAMPOS[tipo]):
        raise ValueError("Planta o parámetros desconocidos")
    p = {}
    for k in CAMPOS[tipo]:
        defecto, lo, hi = AJUSTES[k]
        v = datos.get(k,defecto)
        if type(v) not in (int,float) or not lo<=v<=hi or (k=="elementos" and int(v)!=v):
            raise ValueError(f"{k}: se requiere un valor entre {lo} y {hi}")
        p[k]=int(v) if k=="elementos" else float(v)
    if p["paso_ms"] not in (.5,1.):
        raise ValueError("Escoge un paso de 0,5 o 1 ms")
    if p["instante"]>=p["duracion"]:
        raise ValueError("El escalón debe ser anterior a la duración")
    return p


def rk4(f,t,x,h):
    def sumar(x,k,c):
        return [a+c*b for a,b in zip(x,k)]
    a=f(t,x)
    b=f(t+h/2,sumar(x,a,h/2))
    c=f(t+h/2,sumar(x,b,h/2))
    d=f(t+h,sumar(x,c,h))
    return [v+h*(aa+2*bb+2*cc+dd)/6 for v,aa,bb,cc,dd in zip(x,a,b,c,d)]


C_ENERGIA = ["energia_J","trabajo_externo_J","disipacion_J","residuo_balance_J"]


def integrar(p, x, f, observar, valido, motivo, energia, potencias):
    dt=p["paso_ms"]/1000
    n = round(p["duracion"]/dt)
    cambio = min(n-1,round(p["instante"]/dt))
    cada = round(.01/dt)
    filas, estado = [], "completo"
    E0 = energia(x)
    x = x+[0.,0.]  # integrate work and dissipation using the same RK stages
    max_residuo=0.
    def derivada(y, fuerza):
        return f(y[:-2],fuerza)+list(potencias(y[:-2],fuerza))
    for i in range(n+1):
        t=i*dt
        if not all(isfinite(v) for v in x):
            raise ValueError("Estado numérico no finito")
        fisico=x[:-2]
        e=energia(fisico)
        trabajo,disipada=x[-2:]
        residuo=(e-E0)-trabajo+disipada
        max_residuo=max(max_residuo,abs(residuo))
        dentro=valido(fisico)
        if i%cada == 0 or i in (cambio,n) or not dentro:
            filas.append(observar(t,fisico)+[e,trabajo,disipada,residuo])
        if not dentro:
            estado=motivo
            break
        if i<n:
            # Do not average an input discontinuity across one RK step.
            carga=p["carga"] if i>=cambio else 0.
            x=rk4(lambda _,y:derivada(y,carga),t,x,dt)
    return dict(muestras=filas, estado=estado, paso_s=dt,
                instante_aplicado_s=cambio*dt,max_residuo_energia_J=max_residuo)


class ModeloBola(NamedTuple):
    viga: Viga
    masa_rodante: float
    inercia: float
    amortiguamiento_modal: float
    peso_modal_viga: float


def modelo_bola(p):
    L=.40
    v=Viga(L,p["EI"],p["masa_lineal"],p["elementos"],"articulada")
    return ModeloBola(v, 1.4*p["masa_bola"], p["masa_lineal"]*L**3/12,
                      2*p["zeta"]*sqrt(v.mm*v.kk),
                      sum(p["gravedad"]*v.rho*w*v.en(s)[0] for s,w in v.cuadratura()))


def bola_viga(p):
    v, me, j, cd, peso_modal_viga = modelo_bola(p)
    L = v.largo
    g, mb = p["gravedad"],p["masa_bola"]
    cr=p["viscosidad"]
    ca=p["viscosidad2"]
    k=p["suspension"]
    fm0=g*mb+peso_modal_viga
    def ode(q,torque):
        x,alpha,eta,dx,da,de=q
        phi,slope=v.en(x)
        return [dx,da,de,(mb*g*(alpha+eta*slope)-cr*dx)/me,
                (torque+mb*g*(x-L/2)-k*alpha-ca*da)/j,
                (fm0+mb*g*(phi-1)-v.kk*eta-cd*de)/v.mm]
    def energia(q):
        x,alpha,eta,dx,da,de=q
        phi,_=v.en(x)
        return (.5*(me*dx**2+j*da**2+v.mm*de**2+k*alpha**2+v.kk*eta**2)
                -mb*g*(x-L/2)*alpha-(fm0+mb*g*(phi-1))*eta)
    def potencias(q,torque):
        dx,da,de=q[3:]
        return torque*da,cr*dx**2+ca*da**2+cd*de**2
    def observar(t,q):
        return [t,*q]
    resultado=integrar(p,[L/2,0.,fm0/v.kk,0.,0.,0.],ode,observar,
                       lambda q: 0<q[0]<L and abs(q[1])<.3 and abs(q[2])<L/15,
                       "salida_del_riel_o_del_rango_de_pequena_flexion",energia,potencias)
    return resultado | dict(columnas=["t_s","posicion_m","inclinacion_rad","flecha_centro_m",
                 "velocidad_m_s","velocidad_viga_rad_s","velocidad_flecha_m_s"]+C_ENERGIA, vigas=[v.exportar()],
                 matrices=dict(orden=["x (m)","alpha (rad)","eta (m)"],
                     M=[[me,0,0],[0,j,0],[0,0,v.mm]],
                     D=[[cr,0,0],[0,ca,0],[0,0,cd]],
                     K_pasiva=[[0,0,0],[0,k,0],[0,0,v.kk]],
                     nota="Carga móvil y pendiente se evalúan aparte; K no es el jacobiano total."))


class ModeloPenduloDoble(NamedTuple):
    vigas: tuple
    masa: list
    amortiguamiento: list
    rigidez_elastica: list
    rigidez_gravitatoria: list
    rigidez_total: list
    bisagra: list


def modelo_pendulo_doble(p):
    L1,L2=.34,.27
    v1=Viga(L1,p["EI"],p["masa_lineal"],p["elementos"],"empotrada")
    v2=Viga(L2,p["EI2"],p["masa_lineal2"],p["elementos"],"empotrada")
    g=p["gravedad"]
    M,K,G,D=(ceros(4) for _ in range(4))
    # q=[orientation 1, absolute orientation 2, tip bend 1, tip bend 2].
    # The upper hinge carries the lower link's distributed mass, translating it.
    for v,index in ((v1,0),(v2,1)):
        for s,w in v.cuadratura():
            shape,slope=v.en(s)
            B=[s,0,shape,0] if index==0 else [L1,s,1,shape]
            exterior(M,B,v.rho*w)
            slope_vector=[1,0,slope,0] if index==0 else [0,1,0,slope]
            masa_encima=v.rho*(v.largo-s)+(v2.rho*L2 if index==0 else 0)
            exterior(G,slope_vector,-g*masa_encima*w)
        K[2+index][2+index] = v.kk
        D[2+index][2+index] = 2*p["zeta"]*sqrt(v.kk*v.mm)
    base=[1,0,0,0]
    bisagra=[-1,1,-v1.en(L1)[1],0]
    for matriz,a,b in ((K,p["suspension"],p["suspension2"]),(D,p["viscosidad"],p["viscosidad2"])):
        exterior(matriz,base,a)
        exterior(matriz,bisagra,b)
    KT=[[k+gg for k,gg in zip(a,b)] for a,b in zip(K,G)]
    return ModeloPenduloDoble((v1, v2), M, D, K, G, KT, bisagra)


def pendulo_doble(p):
    (v1, v2), M, D, K, G, KT, _ = modelo_pendulo_doble(p)
    L1, L2 = v1.largo, v2.largo
    def ode(s,torque):
        q,dq=s[:4],s[4:]
        fuerza=[torque,0,0,0]
        return dq+resolver(M,[a-b-c for a,b,c in zip(fuerza,mv(D,dq),mv(KT,q))])
    def energia(s):
        q,dq=s[:4],s[4:]
        return .5*(producto(dq,mv(M,dq))+producto(q,mv(KT,q)))
    def potencias(s,torque):
        dq=s[4:]
        return torque*dq[0],producto(dq,mv(D,dq))
    def observar(t,s):
        return [t,*s,L1*s[0]+s[2]+L2*s[1]+s[3]]
    resultado=integrar(p,[.002,-.001,0,0,0,0,0,0],ode,observar,
                       lambda q: max(abs(q[0]),abs(q[1]))<.23 and max(abs(q[2]),abs(q[3]))<.015,
                       "salida_de_la_zona_lineal",energia,potencias)
    return resultado | dict(columnas=["t_s","theta1_rad","theta2_rad","flecha1_m","flecha2_m",
               "vel1_rad_s","vel2_rad_s","vel_flecha1_m_s","vel_flecha2_m_s","punta_total_m"]+C_ENERGIA,
               vigas=[v1.exportar(),v2.exportar()],
               matrices=dict(orden=["theta1 (rad)","theta2 (rad)","eta1 (m)","eta2 (m)"],
                             M=M,D=D,K_elastica=K,K_gravitatoria=G,K_total=KT))


def simular_fem(tipo, datos):
    p=validar(tipo,datos)
    r=(bola_viga if tipo=="bola_viga" else pendulo_doble)(p)
    return r | dict(planta=tipo,parametros=p)


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("planta",choices=CAMPOS)
    a.add_argument("--parametros",default="{}",help="Objeto JSON con los valores a variar")
    a.add_argument("--salida",type=Path,default=Path("resultado-fem"))
    v=a.parse_args()
    r=simular_fem(v.planta,json.loads(v.parametros))
    v.salida.with_suffix(".json").write_text(json.dumps(r,indent=2,allow_nan=False),encoding="utf-8")
    with v.salida.with_suffix(".csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f)
        w.writerow(r["columnas"])
        w.writerows(r["muestras"])
    print(r["estado"],"· modos (Hz):",*[round(m["frecuencia_hz"],3) for m in r["vigas"]])


if __name__=="__main__":
    main()
