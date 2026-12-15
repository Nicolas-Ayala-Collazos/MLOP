# Usar y publicar el simulador web

**[Abrir el banco de dinámica](https://nicolas-ayala-collazos.github.io/MLOP/)** · [Manual](https://nicolas-ayala-collazos.github.io/MLOP/manual.html) · [Curvas de lazo abierto y cerrado](https://nicolas-ayala-collazos.github.io/MLOP/lazos.html) · [Comparar 224 ensayos](https://nicolas-ayala-collazos.github.io/MLOP/ensayos.html)

## Primer ensayo

Para seguir objetivos móviles elige **Trayectoria → Secuencia de puntos** y pulsa **Editar**. Puedes importar el [CSV del brazo](../examples/ros2/trayectoria_brazo.csv). El [ejemplo completo](trayectorias-ros2.md) explica el agente de estrategia y la transferencia del ensayo a ROS 2.

1. Elige el brazo, la bola sobre viga, el péndulo doble o el cubo. La primera vista con los ajustes de fábrica ofrece un ejemplo precalculado.
2. Cambia la gravedad, el rozamiento o una ganancia. Pulsa **Simular ensayo**. La primera ejecución descarga el motor de Python, por lo que puede tardar unos segundos. Los siguientes cálculos reutilizan el proceso mientras la página permanezca abierta.
3. Pulsa **Agente B** para saltar al relevo. Elige otra señal o arrastra el mecanismo para cambiar el punto de vista. En una pantalla estrecha encontrarás los enlaces al manual y los ejemplos en **Guía**.
4. Copia la dirección después de simular para repetir los parámetros. Exporta el CSV, el JSON o la imagen para conservar un resultado. El JSON también guarda la serie fijada con **Fijar ensayo**.

Puedes empezar con la [comparación de ADRC con Kalman y ESO](https://nicolas-ayala-collazos.github.io/MLOP/?planta=brazo&observador=Kalman&referencia=ADRC/ESO&ruido=0.02&senal=residuos) o el [péndulo con GPI y uno o dos sensores](https://nicolas-ayala-collazos.github.io/MLOP/?planta=pendulo&controlador=GPI&observador=Kalman%20FEM%202&referencia=GPI/Kalman%20FEM&ruido=0.02&fuerza=0.02&senal=flexion1).

## Dónde se ejecuta la simulación

El sitio usa [Pyodide en un proceso web](https://pyodide.org/en/stable/usage/webworker.html) para ejecutar [las mismas funciones de Python](../lab_adrc/api.py) que el [servidor local](../lab_adrc/servidor.py). Un navegador moderno con JavaScript y WebAssembly basta para probarlo. La configuración se pasa al motor como JSON. Los nuevos cálculos ocurren en el dispositivo. La dirección compartida incluye los parámetros elegidos y, al abrirla, se solicita esa dirección a GitHub Pages. Usa solo ejemplos sintéticos.

La web simula el intercambio de turnos en el mismo dispositivo. Para comunicar procesos por DDS se necesita [el entorno local de ROS 2 Jazzy](banco-ros2.md). Los límites, contactos y modos de flexión están descritos en [el modelo del banco](banco-dinamica.md).

## Generar una copia

Desde la raíz de MLOP usa Python 3.10 o posterior. Elige una carpeta de salida nueva.

```sh
python -m scripts.generar_sitio reports/vista/MLOP
python -m http.server 8000 --bind 127.0.0.1 --directory reports/vista
```

Abre [la vista local](http://127.0.0.1:8000/MLOP/). El navegador necesita HTTP para cargar el proceso web. El [generador](../scripts/generar_sitio.py) descarga una versión fija de Pyodide y los avisos de licencia, comprueba sus huellas y reutiliza los archivos de `reports/pages-runtime`. La copia básica enlaza las guías del repositorio.

La distribución completa agrega `--materiales reports` al primer comando. Esta opción toma únicamente `Manual-control-MLOP.html`, `output/pdf/Manual-control-MLOP.pdf`, `comparacion-control.html` y `comparacion-control.csv` de la carpeta indicada. Se pueden recuperar de la rama `gh-pages`, donde se publican como `manual.html`, `manual.pdf`, `ensayos.html` y `comparacion-control.csv`. Antes de publicarlos revisa la vigencia de los resultados y los enlaces.

## Verificar y actualizar GitHub Pages

```sh
python -m unittest discover -s tests -p "test_lab_pages.py" -v
playwright-cli open http://127.0.0.1:8000/MLOP/
playwright-cli run-code --filename=tests/pages_playwright.js
playwright-cli goto http://127.0.0.1:8000/MLOP/
playwright-cli run-code --filename=tests/trayectorias_playwright.js
playwright-cli close
```

[La prueba del navegador](../tests/pages_playwright.js) revisa los cuatro mecanismos, cambios de gravedad, recarga de un enlace, exportaciones, relevo, gráficos y vistas originales. La prueba requiere Playwright CLI y un navegador compatible.

El código fuente se mantiene en `main`. La rama `gh-pages` contiene exclusivamente los archivos generados y `.nojekyll`. Para actualizarla, toma una copia separada de esa rama, sustituye los archivos del sitio por el contenido del directorio generado y revisa las diferencias antes de confirmar y subir el cambio. No incluyas directorios de trabajo, credenciales, memorias, registros de ejecución o cachés en la distribución. En GitHub Pages la fuente es la raíz de `gh-pages`. Tras el despliegue, repite la prueba abriendo primero la dirección pública y confirma que el enlace de un ensayo funciona desde una sesión nueva.
