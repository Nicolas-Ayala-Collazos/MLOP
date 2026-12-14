# Dialecto Grados v1

Los **grados son códigos discretos**, no coordenadas ni cifrado. El dialecto es propio del proyecto, pero el diccionario es público y auditable. Un número por sí solo no ejecuta acciones: cada receptor valida versión, corrida, secuencia, ruta y transición.

| Código | Emisor → receptor | Significado |
| --- | --- | --- |
| 0° | generador → validador | La captura de la señal de prueba está lista. |
| 90° | validador → priorizador | La captura pasó la validación. |
| 180° | priorizador → revisor | El informe de la captura está listo para revisión humana. No está aprobado. |
| 270° | etapa actual → revisor | La etapa falló; la corrida se detuvo. |

Secuencia normal: **0° → 90° → 180°**. El rechazo **270°** puede cerrar la corrida en cualquier etapa; ningún agente continúa después. No se acepta un mensaje duplicado, de otra corrida o fuera de orden.

## Formato interoperable

Un objeto JSON por línea, sin texto libre ni datos operativos:

```json
{"version":"grados/1","corrida":"f3fd19e2c5344ddc99cbb7c46fbf7c3a","secuencia":2,"emisor":"validador","receptor":"priorizador","grado":90}
```

El campo `grado` es un entero sin el símbolo °. El identificador de corrida es hexadecimal de 32 caracteres. Los grados no codifican nombres, información privada ni instrucciones ocultas. Otros entornos que implementen este contrato deben proveer su propio transporte y autenticación; esta demostración intercambia mensajes **localmente** y no expone servicios ni utiliza modelos de lenguaje. El rol `revisor` es un punto de revisión humana, no un cuarto agente que toma decisiones.

## Prueba local

Una vez instaladas las [dependencias](../README.md), ejecuta `python src/demo_agentes.py`. El resultado se escribe en `reports/mensajes_grados.jsonl`; ese archivo se reemplaza al iniciar una corrida. Para simular una captura inválida y verificar la parada, añade `--captura-invalida`. El 270° cierra la corrida sin emitir 180°.

## Predicción con un tensor de transiciones

El tensor tiene forma **(2, 3, 4)**: **perfil de corrida × grado previo × próximo grado**. Los perfiles `estable` y `estres` se eligen **antes** de ejecutar la demo. A partir de conteos ficticios, se agrega uno a cada transición permitida y se normalizan las probabilidades por fila. Las transiciones imposibles conservan probabilidad cero.

Por ejemplo, tras **0°**, el perfil estable estima **81,8 % para 90°** y **18,2 % para 270°**. El receptor puede anticipar qué resultado es más probable sin recibir una frase completa. El emisor todavía confirma lo que pasó con el grado real. Una predicción nunca sustituye un mensaje ni autoriza avanzar.

Prueba `python src/demo_agentes.py --perfil estres`: el perfil cambia **el pronóstico**, no el resultado de la revisión de la captura. Compara `reports/predicciones_grados.jsonl` (pronóstico registrado antes de ejecutar cada etapa) con `reports/mensajes_grados.jsonl` (hecho confirmado). Es un modelo probabilístico didáctico, no un LLM ni una medición de desempeño con agentes reales.
