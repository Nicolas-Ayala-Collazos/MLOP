"""Observador del péndulo flexible con estados de carga aumentados."""

from math import isfinite, sqrt, tanh
from operator import mul

from .fem import producto


def _identidad(n):
    return [[float(i == j) for j in range(n)] for i in range(n)]


def _multiplicar(a, b):
    columnas = list(zip(*b))
    return [[sum(map(mul, fila, columna)) for columna in columnas] for fila in a]


def _covarianza(f, p, q):
    fp = _multiplicar(f, p)
    n = len(f)
    resultado = [[0.] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            resultado[i][j] = resultado[j][i] = sum(map(mul, fp[i], f[j])) + q[i][j]
    return resultado


def _transicion(a, t, orden):
    """Polinomio de Taylor de exp(At) a orden 4, o de su integral a orden 3."""
    n = len(a)
    at = [[t * valor for valor in fila] for fila in a]
    base = _identidad(n)
    acumulada = [fila[:] for fila in base]
    for k in range(1, 5 - orden):
        base = _multiplicar(at, base)
        base = [[v / (k + orden) for v in fila] for fila in base]
        for fila, nueva in zip(acumulada, base):
            for j, v in enumerate(nueva):
                fila[j] += v
    return acumulada


def _discretizar(a, entrada, bisagra, h, subpasos, densidades):
    """RK4 compuesto para F y B. Cuadratura de Gauss positiva para Q."""
    n = len(a)
    dt = h / subpasos
    f_dt = _transicion(a, dt, 0)
    integral = _transicion(a, dt, 1)
    b_dt = [dt * producto(fila, entrada) for fila in integral]
    c_dt = [dt * producto(fila, bisagra) for fila in integral]

    # Cada caminata aporta q ∫ g(t)g(t)ᵀ dt desde su columna de exp(At).
    q_dt = [[0.] * n for _ in range(n)]
    raiz = sqrt(3 / 5)
    for nodo, peso in ((-raiz, 5 / 9), (0., 8 / 9), (raiz, 5 / 9)):
        transicion = _transicion(a, dt * (1 + nodo) / 2, 0)
        for indice, densidad in enumerate(densidades, start=8):
            g = [fila[indice] for fila in transicion]
            escala = densidad * dt * peso / 2
            for i in range(n):
                for j in range(i + 1):
                    q_dt[i][j] = q_dt[j][i] = q_dt[i][j] + escala * g[i] * g[j]

    f, b, c, q = _identidad(n), [0.] * n, [0.] * n, [[0.] * n for _ in range(n)]
    for _ in range(subpasos):
        f = _multiplicar(f_dt, f)
        b = [producto(fila, b) + valor for fila, valor in zip(f_dt, b_dt)]
        c = [producto(fila, c) + valor for fila, valor in zip(f_dt, c_dt)]
        q = _covarianza(f_dt, q, q_dt)
    return f, b, c, q


def _actualizar_covarianza(p, r, canal):
    """Actualización escalar Joseph para una componente observada del estado."""
    n = len(p)
    s = p[canal][canal] + r
    k = [fila[canal] / s for fila in p]
    a = r / s
    posterior = [[0.] * n for _ in range(n)]
    for i in range(n):
        ap_ic = a * p[i][canal]
        for j in range(i + 1):
            ap_ij = p[i][j] - k[i] * p[canal][j]
            valor = ap_ij - ap_ic * k[j] + k[i] * r * k[j]
            posterior[i][j] = posterior[j][i] = valor
    posterior[canal][canal] = a**2 * p[canal][canal] + k[canal]**2 * r
    return posterior, k, s


class KalmanModal:
    """Estima cuatro posiciones, cuatro velocidades y un par efectivo en el eje.

    h en segundos, q en (N·m)²/s y r en rad². Si se especifica r2 en rad²,
    también se mide θ2 absoluto y se estima una fuerza transversal de punta
    con densidad q_fuerza en N²/s. El par aplicado entra en N·m e incluye
    cualquier sesgo del mando.
    La pose inicial puede darse por la consigna de equilibrio. Si se omite,
    la media inicial es cero. El prior diagonal admite desplazamientos de
    0,05 rad, flexiones de 5 mm, un par de 0,03 N·m y una fuerza de 0,05 N
    (desviaciones estándar).
    """

    def __init__(self, h, planta, q, r, pose=None, r2=None, q_fuerza=.001):
        if not all(isfinite(valor) and valor > 0 for valor in (h, q, r)):
            raise ValueError("h, q y r deben ser finitos y positivos")
        dual = r2 is not None
        if dual and not all(isfinite(valor) and valor > 0 for valor in (r2, q_fuerza)):
            raise ValueError("r2 y q_fuerza deben ser finitos y positivos")
        if planta._tipo != "pendulo":
            raise ValueError("KalmanModal requiere la mecánica del péndulo flexible")
        mecanica = planta._mecanica
        self._umbral = mecanica.umbral_seco
        self._friccion = (mecanica.p["friccion"], mecanica.p["friccion2"])
        self._bisagra = tuple(mecanica.bisagra)
        fr1, fr2 = (f / self._umbral for f in self._friccion)
        n = 10 if dual else 9
        a = [[0.] * n for _ in range(n)]
        for i in range(4):
            a[i][4 + i] = 1.
            a[4 + i][:4] = [-v for v in mecanica.acc_K[i]]
            a[4 + i][4:8] = [-v - fr2 * mecanica.acc_bisagra[i] * b
                              for v, b in zip(mecanica.acc_D[i], self._bisagra)]
            a[4 + i][4] -= fr1 * mecanica.acc_eje[i]
            a[4 + i][8] = mecanica.acc_eje[i]
            if dual:
                a[4 + i][9] = mecanica.acc_punta[i]
        b = [0., 0., 0., 0., *mecanica.acc_eje] + [0.] * (n - 8)
        c = [0., 0., 0., 0., *mecanica.acc_bisagra] + [0.] * (n - 8)
        subpasos = mecanica.subpasos(h)
        if subpasos > 8:
            raise ValueError("Paso demasiado grande para la dinámica del péndulo")
        densidades = (q, q_fuerza) if dual else (q,)
        self._F, self._B, self._C, self._Q = _discretizar(a, b, c, h, subpasos, densidades)
        self._x = [0.] * n
        if pose is not None:
            if len(pose) != 4 or not all(map(isfinite, pose)):
                raise ValueError("La pose nominal del péndulo debe tener cuatro coordenadas finitas")
            self._x[:4] = pose
        desvios = (.05, .05, .005, .005, .3, .3, .03, .03, .03)
        if dual:
            desvios += (.05,)
        self._P = [[di**2 if i == j else 0. for j in range(n)] for i, di in enumerate(desvios)]
        self._r = r
        self._r2 = r2
        self.sigma = desvios[0]
        self.var_innovacion = self._P[0][0] + r
        self.innovacion = 0.
        self.innovacion2 = None
        self.nis = 0.
        self._S = [[self.var_innovacion, 0.], [0., self._P[1][1] + r2]] if dual else [[self.var_innovacion]]
        self._ganancia = [[0., 0.] for _ in range(n)] if dual else [0.] * n

    @property
    def estados(self):
        return self._x[:8]

    @property
    def par_estimado(self):
        return self._x[8]

    @property
    def fuerza_estimada(self):
        return self._x[9] if self._r2 is not None else None

    @property
    def P(self):
        return [fila[:] for fila in self._P]

    @property
    def Q(self):
        return [fila[:] for fila in self._Q]

    @property
    def F(self):
        return [fila[:] for fila in self._F]

    @property
    def B(self):
        return self._B[:]

    @property
    def C(self):
        return self._C[:]

    @property
    def H(self):
        if self._r2 is None:
            return [1.] + [0.] * 8
        return [[1.] + [0.] * 9, [0., 1.] + [0.] * 8]

    @property
    def ganancia(self):
        if self._r2 is None:
            return self._ganancia[:]
        return [fila[:] for fila in self._ganancia]

    @property
    def S(self):
        return [fila[:] for fila in self._S]

    def corregir(self, medida, wo, medida2=None):
        """Asimila las medidas disponibles y devuelve los ocho estados posteriores.

        wo se conserva para la interfaz común. Si falta medida2 en modo dual,
        se corrige solo θ1 y el NIS se calcula con la medida disponible.
        """
        p = self._P
        posterior, k1, s = _actualizar_covarianza(p, self._r, 0)
        self.var_innovacion = s
        self.innovacion = medida - self._x[0]
        predicha2 = self._x[1]
        self._x = [x + ki * self.innovacion for x, ki in zip(self._x, k1)]
        self.innovacion2 = None
        self.nis = self.innovacion**2 / s
        self._ganancia = k1
        if self._r2 is None:
            self._S = [[s]]
        else:
            cruzada = p[1][0]
            self._S = [[s, cruzada], [cruzada, p[1][1] + self._r2]]
            if medida2 is None:
                self._ganancia = [[ki, 0.] for ki in k1]
            else:
                self.innovacion2 = medida2 - predicha2
                posterior, k2, s2 = _actualizar_covarianza(posterior, self._r2, 1)
                # La segunda innovación condicional elimina la parte explicada por θ1.
                # Deshacer ese cambio de base da la ganancia para las dos medidas originales.
                ajuste = cruzada / s
                condicional = self.innovacion2 - ajuste * self.innovacion
                self.nis += condicional**2 / s2
                self._ganancia = [[ki - ajuste * kj, kj] for ki, kj in zip(k1, k2)]
                self._x = [x + ki * condicional for x, ki in zip(self._x, k2)]

        self._P = posterior
        self.sigma = sqrt(posterior[0][0])
        return self.estados

    def predecir(self, par_aplicado):
        """Integra el modelo nominal más las cargas estimadas, con par aplicado ZOH.

        F incluye la tangente de la fricción seca en reposo. En la media se
        compensa su diferencia con tanh usando las velocidades estimadas al
        principio del paso. La covarianza usa la linealización fija.
        """
        v1 = self._x[4] / self._umbral
        v2 = producto(self._bisagra, self._x[4:8]) / self._umbral
        u = par_aplicado + self._friccion[0] * (v1 - tanh(v1))
        c = self._friccion[1] * (v2 - tanh(v2))
        self._x = [producto(fila, self._x) + bi * u + ci * c
                   for fila, bi, ci in zip(self._F, self._B, self._C)]
        self._P = _covarianza(self._F, self._P, self._Q)
