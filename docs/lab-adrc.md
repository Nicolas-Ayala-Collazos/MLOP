# Laboratorio interactivo: PD y ADRC

Para comparar las cuatro plantas, ajustar los controladores de A y B y probar
el relevo con o sin ROS 2, abre el [banco de dinámica 3D](banco-dinamica.md).
Las [funciones de transferencia](lazos-control.md) y el [taller del ESO](implementacion-eso.md) emplean los parámetros de ese banco. La ruta `/` que se explica aquí conserva el ensayo original de una sola articulación.

Sostén un brazo a 30° y agrega un torque externo en el segundo 2. La carga se
mantiene hasta el final. ¿Cuánto se desvía? ¿Vuelve a su sitio? La vista lateral
y las curvas se leen en el mismo instante; mueve el control de tiempo para verlas.

## Abrir el laboratorio

Desde la raíz del repositorio, en Windows con Docker Desktop o en Linux:

```sh
docker compose --profile lab up --build lab-adrc
```

Abre **http://localhost:8081**. No necesita ROS, cuenta, nube ni API. Si solo
tienes Python 3.10 o posterior, usa `python -m lab_adrc.servidor` desde la raíz.
El paquete Docker no arranca el demo de ROS/Rust; la demo original sigue en el
servicio `brazo`. Para parar solo el laboratorio, usa
`docker compose --profile lab stop lab-adrc`.

## Tres experimentos

1. **Base:** PD y ADRC reciben el mismo escalón, modelo y límite. En la
   simulación, PD alcanza un pico de **42,27°** y no vuelve a la banda antes de
   6 s; ADRC alcanza **12,67°** y vuelve en **2,434 s** desde el escalón. Ninguno
   recorta torque en este ensayo. Estos valores son de este caso sintético,
   no de la misión normalizada ni de un robot físico.
2. **Cambia una cosa:** baja `wc` de 5 a 2,5 o pon gravedad en cero. Simula,
   compara y descarga el CSV antes de cambiar el siguiente parámetro. `wc`
   ajusta la agresividad del control, `wo` la rapidez del observador y el
   factor `b0` su ganancia nominal en relación con la inversa de la inercia.
3. **Torque limitado:** compara el torque solicitado del CSV con el aplicado.
   Si el límite ni siquiera sostiene el peso inicial, el brazo cae antes del
   escalón. Un resultado sin recuperación también es válido; ADRC no puede
   compensar un torque que el actuador simulado no puede aplicar.

## Qué física representa

Varilla uniforme de 0,30 kg y 0,25 m, con una masa puntual ajustable en la
punta. Ángulo positivo hacia arriba medido desde la horizontal. El modelo
integra `J·q'' = u_aplicado + d - b·q' - g·L·(m_brazo/2+m_carga)·cos(q)`,
con `J=L²·(m_brazo/3+m_carga)`. Ambas pruebas usan el mismo torque nominal
de arranque para el equilibrio inicial, el mismo observador y el mismo
límite; en ADRC se resta además la perturbación total estimada. El observador
recibe el torque aplicado, no el solicitado. Se integra con Euler explícito
cada 2 ms y se exportan datos normalmente cada 10 ms. La recuperación requiere
±1° de error y ±0,035 rad/s, por al menos 50 ms y hasta el final. La métrica usa
las muestras de 2 ms, no la gráfica reducida.

El dibujo es un **esquema 2D**, no CAD, ni un resultado de elementos finitos.
El modelo no incluye topes, contacto, flexión, ruido ni hardware. Valores
grandes de ángulo en una prueba saturada muestran cómo diverge esta ecuación
idealizada; no son una trayectoria realizable por el brazo del URDF. Los
siguientes pasos son una planta en Gazebo/ROS 2 y una variante flexible con
validación modal separada. Para el brazo original con ROS 2 y Rust, ver
[la otra demo](docker-brazo.md).

Para experimentar con **bola sobre viga flexible y péndulo doble invertido**,
abre la sección [Plantas por elementos finitos](plantas-fem.md) del mismo paquete.

El mismo contenedor incluye el [cubo con rueda de reacción](cubo-inercial.md)
en `http://localhost:8081/cubo`.

[Visor 3D individual](visor-3d.md): cámaras ortográficas e isométrica, órbita y
reproducción de la misma simulación en geometría con profundidad.
