"""Películas y series en TMDB (themoviedb.org), en español. Hace falta TMDB_TOKEN en el .env de la Raspberry: el
«token de acceso de lectura» de la API (el largo, que empieza por eyJ)."""
import os
import re

from biblioteca import externo

URL = "https://api.themoviedb.org/3"
IMAGENES = "https://image.tmdb.org/t/p"
WEB = "https://www.themoviedb.org"
CLASES = {"pelicula": "movie", "serie": "tv"}


def _pedir(conn, ruta: str, parametros: dict) -> dict:
    token = (os.environ.get("TMDB_TOKEN") or "").strip()
    if not token:
        raise externo.ErrorExterno("Falta TMDB_TOKEN en el .env de la Raspberry")
    return externo.pedir(conn, "TMDB", f"{URL}{ruta}", {**parametros, "language": "es-ES"},
                         cabeceras={"Authorization": f"Bearer {token}", "Accept": "application/json"})


def _imagen(ruta: str | None, tamano: str) -> str | None:
    return f"{IMAGENES}/{tamano}{ruta}" if ruta else None


def _anio(fecha: str | None) -> int | None:
    return int(fecha[:4]) if fecha and re.match(r"^\d{4}", fecha) else None


def buscar(conn, tipo: str, texto: str) -> list[dict]:
    clase = CLASES[tipo]
    datos = _pedir(conn, f"/search/{clase}", {"query": texto, "include_adult": "false"})
    pelicula = clase == "movie"
    return [{
        "ref": str(d["id"]),
        "titulo": d.get("title" if pelicula else "name"),
        "titulo_original": d.get("original_title" if pelicula else "original_name"),
        "anio": _anio(d.get("release_date" if pelicula else "first_air_date")),
        "miniatura": _imagen(d.get("poster_path"), "w185"),
    } for d in datos.get("results", [])[:12] if d.get("id")]


def detalle(conn, tipo: str, ref: str) -> dict:
    if not re.fullmatch(r"\d{1,10}", ref or ""):
        raise ValueError("Referencia de TMDB no válida")
    clase = CLASES[tipo]
    pelicula = clase == "movie"
    d = _pedir(conn, f"/{clase}/{ref}", {"append_to_response": "credits"} if pelicula else {})
    if pelicula:
        autor = [p.get("name") for p in (d.get("credits") or {}).get("crew") or [] if p.get("job") == "Director"]
    else:
        autor = [p.get("name") for p in d.get("created_by") or []]
    return {
        "titulo": d.get("title" if pelicula else "name"),
        "titulo_original": d.get("original_title" if pelicula else "original_name"),
        "anio": _anio(d.get("release_date" if pelicula else "first_air_date")),
        "autor": ", ".join(n for n in autor if n)[:200],
        "temporadas": None if pelicula else d.get("number_of_seasons"),
        "descripcion": d.get("overview") or "",
        "generos": [g.get("name") for g in d.get("genres") or [] if g.get("name")],
        "portada": _imagen(d.get("poster_path"), "w780"),
        "enlace": f"{WEB}/{clase}/{ref}",
    }
