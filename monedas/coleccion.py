"""Lógica de la colección: leer, filtrar, ordenar, estadísticas y altas/cambios. La API solo traduce a HTTP.

La colección es pequeña (unas mil monedas), así que se carga entera y se filtra en Python: así la búsqueda
ignora tildes y mayúsculas, y los filtros por ejemplar (año, siglo, monarca, ceca) son fáciles de combinar.

Errores: LookupError si algo no existe, ValueError si los datos no son válidos.
"""
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from monedas import etiquetas, historia, imagenes
from monedas.excel import normalizar
from monedas.paises import CONTINENTES

ORDENES = ("excel", "anio", "pais", "categoria", "titulo", "recientes")
ROMANOS = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI",
           "XVII", "XVIII", "XIX", "XX", "XXI", "XXII"]

SQL_MONEDAS = """
    SELECT m.id, m.titulo, m.descripcion, m.numista_id, m.enlace, m.imagen, m.imagen_otra, m.notas, m.es_replica, m.orden, m.creada,
           g.id AS grupo_id, g.nombre AS grupo, g.bandera, g.etiqueta_pais, g.etiqueta_bandera,
           c.id AS categoria_id, c.nombre AS categoria,
           p.id AS pais_id, p.nombre AS pais, p.continente
    FROM monedas m
    JOIN grupos g ON g.id = m.grupo_id
    JOIN categorias c ON c.id = g.categoria_id
    JOIN paises p ON p.id = g.pais_id
"""


def siglo(anio: int | None) -> int | None:
    return None if anio is None else (anio - 1) // 100 + 1


def nombre_siglo(numero: int) -> str:
    return f"s. {ROMANOS[numero] if 0 < numero < len(ROMANOS) else numero}"


# ---------------------------------------------------------------- lectura


def _moneda(fila: sqlite3.Row, unidades: list) -> dict:
    anios = [u["anio"] for u in unidades if u["anio"]]
    return {
        "id": fila["id"], "titulo": fila["titulo"], "descripcion": fila["descripcion"],
        "numista_id": fila["numista_id"], "enlace": fila["enlace"], "imagen": fila["imagen"],
        "imagen_otra": fila["imagen_otra"],
        "notas": fila["notas"], "es_replica": bool(fila["es_replica"]), "creada": fila["creada"],
        "orden": fila["orden"],
        "categoria": {"id": fila["categoria_id"], "nombre": fila["categoria"]},
        "grupo": {"id": fila["grupo_id"], "nombre": fila["grupo"], "bandera": fila["bandera"],
                  "etiqueta_pais": fila["etiqueta_pais"], "etiqueta_bandera": fila["etiqueta_bandera"]},
        "pais": {"id": fila["pais_id"], "nombre": fila["pais"], "continente": fila["continente"]},
        "unidades": unidades,
        "anio_min": min(anios) if anios else None,
        "anio_max": max(anios) if anios else None,
    }


def _unidades(conn, ids: list | None = None) -> dict:
    sql = "SELECT id, moneda_id, anio, ceca, ceca_nombre, monarca FROM unidades"
    parametros = ()
    if ids is not None:
        sql += f" WHERE moneda_id IN ({','.join('?' * len(ids))})"
        parametros = tuple(ids)
    por_moneda = defaultdict(list)
    for u in conn.execute(sql + " ORDER BY anio IS NULL, anio, id", parametros):
        por_moneda[u["moneda_id"]].append(
            {"id": u["id"], "anio": u["anio"], "ceca": u["ceca"], "ceca_nombre": u["ceca_nombre"], "monarca": u["monarca"]})
    return por_moneda


def todas(conn) -> list[dict]:
    unidades = _unidades(conn)
    return [_moneda(f, unidades.get(f["id"], [])) for f in conn.execute(SQL_MONEDAS + " ORDER BY c.orden, g.orden, m.orden, m.id")]


