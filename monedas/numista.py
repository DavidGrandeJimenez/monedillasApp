"""Cliente de la API v3 de Numista, solo para dar de alta monedas nuevas.

La clave (NUMISTA_API_KEY) vive en el .env de la Raspberry y va en la cabecera Numista-API-Key. Las respuestas
se guardan en la tabla numista_cache para no gastar cuota repitiendo la misma consulta. Los campos se leen con
.get() porque la API puede añadir o quitar campos opcionales.
"""
import json
import os
import re
from urllib.parse import urlparse

import httpx

from monedas.excel import normalizar, numista_id_de

DIAS_CACHE = 30
MAX_IMAGEN = 10 * 1024 * 1024


class ErrorNumista(Exception):
    """Numista no responde, la clave falta o es incorrecta, o se acabó la cuota."""


def url_api() -> str:
    return (os.environ.get("NUMISTA_API_URL") or "https://api.numista.com/v3").rstrip("/")


def _clave() -> str:
    clave = (os.environ.get("NUMISTA_API_KEY") or "").strip()
    if not clave:
        raise ErrorNumista("Falta NUMISTA_API_KEY en el .env de la Raspberry")
    return clave


def _pedir(conn, ruta: str, parametros: dict, cliente: httpx.Client | None = None) -> dict:
    clave_cache = f"{ruta}?{json.dumps(parametros, sort_keys=True)}"
    fila = conn.execute(
        "SELECT json FROM numista_cache WHERE clave = ? AND fecha > datetime('now', ?)",
        (clave_cache, f"-{DIAS_CACHE} days")).fetchone()
    if fila:
        return json.loads(fila["json"])
    propio = cliente is None
    cliente = cliente or httpx.Client(timeout=15)
    try:
        r = cliente.get(f"{url_api()}{ruta}", params=parametros,
                        headers={"Numista-API-Key": _clave(), "User-Agent": "monedillas"})
    except httpx.HTTPError as e:
        raise ErrorNumista(f"Numista no responde: {e}") from e
    finally:
        if propio:
            cliente.close()
    if r.status_code == 404:
        raise LookupError("Esa moneda no existe en Numista")
    if r.status_code in (401, 403):
        raise ErrorNumista("Numista no acepta la clave de API")
    if r.status_code == 429:
        raise ErrorNumista("Se ha agotado la cuota de Numista de este mes")
    if r.status_code >= 400:
        raise ErrorNumista(f"Numista respondió {r.status_code}")
    datos = r.json()
    with conn:
        conn.execute("INSERT OR REPLACE INTO numista_cache (clave, json, fecha) VALUES (?, ?, datetime('now'))",
                     (clave_cache, json.dumps(datos)))
    return datos


def id_de(referencia: str) -> int:
    """Admite el número o cualquier enlace de Numista (pieces123.html, numista.com/123...)."""
    referencia = (referencia or "").strip()
    if re.fullmatch(r"\d+", referencia):
        return int(referencia)
    numista_id, _ = numista_id_de(referencia)
    if not numista_id:
        raise ValueError("No reconozco ese enlace de Numista: pega la URL de la ficha de la moneda o su número")
    return numista_id


def _cara(datos: dict | None) -> dict | None:
    if not datos or not datos.get("picture"):
        return None
    return {
        "imagen": datos.get("picture"),
        "miniatura": datos.get("thumbnail") or datos.get("picture"),
        "descripcion": datos.get("description"),
        "leyenda": datos.get("lettering"),
        "copyright": datos.get("picture_copyright"),
    }


def buscar(conn, texto: str, pagina: int = 1, cliente=None) -> dict:
    if len((texto or "").strip()) < 2:
        raise ValueError("Escribe al menos dos letras para buscar")
    datos = _pedir(conn, "/types", {"q": texto.strip(), "page": pagina, "count": 20, "lang": "es"}, cliente)
    return {
        "total": datos.get("count", 0),
        "pagina": pagina,
        "resultados": [{
            "numista_id": t.get("id"),
            "titulo": t.get("title"),
            "emisor": (t.get("issuer") or {}).get("name"),
            "anio_min": t.get("min_year"),
            "anio_max": t.get("max_year"),
            "anverso": t.get("obverse_thumbnail"),
            "reverso": t.get("reverse_thumbnail"),
        } for t in datos.get("types", [])],
    }


