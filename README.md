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

## La otra cara de cada moneda

Del Excel solo sale una foto por moneda. La de la otra cara se trae de Numista: el comando compara tu foto con el anverso y el reverso de la ficha y guarda la cara que no coincide. Si la comparación no es clara, no toca nada y lo apunta en el informe.

```bash
python -m monedas.otras_caras              # informe: qué cara guardaría de cada moneda
python -m monedas.otras_caras --confirmar  # guarda las fotos (con --limite N, solo N monedas)
```

Hace falta `NUMISTA_API_KEY`. Cada moneda gasta una consulta de la cuota mensual. Si se corta por cuota, al volver a lanzarlo sigue con las que faltan. Las monedas nuevas que se dan de alta desde Numista ya guardan las dos caras.

## API

FastAPI en `api/main.py`; la lógica está en `monedas/coleccion.py` y el cliente de Numista en `monedas/numista.py`.

```bash
# En el PC: sin clave ni sesión, documentación en http://127.0.0.1:8002/api/docs
MONEDAS_DESARROLLO=1 venv/Scripts/python -m uvicorn api.main:app --reload --port 8002
```

| Ruta | Para qué |
|---|---|
| `GET /api/monedas` | Listado con filtros `categoria`, `pais`, `grupo`, `continente`, `siglo`, `anio_desde`, `anio_hasta`, `monarca`, `ceca`, `q`, `replicas` y `orden` (`excel`, `anio`, `pais`, `categoria`, `titulo`, `recientes`) + `desc`. Los filtros de ejemplar los tiene que cumplir un mismo ejemplar. La búsqueda ignora tildes. |
| `GET /api/monedas/{id}` | Ficha |
| `GET /api/catalogos` | Categorías, grupos, países (con bandera y recuentos), continentes, monarcas, cecas, siglos, años |
| `GET /api/estadisticas` | Totales y recuentos por continente, país, categoría, siglo, década, monarca y ceca |
| `GET /api/imagenes/{hash}[-m].webp` | Fotos y banderas (caché permanente) |
| `POST /api/sesion` | Contraseña → token de 30 días. 5 fallos en 15 min desde una IP la bloquean |
| `POST/PUT/DELETE /api/monedas…`, `PUT …/imagen`, `POST/PUT /api/grupos…`, `PUT /api/paises/{id}`, `POST /api/categorias` | Cambios (con sesión). Al guardar, el monarca y el nombre de la ceca se calculan como en el importador |
| `GET /api/etiquetas/banderas`; `POST`, `PUT /{nombre}` (renombrar, también en los grupos) y `DELETE /{nombre}` con sesión | Catálogo de banderas de etiqueta |
| `POST /api/etiquetas/pdf` | El PDF de las etiquetas (con sesión). Las banderas que faltan van en la cabecera `X-Banderas-Faltan` |
| `PUT /api/grupos/{id}/etiqueta` | Texto del país y bandera de las etiquetas impresas de ese grupo (con sesión). Vacíos: se deducen del nombre |
| `GET /api/numista/buscar?q=`, `GET /api/numista/tipo?ref=<url o número>` | Numista (con sesión), con caché de 30 días |
| `GET /api/biblioteca/obras`, `GET /api/biblioteca/obras/{id}` | Biblioteca: todas las obras (con géneros y etiquetas) o una |
| `POST/PUT/DELETE /api/biblioteca/obras…` | Cambios en la Biblioteca (con sesión). La portada llega como fichero o como URL de Open Library, AniList, TMDB o IGDB |
| `/api/biblioteca/anotaciones…` | Anotaciones privadas: **también leerlas exige la sesión**. `POST …/apartados/{id}/elementos` apunta en una lista y `PUT …/elementos/{id}/hecho` marca una casilla. `PUT` lleva la `version` que se abrió: si la ficha ha cambiado entretanto, 409 |
| `GET /api/biblioteca/buscar?tipo=&q=`, `GET /api/biblioteca/detalle?tipo=&ref=` | Buscar para rellenar fichas (con sesión), con caché de 30 días: libros en Open Library (sin clave), mangas en AniList (`tipo=manga`, sin clave; se guardan como libros con la etiqueta «Manga»), películas y series en TMDB (`TMDB_TOKEN`), videojuegos en IGDB (`IGDB_CLIENT_ID` e `IGDB_CLIENT_SECRET`, de una aplicación de dev.twitch.tv) |

Seguridad: todas las rutas salvo `/api/salud` exigen `X-Api-Key` (solo la conoce la función de Cloudflare Pages);
escribir exige además `Authorization: Bearer <token>`. Ver `.env.example`.

## Etiquetas