def una(conn, moneda_id: int) -> dict:
    fila = conn.execute(SQL_MONEDAS + " WHERE m.id = ?", (moneda_id,)).fetchone()
    if not fila:
        raise LookupError("Esa moneda no existe")
    return _moneda(fila, _unidades(conn, [moneda_id]).get(moneda_id, []))


# ---------------------------------------------------------------- filtros y orden


def _texto(m: dict) -> str:
    partes = [m["titulo"], m["descripcion"], m["notas"], m["grupo"]["nombre"], m["pais"]["nombre"],
              m["categoria"]["nombre"]]
    partes += [u["monarca"] or "" for u in m["unidades"]] + [u["ceca_nombre"] or "" for u in m["unidades"]]
    return normalizar(" ".join(partes))


def filtrar(monedas: list[dict], categoria: int | None = None, pais: int | None = None, grupo: int | None = None,
            continente: str | None = None, siglo_: int | None = None, anio_desde: int | None = None,
            anio_hasta: int | None = None, monarca: str | None = None, ceca: str | None = None,
            q: str | None = None, replicas: bool = True) -> list[dict]:
    """Los filtros de ejemplar (siglo, años, monarca, ceca) se cumplen si algún ejemplar los cumple todos a la vez."""
    palabras = normalizar(q or "").split()

    def ejemplar_vale(u: dict) -> bool:
        if siglo_ is not None and siglo(u["anio"]) != siglo_:
            return False
        if anio_desde is not None and (u["anio"] is None or u["anio"] < anio_desde):
            return False
        if anio_hasta is not None and (u["anio"] is None or u["anio"] > anio_hasta):
            return False
        if monarca is not None and (u["monarca"] or "") != monarca:
            return False
        if ceca is not None and (u["ceca_nombre"] or "") != ceca:
            return False
        return True

    filtra_ejemplar = any(v is not None for v in (siglo_, anio_desde, anio_hasta, monarca, ceca))
    resultado = []
    for m in monedas:
        if categoria is not None and m["categoria"]["id"] != categoria:
            continue
        if pais is not None and m["pais"]["id"] != pais:
            continue
        if grupo is not None and m["grupo"]["id"] != grupo:
            continue
        if continente is not None and m["pais"]["continente"] != continente:
            continue
        if not replicas and m["es_replica"]:
            continue
        if filtra_ejemplar and not any(ejemplar_vale(u) for u in m["unidades"]):
            continue
        if palabras:
            texto = _texto(m)
            if not all(p in texto for p in palabras):
                continue
        resultado.append(m)
    return resultado


def ordenar(monedas: list[dict], orden: str = "excel", descendente: bool = False) -> list[dict]:
    if orden not in ORDENES:
        raise ValueError(f"Orden no válido: {orden}")
    sin_anio = 9999
    claves = {
        "excel": lambda m: (m["categoria"]["id"], m["orden"], m["id"]),
        "anio": lambda m: (m["anio_min"] or sin_anio, normalizar(m["pais"]["nombre"]), m["id"]),
        "pais": lambda m: (normalizar(m["pais"]["nombre"]), m["anio_min"] or sin_anio, m["id"]),
        "categoria": lambda m: (m["categoria"]["id"], normalizar(m["pais"]["nombre"]), m["anio_min"] or sin_anio),
        "titulo": lambda m: (normalizar(m["titulo"]), m["id"]),
        "recientes": lambda m: (m["creada"], m["id"]),
    }
    resultado = sorted(monedas, key=claves[orden], reverse=descendente)
    if orden == "recientes" and not descendente:
        resultado.reverse()  # por defecto, lo último añadido primero
    return resultado


# ---------------------------------------------------------------- catálogos y estadísticas


