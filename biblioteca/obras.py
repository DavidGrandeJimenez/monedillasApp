"""Altas, cambios y lecturas de las obras de la Biblioteca."""
import sqlite3
from pathlib import Path

from monedas import imagenes

CAMPOS = ("tipo", "titulo", "titulo_original", "anio", "autor", "plataforma", "temporadas", "paginas",
          "descripcion", "notas", "estado", "fecha", "enlace")


def _limpiar_terminos(nombres: list[str]) -> list[str]:
    """Sin espacios de sobra ni repetidos (sin distinguir mayúsculas), en el orden en que se escribieron."""
    vistos, lista = set(), []
    for n in nombres:
        n = " ".join((n or "").split())
        if n and n.lower() not in vistos:
            vistos.add(n.lower())
            lista.append(n)
    return lista


def _obras(conn: sqlite3.Connection, donde: str = "", parametros: tuple = ()) -> list[dict]:
    filas = conn.execute(f"SELECT * FROM obras {donde} ORDER BY id", parametros).fetchall()
    terminos: dict[int, dict[str, list[str]]] = {}
    for t in conn.execute("SELECT obra_id, clase, nombre FROM terminos ORDER BY rowid"):
        terminos.setdefault(t["obra_id"], {"genero": [], "etiqueta": []})[t["clase"]].append(t["nombre"])
    obras = []
    for f in filas:
        o = dict(f)
        t = terminos.get(o["id"], {"genero": [], "etiqueta": []})
        o["generos"], o["etiquetas"] = t["genero"], t["etiqueta"]
        obras.append(o)
    return obras


def todas(conn: sqlite3.Connection) -> list[dict]:
    return _obras(conn)


def una(conn: sqlite3.Connection, obra_id: int) -> dict:
    obras = _obras(conn, "WHERE id = ?", (obra_id,))
    if not obras:
        raise LookupError("Esa obra no está en la Biblioteca")
    return obras[0]


def _guardar_terminos(conn, obra_id: int, generos: list[str], etiquetas: list[str]) -> None:
    conn.execute("DELETE FROM terminos WHERE obra_id = ?", (obra_id,))
    for clase, nombres in (("genero", generos), ("etiqueta", etiquetas)):
        conn.executemany("INSERT INTO terminos (obra_id, clase, nombre) VALUES (?, ?, ?)",
                         [(obra_id, clase, n) for n in _limpiar_terminos(nombres)])


def crear(conn: sqlite3.Connection, datos: dict, portada: str | None = None) -> dict:
    with conn:
        cur = conn.execute(
            f"INSERT INTO obras ({', '.join(CAMPOS)}, portada) VALUES ({', '.join('?' * len(CAMPOS))}, ?)",
            [datos.get(c) for c in CAMPOS] + [portada])
        _guardar_terminos(conn, cur.lastrowid, datos.get("generos", []), datos.get("etiquetas", []))
    return una(conn, cur.lastrowid)


def actualizar(conn: sqlite3.Connection, obra_id: int, datos: dict, portada: str | None = None,
               quitar_portada: bool = False) -> dict:
    una(conn, obra_id)
    cambios = [f"{c} = ?" for c in CAMPOS] + ["actualizada = datetime('now')"]
    valores = [datos.get(c) for c in CAMPOS]
    if portada or quitar_portada:
        cambios.append("portada = ?")
        valores.append(portada)
    with conn:
        conn.execute(f"UPDATE obras SET {', '.join(cambios)} WHERE id = ?", [*valores, obra_id])
        _guardar_terminos(conn, obra_id, datos.get("generos", []), datos.get("etiquetas", []))
    return una(conn, obra_id)


def borrar(conn: sqlite3.Connection, obra_id: int) -> None:
    una(conn, obra_id)
    with conn:
        conn.execute("DELETE FROM obras WHERE id = ?", (obra_id,))


def guardar_portada(datos: bytes, carpeta: Path) -> str:
    try:
        return imagenes.guardar(datos, carpeta)
    except OSError as e:
        raise ValueError("La imagen de la portada no se puede leer") from e
