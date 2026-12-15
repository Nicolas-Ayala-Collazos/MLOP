"use strict"
const solicitar = window.MLOPWeb?.solicitar ?? window.fetch.bind(window);

const plantas = {
  brazo: {
    resumen: "Varilla rígida con carga en la punta. El comparador clásico usa un PD de posición y velocidad.",
    motor: "Par en la base. El signo positivo eleva la punta.",
    carga: "Par externo con el mismo signo mecánico que u.",
    salida: "Ángulo del brazo respecto a la horizontal.",
    eso: "La entrada a del ESO es el incremento de par aplicado sobre el sesgo de equilibrio.",
    inestable: true
  },
  bola: {
    resumen: "El comparador clásico usa una cascada PD. El lazo de posición pide una inclinación y el lazo interno mueve la viga.",
    motor: "Par en el eje de la viga. El signo positivo favorece el avance de la bola.",
    carga: "Par externo sobre el mismo eje y con el mismo signo mecánico que u.",
    salida: "Posición de la bola a lo largo del riel, creciente hacia el extremo positivo.",
    eso: "La entrada a del ESO es una inclinación virtual reconstruida a partir del par aplicado y del estado de la viga. P(s) usa el par del motor.",
    inestable: false
  },
  pendulo: {
    resumen: "Dos eslabones flexibles unidos por una bisagra pasiva. El comparador clásico usa un PD con velocidad estimada.",
    motor: "Par que gira el primer eslabón en el sentido positivo del ángulo de base.",
    carga: "Par externo en la base con el mismo signo mecánico que u.",
    salida: "Ángulo absoluto del primer eslabón respecto a la vertical invertida.",
    eso: "La entrada a del ESO es el incremento de par aplicado sobre el sesgo de equilibrio. El control clásico también usa z₂ para la velocidad de base.",
    inestable: true
  },
  cubo: {
    resumen: "Un cubo sobre una arista se equilibra con una rueda de reacción. El comparador clásico realimenta ángulo, velocidad y momento angular.",
    motor: "Par sobre la rueda. La reacción sobre el cuerpo tiene signo opuesto.",
    carga: "Par externo sobre el cuerpo en el sentido positivo de su inclinación.",
    salida: "Inclinación respecto a la vertical. La prueba parte de 0° y regula alrededor de ese ángulo.",
    eso: "La entrada a del ESO es el par de la rueda. La reacción sobre el cuerpo explica el signo negativo de b₀.",
    inestable: true
  }
}

const porId = id => document.getElementById(id)
const pestañas = [...document.querySelectorAll("[data-planta]")]
const tiempo = porId("tiempo")
const frecuencia = porId("frecuencia")
const canvas = porId("curva-tiempo")
const contexto = canvas.getContext("2d")
const series = [
  { col: 1, control: porId("serie-libre"), lectura: porId("lectura-libre"), color: "#bccadd", guiones: [7, 5] },
  { col: 2, control: porId("serie-clasico"), lectura: porId("lectura-clasico"), color: "#ffd197", guiones: [4, 3] },
  { col: 3, control: porId("serie-adrc"), lectura: porId("lectura-adrc"), color: "#7edbff", guiones: [] },
  { col: 4, control: porId("serie-z1"), lectura: porId("lectura-z1"), color: "#d6b3f8", guiones: [1, 4] }
]
const formatos = new Map()
const bancoBase = location.protocol === "file:" ? "http://127.0.0.1:8081" : ""
let archivo
let planta
let cuadro = 0
let area

function formato(cifras) {
  if (!formatos.has(cifras)) {
    formatos.set(cifras, new Intl.NumberFormat("es-CO", {
      maximumSignificantDigits: cifras,
      useGrouping: false
    }))
  }
  return formatos.get(cifras)
}

function cientifico(valor, cifras) {
  const [coeficiente, exponente] = valor.toExponential(cifras - 1).split("e")
  return [formato(cifras).format(Number(coeficiente)), String(Number(exponente))]
}

function numero(valor, cifras = 4) {
  if (!Number.isFinite(valor)) return "—"
  if (valor === 0) return "0"
  const magnitud = Math.abs(valor)
  if (magnitud < 0.001 || magnitud >= 1000000) {
    const [coeficiente, exponente] = cientifico(valor, cifras)
    return `${coeficiente}e${exponente}`.replaceAll("-", "−")
  }
  return formato(cifras).format(valor).replace("-", "−")
}

