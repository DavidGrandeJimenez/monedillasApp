"""Libros en Open Library (openlibrary.org): gratis y sin clave. Los campos se leen con .get() porque son
opcionales en muchos libros."""
import re

from biblioteca import externo

URL = "https://openlibrary.org"
PORTADAS = "https://covers.openlibrary.org"


def _pedir(conn, ruta: str, parametros: dict) -> dict:
    return externo.pedir(conn, "Open Library", f"{URL}{ruta}", parametros)


def url_portada(cover_id: int | None, tamano: str = "L") -> str | None:
    return f"{PORTADAS}/b/id/{cover_id}-{tamano}.jpg" if cover_id else None


def buscar(conn, texto: str) -> list[dict]:
    datos = _pedir(conn, "/search.json", {
        "q": texto, "limit": 12, "lang": "es",
        "fields": "key,title,author_name,first_publish_year,cover_i,number_of_pages_median"})
    return [{
        "ref": d.get("key"),
        "titulo": d.get("title"),
        "autor": ", ".join((d.get("author_name") or [])[:3]),
        "anio": d.get("first_publish_year"),
        "paginas": d.get("number_of_pages_median"),
        "portada": url_portada(d.get("cover_i"), "L"),
        "miniatura": url_portada(d.get("cover_i"), "M"),
        "enlace": f"{URL}{d.get('key')}",
    } for d in datos.get("docs", []) if d.get("key") and d.get("title")]


def detalle(conn, ref: str) -> dict:
    """La descripción, los temas y la portada de una obra (/works/OL…W): lo que la búsqueda no trae."""
    if not re.fullmatch(r"/works/OL\d+W", ref or ""):
        raise ValueError("Referencia de Open Library no válida")
    d = _pedir(conn, f"{ref}.json", {})
    descripcion = d.get("description")
    if isinstance(descripcion, dict):
        descripcion = descripcion.get("value")
    # Las descripciones traen a veces enlaces y notas al final, tras una raya: se cortan
    descripcion = re.split(r"\n\s*(-{3,}|\*\*\*|\(\[source\])", descripcion or "")[0].strip()
    portadas = [c for c in d.get("covers") or [] if isinstance(c, int) and c > 0]
    return {
        "descripcion": descripcion,
        "temas": [t for t in (d.get("subjects") or []) if isinstance(t, str)][:8],
        "portada": url_portada(portadas[0]) if portadas else None,
        "enlace": f"{URL}{ref}",
    }
