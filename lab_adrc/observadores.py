"""Observadores discretos de posición con aceleración modelada conocida, en SI."""

from math import expm1, isfinite, sqrt


def _positivo(valor, nombre):
    if not isfinite(valor) or valor <= 0:
        raise ValueError(f"{nombre} debe ser finito y positivo")


class Luenberger:
    """Estimador de posición y velocidad con dos polos discretos iguales."""

    def __init__(self, h, inicial):
        _positivo(h, "h")
        if not isfinite(inicial):
            raise ValueError("La posición inicial debe ser finita")
        self._h = h
        self._medio_h2 = h * h / 2
        self._posicion = float(inicial)
        self._velocidad = 0.0
        self._wo = None
        self._ganancia = (0.0, 0.0)
        self.innovacion = 0.0
        self.sigma = None

    @property
    def ganancia(self):
        return list(self._ganancia)

    @property
    def z(self):
        return [self._posicion, self._velocidad, 0.0]

    def corregir(self, medida, wo):
        """Asimila la medida actual y devuelve el estado posterior."""
        if wo != self._wo or self._wo is None:
            _positivo(wo, "wo")
            # Con p = exp(-wo*h), F(I-KH) tiene traza 2p y determinante p².
            exponente = -wo * self._h
            diferencia = expm1(exponente)
            self._ganancia = (-expm1(2 * exponente), diferencia * (diferencia / self._h))
            self._wo = wo
        k_posicion, k_velocidad = self._ganancia
        self.innovacion = medida - self._posicion
        self._posicion += k_posicion * self.innovacion
        self._velocidad += k_velocidad * self.innovacion
        return self.z

    def predecir(self, aceleracion):
        """Propaga el estado con la aceleración modelada constante en el paso."""
        self._posicion += self._h * self._velocidad + self._medio_h2 * aceleracion
        self._velocidad += self._h * aceleracion


class Kalman:
    """Estimador con aceleración residual impulsada por ruido blanco de densidad q.

    El ruido de medida tiene varianza r. El prior asigna a la posición una
    varianza r y usa T = 0,1 s como escala inicial para sus derivadas. Sus
    varianzas son r/T² para la velocidad y r/T⁴ + qT para la aceleración residual.
    """

    def __init__(self, h, inicial, q, r):
        _positivo(h, "h")
        _positivo(q, "q")
        _positivo(r, "r")
        if not isfinite(inicial):
            raise ValueError("La posición inicial debe ser finita")
        self._h = h
        h2, h3 = h * h, h * h * h
        self._medio_h2 = h2 / 2
        self._r = r
        # Entradas 00, 01, 02, 11, 12, 22 de la integral exacta del ruido.
        self._Q = (q * h3 * h2 / 20, q * h3 * h / 8, q * h3 / 6,
                   q * h3 / 3, q * h2 / 2, q * h)
        t = 0.1
        self._P = (r, 0.0, 0.0, r / t**2, 0.0, r / t**4 + q * t)
        self._posicion = float(inicial)
        self._velocidad = 0.0
        self._residual = 0.0
        self._ganancia = (0.0, 0.0, 0.0)
        self.innovacion = 0.0
        self.var_innovacion = None
        self.sigma = sqrt(r)

    @property
    def ganancia(self):
        return list(self._ganancia)

    @property
    def z(self):
        return [self._posicion, self._velocidad, self._residual]

    @property
    def Q(self):
        """Covarianza de proceso para un intervalo h."""
        q00, q01, q02, q11, q12, q22 = self._Q
        return [[q00, q01, q02], [q01, q11, q12], [q02, q12, q22]]

    @property
    def P(self):
        """Covarianza del estado actual, antes o después de la corrección."""
        p00, p01, p02, p11, p12, p22 = self._P
        return [[p00, p01, p02], [p01, p11, p12], [p02, p12, p22]]

    def corregir(self, medida, wo):
        """Asimila la medida actual. q y r determinan la ganancia de Kalman."""
        p00, p01, p02, p11, p12, p22 = self._P
        r = self._r
        s = p00 + r
        self.var_innovacion = s
        k0, k1, k2 = p00 / s, p01 / s, p02 / s
        self._ganancia = (k0, k1, k2)
        self.innovacion = medida - self._posicion
        self._posicion += k0 * self.innovacion
        self._velocidad += k1 * self.innovacion
        self._residual += k2 * self.innovacion

        # Joseph: A P Aᵀ + K r Kᵀ, con A = I - KH y H = [1, 0, 0].
        a = r / s  # Equivale a 1 - k0 y evita la resta cerca de k0 = 1.
        ap10 = p01 - k1 * p00
        ap20 = p02 - k2 * p00
        posterior00 = a * a * p00 + k0 * k0 * r
        self._P = (
            posterior00,
            a * ap10 + k0 * k1 * r,
            a * ap20 + k0 * k2 * r,
            (p11 - k1 * p01) - k1 * ap10 + k1 * k1 * r,
            (p12 - k1 * p02) - k2 * ap10 + k1 * k2 * r,
            (p22 - k2 * p02) - k2 * ap20 + k2 * k2 * r,
        )
        self.sigma = sqrt(posterior00)
        return self.z

    def predecir(self, aceleracion):
        """Integra la aceleración conocida más el residual y propaga P."""
        h, b = self._h, self._medio_h2
        total = aceleracion + self._residual
        self._posicion += h * self._velocidad + b * total
        self._velocidad += h * total

        p00, p01, p02, p11, p12, p22 = self._P
        q00, q01, q02, q11, q12, q22 = self._Q
        # F P Fᵀ + Q para F = [[1, h, h²/2], [0, 1, h], [0, 0, 1]].
        fp00 = p00 + h * p01 + b * p02
        fp01 = p01 + h * p11 + b * p12
        fp02 = p02 + h * p12 + b * p22
        fp11 = p11 + h * p12
        fp12 = p12 + h * p22
        self._P = (
            fp00 + h * fp01 + b * fp02 + q00,
            fp01 + h * fp02 + q01,
            fp02 + q02,
            fp11 + h * fp12 + q11,
            fp12 + q12,
            p22 + q22,
        )
