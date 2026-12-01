"""Monarcas por país y año, y cecas por letra.

Los tramos siguen las fechas de las monedas, no las de coronación: Juliana acuñó de 1950 a 1980 y Beatriz
desde 1982, así que 1980 es de Juliana sin dudas.

El monarca de una unidad sale de su año. Si el año cae en un cambio de reinado, desempata el nombre escrito en
la moneda, en el país o época, o el último monarca nombrado en la columna. Un tramo sin nombre (None) es una
época sin monarca (repúblicas, Franco...), que también tiene alias para poder desempatar.
"""
import re

# (desde, hasta, monarca o None, alias en minúsculas y sin tildes). Años inclusivos: un año en dos tramos es
# un año de cambio de reinado.
REINADOS = {
    "reino unido": [
        (1838, 1901, "Victoria", ["victoria"]),
        (1902, 1910, "Eduardo VII", ["eduardo vii", "edward vii"]),
        (1911, 1936, "Jorge V", ["jorge v", "george v"]),
        (1937, 1952, "Jorge VI", ["jorge vi", "george vi"]),
        (1953, 2022, "Isabel II", ["isabel ii", "elizabeth ii"]),
        (2022, 9999, "Carlos III", ["carlos iii", "charles iii"]),
    ],
    "chipre": [
        (1879, 1901, "Victoria", ["victoria"]),
        (1902, 1910, "Eduardo VII", ["eduardo vii", "edward vii"]),
        (1911, 1936, "Jorge V", ["jorge v", "george v"]),
        (1937, 1952, "Jorge VI", ["jorge vi", "george vi"]),
        (1953, 1960, "Isabel II", ["isabel ii", "elizabeth ii", "colonia"]),
        (1960, 9999, None, ["republica"]),
    ],
    "dinamarca": [
        (1863, 1906, "Cristián IX", ["christian ix", "cristian ix"]),
        (1906, 1912, "Federico VIII", ["frederik viii", "federico viii"]),
        (1912, 1947, "Cristián X", ["christian x", "cristian x"]),
        (1947, 1972, "Federico IX", ["frederik ix", "federico ix"]),
        (1972, 2024, "Margarita II", ["margrethe ii", "margarita ii"]),
        (2024, 9999, "Federico X", ["frederik x", "federico x"]),
    ],
    "noruega": [
        (1872, 1905, "Óscar II", ["oscar ii"]),
        (1905, 1957, "Haakon VII", ["haakon vii"]),
        (1957, 1991, "Olav V", ["olav v", "olaf v"]),
        (1991, 9999, "Harald V", ["harald v"]),
    ],
    "suecia": [
        (1872, 1907, "Óscar II", ["oscar ii"]),
        (1907, 1950, "Gustavo V", ["gustaf v", "gustav v", "gustavo v"]),
        (1950, 1973, "Gustavo VI Adolfo", ["gustaf vi", "gustav vi", "gustavo vi"]),
        (1973, 9999, "Carlos XVI Gustavo", ["carl xvi", "carlos xvi"]),
    ],
    "paises bajos": [
        (1849, 1890, "Guillermo III", ["willem iii", "guillermo iii"]),
        (1890, 1948, "Guillermina", ["wilhelmina", "guillermina"]),
        (1949, 1980, "Juliana", ["juliana"]),
        (1981, 2013, "Beatriz", ["beatrix", "beatriz"]),
        (2013, 9999, "Guillermo Alejandro", ["willem-alexander", "guillermo alejandro"]),
    ],
    "imperio aleman": [
        (1871, 1888, "Guillermo I", ["wilhelm i", "guillermo i"]),
        (1888, 1888, "Federico III", ["friedrich iii", "federico iii"]),
        (1888, 1918, "Guillermo II", ["wilhelm ii", "guillermo ii"]),
        (1919, 1933, None, ["weimar"]),
    ],
    "austria-hungria": [
        (1867, 1916, "Francisco José I", ["francisco jose", "franz joseph", "franz josef"]),
        (1916, 1918, "Carlos I", ["carlos i", "karl i"]),
    ],
    "grecia": [
        (1863, 1913, "Jorge I", ["jorge i", "george i"]),
        (1913, 1917, "Constantino I", ["constantino i", "constantine i"]),
        (1917, 1920, "Alejandro", ["alejandro", "alexander"]),
        (1920, 1922, "Constantino I", ["constantino i", "constantine i"]),
        (1922, 1924, "Jorge II", ["jorge ii", "george ii"]),
        (1924, 1935, None, ["republica"]),
        (1935, 1947, "Jorge II", ["jorge ii", "george ii"]),
        (1947, 1964, "Pablo I", ["pablo i", "paul i"]),
        (1964, 1973, "Constantino II", ["constantino ii", "constantine ii"]),
    ],
    "italia": [
        (1861, 1878, "Víctor Manuel II", ["victor manuel ii", "vittorio emanuele ii", "victor emmanuel ii"]),
        (1878, 1900, "Humberto I", ["humberto i", "umberto i"]),
        (1900, 1946, "Víctor Manuel III", ["victor manuel iii", "vittorio emanuele iii", "victor emmanuel iii"]),
    ],
    "monaco": [
        (1856, 1889, "Carlos III", ["carlos iii", "charles iii"]),
        (1889, 1922, "Alberto I", ["alberto i", "albert i"]),
        (1922, 1949, "Luis II", ["luis ii", "louis ii"]),
        (1949, 2005, "Rainiero III", ["rainiero iii", "rainier iii"]),
        (2005, 9999, "Alberto II", ["alberto ii", "albert ii"]),
    ],
    "japon": [
        (1868, 1912, "Mutsuhito (era Meiji)", ["meiji", "mutsuhito"]),
        (1912, 1926, "Yoshihito (era Taishō)", ["taisho", "yoshihito"]),
        (1926, 1989, "Hirohito (era Shōwa)", ["showa", "hirohito"]),
        (1989, 2019, "Akihito (era Heisei)", ["heisei", "akihito"]),
        (2019, 9999, "Naruhito (era Reiwa)", ["reiwa", "naruhito"]),
    ],
    "espana": [
        (1833, 1868, "Isabel II", ["isabel ii"]),
        (1868, 1870, None, ["gobierno provisional"]),
        (1871, 1873, "Amadeo I", ["amadeo", "saboya"]),
        (1873, 1874, None, ["i republica"]),
        (1875, 1885, "Alfonso XII", ["alfonso xii"]),
        (1886, 1931, "Alfonso XIII", ["alfonso xiii"]),
        (1931, 1975, None, ["ii republica", "guerra civil", "franquista", "franco"]),
        (1975, 2014, "Juan Carlos I", ["juan carlos", "transicion"]),
        (2014, 9999, "Felipe VI", ["felipe vi"]),
    ],
}

