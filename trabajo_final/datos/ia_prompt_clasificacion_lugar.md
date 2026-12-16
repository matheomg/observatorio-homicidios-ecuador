# Prompt usado para clasificar el campo `lugar`

**Herramienta:** Claude (Anthropic), modelo `claude-sonnet-5-5`, mediante Claude Code. Fecha: 15 de diciembre de 2026.
**Entrada:** los 107 valores distintos del campo `lugar` del registro de homicidios, que quedan en 104 al quitar acentos y pasar a mayúsculas (tres pares solo difieren por el acento), con su frecuencia y la etiqueta `tipo_lugar` (PUBLICO/PRIVADO) que trae el registro.

**Prompt (resumen fiel de la instrucción dada):**

> Clasifica cada valor del campo `lugar` en exactamente una de estas categorías: VIVIENDA; VIA_PUBLICA_Y_ESPACIO_URBANO; ESPACIO_NATURAL_O_RURAL; COMERCIO_Y_OCIO; VEHICULO_Y_TRANSPORTE; INSTITUCION (cárceles, salud, educación, gobierno, seguridad, culto); NO_CLASIFICABLE.
> Para cada valor devuelve: la categoría, la confianza (alta o baja) y una nota cuando la confianza sea baja. Usa NO_CLASIFICABLE solo si el valor no tiene un significado reconocible. Marca con confianza baja los valores que podrían pertenecer a más de una categoría y los lugares improbables para un homicidio.

**Resultado de la IA:** `ia_clasificacion_lugar.csv` (104 filas, una por valor normalizado). El cuaderno lo carga, mide su cobertura y lo verifica (sección 8).

**Procedimiento de verificación (en el cuaderno):**
1. Cobertura: todos los valores distintos de los datos tienen categoría, y ninguna categoría del mapa sobra.
2. Concordancia con la etiqueta `tipo_lugar` del propio registro (público/privado) y con una regla de palabras clave independiente (kappa de Cohen).
3. Revisión manual de todos los valores marcados con confianza baja y de las filas donde la clasificación contradice `tipo_lugar`.

**Limitaciones:** el campo es una lista corta de categorías y no texto libre, por lo que la IA generativa aporta poco frente a una tabla de equivalencias hecha a mano; sirve para agilizar la tarea y para señalar valores dudosos. La clasificación no se repitió con otra instancia ni con otro modelo, así que no se mide su variabilidad. No hubo llamadas a una API desde el cuaderno: el mapa se generó una vez y se guarda como archivo para que el análisis sea reproducible sin credenciales.

## Corrección posterior a la revisión manual

Al revisar los 21 valores de baja confianza frente al área del hecho (urbano o rural) se encontró que `TERRENO BALDIO` (1.091 hechos), que la IA había asignado a `ESPACIO_NATURAL_O_RURAL`, ocurre en área urbana en el 49 % de los casos, frente al 31 % de esa categoría. Se separó en una categoría propia, `TERRENO_BALDIO`, en lugar de forzarlo a una de las siete categorías pedidas. El archivo `ia_clasificacion_lugar.csv` contiene la versión corregida (ocho categorías); la asignación original de la IA no se conserva en el archivo.
