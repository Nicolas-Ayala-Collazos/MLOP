"""Generate a standalone SVG preview from actual FEM simulations."""
from html import escape
from pathlib import Path

from .fem import Viga
from .plantas_fem import simular_fem

AZUL, NARANJA, BLANCO = "#68d9f2", "#ffc171", "#e9f2ff"


def texto(x,y,valor,color=BLANCO,tam=15):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{tam}" font-family="sans-serif">{escape(valor)}</text>'


def linea(puntos,color,ancho=2):
    xy=" ".join(f"{x:.2f},{y:.2f}" for x,y in puntos)
    return f'<polyline points="{xy}" fill="none" stroke="{color}" stroke-width="{ancho}"/>'


def render():
    b=simular_fem("bola_viga",{})
    p=simular_fem("pendulo_doble",{})
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1060 465" role="img" aria-labelledby="titulo desc">',
         '<title id="titulo">MLOP: modos y balance energético</title><desc id="desc">Dos gráficas obtenidas de los ensayos base. Primeros modos de flexión y balance energético del péndulo.</desc>',
         '<rect width="1060" height="465" fill="#101b2a"/>',
         texto(28,41,"MLOP · Plantas flexibles | Casos base",tam=26),
         texto(34,86,"Primer modo de cada pieza",tam=19),
         texto(556,86,"Péndulo doble · balance de energía",tam=19)]
    colores=[AZUL,NARANJA,BLANCO]
    plp,plb=p["parametros"],b["parametros"]
    rigideces=(plb["EI"],plp["EI"],plp["EI2"])
    masas=(plb["masa_lineal"],plp["masa_lineal"],plp["masa_lineal2"])
    for j,(v,col) in enumerate(zip(b["vigas"]+p["vigas"],colores)):
        viga=Viga(v["largo_m"],rigideces[j],masas[j],v["elementos"],v["apoyo"])
        origen=172+j*83
        svg.append(linea([(78,origen),(505,origen)],"#45637d"))
        svg.append(linea([(78+427*i/100,origen-52*viga.en(viga.largo*i/100)[0]) for i in range(101)],col,3))
        for i in range(viga.n+1):
            x=78+427*i/viga.n;y=origen-52*viga.en(viga.largo*i/viga.n)[0]
            svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="{col}"/>')
        nombre=("Bola: viga biapoyada","Péndulo: eslabón 1","Péndulo: eslabón 2")[j]
        svg.append(texto(78,origen+20,f"{nombre} · {viga.hz:.3f} Hz",col,13))
    svg.append(texto(34,440,"Forma normalizada; la escala vertical no representa desplazamiento en mm.","#b1c4dc",13))
    m=p["muestras"]; E0=m[0][-4]
    series=[[f[-4]-E0 for f in m],[f[-3] for f in m],[f[-2] for f in m]]
    maximo=max(abs(y) for serie in series for y in serie)
    amplitud=maximo*1.11
    def X(t): return 630+399*t/m[-1][0]
    def Y(y): return 240-105*y/amplitud
    for fac in (-1,-.5,0,.5,1):
        y=Y(fac*amplitud)
        svg.append(linea([(630,y),(1029,y)],"#344b65"))
        svg.append(texto(552,y+4,f"{1000*fac*amplitud:.2f} mJ","#b1c4dc",12))
    for arr,col in zip(series,colores):
        svg.append(linea([(X(f[0]),Y(y)) for f,y in zip(m,arr)],col,2.6))
    svg.extend((texto(630,368,"0 s"),texto(981,368,f"{m[-1][0]:.3f} s",tam=13),
                texto(556,401,"● Δ energía",AZUL),texto(698,401,"● Trabajo",NARANJA),
                texto(826,401,"● Disipación",BLANCO),
                texto(556,440,f"Máx. |ΔE − W + Q| = {p['max_residuo_energia_J']:.2e} J","#b1c4dc",13),
                '</svg>'))
    return "\n".join(svg)+"\n"


if __name__=="__main__":
    import sys
    destino=Path(sys.argv[1] if len(sys.argv)>1 else "docs/assets/fem-modos-energia.svg")
    destino.write_text(render(),encoding="utf-8")