def catalogos(conn) -> dict:
    """Todo lo que hace falta para los desplegables de filtros y para elegir grupo al dar de alta."""
    monedas = todas(conn)
    por_grupo = Counter(m["grupo"]["id"] for m in monedas)
    por_pais_m = Counter(m["pais"]["id"] for m in monedas)
    por_pais_u = Counter()
    for m in monedas:
        por_pais_u[m["pais"]["id"]] += len(m["unidades"])
    por_categoria = Counter(m["categoria"]["id"] for m in monedas)
    unidades = [u for m in monedas for u in m["unidades"]]
    anios = [u["anio"] for u in unidades if u["anio"]]

    grupos = [dict(g) | {"monedas": por_grupo[g["id"]]} for g in conn.execute(
        "SELECT id, categoria_id, nombre, pais_id, bandera, etiqueta_pais, etiqueta_bandera, orden FROM grupos"
        " ORDER BY categoria_id, orden, id")]
    bandera_de_pais = {}
    for g in grupos:
        if g["bandera"] and por_grupo[g["id"]] >= por_grupo.get(bandera_de_pais.get(g["pais_id"], (None, 0))[0], 0):
            bandera_de_pais[g["pais_id"]] = (g["id"], g["bandera"])
    paises = [dict(p) | {"bandera": bandera_de_pais.get(p["id"], (None, None))[1],
                         "monedas": por_pais_m[p["id"]], "unidades": por_pais_u[p["id"]]}
              for p in conn.execute("SELECT id, nombre, continente FROM paises")]
    paises.sort(key=lambda p: normalizar(p["nombre"]))
    return {
        "categorias": [dict(c) | {"monedas": por_categoria[c["id"]]}
                       for c in conn.execute("SELECT id, nombre, orden FROM categorias ORDER BY orden, id")],
        "grupos": grupos,
        "paises": paises,
        "continentes": CONTINENTES,
        "monarcas": [{"nombre": n, "unidades": c} for n, c in
                     sorted(Counter(u["monarca"] for u in unidades if u["monarca"]).items())],
        "cecas": [{"nombre": n, "letra": letra, "unidades": c} for (n, letra), c in
                  sorted(Counter((u["ceca_nombre"], u["ceca"]) for u in unidades if u["ceca_nombre"]).items())],
        "siglos": [{"siglo": s, "nombre": nombre_siglo(s)} for s in sorted({siglo(a) for a in anios})],
        "anios": {"min": min(anios) if anios else None, "max": max(anios) if anios else None},
    }


def _recuento(pares: list[tuple], etiqueta=lambda k: k, orden_por_clave: bool = False) -> list[dict]:
    """pares: [(clave, monedas_id)] -> [{clave, nombre, monedas (distintas), unidades}]."""
    unidades = Counter(k for k, _ in pares)
    monedas = defaultdict(set)
    for k, mid in pares:
        monedas[k].add(mid)
    filas = [{"clave": k, "nombre": etiqueta(k), "monedas": len(monedas[k]), "unidades": n} for k, n in unidades.items()]
    if orden_por_clave:
        return sorted(filas, key=lambda f: f["clave"])
    return sorted(filas, key=lambda f: (-f["unidades"], normalizar(str(f["nombre"]))))