function texto(id, valor) {
  porId(id).textContent = valor
}

function elemento(etiqueta, contenido, clase) {
  const nodo = document.createElement(etiqueta)
  nodo.textContent = contenido
  if (clase) nodo.className = clase
  return nodo
}

function polinomio(id, coeficientes) {
  const terminos = []
  const leidos = []
  for (const [indice, valor] of coeficientes.entries()) {
    if (valor === 0) continue
    const grado = coeficientes.length - indice - 1
    const signo = valor < 0 ? "−" : terminos.length ? "+" : ""
    const termino = elemento("span", signo)
    const partes = [signo]
    const magnitud = Math.abs(valor)
    if (magnitud < 0.001 || magnitud >= 1000000) {
      const [coeficiente, exponente] = cientifico(magnitud, 6)
      termino.append(`${coeficiente}×10`, elemento("sup", exponente.replace("-", "−")))
      partes.push(`${coeficiente} por diez elevado a ${exponente}`)
    } else if (magnitud !== 1 || grado === 0) {
      const coeficiente = numero(magnitud, 6)
      termino.append(coeficiente)
      partes.push(coeficiente)
    }
    if (grado > 0) {
      termino.append(elemento("var", "s"))
      partes.push("s")
      if (grado > 1) {
        termino.append(elemento("sup", grado))
        partes.push(`elevado a ${grado}`)
      }
    }
    terminos.push(termino)
    leidos.push(partes.join(" ").trim())
  }
  porId(id).replaceChildren(...(terminos.length ? terminos : ["0"]))
  return leidos.join(" ") || "0"
}

function ganancia(id, valor, unidad) {
  porId(id).replaceChildren(numero(valor, 5), elemento("small", unidad))
}

function leerTiempo() {
  const fila = planta.tiempo[Number(tiempo.value)]
  const instante = `${numero(fila[0], 6)} s`
  texto("lectura-tiempo", instante)
  tiempo.setAttribute("aria-valuetext", instante)
  for (const serie of series) {
    serie.lectura.textContent = `${numero(fila[serie.col])} ${planta.unidad}`
  }
  texto("lectura-z3", `${numero(fila[5])} ${planta.unidad_si}/s²`)
  prepararGrafica()
}

function respuestaCompleja(id, complejo) {
  const [real, imaginaria] = complejo
  const magnitud = Math.hypot(real, imaginaria)
  const db = magnitud ? `${numero(20 * Math.log10(magnitud))} dB` : "−∞ dB"
  const grados = Math.atan2(imaginaria, real) * 180 / Math.PI
  const fase = magnitud ? `∠ ${numero(grados)}°` : "∠ —"
  porId(id).replaceChildren(
    elemento("span", db, "magnitud-frecuencia"),
    elemento("span", fase, "fase-frecuencia"),
    elemento("span", `|H| ${numero(magnitud)}`, "lineal-frecuencia")
  )
}

function leerFrecuencia() {
  const punto = planta.frecuencia[Number(frecuencia.value)]
  const omega = `${numero(punto.omega, 6)} rad/s`
  texto("lectura-frecuencia", omega)
  frecuencia.setAttribute("aria-valuetext", omega)
  respuestaCompleja("frecuencia-p", punto.P)
  for (const metodo of ["clasico", "adrc"]) {
    for (const transferencia of ["L", "Tr", "Td"]) {
      respuestaCompleja(`frecuencia-${transferencia.toLowerCase()}-${metodo}`, punto[metodo][transferencia])
    }
  }
}

