"""Videojuegos en RAWG (rawg.io). Hace falta RAWG_API_KEY en el .env de la Raspberry. RAWG da los textos en
inglés: los géneros se traducen aquí; la descripción se queda como viene."""
import os
import re

from biblioteca import externo

URL = "https://api.rawg.io/api"
WEB = "https://rawg.io/games"

GENEROS = {
    "Action": "Acción", "Adventure": "Aventura", "RPG": "Rol", "Shooter": "Disparos", "Puzzle": "Puzles",
    "Racing": "Carreras", "Sports": "Deportes", "Strategy": "Estrategia", "Simulation": "Simulación",
    "Platformer": "Plataformas", "Fighting": "Lucha", "Family": "Familiar", "Arcade": "Arcade", "Casual": "Casual",
    "Indie": "Indie", "Massively Multiplayer": "Multijugador masivo", "Board Games": "Juegos de mesa",
    "Educational": "Educativo", "Card": "Cartas",
}


def _pedir(conn, ruta: str, parametros: dict) -> dict:
    clave = (os.environ.get("RAWG_API_KEY") or "").strip()
    if not clave:
        raise externo.ErrorExterno("Falta RAWG_API_KEY en el .env de la Raspberry")
    return externo.pedir(conn, "RAWG", f"{URL}{ruta}", parametros, secretos={"key": clave})


def _anio(fecha: str | None) -> int | None:
    return int(fecha[:4]) if fecha and re.match(r"^\d{4}", fecha) else None


def _plataformas(d: dict) -> str:
    return ", ".join(p["platform"]["name"] for p in d.get("platforms") or [] if (p.get("platform") or {}).get("name"))


def buscar(conn, texto: str) -> list[dict]:
    datos = _pedir(conn, "/games", {"search": texto, "page_size": 12})
    return [{
        "ref": str(d["id"]),
        "titulo": d.get("name"),
        "anio": _anio(d.get("released")),
        "plataforma": _plataformas(d),
        "miniatura": d.get("background_image"),
    } for d in datos.get("results", []) if d.get("id")]


def detalle(conn, ref: str) -> dict:
    if not re.fullmatch(r"\d{1,10}", ref or ""):
        raise ValueError("Referencia de RAWG no válida")
    d = _pedir(conn, f"/games/{ref}", {})
    return {
        "titulo": d.get("name"),
        "anio": _anio(d.get("released")),
        "autor": ", ".join(x.get("name") for x in d.get("developers") or [] if x.get("name"))[:200],
        "plataforma": _plataformas(d)[:100],
        "descripcion": (d.get("description_raw") or "").strip(),
        "generos": [GENEROS.get(g.get("name"), g.get("name")) for g in d.get("genres") or [] if g.get("name")],
        "portada": d.get("background_image"),
        "enlace": f"{WEB}/{d.get('slug') or ref}",
    }
