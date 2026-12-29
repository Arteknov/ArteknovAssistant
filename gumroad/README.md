# De la carpeta a Gumroad

Herramientas para revisar un producto y hacer su portada antes de subirlo. No publican nada.

## Una carpeta por producto

En `privado/`, que no se sube a git porque este repositorio es público:

```
privado/nombre/
  ficha.json      lo que promete la página de venta
  producto.zip    lo que recibe quien compra
  obra.png        cuadro de la obra, de 2560 px de ancho o más, sin texto ni logo
```

`fichas/generative-shader-library.json` sirve de ejemplo. Solo se guardan ahí fichas de productos ya publicados.

## Pasos

```bash
python3 revisar.py --inventario producto.zip      # qué trae
node portada.js ficha.json obra.png salida/nombre # portada y miniatura
python3 revisar.py ficha.json producto.zip --portada salida/nombre/portada.png --abrir
```

1. Corregir todo lo que salga como `CORREGIR`.
2. Resolver a mano lo que salga como `REVISAR`.
3. Subir el mismo ZIP a Gumroad, hacer una compra de prueba y publicar.

## Qué revisa

- Que el ZIP abra y no traiga archivos sobrantes, claves ni rutas de tu computadora.
- Que haya tantos archivos como promete la ficha.
- Resolución, fps, duración, códec, audio y cierre del bucle.
- Que los PDF abran y los scripts de Python no tengan errores de sintaxis.
- Con `--abrir`, que los HTML carguen sin internet ni errores.
- Menciones de Ultralytics, por su licencia AGPL.
- Que la portada sea 16:9 y mida al menos 1280×720.

No comprueba que los programas funcionen ni que las traducciones sean correctas; eso va en `a_mano`.

Necesita Python 3, ffmpeg y Node con Playwright. `pdfinfo` es opcional. `python3 prueba.py` comprueba el revisor.

## Reunir todo para probar

```bash
python3 reunir.py
```

Busca los productos de `privado/` en tu carpeta personal y en los discos conectados, y los copia en `Arteknov-Pruebas`, en el Escritorio. No toca los originales. Cada ficha necesita `buscar` y `extensiones`.

`PRUEBAS.csv` tiene una columna para Mac y otra para Windows. Para la segunda vuelta se copia la carpeta completa a la computadora con Windows.