function mostrarFuncion() {
  const camino = porId("funcion").value
  const ley = porId("ley")
  const libre = camino === "P"
  ley.disabled = libre
  const coef = libre ? planta.planta : planta.lazos[ley.value][camino]
  const numerador = polinomio("numerador-lazo", coef.num)
  const denominador = polinomio("denominador-lazo", coef.den)
  const simbolo = porId("simbolo-lazo")
  simbolo.textContent = camino[0]
  if (camino.length > 1) simbolo.append(elemento("sub", camino[1]))
  simbolo.append("(s)")
  porId("modelo-lazo").setAttribute("aria-label", camino + " de s igual a " + numerador + ", dividido entre " + denominador)
  const unidad = planta.unidad_si + "/(N·m)"
  const explicacion = {
    P: "Salida por par de motor, sin realimentación, en " + unidad + ". Es la misma para las dos leyes.",
    L: "Retorno adimensional al abrir el lazo en el motor. El cierre utiliza 1 + L.",
    Tr: "Seguimiento adimensional de una referencia virtual introducida en la parte proporcional con el equilibrio fijo.",
    Td: "Salida por par externo en lazo cerrado, en " + unidad + ". La carga se aplica sobre la mecánica."
  }
  texto("interpretacion", explicacion[camino] + " Los coeficientes de la fracción se muestran redondeados.")
  texto("coeficientes", "num = [" + coef.num.join(", ") + "]\nden = [" + coef.den.join(", ") + "]")
}

function elegirPlanta(tipo) {
  planta = archivo[tipo]
  const ficha = plantas[tipo]
  const panel = porId("panel-planta")
  for (const pestaña of pestañas) {
    const activa = pestaña.dataset.planta === tipo
    pestaña.setAttribute("aria-selected", activa)
    pestaña.tabIndex = activa ? 0 : -1
    if (activa) panel.setAttribute("aria-labelledby", pestaña.id)
  }

  texto("nombre-planta", planta.nombre)
  texto("resumen-planta", ficha.resumen)
  texto("entrada-planta", ficha.motor)
  texto("carga-planta", ficha.carga)
  texto("salida-planta", ficha.salida)
  texto("entrada-eso", ficha.eso)
  const numerador = polinomio("numerador-planta", planta.planta.num)
  const denominador = polinomio("denominador-planta", planta.planta.den)
  porId("modelo-planta").setAttribute("aria-label", `P de s igual a ${numerador}, dividido entre ${denominador}`)
  const transferencia = `${planta.unidad_si}/(N·m)`
  texto("unidad-planta", `P = Y/U en ${transferencia}. Coeficientes redondeados para lectura.`)
  ganancia("ganancia-wc", planta.wc, "rad/s")
  ganancia("ganancia-wo", planta.wo, "rad/s")
  const unidadEntrada = tipo === "bola" ? "rad" : "(N·m)"
  ganancia("ganancia-b0", planta.b0, `(${planta.unidad_si}/s²)/${unidadEntrada}`)

  texto("eje-salida", `Cambio de salida Δy (${planta.unidad})`)
  const signo = planta.amplitud > 0 ? "+" : ""
  texto("detalle-escalon", `Δd = ${signo}${numero(planta.amplitud)} N·m desde t = 0 s`)
  tiempo.max = planta.tiempo.length - 1
  tiempo.value = Math.round((planta.tiempo.length - 1) / 2)
  frecuencia.max = planta.frecuencia.length - 1
  frecuencia.value = planta.indice_wc
  texto("omega-min", `${numero(planta.frecuencia[0].omega)} rad/s`)
  texto("omega-max", `${numero(planta.frecuencia.at(-1).omega)} rad/s`)
  texto("unidad-frecuencia", transferencia)
  texto("nota-frecuencia", ficha.inestable
    ? "P(jω) es una evaluación algebraica. En esta planta, los polos de lazo abierto en el semiplano derecho pueden hacer crecer la respuesta libre. Interpretar la magnitud como un régimen sinusoidal exige que los transitorios decaigan."
    : "P(jω) evalúa la planta linealizada en cada frecuencia. Las curvas temporales muestran el transitorio producido por un escalón.")
  const pasoMs = numero(planta.paso * 1000)
  const notaCubo = tipo === "cubo" ? " En el banco el cubo parte inclinado y recibe un golpe breve." : ""
  texto("nota-banco", `El ensayo temporal usa el modelo lineal local sin ruido ni saturación, con un paso de ${pasoMs} ms (planta con RK4 y ESO con Euler). El banco permite variar las cargas, el ruido y el relevo, y aplica los límites del actuador.${notaCubo}`)
  porId("ir-banco").href = (window.MLOPWeb?.banco ?? bancoBase + "/banco") + "?planta=" + tipo

  panel.hidden = false
  mostrarFuncion()
  leerTiempo()
  leerFrecuencia()
}

