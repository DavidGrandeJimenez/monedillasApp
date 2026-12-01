"""Lee "Monedillas.xlsx": categorías (pestañas), grupos (columnas: país o época), monedas, enlaces e imágenes.

Cómo está hecho el Excel:
- Cada pestaña es una categoría. Euro y Polygon no se importan.
- Fila 1: el nombre del grupo (país, o época en la pestaña España). Justo debajo, la bandera o el escudo.
- Desde la fila 3: "Tengo:" y luego una moneda cada dos filas, con su foto en la fila de debajo.
- El enlace a Numista está como hipervínculo de la celda o como fórmula =HYPERLINK("url","texto").
- Varias fechas en una moneda = varias unidades, una de cada año: "1 Stotinka (1974 y 1990)" son dos.
"""
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from posixpath import dirname, join, normpath

import openpyxl

from monedas import historia, paises

CATEGORIAS_IGNORADAS = {"euro", "polygon"}
# En estas pestañas las columnas son épocas, no países

@dataclass
class Grupo:
    categoria: str
    nombre: str
    pais: str  # país canónico (monedas/paises.py)
    continente: str | None
    columna: int
    bandera: str | None = None  # ruta de la imagen dentro del .xlsx


@dataclass
class Unidad:
    anio: int | None
    ceca: str | None = None  # letra: "A", "D"...
    ceca_nombre: str | None = None  # "Berlin", "Denver"...
    monarca: str | None = None


@dataclass
class Moneda:
    categoria: str
    grupo: str
    pais: str
    celda: str
    texto: str  # tal cual en el Excel
    titulo: str
    unidades: list  # una Unidad por ejemplar que tengo
    enlace: str | None = None
    numista_id: int | None = None
    imagen: str | None = None
    notas: list = field(default_factory=list)
    avisos: list = field(default_factory=list)

    @property
    def anios(self) -> list:
        return [u.anio for u in self.unidades]


@dataclass
class Libro:
    grupos: list = field(default_factory=list)
    monedas: list = field(default_factory=list)
    ignoradas: list = field(default_factory=list)  # pestañas que no se importan
    avisos: list = field(default_factory=list)  # avisos que no son de una moneda concreta


# ---------------------------------------------------------------- reglas sobre el texto


def normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


def limpiar(texto: str) -> str:
    """Una sola línea, sin espacios dobles ni paréntesis de cierre repetidos."""
    texto = " ".join(str(texto).split())
    return re.sub(r"\)\)+", ")", texto)


def titulo_de(texto: str) -> str:
    sin_unidades = re.sub(r"\[\s*\d+\s*unidades\s*\]", "", limpiar(texto), flags=re.I)
    return " ".join(sin_unidades.split()).rstrip(",").strip()


def anios_de(texto: str) -> tuple[list, list]:
    """Años de cada unidad a partir del texto de la celda. Devuelve (años, avisos).

    "(1993, 95, 07 y 2016)" -> 1993, 1995, 2007, 2016 · "(1970 / 1349)" -> 1970 (el otro es su calendario)
    "(1950 F y 1984 J)" -> 1950, 1984 · "(1959) [2 unidades]" -> 1959, 1959
    Los avisos son "tipo" o "tipo · detalle", para poder agruparlos en el informe.
    """
    unidades, avisos = unidades_de(texto)
    return [u[0] for u in unidades], avisos


