"""Small Euler–Bernoulli FE model; standard library only, SI units."""
from math import pi, sqrt


def producto(a, b):
    return sum(x*y for x, y in zip(a, b))


def mv(a, x):
    return [producto(r, x) for r in a]


def ceros(n):
    return [[0.]*n for _ in range(n)]


def exterior(a, v, f):
    for i, vi in enumerate(v):
        for j, vj in enumerate(v):
            a[i][j] += f*vi*vj


def resolver(a, b):
    """Elimination with partial pivoting. No inverse of FE matrices needed."""
    m = [list(r)+[v] for r, v in zip(a, b)]
    n = len(m)
    for j in range(n):
        k = max(range(j,n), key=lambda i: abs(m[i][j]))
        m[j], m[k] = m[k], m[j]
        if abs(m[j][j]) < 1e-14:
            raise ValueError("Matriz singular")
        for k in range(j+1,n):
            f = m[k][j]/m[j][j]
            for c in range(j+1,n+1):
                m[k][c] -= f*m[j][c]
    x = [0.]*n
    for j in reversed(range(n)):
        x[j] = (m[j][-1]-sum(m[j][k]*x[k] for k in range(j+1,n)))/m[j][j]
    return x


class Viga:
    def __init__(self, largo, EI, masa_lineal, n, apoyo):
        self.largo, self.n, self.h = largo, n, largo/n
        self.rho, self.EI = masa_lineal, EI
        h = self.h
        self.K, self.M = ceros(2*(n+1)), ceros(2*(n+1))
        ke = ((12,6*h,-12,6*h),(6*h,4*h*h,-6*h,2*h*h),
              (-12,-6*h,12,-6*h),(6*h,2*h*h,-6*h,4*h*h))
        me = ((156,22*h,54,-13*h),(22*h,4*h*h,13*h,-3*h*h),
              (54,13*h,156,-22*h),(-13*h,-3*h*h,-22*h,4*h*h))
        for e in range(n):
            for i in range(4):
                for j in range(4):
                    self.K[2*e+i][2*e+j] += EI/h**3 * ke[i][j]
                    self.M[2*e+i][2*e+j] += masa_lineal*h/420 * me[i][j]
        fijos = {0,2*n} if apoyo == "articulada" else {0,1}
        self.libres = [i for i in range(len(self.K)) if i not in fijos]
        k, m = ([[a[i][j] for j in self.libres] for i in self.libres] for a in (self.K,self.M))
        z = [1. if i%2==0 else 0. for i in self.libres]
        for _ in range(20):
            zz = resolver(k, mv(m, z))
            norma = sqrt(producto(zz, mv(m, zz)))
            z = [v/norma for v in zz]
        self.phi = [0.]*len(self.K)
        for i, v in zip(self.libres, z):
            self.phi[i] = v
        referencia = largo/2 if apoyo == "articulada" else largo
        factor = self.en(referencia)[0]
        self.phi = [v/factor for v in self.phi]
        self.mm = producto(self.phi,mv(self.M,self.phi))
        self.kk = producto(self.phi,mv(self.K,self.phi))
        self.hz = sqrt(self.kk/self.mm)/(2*pi)
        self.apoyo = apoyo

    def en(self, x):
        x = max(0., min(self.largo,x))
        i = min(self.n-1, int(x/self.h))
        h = self.h
        s = (x-i*h)/h
        h0 = [1-3*s*s+2*s**3, h*(s-2*s*s+s**3), 3*s*s-2*s**3, h*(-s*s+s**3)]
        h1 = [(-6*s+6*s*s)/h,1-4*s+3*s*s,(6*s-6*s*s)/h,-2*s+3*s*s]
        return [producto(self.phi[2*i:2*i+4],a) for a in (h0,h1)]

    def cuadratura(self):
        # 4-point Gauss: exact for products of cubic shape functions.
        for e in range(self.n):
            for x,w in ((-.8611363115940526,.3478548451374538),
                        (-.3399810435848563,.6521451548625461),
                        (.3399810435848563,.6521451548625461),
                        (.8611363115940526,.3478548451374538)):
                yield (e+(1+x)/2)*self.h, w*self.h/2

    def exportar(self):
        return dict(largo_m=self.largo, elementos=self.n, apoyo=self.apoyo,
                    K=self.K,M=self.M,gdl_libres=self.libres,modo=self.phi,
                    frecuencia_hz=self.hz,masa_modal_kg=self.mm,rigidez_modal_N_m=self.kk)