function escalaVertical(visibles) {
  let minimo = 0
  let maximo = 0
  for (const fila of planta.tiempo) {
    for (const serie of visibles) {
      const valor = fila[serie.col]
      if (!Number.isFinite(valor)) continue
      minimo = Math.min(minimo, valor)
      maximo = Math.max(maximo, valor)
    }
  }
  if (maximo === minimo) return [-1, -0.5, 0, 0.5, 1]
  const intervalo = (maximo - minimo) / 4
  const unidad = 10 ** Math.floor(Math.log10(intervalo))
  const factor = [1, 2, 2.5, 5, 10].find(n => n * unidad >= intervalo)
  const paso = (factor ?? 10) * unidad
  const inferior = Math.floor(minimo / paso)
  const superior = Math.ceil(maximo / paso)
  return Array.from({ length: superior - inferior + 1 }, (_, indice) => (inferior + indice) * paso)
}

function prepararGrafica() {
  if (!cuadro && contexto && planta) cuadro = requestAnimationFrame(dibujar)
}

function dibujar() {
  cuadro = 0
  const { width: ancho, height: alto } = canvas.getBoundingClientRect()
  if (!ancho || !alto) return
  const proporcion = window.devicePixelRatio || 1
  const anchoReal = Math.round(ancho * proporcion)
  const altoReal = Math.round(alto * proporcion)
  if (canvas.width !== anchoReal || canvas.height !== altoReal) {
    canvas.width = anchoReal
    canvas.height = altoReal
  }
  contexto.setTransform(proporcion, 0, 0, proporcion, 0, 0)
  contexto.clearRect(0, 0, ancho, alto)
  contexto.font = "12px Segoe UI, system-ui, sans-serif"
  contexto.lineJoin = "round"
  contexto.lineCap = "round"

  const visibles = series.filter(serie => serie.control.checked)
  porId("sin-series").hidden = visibles.length > 0
  const marcas = escalaVertical(visibles)
  const etiquetas = marcas.map(marca => numero(marca, 3))
  const izquierda = Math.ceil(Math.max(...etiquetas.map(etiqueta => contexto.measureText(etiqueta).width))) + 9
  const derecha = ancho - 16
  const arriba = 11
  const abajo = alto - 40
  const minY = marcas[0]
  const maxY = marcas.at(-1)
  const minT = planta.tiempo[0][0]
  const maxT = planta.tiempo.at(-1)[0]
  const x = valor => izquierda + (valor - minT) / (maxT - minT || 1) * (derecha - izquierda)
  const y = valor => abajo - (valor - minY) / (maxY - minY) * (abajo - arriba)
  area = { izquierda, derecha, minT, maxT }

  contexto.lineWidth = 1
  contexto.fillStyle = "#c4d5e6"
  contexto.textAlign = "right"
  contexto.textBaseline = "middle"
  marcas.forEach((marca, indice) => {
    const fila = y(marca)
    contexto.strokeStyle = marca === 0 ? "#627d98" : "#30485e"
    contexto.beginPath()
    contexto.moveTo(izquierda, fila)
    contexto.lineTo(derecha, fila)
    contexto.stroke()
    contexto.fillText(etiquetas[indice], izquierda - 6, fila)
  })

  contexto.strokeStyle = "#30485e"
  contexto.textAlign = "center"
  contexto.textBaseline = "top"
  const divisiones = ancho < 370 ? 3 : 5
  for (let indice = 0; indice <= divisiones; indice++) {
    const marca = minT + (maxT - minT) * indice / divisiones
    const columna = x(marca)
    contexto.beginPath()
    contexto.moveTo(columna, arriba)
    contexto.lineTo(columna, abajo)
    contexto.stroke()
    contexto.fillText(numero(marca, 3), columna, abajo + 5)
  }
  contexto.fillText("Tiempo (s)", (izquierda + derecha) / 2, abajo + 23)

  const muestra = planta.tiempo[Number(tiempo.value)]
  const cursor = x(muestra[0])
  contexto.strokeStyle = "#8cabc6"
  contexto.setLineDash([2, 4])
  contexto.beginPath()
  contexto.moveTo(cursor, arriba)
  contexto.lineTo(cursor, abajo)
  contexto.stroke()

  for (const serie of visibles) dibujarSerie(serie, x, y, muestra, cursor)
  contexto.setLineDash([])
}

