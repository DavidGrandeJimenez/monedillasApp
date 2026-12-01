"""Base de datos SQLite de la colección.

Esquema versionado con PRAGMA user_version: cada entrada de MIGRACIONES lleva la base de una versión a la
siguiente, y conectar() aplica las que falten.
"""
import os
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

MIGRACIONES = [
    # 1: esquema inicial
    """
    CREATE TABLE categorias (
        id INTEGER PRIMARY KEY,
        nombre TEXT NOT NULL UNIQUE,
        orden INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE paises (
        id INTEGER PRIMARY KEY,
        nombre TEXT NOT NULL UNIQUE,
        continente TEXT
    );
    -- Una columna del Excel: un país, o una época en la pestaña España
    CREATE TABLE grupos (
        id INTEGER PRIMARY KEY,
        categoria_id INTEGER NOT NULL REFERENCES categorias(id),
        nombre TEXT NOT NULL,
        pais_id INTEGER NOT NULL REFERENCES paises(id),
        bandera TEXT,
        orden INTEGER NOT NULL DEFAULT 0,
        UNIQUE (categoria_id, nombre)
    );
    CREATE TABLE monedas (
        id INTEGER PRIMARY KEY,
        grupo_id INTEGER NOT NULL REFERENCES grupos(id),
        titulo TEXT NOT NULL,
        descripcion TEXT NOT NULL DEFAULT '',
        numista_id INTEGER,
        enlace TEXT,
        imagen TEXT,
        notas TEXT NOT NULL DEFAULT '',
        es_replica INTEGER NOT NULL DEFAULT 0,
        orden INTEGER NOT NULL DEFAULT 0,
        creada TEXT NOT NULL DEFAULT (datetime('now'))
    );
    -- Cada ejemplar que tengo de una moneda
    CREATE TABLE unidades (
        id INTEGER PRIMARY KEY,
        moneda_id INTEGER NOT NULL REFERENCES monedas(id) ON DELETE CASCADE,
        anio INTEGER,
        ceca TEXT,
        ceca_nombre TEXT,
        monarca TEXT
    );
    CREATE TABLE numista_cache (
        clave TEXT PRIMARY KEY,
        json TEXT NOT NULL,
        fecha TEXT NOT NULL DEFAULT (datetime('now'))
    );
    CREATE TABLE config (
        clave TEXT PRIMARY KEY,
        valor TEXT NOT NULL
    );
    CREATE INDEX monedas_grupo ON monedas(grupo_id);
    CREATE INDEX unidades_moneda ON unidades(moneda_id);
    CREATE INDEX unidades_anio ON unidades(anio);
    CREATE INDEX grupos_pais ON grupos(pais_id);
    """,
]


def ruta_bd() -> Path:
    return Path(os.environ.get("MONEDAS_DB") or RAIZ / "data" / "monedas.db")


def carpeta_imagenes() -> Path:
    return Path(os.environ.get("MONEDAS_IMAGENES") or RAIZ / "data" / "imagenes")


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
