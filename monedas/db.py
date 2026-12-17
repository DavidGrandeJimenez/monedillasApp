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
    # 2: la otra cara de la moneda; monarcas nórdicos y de Mónaco y cecas alemanas con su nombre original
    """
    ALTER TABLE monedas ADD COLUMN imagen_otra TEXT;
    CREATE TEMP TABLE renombrar (pais TEXT, antes TEXT, despues TEXT);
    INSERT INTO renombrar VALUES
        ('Dinamarca', 'Cristián IX', 'Christian IX'), ('Dinamarca', 'Federico VIII', 'Frederik VIII'),
        ('Dinamarca', 'Cristián X', 'Christian X'), ('Dinamarca', 'Federico IX', 'Frederik IX'),
        ('Dinamarca', 'Margarita II', 'Margrethe II'), ('Dinamarca', 'Federico X', 'Frederik X'),
        ('Noruega', 'Óscar II', 'Oscar II'), ('Suecia', 'Óscar II', 'Oscar II'),
        ('Suecia', 'Gustavo V', 'Gustaf V'), ('Suecia', 'Gustavo VI Adolfo', 'Gustaf VI Adolf'),
        ('Suecia', 'Carlos XVI Gustavo', 'Carl XVI Gustaf'),
        ('Mónaco', 'Carlos III', 'Charles III'), ('Mónaco', 'Alberto I', 'Albert Ier'),
        ('Mónaco', 'Luis II', 'Louis II'), ('Mónaco', 'Rainiero III', 'Rainier III'),
        ('Mónaco', 'Alberto II', 'Albert II');
    UPDATE unidades SET monarca = (
        SELECT r.despues FROM renombrar r
        JOIN paises p ON p.nombre = r.pais JOIN grupos g ON g.pais_id = p.id JOIN monedas m ON m.grupo_id = g.id
        WHERE m.id = unidades.moneda_id AND r.antes = unidades.monarca)
    WHERE EXISTS (
        SELECT 1 FROM renombrar r
        JOIN paises p ON p.nombre = r.pais JOIN grupos g ON g.pais_id = p.id JOIN monedas m ON m.grupo_id = g.id
        WHERE m.id = unidades.moneda_id AND r.antes = unidades.monarca);
    DROP TABLE renombrar;
    UPDATE unidades SET ceca_nombre = CASE ceca_nombre
        WHEN 'Berlín' THEN 'Berlin' WHEN 'Fráncfort' THEN 'Frankfurt' WHEN 'Múnich' THEN 'München'
        WHEN 'Muldenhütten (Dresde)' THEN 'Muldenhütten (Dresden)' WHEN 'Hamburgo' THEN 'Hamburg' END
    WHERE ceca_nombre IN ('Berlín', 'Fráncfort', 'Múnich', 'Muldenhütten (Dresde)', 'Hamburgo');
    """,
    # 3: texto y bandera que llevan las etiquetas impresas de cada grupo (vacíos: se deducen del nombre)
    """
    ALTER TABLE grupos ADD COLUMN etiqueta_pais TEXT;
    ALTER TABLE grupos ADD COLUMN etiqueta_bandera TEXT;
    """,
    # 4: catálogo de banderas de etiqueta (PNG tal cual en la carpeta de imágenes, buscadas por nombre)
    """
    CREATE TABLE banderas_etiqueta (
        nombre TEXT PRIMARY KEY,
        imagen TEXT NOT NULL,
        escudo INTEGER NOT NULL DEFAULT 0
    );
    UPDATE grupos SET etiqueta_bandera = lower(trim(etiqueta_bandera)) WHERE etiqueta_bandera IS NOT NULL;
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
