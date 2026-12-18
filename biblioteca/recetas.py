"""Altas, cambios y lecturas de las recetas de la Biblioteca."""
import sqlite3

CAMPOS = ("nombre", "ingredientes", "elaboracion", "estado", "fecha", "categoria", "observaciones", "url")


def todas(conn: sqlite3.Connection) -> list[dict]:
    return [dict(f) for f in conn.execute("SELECT * FROM recetas ORDER BY id")]


def una(conn: sqlite3.Connection, receta_id: int) -> dict:
    fila = conn.execute("SELECT * FROM recetas WHERE id = ?", (receta_id,)).fetchone()
    if not fila:
        raise LookupError("Esa receta no está en la Biblioteca")
    return dict(fila)


def crear(conn: sqlite3.Connection, datos: dict, foto: str | None = None) -> dict:
    with conn:
        cur = conn.execute(
            f"INSERT INTO recetas ({', '.join(CAMPOS)}, foto) VALUES ({', '.join('?' * len(CAMPOS))}, ?)",
            [datos.get(c) for c in CAMPOS] + [foto])
    return una(conn, cur.lastrowid)


def actualizar(conn: sqlite3.Connection, receta_id: int, datos: dict, foto: str | None = None,
               quitar_foto: bool = False) -> dict:
    una(conn, receta_id)
    cambios = [f"{c} = ?" for c in CAMPOS] + ["actualizada = datetime('now')"]
    valores = [datos.get(c) for c in CAMPOS]
    if foto or quitar_foto:
        cambios.append("foto = ?")
        valores.append(foto)
    with conn:
        conn.execute(f"UPDATE recetas SET {', '.join(cambios)} WHERE id = ?", [*valores, receta_id])
    return una(conn, receta_id)


def borrar(conn: sqlite3.Connection, receta_id: int) -> None:
    una(conn, receta_id)
    with conn:
        conn.execute("DELETE FROM recetas WHERE id = ?", (receta_id,))
