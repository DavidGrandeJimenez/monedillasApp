"""Base de datos SQLite de la Biblioteca, aparte de la de monedas: si una se estropea, la otra sigue.

Esquema versionado con PRAGMA user_version, como monedas/db.py.
"""
import os
import sqlite3
from pathlib import Path

from monedas.db import RAIZ

TIPOS = ("pelicula", "serie", "videojuego", "libro")
ESTADOS = ("terminado", "en_curso", "abandonado", "pendiente")
CLASES = ("genero", "etiqueta")
ESTADOS_RECETA = ("cocinada", "pendiente")
CLASES_APARTADO = ("texto", "lista", "regalos")

MIGRACIONES = [
    # 1: esquema inicial
    f"""
    CREATE TABLE obras (
        id INTEGER PRIMARY KEY,
        tipo TEXT NOT NULL CHECK (tipo IN {TIPOS}),
        titulo TEXT NOT NULL,
        titulo_original TEXT NOT NULL DEFAULT '',
        anio INTEGER,
        autor TEXT NOT NULL DEFAULT '',          -- autor, dirección, creación o estudio, según el tipo
        plataforma TEXT NOT NULL DEFAULT '',     -- videojuegos
        temporadas INTEGER,                      -- series
        paginas INTEGER,                         -- libros
        descripcion TEXT NOT NULL DEFAULT '',
        notas TEXT NOT NULL DEFAULT '',
        estado TEXT NOT NULL DEFAULT 'terminado' CHECK (estado IN {ESTADOS}),
        fecha TEXT,                              -- cuándo: AAAA, AAAA-MM o AAAA-MM-DD
        portada TEXT,                            -- nombre de la imagen (como las fotos de monedas)
        enlace TEXT,
        creada TEXT NOT NULL DEFAULT (datetime('now')),
        actualizada TEXT NOT NULL DEFAULT (datetime('now'))
    );
    -- Géneros y etiquetas libres de cada obra
    CREATE TABLE terminos (
        obra_id INTEGER NOT NULL REFERENCES obras(id) ON DELETE CASCADE,
        clase TEXT NOT NULL CHECK (clase IN {CLASES}),
        nombre TEXT NOT NULL,
        PRIMARY KEY (obra_id, clase, nombre)
    );
    CREATE TABLE cache (
        clave TEXT PRIMARY KEY,
        json TEXT NOT NULL,
        fecha TEXT NOT NULL DEFAULT (datetime('now'))
    );
    CREATE INDEX obras_tipo ON obras(tipo);
    """,
    # 2: sitios (restaurantes, tiendas, museos...): otra cosa que las obras, con su propia tabla
    """
    CREATE TABLE sitios (
        id INTEGER PRIMARY KEY,
        nombre TEXT NOT NULL,
        categoria TEXT NOT NULL,                 -- libre: «Restaurante», «Librería», «Mirador»...
        observaciones TEXT NOT NULL DEFAULT '',
        direccion TEXT NOT NULL DEFAULT '',
        url TEXT,
        creada TEXT NOT NULL DEFAULT (datetime('now')),
        actualizada TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    # 3: zona o estación de los sitios («Malasaña», «Metro Sol»...), opcional
    """
    ALTER TABLE sitios ADD COLUMN zona TEXT NOT NULL DEFAULT '';
    """,
    # 4: recetas de cocina, también aparte de las obras
    f"""
    CREATE TABLE recetas (
        id INTEGER PRIMARY KEY,
        nombre TEXT NOT NULL,
        ingredientes TEXT NOT NULL,
        elaboracion TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN {ESTADOS_RECETA}),
        fecha TEXT,                              -- cuándo se cocinó (solo si está cocinada): AAAA, AAAA-MM o AAAA-MM-DD
        categoria TEXT NOT NULL DEFAULT '',      -- libre y opcional: «Postre», «Arroz»...
        observaciones TEXT NOT NULL DEFAULT '',
        url TEXT,                                -- de dónde se sacó
        foto TEXT,                               -- nombre de la imagen del plato (como las portadas)
        creada TEXT NOT NULL DEFAULT (datetime('now')),
        actualizada TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    # 5: anotaciones privadas: fichas con apartados de texto o de casillas (biblioteca/anotaciones.py)
    f"""
    CREATE TABLE anotaciones (
        id INTEGER PRIMARY KEY,
        nombre TEXT NOT NULL,                    -- una persona o un tema
        version INTEGER NOT NULL DEFAULT 1,      -- sube con cada cambio, para no guardar encima de otro
        creada TEXT NOT NULL DEFAULT (datetime('now')),
        actualizada TEXT NOT NULL DEFAULT (datetime('now'))
    );
    CREATE TABLE apartados (
        id INTEGER PRIMARY KEY,
        anotacion_id INTEGER NOT NULL REFERENCES anotaciones(id) ON DELETE CASCADE,
        orden INTEGER NOT NULL,
        nombre TEXT NOT NULL,
        clase TEXT NOT NULL CHECK (clase IN {CLASES_APARTADO}),
        texto TEXT NOT NULL DEFAULT ''           -- solo los de texto
    );
    -- Las casillas de los apartados de lista y de regalos
    CREATE TABLE elementos (
        id INTEGER PRIMARY KEY,
        apartado_id INTEGER NOT NULL REFERENCES apartados(id) ON DELETE CASCADE,
        orden INTEGER NOT NULL,
        texto TEXT NOT NULL,
        enlace TEXT,                             -- enlace, precio y ocasión: regalos
        precio TEXT NOT NULL DEFAULT '',         -- libre: «25 €», «unos 30»
        ocasion TEXT NOT NULL DEFAULT '',
        hecho_el TEXT                            -- cuándo se marcó (AAAA-MM-DD); vacío, sin marcar
    );
    CREATE INDEX apartados_anotacion ON apartados(anotacion_id);
    CREATE INDEX elementos_apartado ON elementos(apartado_id);
    """,
]


def ruta_bd() -> Path:
    return Path(os.environ.get("BIBLIOTECA_DB") or RAIZ / "data" / "biblioteca.db")


def migrar(conn: sqlite3.Connection) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for numero, sql in enumerate(MIGRACIONES[version:], start=version + 1):
        conn.executescript(f"BEGIN; {sql}; PRAGMA user_version = {numero}; COMMIT;")


def conectar(ruta: str | Path | None = None, crear: bool = True) -> sqlite3.Connection:
    ruta = Path(ruta) if ruta else ruta_bd()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ruta, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 10000")
    if crear:
        migrar(conn)
    return conn
