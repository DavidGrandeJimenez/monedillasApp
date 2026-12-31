"""Mangas en AniList (anilist.co): gratis y sin clave. Se guardan como libros, con la etiqueta «Manga».

Open Library solo tiene tomos sueltos, casi siempre con el título en japonés; AniList tiene una ficha por serie y
encuentra también los títulos en español. Es GraphQL: todas las consultas van por POST a la misma dirección. La
sinopsis viene en inglés; los géneros se traducen aquí.
"""
import html
import json
import re
import unicodedata

from biblioteca import externo

URL = "https://graphql.anilist.co"

GENEROS = {
    "Action": "Acción", "Adventure": "Aventura", "Comedy": "Comedia", "Drama": "Drama", "Ecchi": "Ecchi",
    "Fantasy": "Fantasía", "Horror": "Terror", "Mahou Shoujo": "Chicas mágicas", "Mecha": "Mecha",
    "Music": "Música", "Mystery": "Misterio", "Psychological": "Psicológico", "Romance": "Romance",
    "Sci-Fi": "Ciencia ficción", "Slice of Life": "Vida cotidiana", "Sports": "Deportes",
    "Supernatural": "Sobrenatural", "Thriller": "Suspense",
}

PERSONAS = "staff(perPage: 10, sort: RELEVANCE) { edges { role node { name { full } } } }"
BUSCAR = ("query ($q: String) { Page(perPage: 12) { media(search: $q, type: MANGA, format_not: NOVEL, isAdult: false) "
          "{ id title { romaji english } synonyms startDate { year } coverImage { large } " + PERSONAS + " } } }")
DETALLE = ("query ($id: Int) { Media(id: $id, type: MANGA) { id description(asHtml: false) genres siteUrl "
           "coverImage { extraLarge } } }")


def _consultar(conn, consulta: str, variables: dict) -> dict:
    cuerpo = json.dumps({"query": consulta, "variables": variables}, ensure_ascii=False, sort_keys=True)
    try:
        datos = externo.pedir(conn, "AniList", URL, {}, cuerpo=cuerpo,
                              cabeceras={"Content-Type": "application/json", "Accept": "application/json"})
    except externo.ClaveRechazada as e:
        # No lleva clave: un 403 es que AniList ha cerrado la API un rato
        raise externo.ErrorExterno("AniList no admite consultas ahora mismo. Prueba más tarde") from e
    return datos.get("data") or {}


def _simple(texto: str) -> str:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", sin_tildes))


def _titulo(d: dict, buscado: str) -> str:
    """Si lo buscado es uno de sus otros títulos («Guardianes de la noche»), ese; si no, el inglés o el japonés."""
    titulos = d.get("title") or {}
    propios = [t for t in (titulos.get("english"), titulos.get("romaji")) if t]
    for t in [*propios, *(d.get("synonyms") or [])]:
        if t and _simple(t) == _simple(buscado):
            return t
    return propios[0] if propios else ""


def _autores(d: dict) -> str:
    """Guion y dibujo; ni ayudantes ni traductores."""
    nombres = []
    for e in (d.get("staff") or {}).get("edges") or []:
        nombre = (((e.get("node") or {}).get("name")) or {}).get("full")
        if nombre and nombre not in nombres and re.match(r"(Story|Art|Original (Creator|Story))\b(?! Assist)", e.get("role") or ""):
            nombres.append(nombre)
    return ", ".join(nombres[:3])


def _limpiar(descripcion: str | None) -> str:
    """Sin etiquetas HTML, destripes (~!…!~), procedencia ni las notas de la edición del final."""
    t = re.sub(r"~!.*?!~", "", descripcion or "", flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"\s*<br\s*/?>\s*", "\n", t, flags=re.I)))
    t = re.split(r"\n\s*\(Source:|\(Source:|\n\s*Notes?:", t)[0]
    return re.sub(r"\n{2,}", "\n\n", t).strip()[:6000]


def buscar(conn, texto: str) -> list[dict]:
    mangas = (_consultar(conn, BUSCAR, {"q": texto}).get("Page") or {}).get("media") or []
    resultados = []
    for d in mangas:
        titulo = _titulo(d, texto)
        if not d.get("id") or not titulo:
            continue
        resultados.append({
            "ref": str(d["id"]),
            "titulo": titulo[:200],
            "titulo_original": ((d.get("title") or {}).get("romaji") or "")[:200],
            "autor": _autores(d)[:200],
            "anio": (d.get("startDate") or {}).get("year"),
            "miniatura": (d.get("coverImage") or {}).get("large"),
        })
    return resultados


def detalle(conn, ref: str) -> dict:
    if not re.fullmatch(r"\d{1,9}", ref or ""):
        raise ValueError("Referencia de AniList no válida")
    d = _consultar(conn, DETALLE, {"id": int(ref)}).get("Media")
    if not d:
        raise LookupError("Ese manga no está en AniList")
    return {
        "descripcion": _limpiar(d.get("description")),
        "generos": [GENEROS.get(g, g) for g in d.get("genres") or []],
        "etiquetas": ["Manga"],
        "portada": (d.get("coverImage") or {}).get("extraLarge"),
        "enlace": d.get("siteUrl") or f"https://anilist.co/manga/{ref}",
    }
