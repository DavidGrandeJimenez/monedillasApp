"""Lo común a las fuentes de fichas (Open Library, AniList, TMDB e IGDB): peticiones con caché de 30 días en la tabla cache
de la Biblioteca, errores y descarga de portadas solo de sus servidores de imágenes."""
import json
from urllib.parse import urlparse

import httpx

DIAS_CACHE = 30
MAX_IMAGEN = 10 * 1024 * 1024
CABECERAS = {"User-Agent": "monedillas-biblioteca/1.0"}
# Solo se descargan portadas de aquí: la API no baja direcciones cualesquiera
SERVIDORES_IMAGENES = {"covers.openlibrary.org", "image.tmdb.org", "images.igdb.com", "s4.anilist.co"}


class ErrorExterno(Exception):
    """La fuente no responde, falta su clave o devuelve algo inesperado."""


class ClaveRechazada(ErrorExterno):
    """La fuente responde 401 o 403: la clave o el token no valen (o el token de IGDB ha caducado)."""


def cliente() -> httpx.Client:
    return httpx.Client(timeout=15, headers=CABECERAS, follow_redirects=True)


def pedir(conn, fuente: str, url: str, parametros: dict, secretos: dict | None = None,
          cabeceras: dict | None = None, cuerpo: str | None = None):
    """GET (o POST si hay «cuerpo») con caché. Los «secretos» y las cabeceras (claves) van en la petición pero no
    en la clave de la caché."""
    clave = f"{fuente}:{url}?{json.dumps(parametros, sort_keys=True)}" + (f"#{cuerpo}" if cuerpo else "")
    fila = conn.execute("SELECT json FROM cache WHERE clave = ? AND fecha > datetime('now', ?)",
                        (clave, f"-{DIAS_CACHE} days")).fetchone()
    if fila:
        return json.loads(fila["json"])
    try:
        with cliente() as c:
            if cuerpo is None:
                r = c.get(url, params={**parametros, **(secretos or {})}, headers=cabeceras or {})
            else:
                r = c.post(url, params={**parametros, **(secretos or {})}, headers=cabeceras or {}, content=cuerpo)
    except httpx.HTTPError as e:
        raise ErrorExterno(f"{fuente} no responde: {type(e).__name__}") from e
    if r.status_code == 404:
        raise LookupError(f"Eso no está en {fuente}")
    if r.status_code in (401, 403):
        raise ClaveRechazada(f"{fuente} no acepta la clave del .env de la Raspberry")
    if r.status_code == 429:
        raise ErrorExterno(f"{fuente} pide esperar: demasiadas consultas seguidas")
    if r.status_code >= 400:
        raise ErrorExterno(f"{fuente} respondió {r.status_code}")
    datos = r.json()
    with conn:
        conn.execute("INSERT OR REPLACE INTO cache (clave, json, fecha) VALUES (?, ?, datetime('now'))",
                     (clave, json.dumps(datos)))
    return datos


def descargar_portada(url: str) -> bytes:
    partes = urlparse(url or "")
    if partes.scheme != "https" or partes.hostname not in SERVIDORES_IMAGENES:
        raise ValueError("Solo se pueden descargar portadas de Open Library, AniList, TMDB o IGDB")
    try:
        with cliente() as c:
            r = c.get(url)
    except httpx.HTTPError as e:
        raise ErrorExterno(f"No se pudo descargar la portada: {type(e).__name__}") from e
    if r.status_code >= 400 or not r.content:
        raise ErrorExterno("No se pudo descargar la portada")
    if len(r.content) > MAX_IMAGEN:
        raise ValueError("La portada pasa de 10 MB")
    return r.content