function dibujarSerie(serie, x, y, muestra, cursor) {
  contexto.strokeStyle = serie.color
  contexto.lineWidth = serie.col === 3 ? 2.5 : 1.9
  contexto.setLineDash(serie.guiones)
  contexto.beginPath()
  let conectado = false
  for (const fila of planta.tiempo) {
    const valor = fila[serie.col]
    if (!Number.isFinite(valor)) {
      conectado = false
      continue
    }
    if (conectado) contexto.lineTo(x(fila[0]), y(valor))
    else contexto.moveTo(x(fila[0]), y(valor))
    conectado = true
  }
  contexto.stroke()
  if (!Number.isFinite(muestra[serie.col])) return
  contexto.beginPath()
  contexto.arc(cursor, y(muestra[serie.col]), 3.3, 0, 2 * Math.PI)
  contexto.fillStyle = serie.color
  contexto.fill()
}

function buscarInstante(evento) {
  if (!area) return
  const cursor = evento.clientX - canvas.getBoundingClientRect().left
  const fraccion = Math.max(0, Math.min(1, (cursor - area.izquierda) / (area.derecha - area.izquierda)))
  const deseado = area.minT + fraccion * (area.maxT - area.minT)
  let inferior = 0
  let superior = planta.tiempo.length - 1
  while (inferior + 1 < superior) {
    const medio = Math.floor((inferior + superior) / 2)
    if (planta.tiempo[medio][0] <= deseado) inferior = medio
    else superior = medio
  }
  tiempo.value = deseado - planta.tiempo[inferior][0] <= planta.tiempo[superior][0] - deseado ? inferior : superior
  leerTiempo()
}

function cambiarPestaña(pestaña) {
  const plantaElegida = pestaña.dataset.planta
  if (pestaña.getAttribute("aria-selected") !== "true") elegirPlanta(plantaElegida)
  if (!bancoBase) {
    const url = new URL(location.href)
    url.searchParams.set("planta", plantaElegida)
    history.replaceState(null, "", url)
  }
}

function desplazarPestaña(evento) {
  const indice = pestañas.indexOf(evento.currentTarget)
  const ultima = pestañas.length - 1
  const destino = {
    ArrowLeft: (indice + ultima) % pestañas.length,
    ArrowRight: (indice + 1) % pestañas.length,
    Home: 0,
    End: ultima
  }[evento.key]
  if (destino === undefined) return
  evento.preventDefault()
  pestañas[destino].focus()
  cambiarPestaña(pestañas[destino])
}

async function iniciar() {
  if (bancoBase) porId("inicio").href = `${bancoBase}/`
  try {
    archivo = window.MLOP_LAZOS
    if (!archivo) {
      const respuesta = await solicitar("/api/lazos")
      if (!respuesta.ok) throw new Error("No se pudo cargar la guía")
      archivo = await respuesta.json()
    }
    const pedida = new URLSearchParams(location.search).get("planta")
    elegirPlanta(Object.hasOwn(plantas, pedida) ? pedida : "brazo")
  } catch {
    const estado = porId("estado")
    estado.textContent = "No se pudieron cargar los modelos. Recarga la guía para volver a intentarlo."
    estado.classList.add("error")
    return
  }

  porId("estado").hidden = true
  for (const pestaña of pestañas) {
    pestaña.disabled = false
    pestaña.addEventListener("click", () => cambiarPestaña(pestaña))
    pestaña.addEventListener("keydown", desplazarPestaña)
  }
  tiempo.addEventListener("input", leerTiempo)
  porId("funcion").addEventListener("change", mostrarFuncion)
  porId("ley").addEventListener("change", mostrarFuncion)
  frecuencia.addEventListener("input", leerFrecuencia)
  porId("volver-wc").addEventListener("click", () => {
    frecuencia.value = planta.indice_wc
    leerFrecuencia()
  })
  for (const serie of series) serie.control.addEventListener("change", prepararGrafica)
  canvas.addEventListener("click", buscarInstante)
  new ResizeObserver(prepararGrafica).observe(canvas)
}

iniciar()
