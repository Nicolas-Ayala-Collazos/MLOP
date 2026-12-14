"""Cubo sobre una arista, una rueda de reacción, simulación en SI."""
import math

CUBO_AJUSTES = {
    "masa": (.36,.15,.8), "lado": (.10,.06,.18), "inercia_rueda": (.00008,.00003,.00025),
    "gravedad": (9.81,3,12), "viscosidad": (.001,0,.008),
    "torque_max": (.04,.005,.12), "velocidad_max": (260,20,500),
    "angulo_inicial": (2.,-12,12), "golpe": (.025,-.2,.2),
    "duracion": (5.,2,8)
}


def simular_cubo(datos):
    if not isinstance(datos, dict) or datos.keys()-CUBO_AJUSTES.keys():
        raise ValueError("Parámetros de cubo desconocidos")
    p={}
    for k,(d,lo,hi) in CUBO_AJUSTES.items():
        x=datos.get(k,d)
        if type(x) not in (float,int) or not lo<=x<=hi:
            raise ValueError(f"{k}: valor fuera del rango {lo} a {hi}")
        p[k]=float(x)
    lado,m,jr=p["lado"],p["masa"],p["inercia_rueda"]
    j=2*m*lado**2/3    # shell/effective uniform body about the edge
    g=p["gravedad"]*m*lado/math.sqrt(2)
    visc=p["viscosidad"]
    ratio=1+j/jr
    # Coordinates [theta, theta_dot, h/jr]; target poles -4,-6,-8.
    kw=192*j*jr/g
    kt=g+104*j
    kv=18*j-visc+ratio*kw
    dt=.001
    n=round(p["duracion"]/dt)
    t_on,t_off=1000,1100
    s=[math.radians(p["angulo_inicial"]),0.,0.,0.,0.]
    E0=g*math.cos(s[0])
    filas=[]
    estado="completo"
    max_residuo=0.
    limitado=False

    def dinamica(y,d):
        theta,v,w,_,_=y
        pedido=kt*theta+kv*v+kw*w
        u=max(-p["torque_max"],min(p["torque_max"],pedido))
        # Forward back-EMF envelope: torque accelerating the current relative
        # spin fades to zero; braking still allowed. Never overwrite wheel speed.
        if u*w>0:
            u*=max(0.,1-abs(w)/p["velocidad_max"])
        a=(g*math.sin(theta)-visc*v+d-u)/j
        return [v,a,u/jr-a,d*v+u*w,visc*v*v],pedido,u

    for i in range(n+1):
        d=p["golpe"] if t_on<=i<t_off else 0.
        dy,pedido,u=dinamica(s,d)
        theta,v,w,trabajo,disipada=s
        e=.5*j*v*v+.5*jr*(v+w)**2+g*math.cos(theta)
        saldo=e-E0-trabajo+disipada
        max_residuo=max(max_residuo,abs(saldo))
        fuera=abs(theta)>=math.pi/4
        limitado=limitado or abs(pedido-u)>1e-9
        if i%10==0 or i in (n,t_on,t_off) or fuera:
            filas.append([i*dt,math.degrees(theta),v,w,pedido,u,d,saldo])
        if fuera:
            estado="perdio_equilibrio"
            break
        if i<n:
            def avanzar(k,h):
                return [x+h*z for x,z in zip(s,k)]
            k2=dinamica(avanzar(dy,dt/2),d)[0]
            k3=dinamica(avanzar(k2,dt/2),d)[0]
            k4=dinamica(avanzar(k3,dt),d)[0]
            s=[x+dt*(a+2*b+2*c+e)/6 for x,a,b,c,e in zip(s,dy,k2,k3,k4)]
    return dict(parametros=p,estado=estado,muestras=filas,
        columnas=["t_s","angulo_deg","vel_cubo_rad_s","vel_rel_rueda_rad_s","torque_pedido_Nm",
                  "torque_motor_Nm","torque_externo_Nm","residuo_energia_J"],
        inercia_cuerpo_kgm2=j,limitado=limitado,max_residuo_J=max_residuo,
        ganancia=dict(theta=kt,velocidad=kv,rueda=kw))
