"""Altas, cambios y lecturas de los sitios de la Biblioteca (restaurantes, tiendas, museos...)."""
import sqlite3

CAMPOS = ("nombre", "categoria", "zona", "observaciones", "direccion", "url")


def todos(conn: sqlite3.Connection) -> list[dict]:
    return [dict(f) for f in conn.execute("SELECT * FROM sitios ORDER BY id")]


def uno(conn: sqlite3.Connection, sitio_id: int) -> dict:
    fila = conn.execute("SELECT * FROM sitios WHERE id = ?", (sitio_id,)).fetchone()
    if not fila:
        raise LookupError("Ese sitio no está en la Biblioteca")
    return dict(fila)


def crear(conn: sqlite3.Connection, datos: dict) -> dict:
    with conn:
        cur = conn.execute(f"INSERT INTO sitios ({', '.join(CAMPOS)}) VALUES ({', '.join('?' * len(CAMPOS))})",
                           [datos.get(c) for c in CAMPOS])
    return uno(conn, cur.lastrowid)


def actualizar(conn: sqlite3.Connection, sitio_id: int, datos: dict) -> dict:
    uno(conn, sitio_id)
    cambios = ", ".join(f"{c} = ?" for c in CAMPOS)
    with conn:
        conn.execute(f"UPDATE sitios SET {cambios}, actualizada = datetime('now') WHERE id = ?",
                     [*(datos.get(c) for c in CAMPOS), sitio_id])
    return uno(conn, sitio_id)


def borrar(conn: sqlite3.Connection, sitio_id: int) -> None:
    uno(conn, sitio_id)
    with conn:
        conn.execute("DELETE FROM sitios WHERE id = ?", (sitio_id,))