En Colección, «Elegir para etiquetas» marca monedas (todos sus ejemplares); «Revisar y descargar» abre `#/etiquetas`,
una tabla editable con una fila por ejemplar (los iguales se juntan en `copias`). Con sesión se descarga el **PDF**
(hojas A4 de 4 × 21); sin ella, el JSON. La selección se guarda en el navegador. Valor y unidad salen del
título ("10 pesetas Sarasate (1994)" → 10 / Pesetas); el país y la bandera, de lo guardado en el grupo («Editar nombre»
o «Guardar para el grupo»), o si no, del nombre del grupo sin el paréntesis final y sin tildes.

El dibujo está en `monedas/etiquetas.py`: es el de `generar_etiquetas.py` (carpeta «imagen etiqueta» del PC, que ya no
se usa) con las mismas medidas, pero sin guardar cada etiqueta como PNG. Las **banderas de etiqueta** son un catálogo
aparte de las de la enciclopedia (`#/etiquetas/banderas`): PNG tal cual en la carpeta de imágenes (`<hash>.png`),
buscadas por nombre sin tildes; las de fondo transparente son escudos (centrados y sin marco). Se suben muchas a la
vez desde esa página; cada fichero toma su nombre («uk.png» → «uk»).

Necesita la fuente **Times New Roman Negrita**: en Windows la coge de `C:/Windows/Fonts/timesbd.ttf`; en la Pi se instala
con `sudo apt install ttf-mscorefonts-installer`, o se copia a `data/fuentes/timesbd.ttf` (tiene prioridad), o a la
ruta de `MONEDAS_FUENTE_ETIQUETAS`. No va en el repositorio.

## Web

React + Vite en `web/`. Se publica en Cloudflare Pages; la función `web/functions/api/[[path]].js` reenvía `/api/...` a la Raspberry añadiendo la `X-Api-Key`.

```bash
# Con la API en marcha (MONEDAS_DESARROLLO=1 ... --port 8002):
cd web
npm install
npm run dev     # http://localhost:5175, con /api redirigido a la API local
npm test        # pruebas de la función de Pages
npm run build
```

Páginas:

- **Portada:** una moneda al azar que gira y los tomos de cada categoría.
- **Colección:** índice de filtros (categoría, continente, país, siglo, años, monarca, ceca, réplicas). Se ve como entradas por país o como láminas sueltas. Con sesión, cada entrada tiene «Editar nombre»: cambia su nombre, el país en el que se cuenta (p. ej. meter «Prusia» en Alemania) y el nombre del país.
- **Ficha:** la moneda en 3D (se arrastra para girarla; al pulsarla se ve un reverso grabado con sus datos), sus ejemplares y el enlace a Numista.
- **Países:** índice de la A a la Z por continente.
- **Estadísticas:** cifras y gráficas por continente, siglo, década, país, categoría, monarca y ceca. Cada una se puede ver como tabla (la de monarcas sale como tabla de entrada) y cuenta ejemplares o monedas distintas.
- **Añadir / editar** (con sesión): se pega el enlace de Numista o se busca, se elige el anverso, el reverso o una foto propia, y se completan los datos y los ejemplares.
- **Biblioteca** (`#/biblioteca`, desde el cajón de la portada): películas, series, videojuegos y libros como fichas de un fichero de biblioteca. Filtros por tipo, estado (terminado, en curso, abandonado, pendiente), género, etiqueta y año, y vista de fichas o de portadas. Sin puntuaciones. Con sesión se añaden y editan fichas; se rellenan buscando en Open Library (libros, sin clave), AniList (mangas, sin clave; sinopsis en inglés), TMDB (películas y series, en español; `TMDB_TOKEN`) o IGDB (videojuegos con su carátula, en inglés salvo los géneros; `IGDB_CLIENT_ID` e `IGDB_CLIENT_SECRET`). La pestaña **Anotaciones** solo sale con la sesión abierta: fichas de personas o temas con apartados de texto, casillas o regalos (con precio, ocasión, enlace y la fecha en que se regaló). Al pie del fichero va la atribución de las fuentes. Las portadas apaisadas se ven enteras, sin recortar. Su código está en `biblioteca/` (API) y `web/src/biblioteca/`, y su base de datos es aparte: `data/biblioteca.db` (`BIBLIOTECA_DB`), con su propia copia diaria. Las portadas van con las fotos de monedas.

Todo en Times New Roman. Tiene modo nocturno y respeta «reducir movimiento».

## Despliegue

En la Raspberry Pi (API, base de datos y fotos, con copia diaria y actualización automática desde GitHub) y en
Cloudflare Pages (la web). Paso a paso en [docs/despliegue.md](docs/despliegue.md).

Para comprobar la clave de Numista: `venv/bin/python -m monedas.numista <número o enlace de Numista> "texto"`.
