"""Videojuegos en IGDB (igdb.com, de Twitch), con su carátula. Hacen falta IGDB_CLIENT_ID e IGDB_CLIENT_SECRET en el
.env de la Raspberry (una aplicación de dev.twitch.tv).

Con ellos se pide a Twitch un token de aplicación, que dura unos dos meses; se guarda en memoria y se renueva al
caducar o si IGDB lo rechaza. Las consultas a IGDB van por POST en su lenguaje (Apicalypse). IGDB da los textos en
inglés: los géneros se traducen aquí; el resumen se queda como viene.
"""
import os
import re
import time
from datetime import datetime, timezone

import httpx

from biblioteca import externo

URL = "https://api.igdb.com/v4"
TOKEN = "https://id.twitch.tv/oauth2/token"
IMAGENES = "https://images.igdb.com/igdb/image/upload"

GENEROS = {
    "Adventure": "Aventura", "Role-playing (RPG)": "Rol", "Shooter": "Disparos", "Platform": "Plataformas",
    "Puzzle": "Puzles", "Racing": "Carreras", "Sport": "Deportes", "Strategy": "Estrategia",
    "Real Time Strategy (RTS)": "Estrategia en tiempo real", "Turn-based strategy (TBS)": "Estrategia por turnos",
    "Simulator": "Simulación", "Fighting": "Lucha", "Indie": "Indie", "Arcade": "Arcade",
    "Point-and-click": "Aventura gráfica", "Music": "Música", "Hack and slash/Beat 'em up": "Hack and slash",
    "Tactical": "Táctica", "Quiz/Trivia": "Preguntas", "Pinball": "Pinball", "Card & Board Game": "Cartas y tablero",
    "Visual Novel": "Novela visual", "MOBA": "MOBA",
}

_token = {"valor": None, "caduca": 0.0}


def _credenciales() -> tuple[str, str]:
    cid = (os.environ.get("IGDB_CLIENT_ID") or "").strip()
    secreto = (os.environ.get("IGDB_CLIENT_SECRET") or "").strip()
    if not cid or not secreto:
        raise externo.ErrorExterno("Faltan IGDB_CLIENT_ID e IGDB_CLIENT_SECRET en el .env de la Raspberry")
    return cid, secreto


def _token_de_twitch(nuevo: bool = False) -> str:
    if not nuevo and _token["valor"] and time.time() < _token["caduca"]:
        return _token["valor"]
    cid, secreto = _credenciales()
    try:
        with externo.cliente() as c:
            r = c.post(TOKEN, params={"client_id": cid, "client_secret": secreto, "grant_type": "client_credentials"})
    except httpx.HTTPError as e:
        raise externo.ErrorExterno(f"Twitch no responde: {type(e).__name__}") from e
    if r.status_code in (400, 401, 403):
        raise externo.ErrorExterno("Twitch no acepta IGDB_CLIENT_ID o IGDB_CLIENT_SECRET del .env de la Raspberry")
    if r.status_code >= 400:
        raise externo.ErrorExterno(f"Twitch respondió {r.status_code}")
    datos = r.json()
    _token["valor"] = datos["access_token"]
    _token["caduca"] = time.time() + int(datos.get("expires_in", 3600)) - 300
    return _token["valor"]


def _consultar(conn, recurso: str, consulta: str) -> list[dict]:
    cid, _ = _credenciales()
    for intento in range(2):
        cabeceras = {"Client-ID": cid, "Authorization": f"Bearer {_token_de_twitch(nuevo=intento > 0)}",
                     "Accept": "application/json"}
        try:
            return externo.pedir(conn, "IGDB", f"{URL}/{recurso}", {}, cabeceras=cabeceras, cuerpo=consulta)
        except externo.ClaveRechazada:
            if intento:
                raise
    return []


def _imagen(cover: dict | None, tamano: str) -> str | None:
    image_id = (cover or {}).get("image_id")
    return f"{IMAGENES}/t_{tamano}/{image_id}.jpg" if image_id else None


def _anio(segundos: int | None) -> int | None:
    return datetime.fromtimestamp(segundos, timezone.utc).year if segundos else None


def _plataformas(d: dict) -> str:
    return ", ".join(p.get("name") for p in d.get("platforms") or [] if p.get("name"))


def buscar(conn, texto: str) -> list[dict]:
    texto = re.sub(r'["\\\\]', " ", texto)  # las comillas y barras romperían la consulta
    juegos = _consultar(conn, "games", f'search "{texto}"; '
                        "fields name,first_release_date,cover.image_id,platforms.name; "
                        "where version_parent = null; limit 12;")
    return [{
        "ref": str(d["id"]),
        "titulo": d.get("name"),
        "anio": _anio(d.get("first_release_date")),
        "plataforma": _plataformas(d),
        "miniatura": _imagen(d.get("cover"), "cover_small_2x"),
    } for d in juegos if d.get("id")]


def detalle(conn, ref: str) -> dict:
    if not re.fullmatch(r"\d{1,10}", ref or ""):
        raise ValueError("Referencia de IGDB no válida")
    juegos = _consultar(conn, "games", "fields name,first_release_date,summary,url,cover.image_id,genres.name,"
                        "platforms.name,involved_companies.company.name,involved_companies.developer; "
                        f"where id = {ref};")
    if not juegos:
        raise LookupError("Ese juego no está en IGDB")
    d = juegos[0]
    estudios = [c["company"]["name"] for c in d.get("involved_companies") or []
                if c.get("developer") and (c.get("company") or {}).get("name")]
    return {
        "titulo": d.get("name"),
        "anio": _anio(d.get("first_release_date")),
        "autor": ", ".join(estudios)[:200],
        "plataforma": _plataformas(d)[:100],
        "descripcion": (d.get("summary") or "").strip(),
        "generos": [GENEROS.get(g.get("name"), g.get("name")) for g in d.get("genres") or [] if g.get("name")],
        "portada": _imagen(d.get("cover"), "cover_big_2x"),
        "enlace": d.get("url") or f"https://www.igdb.com/games/{ref}",
    }
