# Cubo inercial: una arista, una rueda de reacción

En el Docker del [laboratorio](lab-adrc.md), abre **http://localhost:8081/cubo**.
Con **Base**, el cubo empieza inclinado 2° y recibe un torque externo entre 1,00 y
1,10 s. El motor intercambia momento angular entre cuerpo y rotor: al acelerar
la rueda, el cubo recibe un torque opuesto. **Torque insuficiente** muestra
la caída, no un ajuste mágico del controlador.

## Modelo y teoría

El cuerpo es rígido, uniformemente distribuido para estimar su inercia
(J_b=2ma^2/3) sobre la arista, y el rotor aporta una inercia axial sintética
(J_r). Se ignora la masa traslacional adicional del rotor. Definimos
(	heta=0) en vertical, (v=dot	heta), (w) velocidad rotor respecto
al cuerpo y (G=mga/sqrt{2}). El rotor en el marco fijo gira a (v+w).

- Cuerpo: (J_bdot v = Gsin	heta - b v + d - u).
- Rotor: (J_r(dot v+dot w)=u).
- Momento angular sobre la arista: (H=(J_b+J_r)v+J_rw). El motor interno
  desaparece de (dot H=Gsin	heta-bv+d).
- Con (	heta) pequeña, usamos realimentación de (	heta,v,w); se
  recalculan ganancias para polos −4, −6 y −8 s⁻¹ sin saturación, no para
  garantizar equilibrio con cualquier masa, golpe o límite.
- La envolvente del motor reduce gradualmente el torque que acelera el rotor
  al acercarse a la velocidad sin carga. Permite frenar y no recorta la
  velocidad como estado; fuerzas externas pueden superar esa referencia.
- Energía (E=J_bv^2/2+J_r(v+w)^2/2+Gcos	heta). La potencia del motor
  es (uw) y el balance es (dot E=uw+dv-bv^2). El CSV entrega el
  residuo tras descontar trabajo y disipación; no es error de medición.

Se integra con RK4 a 1 ms y se grafica cada 10 ms. En los valores base el
ángulo vuelve prácticamente a cero en 5 s; la variante de torque insuficiente
cruza 45° a los 0,229 s. En ese instante se detiene porque ya podría tocar
otra cara. No hay impacto, deslizamiento, controlador físico, tres ruedas,
balance sobre una esquina ni elementos finitos en este caso rígido.
