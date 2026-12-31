"""Anotaciones privadas de la Biblioteca: fichas (una persona, un tema) con apartados de texto o de casillas.

Al guardar una ficha se sustituyen todos sus apartados. «version» sube con cada cambio: si otra pantalla la ha
cambiado entretanto, guardar encima se rechaza en vez de perder lo apuntado.
"""
import sqlite3
from datetime import date

DE_ELEMENTO = ("texto", "enlace", "precio", "ocasion", "hecho_el")


def _montar(conn: sqlite3.Connection, fichas: list[sqlite3.Row]) -> list[dict]:
    por_ficha = {f["id"]: dict(f) | {"apartados": []} for f in fichas}
    por_apartado = {}
    for a in conn.execute("SELECT * FROM apartados ORDER BY orden, id"):
        if a["anotacion_id"] in por_ficha:
            apartado = {"id": a["id"], "nombre": a["nombre"], "clase": a["clase"], "texto": a["texto"], "elementos": []}
            por_apartado[a["id"]] = apartado
            por_ficha[a["anotacion_id"]]["apartados"].append(apartado)
    for e in conn.execute("SELECT * FROM elementos ORDER BY orden, id"):
        if e["apartado_id"] in por_apartado:
            por_apartado[e["apartado_id"]]["elementos"].append({"id": e["id"]} | {c: e[c] for c in DE_ELEMENTO})
    return list(por_ficha.values())


def todas(conn: sqlite3.Connection) -> list[dict]:
    return _montar(conn, conn.execute("SELECT * FROM anotaciones ORDER BY id").fetchall())


def una(conn: sqlite3.Connection, anotacion_id: int) -> dict:
    fila = conn.execute("SELECT * FROM anotaciones WHERE id = ?", (anotacion_id,)).fetchone()
    if not fila:
        raise LookupError("Esa ficha no está en las Anotaciones")
    return _montar(conn, [fila])[0]


def _insertar_elemento(conn: sqlite3.Connection, apartado_id: int, e: dict, orden: int) -> None:
    conn.execute(f"INSERT INTO elementos (apartado_id, orden, {', '.join(DE_ELEMENTO)}) VALUES (?, ?, ?, ?, ?, ?, ?)",
                 [apartado_id, orden, *(e.get(c) for c in DE_ELEMENTO)])


def _insertar_apartados(conn: sqlite3.Connection, anotacion_id: int, apartados: list[dict]) -> None:
    for i, a in enumerate(apartados):
        cur = conn.execute("INSERT INTO apartados (anotacion_id, orden, nombre, clase, texto) VALUES (?, ?, ?, ?, ?)",
                           (anotacion_id, i, a["nombre"], a["clase"], a["texto"]))
        for j, e in enumerate(a["elementos"]):
            _insertar_elemento(conn, cur.lastrowid, e, j)


def _tocar(conn: sqlite3.Connection, anotacion_id: int) -> None:
    conn.execute("UPDATE anotaciones SET version = version + 1, actualizada = datetime('now') WHERE id = ?", (anotacion_id,))


def crear(conn: sqlite3.Connection, datos: dict) -> dict:
    with conn:
        cur = conn.execute("INSERT INTO anotaciones (nombre) VALUES (?)", (datos["nombre"],))
        _insertar_apartados(conn, cur.lastrowid, datos["apartados"])
    return una(conn, cur.lastrowid)


def actualizar(conn: sqlite3.Connection, anotacion_id: int, datos: dict, version: int) -> dict:
    una(conn, anotacion_id)
    with conn:
        cur = conn.execute("UPDATE anotaciones SET nombre = ?, version = version + 1, actualizada = datetime('now') "
                           "WHERE id = ? AND version = ?", (datos["nombre"], anotacion_id, version))
        if not cur.rowcount:
            raise ValueError("Esta ficha ha cambiado en otra pantalla. Copia lo que hayas escrito y vuelve a abrirla")
        conn.execute("DELETE FROM apartados WHERE anotacion_id = ?", (anotacion_id,))
        _insertar_apartados(conn, anotacion_id, datos["apartados"])
    return una(conn, anotacion_id)


def borrar(conn: sqlite3.Connection, anotacion_id: int) -> None:
    una(conn, anotacion_id)
    with conn:
        conn.execute("DELETE FROM anotaciones WHERE id = ?", (anotacion_id,))


def anadir_elemento(conn: sqlite3.Connection, apartado_id: int, elemento: dict) -> dict:
    """Apuntar algo al final de una lista sin abrir el editor."""
    a = conn.execute("SELECT * FROM apartados WHERE id = ?", (apartado_id,)).fetchone()
    if not a:
        raise LookupError("Ese apartado ya no está. Vuelve a cargar la página")
    if a["clase"] == "texto":
        raise ValueError("Ese apartado es de texto, no una lista")
    with conn:
        orden = conn.execute("SELECT COALESCE(MAX(orden), -1) + 1 FROM elementos WHERE apartado_id = ?",
                             (apartado_id,)).fetchone()[0]
        _insertar_elemento(conn, apartado_id, elemento, orden)
        _tocar(conn, a["anotacion_id"])
    return una(conn, a["anotacion_id"])


def marcar(conn: sqlite3.Connection, elemento_id: int, hecho: bool) -> dict:
    """Marca una casilla con la fecha de hoy, o la desmarca. Marcar otra vez no cambia la fecha."""
    e = conn.execute("SELECT e.*, a.anotacion_id FROM elementos e JOIN apartados a ON a.id = e.apartado_id "
                     "WHERE e.id = ?", (elemento_id,)).fetchone()
    if not e:
        raise LookupError("Eso ya no está en la lista. Vuelve a cargar la página")
    with conn:
        conn.execute("UPDATE elementos SET hecho_el = ? WHERE id = ?",
                     ((e["hecho_el"] or date.today().isoformat()) if hecho else None, elemento_id))
        _tocar(conn, e["anotacion_id"])
    return una(conn, e["anotacion_id"])