# Grupo del Excel (normalizado) -> tabla de reinados. En la pestaña España, todas las columnas.
GRUPOS_CON_MONARCA = {
    "japon": "japon", "dinamarca": "dinamarca", "suecia": "suecia", "noruega": "noruega",
    "nederland": "paises bajos", "uk": "reino unido", "uk ultramar": "reino unido",
    "imperio aleman (ii reich)": "imperio aleman", "imperio astrohungaro": "austria-hungria", "chipre": "chipre",
    "reino de grecia": "grecia", "reino de italia": "italia", "monaco": "monaco",
}
CATEGORIAS_CON_MONARCA = {"espana": "espana"}

CECAS = {
    "alemania": {
        "A": "Berlín", "B": "Hannover", "C": "Fráncfort", "D": "Múnich", "E": "Muldenhütten (Dresde)",
        "F": "Stuttgart", "G": "Karlsruhe", "H": "Darmstadt", "J": "Hamburgo",
    },
    "estados unidos": {
        "P": "Filadelfia", "D": "Denver", "S": "San Francisco", "W": "West Point", "O": "Nueva Orleans",
        "CC": "Carson City",
    },
}
GRUPOS_CON_CECA = {
    "alemania": "alemania", "republica democratica alemana": "alemania", "alemania occidental": "alemania",
    "imperio aleman (ii reich)": "alemania", "ee.uu.": "estados unidos",
}


def cecas(tabla: str, crudas: list, texto: str) -> tuple[list, list]:
    """Letra de ceca de cada unidad. `crudas`: (año, letra junto al año, letras antes del paréntesis).

    La letra pegada al año manda ("1950 F y 1984 J"); si no, la que va antes del paréntesis ("2 pfennig F (1962)").
    Sin letra se queda en None: en EE. UU. sin marca suele ser Filadelfia, pero no se supone.
    """
    validas = CECAS[tabla]
    letras, avisos = [], []
    for _, junto, fuera in crudas:
        if junto in validas:
            letras.append(junto)
            continue
        opciones = list(dict.fromkeys(l for l in fuera if l in validas))
        if len(opciones) > 1:
            avisos.append(f"varias letras de ceca · {', '.join(opciones)}: se toma {opciones[0]}")
        letras.append(opciones[0] if opciones else None)
    nombres = "|".join(re.escape(n.split(" (")[0].lower()) for n in validas.values()) + "|philadelphia|munich"
    if not any(letras) and re.search(rf"({nombres})\s+o\s+({nombres})", texto.lower()):
        avisos.append("ceca dudosa · el título duda entre dos cecas")
    return letras, avisos


def nombrados(tabla: str, texto: str) -> set:
    """Tramos de la tabla cuyo alias aparece en el texto (ya normalizado)."""
    return {i for i, (_, _, _, alias) in enumerate(REINADOS[tabla])
            if any(re.search(rf"(?<![\w-]){re.escape(a)}(?![\w-])", texto) for a in alias)}


def monarca(tabla: str, anio: int | None, texto: str, columna: set) -> tuple[str | None, list]:
    """Monarca de una unidad. `texto`: moneda + grupo normalizados; `columna`: tramos nombrados más arriba.

    Devuelve (monarca, avisos).
    """
    if anio is None:
        return None, []
    tramos = REINADOS[tabla]
    candidatos = [i for i, (desde, hasta, _, _) in enumerate(tramos) if desde <= anio <= hasta]
    if not candidatos:
        return None, [f"monarca desconocido · no hay reinado para {anio}"]
    en_texto = nombrados(tabla, texto)
    nombre = lambda i: tramos[i][2] or "sin monarca"
    avisos = []
    if en_texto and not en_texto & set(candidatos):
        avisos.append(f"monarca no cuadra con el año · el título nombra a {', '.join(sorted({nombre(i) for i in en_texto}))}, "
                      f"pero en {anio} era {' o '.join(nombre(i) for i in candidatos)}")
    if len({tramos[i][2] for i in candidatos}) == 1:
        return tramos[candidatos[0]][2], avisos
    for pista in (en_texto, columna):
        elegidos = {tramos[i][2] for i in candidatos if i in pista}
        if len(elegidos) == 1:
            return elegidos.pop(), avisos
    avisos.append(f"año de cambio de reinado · {anio}: {' o '.join(nombre(i) for i in candidatos)}; se toma "
                  f"{nombre(candidatos[0])}")
    return tramos[candidatos[0]][2], avisos