def estadisticas(conn) -> dict:
    monedas = todas(conn)
    ejemplares = [(m, u) for m in monedas for u in m["unidades"]]
    con_anio = [(m, u) for m, u in ejemplares if u["anio"]]
    antigua = min(con_anio, key=lambda mu: mu[1]["anio"], default=None)
    reciente = max(con_anio, key=lambda mu: mu[1]["anio"], default=None)
    resumen = lambda mu: mu and {"id": mu[0]["id"], "titulo": mu[0]["titulo"], "pais": mu[0]["pais"]["nombre"],
                                 "anio": mu[1]["anio"], "imagen": mu[0]["imagen"]}
    return {
        "totales": {
            "monedas": len(monedas),
            "unidades": len(ejemplares),
            "paises": len({m["pais"]["id"] for m in monedas}),
            "continentes": len({m["pais"]["continente"] for m in monedas if m["pais"]["continente"]}),
            "categorias": len({m["categoria"]["id"] for m in monedas}),
            "con_varias_unidades": sum(len(m["unidades"]) > 1 for m in monedas),
            "replicas": sum(m["es_replica"] for m in monedas),
        },
        "mas_antigua": resumen(antigua),
        "mas_reciente": resumen(reciente),
        "por_continente": _recuento([(m["pais"]["continente"] or "Sin continente", m["id"]) for m, _ in ejemplares]),
        "por_pais": _recuento([(m["pais"]["nombre"], m["id"]) for m, _ in ejemplares]),
        "por_categoria": _recuento([(m["categoria"]["nombre"], m["id"]) for m, _ in ejemplares]),
        "por_siglo": _recuento([(siglo(u["anio"]), m["id"]) for m, u in con_anio], nombre_siglo, orden_por_clave=True),
        "por_decada": _recuento([(u["anio"] // 10 * 10, m["id"]) for m, u in con_anio], lambda d: f"{d}s",
                                orden_por_clave=True),
        "por_monarca": _recuento([(u["monarca"], m["id"]) for m, u in ejemplares if u["monarca"]]),
        "por_ceca": _recuento([(u["ceca_nombre"], m["id"]) for m, u in ejemplares if u["ceca_nombre"]]),
    }


# ---------------------------------------------------------------- altas y cambios


def _grupo(conn, grupo_id: int) -> sqlite3.Row:
    fila = conn.execute("""SELECT g.id, g.nombre, c.nombre AS categoria FROM grupos g
                           JOIN categorias c ON c.id = g.categoria_id WHERE g.id = ?""", (grupo_id,)).fetchone()
    if not fila:
        raise LookupError("Ese país o grupo no existe")
    return fila


def completar_unidades(conn, grupo_id: int, unidades: list[dict]) -> list[dict]:
    """Pone el nombre de la ceca y, si no viene, el monarca según el año (mismas reglas que el importador)."""
    g = _grupo(conn, grupo_id)
    tabla_ceca = historia.GRUPOS_CON_CECA.get(normalizar(g["nombre"]))
    tabla_rey = (historia.CATEGORIAS_CON_MONARCA.get(normalizar(g["categoria"]))
                 or historia.GRUPOS_CON_MONARCA.get(normalizar(g["nombre"])))
    resultado = []
    for u in unidades:
        anio = u.get("anio")
        ceca = (u.get("ceca") or "").strip().upper() or None
        ceca_nombre = u.get("ceca_nombre")
        if ceca and tabla_ceca:
            ceca_nombre = historia.CECAS[tabla_ceca].get(ceca, ceca_nombre)
        monarca = u.get("monarca")
        if monarca is None and tabla_rey and anio:
            monarca, _ = historia.monarca(tabla_rey, anio, normalizar(g["nombre"]), set())
        resultado.append({"anio": anio, "ceca": ceca, "ceca_nombre": ceca_nombre, "monarca": monarca or None})
    return resultado


def _guardar_unidades(conn, moneda_id: int, grupo_id: int, unidades: list[dict]) -> None:
    if not unidades:
        raise ValueError("Una moneda necesita al menos un ejemplar")
    conn.execute("DELETE FROM unidades WHERE moneda_id = ?", (moneda_id,))
    conn.executemany(
        "INSERT INTO unidades (moneda_id, anio, ceca, ceca_nombre, monarca) VALUES (?, ?, ?, ?, ?)",
        [(moneda_id, u["anio"], u["ceca"], u["ceca_nombre"], u["monarca"])
         for u in completar_unidades(conn, grupo_id, unidades)])


CAMPOS = ("grupo_id", "titulo", "descripcion", "numista_id", "enlace", "notas", "es_replica")


def crear(conn, datos: dict, imagen: str | None = None, imagen_otra: str | None = None) -> dict:
    _grupo(conn, datos["grupo_id"])
    with conn:
        orden = conn.execute("SELECT COALESCE(MAX(orden), -1) + 1 FROM monedas WHERE grupo_id = ?",
                             (datos["grupo_id"],)).fetchone()[0]
        moneda_id = conn.execute(
            "INSERT INTO monedas (grupo_id, titulo, descripcion, numista_id, enlace, notas, es_replica, imagen,"
            " imagen_otra, orden) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*(datos.get(c) if c != "es_replica" else int(bool(datos.get(c))) for c in CAMPOS), imagen, imagen_otra,
             orden),
        ).lastrowid
        _guardar_unidades(conn, moneda_id, datos["grupo_id"], datos["unidades"])
    return una(conn, moneda_id)


def actualizar(conn, moneda_id: int, datos: dict) -> dict:
    una(conn, moneda_id)
    _grupo(conn, datos["grupo_id"])
    with conn:
        conn.execute(
            "UPDATE monedas SET grupo_id = ?, titulo = ?, descripcion = ?, numista_id = ?, enlace = ?, notas = ?,"
            " es_replica = ? WHERE id = ?",
            (*(datos.get(c) if c != "es_replica" else int(bool(datos.get(c))) for c in CAMPOS), moneda_id))
        _guardar_unidades(conn, moneda_id, datos["grupo_id"], datos["unidades"])
    return una(conn, moneda_id)


def cambiar_imagen(conn, moneda_id: int, datos: bytes, carpeta: Path, otra: bool = False) -> dict:
    """Cambia la foto principal (la que se ve en la colección) o la de la otra cara."""
    una(conn, moneda_id)
    try:
        nombre = imagenes.guardar(datos, carpeta)
    except OSError as e:
        raise ValueError("La imagen no se puede leer") from e
    with conn:
        conn.execute(f"UPDATE monedas SET {'imagen_otra' if otra else 'imagen'} = ? WHERE id = ?", (nombre, moneda_id))
    return una(conn, moneda_id)


def quitar_otra_cara(conn, moneda_id: int) -> dict:
    una(conn, moneda_id)
    with conn:
        conn.execute("UPDATE monedas SET imagen_otra = NULL WHERE id = ?", (moneda_id,))
    return una(conn, moneda_id)


def intercambiar_caras(conn, moneda_id: int) -> dict:
    """La otra cara pasa a ser la principal y al revés."""
    if not una(conn, moneda_id)["imagen_otra"]:
        raise ValueError("Esta moneda no tiene foto de la otra cara")
    with conn:
        conn.execute("UPDATE monedas SET imagen = imagen_otra, imagen_otra = imagen WHERE id = ?", (moneda_id,))
    return una(conn, moneda_id)


def borrar(conn, moneda_id: int) -> None:
    una(conn, moneda_id)
    with conn:
        conn.execute("DELETE FROM monedas WHERE id = ?", (moneda_id,))


# ---------------------------------------------------------------- grupos, países y categorías


def _pais_id(conn, pais_id: int | None, pais_nombre: str | None, continente: str | None) -> int:
    if pais_id is not None:
        if not conn.execute("SELECT 1 FROM paises WHERE id = ?", (pais_id,)).fetchone():
            raise LookupError("Ese país no existe")
        return pais_id
    nombre = (pais_nombre or "").strip()
    if not nombre:
        raise ValueError("Indica el país")
    for fila in conn.execute("SELECT id, nombre FROM paises"):
        if normalizar(fila["nombre"]) == normalizar(nombre):
            return fila["id"]
    if continente not in CONTINENTES:
        raise ValueError(f"Para un país nuevo indica el continente: {', '.join(CONTINENTES)}")
    return conn.execute("INSERT INTO paises (nombre, continente) VALUES (?, ?)", (nombre, continente)).lastrowid


def crear_grupo(conn, categoria_id: int, nombre: str, pais_id: int | None = None, pais_nombre: str | None = None,
                continente: str | None = None, bandera: str | None = None) -> dict:
    if not conn.execute("SELECT 1 FROM categorias WHERE id = ?", (categoria_id,)).fetchone():
        raise LookupError("Esa categoría no existe")
    with conn:
        pid = _pais_id(conn, pais_id, pais_nombre or nombre, continente)
        orden = conn.execute("SELECT COALESCE(MAX(orden), -1) + 1 FROM grupos WHERE categoria_id = ?",
                             (categoria_id,)).fetchone()[0]
        gid = conn.execute("INSERT INTO grupos (categoria_id, nombre, pais_id, bandera, orden) VALUES (?, ?, ?, ?, ?)",
                           (categoria_id, nombre.strip(), pid, bandera, orden)).lastrowid
    return dict(conn.execute("SELECT * FROM grupos WHERE id = ?", (gid,)).fetchone())


def actualizar_grupo(conn, grupo_id: int, nombre: str, pais_id: int) -> dict:
    _grupo(conn, grupo_id)
    with conn:
        conn.execute("UPDATE grupos SET nombre = ?, pais_id = ? WHERE id = ?",
                     (nombre.strip(), _pais_id(conn, pais_id, None, None), grupo_id))
    return dict(conn.execute("SELECT * FROM grupos WHERE id = ?", (grupo_id,)).fetchone())


def cambiar_etiqueta_grupo(conn, grupo_id: int, pais: str | None, bandera: str | None) -> dict:
    """Texto del país y nombre de la bandera (de la carpeta del generador de etiquetas). Vacío: se deduce."""
    _grupo(conn, grupo_id)
    with conn:
        conn.execute("UPDATE grupos SET etiqueta_pais = ?, etiqueta_bandera = ? WHERE id = ?",
                     ((pais or "").strip() or None, etiquetas.normalizar(bandera) or None, grupo_id))
    return dict(conn.execute("SELECT * FROM grupos WHERE id = ?", (grupo_id,)).fetchone())


def cambiar_bandera(conn, grupo_id: int, datos: bytes, carpeta: Path) -> dict:
    _grupo(conn, grupo_id)
    try:
        nombre = imagenes.guardar(datos, carpeta)
    except OSError as e:
        raise ValueError("La imagen no se puede leer") from e
    with conn:
        conn.execute("UPDATE grupos SET bandera = ? WHERE id = ?", (nombre, grupo_id))
    return dict(conn.execute("SELECT * FROM grupos WHERE id = ?", (grupo_id,)).fetchone())


def actualizar_pais(conn, pais_id: int, nombre: str, continente: str | None) -> dict:
    if continente is not None and continente not in CONTINENTES:
        raise ValueError(f"Continente no válido: {', '.join(CONTINENTES)}")
    if not conn.execute("SELECT 1 FROM paises WHERE id = ?", (pais_id,)).fetchone():
        raise LookupError("Ese país no existe")
    for fila in conn.execute("SELECT id, nombre FROM paises WHERE id != ?", (pais_id,)):
        if normalizar(fila["nombre"]) == normalizar(nombre):
            raise ValueError(f"Ya hay un país que se llama {fila['nombre']}: para juntarlos, mueve sus entradas a ese país")
    with conn:
        conn.execute("UPDATE paises SET nombre = ?, continente = ? WHERE id = ?", (nombre.strip(), continente, pais_id))
    return dict(conn.execute("SELECT * FROM paises WHERE id = ?", (pais_id,)).fetchone())


def crear_categoria(conn, nombre: str) -> dict:
    with conn:
        orden = conn.execute("SELECT COALESCE(MAX(orden), -1) + 1 FROM categorias").fetchone()[0]
        cid = conn.execute("INSERT INTO categorias (nombre, orden) VALUES (?, ?)", (nombre.strip(), orden)).lastrowid
    return dict(conn.execute("SELECT * FROM categorias WHERE id = ?", (cid,)).fetchone())