def tipo(conn, referencia: str, cliente=None) -> dict:
    numista_id = id_de(referencia)
    t = _pedir(conn, f"/types/{numista_id}", {"lang": "es"}, cliente)
    emisor = (t.get("issuer") or {}).get("name")
    return {
        "numista_id": numista_id,
        "enlace": t.get("url") or f"https://es.numista.com/catalogue/pieces{numista_id}.html",
        "titulo": t.get("title"),
        "categoria": t.get("category"),
        "emisor": emisor,
        "anio_min": t.get("min_year"),
        "anio_max": t.get("max_year"),
        "monarcas": [r.get("name") for r in t.get("ruler") or [] if r.get("name")],
        "valor": (t.get("value") or {}).get("text"),
        "composicion": (t.get("composition") or {}).get("text"),
        "anverso": _cara(t.get("obverse")),
        "reverso": _cara(t.get("reverse")),
        "propuesta": _propuesta(conn, emisor),
    }


def _propuesta(conn, emisor: str | None) -> dict:
    """El grupo de la colección que mejor encaja con el emisor: el de su país con más monedas."""
    if not emisor:
        return {"pais_id": None, "grupo_id": None}
    # Numista añade a veces las fechas del emisor: «Alemania (1871-1948)»
    objetivo = normalizar(re.sub(r"\s*\([^)]*\)\s*$", "", emisor))
    pais = next((p for p in conn.execute("SELECT id, nombre FROM paises") if normalizar(p["nombre"]) == objetivo), None)
    grupo = None
    if pais:
        grupo = conn.execute("""SELECT g.id FROM grupos g LEFT JOIN monedas m ON m.grupo_id = g.id
                                WHERE g.pais_id = ? GROUP BY g.id ORDER BY COUNT(m.id) DESC LIMIT 1""",
                             (pais["id"],)).fetchone()
    else:
        grupo = next((g for g in conn.execute("SELECT id, nombre FROM grupos") if normalizar(g["nombre"]) == objetivo), None)
    return {"pais_id": pais["id"] if pais else None, "grupo_id": grupo["id"] if grupo else None}


def descargar_imagen(url: str, cliente: httpx.Client | None = None) -> bytes:
    """Descarga una foto, solo de Numista (para que nadie use la Raspberry para pedir otras URLs)."""
    partes = urlparse(url or "")
    if partes.scheme != "https" or not (partes.hostname or "").endswith("numista.com"):
        raise ValueError("Solo se pueden descargar imágenes de Numista")
    propio = cliente is None
    cliente = cliente or httpx.Client(timeout=20, follow_redirects=False)
    try:
        r = cliente.get(url, headers={"User-Agent": "monedillas"})
    except httpx.HTTPError as e:
        raise ErrorNumista(f"No se pudo descargar la imagen: {e}") from e
    finally:
        if propio:
            cliente.close()
    if r.status_code == 403:
        raise ErrorNumista("Numista no deja descargar esta foto desde la Raspberry (403). Guárdala desde su web y"
                           " súbela con «Subir una foto»")
    if r.status_code != 200 or len(r.content) > MAX_IMAGEN:
        raise ErrorNumista(f"No se pudo descargar la imagen ({r.status_code})")
    return r.content


def _comprobar(argv=None) -> int:
    """Comprueba la clave y que se leen bien los campos: python -m monedas.numista <enlace o número de Numista>.

    Gasta una consulta (dos con la búsqueda) de la cuota. Avisa de los campos que llegan vacíos: si son muchos,
    Numista ha cambiado los nombres y hay que ajustar tipo() y buscar().
    """
    import sys

    from dotenv import load_dotenv

    from monedas import db

    load_dotenv()
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print("Uso: python -m monedas.numista <enlace o número de Numista> [texto para buscar]")
        return 2
    conn = db.conectar()
    try:
        t = tipo(conn, argv[0])
    except (ErrorNumista, LookupError, ValueError) as e:
        print(f"Error: {e}")
        return 1
    print(json.dumps({k: v for k, v in t.items() if k != "propuesta"}, ensure_ascii=False, indent=2))
    vacios = [k for k in ("titulo", "emisor", "anio_min", "anverso", "reverso") if not t.get(k)]
    vacios += [f"{k}.miniatura" for k in ("anverso", "reverso") if t.get(k) and not t[k].get("miniatura")]
    if len(argv) > 1:
        r = buscar(conn, " ".join(argv[1:]))
        print(f"\nBúsqueda «{' '.join(argv[1:])}»: {r['total']} resultados; el primero: {r['resultados'][:1]}")
        if r["resultados"] and not r["resultados"][0]["titulo"]:
            vacios.append("buscar.titulo")
    print("\nTodo en orden." if not vacios else f"\nCampos vacíos: {', '.join(vacios)}. Revisa monedas/numista.py.")
    return 0 if not vacios else 1


if __name__ == "__main__":
    raise SystemExit(_comprobar())