def unidades_de(texto: str) -> tuple[list, list]:
    """Como anios_de, pero cada unidad es (año, letra junto al año, letras sueltas antes del paréntesis).

    Las letras sirven para la ceca: "1 Mark (1950 F y 1984 J)" -> (1950, "F", ()), (1984, "J", ());
    "2 pfennig F (1962 y 1963)" -> (1962, None, ("F",)), (1963, None, ("F",)).
    """
    avisos = []
    letra = r"(?<![\w.])([A-Z]{1,2})(?![\w.])"
    # "10 pfennig D (1981) 10 pfennig F (1978)" son dos unidades: cuentan todos los paréntesis con año
    parentesis = [m for m in re.finditer(r"\(([^()]*)\)", texto) if re.search(r"\d{4}", m.group(1))]
    if not parentesis:
        return [(None, None, ())], ["sin año entre paréntesis"]

    unidades, desde = [], 0
    for m in parentesis:
        fuera = tuple(re.findall(letra, texto[desde:m.start()]))
        desde = m.end()
        dentro = m.group(1)
        if "?" in dentro:
            avisos.append(f"año dudoso · ({dentro})")
        dentro = re.sub(r"\bs/f\b", " ", dentro, flags=re.I)
        # Calendarios dobles: 1970 / 1349, 1940 / 15 (Showa), 1984 / 73 (Taiwán), 1947 / 2004 (Nepal)
        dentro = re.sub(r"(\d{4})\s*/\s*\d+", r"\1", dentro)

        rango = re.search(r"(\d{4})\s*-\s*(\d{2,4})", dentro)
        if rango:
            avisos.append(f"rango de años · {rango.group(0)}: se toma {rango.group(1)}")
            dentro = dentro.replace(rango.group(0), rango.group(1))

        numeros = list(re.finditer(r"(?<![\w'])(\d{4}|\d{2})(?!\w)(?:\s+" + letra + ")?", dentro))
        # "(93, 94 y 1995)": los abreviados del principio toman el siglo del primer año completo
        siglo = next((int(n.group(1)) // 100 * 100 for n in numeros if len(n.group(1)) == 4), None)
        anterior = None
        for n in numeros:
            numero = n.group(1)
            if len(numero) == 4:
                anio = int(numero)
            else:
                anio = siglo + int(numero)
                if anterior and anio < anterior:  # (1993, 95, 07): van en orden, así que 07 es 2007
                    anio += 100
            siglo, anterior = anio // 100 * 100, anio
            unidades.append((anio, n.group(2), fuera))

    cuantas = re.search(r"(\d+)\s*unidades", texto, flags=re.I)
    if cuantas:
        n = int(cuantas.group(1))
        if len(unidades) == 1 and n > 1:
            unidades = unidades * n
        elif len(unidades) != n:
            avisos.append(f"unidades no cuadran · dice {n} unidades pero hay {len(unidades)} años")
    return unidades or [(None, None, ())], avisos


def numista_id_de(url: str) -> tuple[int | None, list]:
    """ID del tipo de moneda en Numista a partir de su enlace. Devuelve (id, avisos)."""
    if m := re.search(r"/catalogue/pieces(\d+)\.html(l*)$", url):
        return int(m.group(1)), (["enlace mal escrito · termina en .htmll (el ID se lee bien)"] if m.group(2) else [])
    if m := re.search(r"numista\.com/(\d+)/?$", url):
        return int(m.group(1)), []  # enlace corto: numista.com/1234 lleva a la ficha 1234
    if m := re.search(r"/catalogue/exonumia(\d+)\.html$", url):
        return int(m.group(1)), ["ficha de exonumia (medalla o ficha), no de moneda"]
    if "/photos/" in url:
        return None, ["el enlace es una foto, no la ficha de la moneda"]
    return None, ["el enlace no es una ficha de Numista"]


def columna_letra(col: int) -> str:
    letras = ""
    col += 1
    while col:
        col, resto = divmod(col - 1, 26)
        letras = chr(65 + resto) + letras
    return letras


def celda(fila: int, col: int) -> str:
    return f"{columna_letra(col)}{fila + 1}"


# ---------------------------------------------------------------- lectura del .xlsx


def _xml(zf: zipfile.ZipFile, parte: str) -> ET.Element:
    return ET.fromstring(zf.read(parte))


def _local(etiqueta: str) -> str:
    """Nombre sin espacio de nombres: '{http://...}sheet' -> 'sheet'."""
    return etiqueta.rsplit("}", 1)[-1]


def _attr(elemento: ET.Element, nombre: str) -> str | None:
    """Atributo por su nombre local, con o sin prefijo (r:id, Id...)."""
    for clave, valor in elemento.attrib.items():
        if _local(clave) == nombre:
            return valor
    return None


def _rels(zf: zipfile.ZipFile, parte: str) -> dict:
    """Relaciones de una parte del .xlsx: {rId: destino} (destino absoluto dentro del zip o URL)."""
    ruta = join(dirname(parte), "_rels", parte.rsplit("/", 1)[-1] + ".rels")
    if ruta not in zf.namelist():
        return {}
    resultado = {}
    for rel in _xml(zf, ruta):
        destino = _attr(rel, "Target") or ""
        if _attr(rel, "TargetMode") == "External":
            resultado[_attr(rel, "Id")] = destino
        elif destino.startswith("/"):
            resultado[_attr(rel, "Id")] = destino.lstrip("/")
        else:
            resultado[_attr(rel, "Id")] = normpath(join(dirname(parte), destino))
    return resultado


def _hojas(zf: zipfile.ZipFile) -> list[tuple[str, str]]:
    """[(nombre de la pestaña, ruta de su xml)] en el orden del libro."""
    rels = _rels(zf, "xl/workbook.xml")
    return [(_attr(h, "name"), rels[_attr(h, "id")])
            for h in _xml(zf, "xl/workbook.xml").iter() if _local(h.tag) == "sheet"]


def _hipervinculos(zf: zipfile.ZipFile, hoja: str) -> dict:
    rels = _rels(zf, hoja)
    enlaces = {}
    for h in _xml(zf, hoja).iter():
        if _local(h.tag) == "hyperlink" and _attr(h, "id") in rels:
            enlaces[_attr(h, "ref")] = rels[_attr(h, "id")]
    return enlaces


def _imagenes(zf: zipfile.ZipFile, hoja: str) -> list[tuple[int, int, str]]:
    """[(fila, columna, ruta de la imagen)] según la celda en la que está anclada cada imagen."""
    resultado = []
    for destino in _rels(zf, hoja).values():
        if "/drawings/" not in destino:
            continue
        medios = _rels(zf, destino)
        for ancla in _xml(zf, destino):
            if _local(ancla.tag) not in ("oneCellAnchor", "twoCellAnchor"):
                continue
            desde = next((e for e in ancla if _local(e.tag) == "from"), None)
            blip = next((e for e in ancla.iter() if _local(e.tag) == "blip"), None)
            if desde is None or blip is None or _attr(blip, "embed") not in medios:
                continue
            posicion = {_local(e.tag): int(e.text) for e in desde}
            resultado.append((posicion["row"], posicion["col"], medios[_attr(blip, "embed")]))
    return resultado


def _formula_enlace(valor: str) -> tuple[str, str] | None:
    m = re.match(r'=\s*HYPERLINK\(\s*"([^"]*)"\s*[,;]\s*"(.*)"\s*\)\s*$', valor, re.S | re.I)
    return (m.group(1), m.group(2)) if m else None


def leer(ruta: str) -> Libro:
    libro = Libro()
    zf = zipfile.ZipFile(ruta)
    wb = openpyxl.load_workbook(ruta, read_only=True)

    for nombre, parte in _hojas(zf):
        if normalizar(nombre) in CATEGORIAS_IGNORADAS:
            libro.ignoradas.append(nombre)
            continue
        categoria, ws = nombre, wb[nombre]
        valores = {}
        for f, fila in enumerate(ws.iter_rows(values_only=True)):
            for c, v in enumerate(fila):
                if v is not None and str(v).strip():
                    valores[(f, c)] = v
        enlaces = _hipervinculos(zf, parte)

        grupos = {}
        for (f, c), v in sorted(valores.items()):
            if f == 0:
                nombre_grupo = limpiar(v)
                pais, continente = paises.pais_de(categoria, nombre_grupo) or (nombre_grupo, None)
                if continente is None:
                    libro.avisos.append(f"{categoria}: '{nombre_grupo}' no está en monedas/paises.py (sin continente)")
                grupos[c] = Grupo(categoria, nombre_grupo, pais, continente, c)

        monedas = {}
        ultimo_monarca = {}  # columna -> tramos de reinado nombrados en la última moneda que nombró a alguno
        for (f, c), v in sorted(valores.items(), key=lambda k: (k[0][1], k[0][0])):
            if f == 0 or normalizar(str(v)) == "tengo:":
                continue
            texto, enlace = str(v), enlaces.get(celda(f, c))
            if texto.startswith("="):
                formula = _formula_enlace(texto)
                if not formula:
                    continue  # recuentos como =COUNTIF(...)
                enlace, texto = formula
            grupo = grupos.get(c)
            if not grupo:
                libro.avisos.append(f"{categoria} {celda(f, c)}: '{limpiar(texto)}' en una columna sin país, se omite")
                continue
            crudas, avisos = unidades_de(texto)
            unidades = [Unidad(anio) for anio, _, _ in crudas]

            if tabla := historia.GRUPOS_CON_CECA.get(normalizar(grupo.nombre)):
                letras, avisos_ceca = historia.cecas(tabla, crudas, texto)
                for u, letra in zip(unidades, letras):
                    u.ceca, u.ceca_nombre = letra, historia.CECAS[tabla].get(letra)
                avisos += avisos_ceca

            tabla = (historia.CATEGORIAS_CON_MONARCA.get(normalizar(categoria))
                     or historia.GRUPOS_CON_MONARCA.get(normalizar(grupo.nombre)))
            if tabla:
                pistas = normalizar(f"{texto} {grupo.nombre}")
                for u in unidades:
                    u.monarca, avisos_monarca = historia.monarca(tabla, u.anio, pistas, ultimo_monarca.get(c, set()))
                    avisos += avisos_monarca
                if nombrados := historia.nombrados(tabla, normalizar(texto)):
                    ultimo_monarca[c] = nombrados

            moneda = Moneda(categoria, grupo.nombre, grupo.pais, celda(f, c), texto, titulo_de(texto), unidades,
                            enlace=enlace, avisos=list(dict.fromkeys(avisos)))
            if enlace:
                moneda.numista_id, avisos_enlace = numista_id_de(enlace)
                moneda.avisos += avisos_enlace
            monedas[(f, c)] = moneda

        for f, c, imagen in _imagenes(zf, parte):
            if f == 1 and c in grupos:
                if grupos[c].bandera:
                    libro.avisos.append(f"{categoria} {celda(f, c)}: dos imágenes bajo '{grupos[c].nombre}', se queda la primera")
                else:
                    grupos[c].bandera = imagen
                continue
            moneda = monedas.get((f - 1, c))
            if moneda is None:
                libro.avisos.append(f"{categoria} {celda(f, c)}: imagen sin moneda encima, se omite")
            elif moneda.imagen:
                moneda.avisos.append("tiene dos imágenes debajo, se queda la primera")
            else:
                moneda.imagen = imagen

        # Un texto sin año, enlace ni foto es una nota de la moneda de encima ("Réplica de la FNMT")
        por_columna = sorted(monedas.items(), key=lambda k: (k[0][1], k[0][0]))
        anterior = None
        for clave, moneda in por_columna:
            es_nota = moneda.anios == [None] and not moneda.enlace and not moneda.imagen
            if es_nota and anterior and anterior.grupo == moneda.grupo:
                anterior.notas.append(moneda.titulo)
                del monedas[clave]
                continue
            anterior = moneda

        for m in monedas.values():
            if not m.imagen:
                m.avisos.append("sin imagen")
            if not m.enlace:
                m.avisos.append("sin enlace a Numista")
            if "replica" in normalizar(m.texto) or any("replica" in normalizar(n) for n in m.notas):
                m.avisos.append("es una réplica")
        for g in grupos.values():
            if not g.bandera:
                libro.avisos.append(f"{categoria}: '{g.nombre}' sin bandera ni escudo")

        libro.grupos += grupos.values()
        libro.monedas += sorted(monedas.values(), key=lambda m: (list(grupos).index(_col(m.celda)), _fila(m.celda)))
    return libro


def _col(ref: str) -> int:
    letras = re.match(r"[A-Z]+", ref).group(0)
    n = 0
    for letra in letras:
        n = n * 26 + ord(letra) - 64
    return n - 1


def _fila(ref: str) -> int:
    return int(re.search(r"\d+", ref).group(0))
