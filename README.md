# Monedillas

Enciclopedia de mi colección de monedas. Sustituye al Excel "Monedillas.xlsx".

## Desarrollo en el PC

```bash
py -3.12 -m venv venv
venv/Scripts/python -m pip install -r requirements-dev.txt
venv/Scripts/python -m pytest
```

## Importar el Excel

Sin `--confirmar` solo enseña el informe. Con `--html` escribe además una página con cada país, su bandera y cada
moneda con su foto, para revisar a ojo que todo está bien emparejado. Con `--confirmar` guarda en `data/monedas.db`
(o `MONEDAS_DB`) y las fotos en `data/imagenes/` (o `MONEDAS_IMAGENES`), en WebP de 800 y 300 px nombradas por su
hash. Si la base ya tiene monedas se niega, salvo con `--reemplazar`.

```bash
venv/Scripts/python -m monedas.importar_excel "C:/Users/davis/Downloads/Monedillas2.xlsx" --html informe_importacion.html
venv/Scripts/python -m monedas.importar_excel "C:/Users/davis/Downloads/Monedillas2.xlsx" --confirmar
```

| Qué | Cómo se lee |
|---|---|
| Categorías | Una por pestaña. Euro y Polygon no se importan. |
| Grupos | La fila 1 de cada columna: el país (en la pestaña España, la época, y el país es España). La imagen justo debajo es su bandera o escudo. |
| Países | `monedas/paises.py` da a cada grupo su país canónico y continente: el mismo Estado aunque cambie de régimen cuenta como un país (RS Búlgara → Bulgaria, RDA/RFA/II Reich → Alemania); URSS, Checoslovaquia, Yugoslavia o Austria-Hungría van aparte. |
| Monedas | Cada texto bajo "Tengo:", con la foto anclada en la fila de debajo. El enlace a Numista sale del hipervínculo o de la fórmula `=HYPERLINK`. |
| Unidades | Una por año: "(1974 y 1990)" son dos. "(1993, 95, 07)" → 1993, 1995, 2007. "(1970 / 1349)" es un solo año en dos calendarios. "[2 unidades]" con un año repite ese año. |
| ID de Numista | De `catalogue/piecesNNN.html` o del enlace corto `numista.com/NNN`. |
| Notas | Un texto sin año, enlace ni foto ("Réplica de la FNMT") se guarda como nota de la moneda de encima. |
| Monarca | Por unidad, según su año y el país (`monedas/historia.py`): Japón, Dinamarca, Suecia, Noruega, Nederland, UK, UK Ultramar, Imperio Alemán, Imperio Austrohúngaro, Chipre, Reino de Grecia, Reino de Italia, Mónaco y toda la pestaña España. En un año de cambio de reinado desempata el nombre escrito en la moneda, en la columna o el último nombrado más arriba. Si el nombre escrito no cuadra con el año, sale un aviso. Repúblicas y Franco: sin monarca. |
| Ceca | Por unidad, la letra de las monedas alemanas y de EE. UU.: la pegada al año ("1950 F y 1984 J") o la que va antes del paréntesis ("2 pfennig F (1962 y 1963)"). Sin letra se queda vacía (en EE. UU. suele ser Filadelfia, pero no se supone). |
