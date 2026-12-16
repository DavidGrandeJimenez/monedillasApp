import base64
import io
import time

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from api import acceso
from monedas import db, excel, numista
from monedas.importar_excel import guardar

CONTRASENA = "una contraseña larga"


def png_base64(color="red") -> str:
    datos = io.BytesIO()
    Image.new("RGB", (30, 30), color).save(datos, "PNG")
    return base64.b64encode(datos.getvalue()).decode()


@pytest.fixture
def anonimo(tmp_path, monkeypatch, libro_excel):
    monkeypatch.setattr(acceso.Config, "desarrollo", False)
    monkeypatch.setattr(acceso.Config, "api_key", "secreta")
    monkeypatch.setattr(acceso.Config, "hash_contrasena", acceso.hash_de(CONTRASENA))
    monkeypatch.setattr(acceso.Config, "token_secret", "secreto-de-prueba")
    monkeypatch.setattr(acceso, "_fallos", acceso.defaultdict(acceso.deque))
    monkeypatch.setenv("MONEDAS_DB", str(tmp_path / "api.db"))
    monkeypatch.setenv("MONEDAS_IMAGENES", str(tmp_path / "imagenes"))
    monkeypatch.setenv("BIBLIOTECA_DB", str(tmp_path / "biblioteca.db"))
    conn = db.conectar()
    guardar(excel.leer(str(libro_excel)), str(libro_excel), conn, db.carpeta_imagenes())
    conn.close()
    import api.main as m
    with TestClient(m.app) as tc:
        yield tc


@pytest.fixture
def cliente(anonimo):
    anonimo.headers["X-Api-Key"] = "secreta"
    return anonimo


@pytest.fixture
def con_sesion(cliente):
    token = cliente.post("/api/sesion", json={"contrasena": CONTRASENA}).json()["token"]
    cliente.headers["Authorization"] = f"Bearer {token}"
    return cliente


def ids(respuesta) -> list[str]:
    return [m["titulo"] for m in respuesta.json()["monedas"]]


# ---------------------------------------------------------------- seguridad


def test_salud_sin_clave(anonimo):
    assert anonimo.get("/api/salud").json() == {"ok": True}


def test_leer_sin_clave(anonimo):
    assert anonimo.get("/api/monedas").status_code == 401
    assert anonimo.get("/api/monedas", headers={"X-Api-Key": "otra"}).status_code == 401


def test_sin_configuracion_responde_503(cliente, monkeypatch):
    monkeypatch.setattr(acceso.Config, "token_secret", "")
    r = cliente.get("/api/monedas")
    assert r.status_code == 503 and "TOKEN_SECRET" in r.json()["detail"]


def test_escribir_sin_sesion(cliente):
    assert cliente.delete("/api/monedas/1").status_code == 401
    assert cliente.get("/api/numista/tipo", params={"ref": "1"}).status_code == 401
    assert cliente.get("/api/sesion").json() == {"activa": False}


def test_contrasena_y_limite_de_intentos(cliente):
    for _ in range(acceso.MAX_FALLOS):
        assert cliente.post("/api/sesion", json={"contrasena": "mala"}).status_code == 401
    r = cliente.post("/api/sesion", json={"contrasena": CONTRASENA})
    assert r.status_code == 429  # bloqueada aunque ahora acierte
    # desde otra IP sí puede
    r = cliente.post("/api/sesion", json={"contrasena": CONTRASENA}, headers={"X-Cliente-Ip": "10.0.0.2"})
    assert r.status_code == 200


def test_sesion_valida(con_sesion):
    assert con_sesion.get("/api/sesion").json() == {"activa": True}


def test_token_caducado_o_manipulado(monkeypatch):
    monkeypatch.setattr(acceso.Config, "token_secret", "s")
    token, caduca = acceso.crear_token()
    assert acceso.token_valido(token)
    assert not acceso.token_valido(token, ahora=caduca + 1)
    assert not acceso.token_valido(f"{caduca + 999}.{token.split('.')[1]}")
    monkeypatch.setattr(acceso.Config, "token_secret", "otro")
    assert not acceso.token_valido(token)


def test_hash_de_contrasena():
    guardado = acceso.hash_de("abc12345")
    assert acceso.contrasena_correcta("abc12345", guardado)
    assert not acceso.contrasena_correcta("abc1234", guardado)
    assert "$" not in guardado


# ---------------------------------------------------------------- lectura


def test_listar_filtrar_y_ordenar(cliente):
    r = cliente.get("/api/monedas")
    assert r.json()["total"] == 3 and r.json()["unidades"] == 4
    assert ids(cliente.get("/api/monedas", params={"ceca": "Stuttgart"})) == ["1 Mark (1950 F y 1984 J)"]
    assert ids(cliente.get("/api/monedas", params={"q": "victor 1921"})) == ["Victor Emmanuel III: 5 Centesimi (1921)"]
    assert ids(cliente.get("/api/monedas", params={"monarca": "Víctor Manuel III"})) == [
        "Victor Emmanuel III: 5 Centesimi (1921)"]
    assert len(ids(cliente.get("/api/monedas", params={"anio_desde": 1960}))) == 2
    assert ids(cliente.get("/api/monedas", params={"replicas": False})) == [
        "1 Mark (1950 F y 1984 J)", "10 pfennig G (1966)"]
    assert ids(cliente.get("/api/monedas", params={"orden": "anio"}))[0] == "Victor Emmanuel III: 5 Centesimi (1921)"
    assert cliente.get("/api/monedas", params={"orden": "raro"}).status_code == 422


def test_ejemplar_debe_cumplir_todos_los_filtros_a_la_vez(cliente):
    # El marco tiene 1950 F y 1984 J: no hay un ejemplar de Stuttgart posterior a 1960
    assert ids(cliente.get("/api/monedas", params={"ceca": "Stuttgart", "anio_desde": 1960})) == []


def test_ficha_catalogos_y_estadisticas(cliente):
    primera = cliente.get("/api/monedas").json()["monedas"][0]
    ficha = cliente.get(f"/api/monedas/{primera['id']}").json()
    assert ficha["pais"] == {"id": ficha["pais"]["id"], "nombre": "Alemania", "continente": "Europa"}
    assert cliente.get("/api/monedas/9999").status_code == 404

    cat = cliente.get("/api/catalogos").json()
    assert [p["nombre"] for p in cat["paises"]] == ["Alemania", "Italia"]
    assert cat["cecas"] == [{"nombre": "Hamburg", "letra": "J", "unidades": 1},
                            {"nombre": "Karlsruhe", "letra": "G", "unidades": 1},
                            {"nombre": "Stuttgart", "letra": "F", "unidades": 1}]
    assert cat["anios"] == {"min": 1921, "max": 1984}

    est = cliente.get("/api/estadisticas").json()
    assert est["totales"]["monedas"] == 3 and est["totales"]["unidades"] == 4 and est["totales"]["paises"] == 2
    assert [(s["nombre"], s["unidades"]) for s in est["por_siglo"]] == [("s. XX", 4)]
    assert est["mas_antigua"]["anio"] == 1921
    assert est["por_pais"][0] == {"clave": "Alemania", "nombre": "Alemania", "monedas": 2, "unidades": 3}


def test_imagenes(cliente):
    nombre = cliente.get("/api/monedas").json()["monedas"][0]["imagen"]
    r = cliente.get(f"/api/imagenes/{nombre}-m.webp")
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp"
    assert "immutable" in r.headers["cache-control"]
    assert cliente.get("/api/imagenes/..%2F..%2Fapi.db").status_code == 404
    assert cliente.get("/api/imagenes/0123456789abcdef0123.webp").status_code == 404


# ---------------------------------------------------------------- escritura


def test_crear_editar_y_borrar(con_sesion):
    grupos = con_sesion.get("/api/catalogos").json()["grupos"]
    italia = next(g for g in grupos if g["nombre"] == "Reino de Italia")
    alemania = next(g for g in grupos if g["nombre"] == "Alemania Occidental")

    r = con_sesion.post("/api/monedas", json={
        "grupo_id": italia["id"], "titulo": "10 Lire (1930)", "unidades": [{"anio": 1930}, {"anio": 1880}],
        "imagen": {"datos_base64": png_base64()}})
    assert r.status_code == 201, r.text
    nueva = r.json()
    assert [(u["anio"], u["monarca"]) for u in nueva["unidades"]] == [(1880, "Humberto I"), (1930, "Víctor Manuel III")]
    assert nueva["imagen"]

    r = con_sesion.put(f"/api/monedas/{nueva['id']}", json={
        "grupo_id": alemania["id"], "titulo": "1 Mark", "descripcion": "Cambiada",
        "unidades": [{"anio": 1990, "ceca": "j"}]})
    assert r.status_code == 200
    assert r.json()["unidades"] == [{"id": r.json()["unidades"][0]["id"], "anio": 1990, "ceca": "J",
                                     "ceca_nombre": "Hamburg", "monarca": None}]
    assert r.json()["pais"]["nombre"] == "Alemania"

    assert con_sesion.put(f"/api/monedas/{nueva['id']}", json={
        "grupo_id": alemania["id"], "titulo": "x", "unidades": []}).status_code == 422
    assert con_sesion.delete(f"/api/monedas/{nueva['id']}").status_code == 204
    assert con_sesion.get(f"/api/monedas/{nueva['id']}").status_code == 404


def test_imagen_no_valida(con_sesion):
    mid = con_sesion.get("/api/monedas").json()["monedas"][0]["id"]
    assert con_sesion.put(f"/api/monedas/{mid}/imagen", json={"datos_base64": "bm8gZXMgdW5hIGltYWdlbg=="}).status_code == 409
    assert con_sesion.put(f"/api/monedas/{mid}/imagen", json={"url": "https://ejemplo.com/a.jpg"}).status_code == 409
    assert con_sesion.put(f"/api/monedas/{mid}/imagen", json={}).status_code == 422


def test_grupo_y_pais_nuevos(con_sesion):
    categoria = con_sesion.get("/api/catalogos").json()["categorias"][0]["id"]
    r = con_sesion.post("/api/grupos", json={"categoria_id": categoria, "nombre": "Marruecos"})
    assert r.status_code == 409 and "continente" in r.json()["detail"]
    r = con_sesion.post("/api/grupos", json={"categoria_id": categoria, "nombre": "Marruecos", "continente": "África"})
    assert r.status_code == 201
    paises = con_sesion.get("/api/catalogos").json()["paises"]
    assert {"nombre": "Marruecos", "continente": "África"}.items() <= next(
        p for p in paises if p["nombre"] == "Marruecos").items()
    # Un grupo de un país que ya existe no lo duplica
    r = con_sesion.post("/api/grupos", json={"categoria_id": categoria, "nombre": "RFA", "pais_nombre": "alemania"})
    assert r.json()["pais_id"] == next(p["id"] for p in paises if p["nombre"] == "Alemania")


def test_mover_entrada_de_pais_y_renombrar_pais(con_sesion):
    cat = con_sesion.get("/api/catalogos").json()
    pais = {p["nombre"]: p for p in cat["paises"]}
    italia = next(g for g in cat["grupos"] if g["pais_id"] == pais["Italia"]["id"])
    r = con_sesion.put(f"/api/grupos/{italia['id']}", json={"nombre": "Prusia", "pais_id": pais["Alemania"]["id"]})
    assert r.status_code == 200 and r.json()["pais_id"] == pais["Alemania"]["id"]
    # Un nombre de país que ya existe no se repite
    r = con_sesion.put(f"/api/paises/{pais['Italia']['id']}", json={"nombre": "alemania", "continente": "Europa"})
    assert r.status_code == 409
    r = con_sesion.put(f"/api/paises/{pais['Alemania']['id']}", json={"nombre": "Deutschland", "continente": "Europa"})
    assert r.json()["nombre"] == "Deutschland"


# ---------------------------------------------------------------- Numista

TIPO = {
    "id": 300, "url": "https://es.numista.com/catalogue/pieces300.html", "title": "1 Mark", "category": "coin",
    "issuer": {"code": "allemagne", "name": "Alemania"}, "min_year": 1950, "max_year": 2001,
    "ruler": [{"id": 1, "name": "República Federal"}],
    "obverse": {"picture": "https://es.numista.com/catalogue/photos/a.jpg", "thumbnail": "https://es.numista.com/t/a.jpg",
                "description": "Águila"},
    "reverse": {"picture": "https://es.numista.com/catalogue/photos/b.jpg"},
}


@pytest.fixture
def numista_falso(monkeypatch):
    llamadas = []

    def responder(peticion: httpx.Request):
        llamadas.append(peticion)
        if peticion.url.path.endswith("/types/300"):
            return httpx.Response(200, json=TIPO)
        if peticion.url.path.endswith("/types"):
            return httpx.Response(200, json={"count": 1, "types": [TIPO | {"obverse_thumbnail": "x"}]})
        if "photos" in peticion.url.path:
            datos = io.BytesIO()
            Image.new("RGB", (20, 20), "gold").save(datos, "JPEG")
            return httpx.Response(200, content=datos.getvalue())
        return httpx.Response(404)

    clase_real = httpx.Client
    monkeypatch.setattr(numista.httpx, "Client", lambda **kw: clase_real(transport=httpx.MockTransport(responder)))
    monkeypatch.setenv("NUMISTA_API_KEY", "clave-numista")
    return llamadas


def test_numista_tipo_desde_la_url_y_cache(con_sesion, numista_falso):
    url = "https://es.numista.com/catalogue/pieces300.html"
    r = con_sesion.get("/api/numista/tipo", params={"ref": url})
    assert r.status_code == 200, r.text
    tipo = r.json()
    assert tipo["titulo"] == "1 Mark" and tipo["emisor"] == "Alemania" and tipo["anverso"]["descripcion"] == "Águila"
    assert tipo["propuesta"]["grupo_id"] is not None
    assert numista_falso[0].headers["Numista-API-Key"] == "clave-numista"
    con_sesion.get("/api/numista/tipo", params={"ref": "300"})
    assert len(numista_falso) == 1  # la segunda vez sale de la caché

    r = con_sesion.get("/api/numista/buscar", params={"q": "mark"})
    assert r.json()["resultados"][0]["numista_id"] == 300


def test_alta_con_imagen_de_numista(con_sesion, numista_falso):
    grupo = con_sesion.get("/api/catalogos").json()["grupos"][0]["id"]
    r = con_sesion.post("/api/monedas", json={
        "grupo_id": grupo, "titulo": "1 Mark", "numista_id": 300, "unidades": [{"anio": 1970, "ceca": "D"}],
        "imagen": {"url": TIPO["obverse"]["picture"]}})
    assert r.status_code == 201 and r.json()["imagen"]


def test_numista_sin_clave_o_enlace_raro(con_sesion, monkeypatch):
    monkeypatch.delenv("NUMISTA_API_KEY", raising=False)
    assert con_sesion.get("/api/numista/tipo", params={"ref": "300"}).status_code == 502
    assert con_sesion.get("/api/numista/tipo", params={"ref": "https://google.com"}).status_code == 409


def test_comprobar_numista_desde_la_consola(anonimo, numista_falso, capsys):
    assert numista._comprobar(["https://es.numista.com/catalogue/pieces300.html", "mark"]) == 0
    salida = capsys.readouterr().out
    assert "1 Mark" in salida and "Todo en orden." in salida


def test_propuesta_sin_las_fechas_del_emisor(anonimo):
    conn = db.conectar()
    alemania = conn.execute("SELECT id FROM paises WHERE nombre = 'Alemania'").fetchone()["id"]
    assert numista._propuesta(conn, "Alemania (1871-1948)")["pais_id"] == alemania
    assert numista._propuesta(conn, "Alemania")["pais_id"] == alemania


def test_foto_de_numista_servida_por_la_api(cliente, numista_falso):
    r = cliente.get("/api/numista/foto", params={"url": "https://en.numista.com/catalogue/photos/a-180.jpg"})
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.content[:3] == b"\xff\xd8\xff"
    # Solo de Numista: la Raspberry no sirve para pedir cualquier dirección
    assert cliente.get("/api/numista/foto", params={"url": "https://example.com/a.jpg"}).status_code == 409
    assert cliente.get("/api/numista/foto", params={"url": "http://en.numista.com/a.jpg"}).status_code == 409


def test_error_de_numista_queda_en_el_registro(con_sesion, monkeypatch, caplog):
    def falla(url, cliente=None):
        raise numista.ErrorNumista("Numista no deja descargar esta foto desde la Raspberry (403)")
    monkeypatch.setattr(numista, "descargar_imagen", falla)
    grupo = con_sesion.get("/api/catalogos").json()["grupos"][0]["id"]
    r = con_sesion.post("/api/monedas", json={"grupo_id": grupo, "titulo": "x", "unidades": [{"anio": 1970}],
                                              "imagen": {"url": "https://en.numista.com/a.jpg"}})
    assert r.status_code == 502 and "403" in r.json()["detail"]
    assert "Numista no deja descargar" in caplog.text


def test_etiqueta_del_grupo(cliente):
    grupo = cliente.get("/api/monedas").json()["monedas"][0]["grupo"]
    assert grupo["etiqueta_pais"] is None and grupo["etiqueta_bandera"] is None
    ruta = f"/api/grupos/{grupo['id']}/etiqueta"
    assert cliente.put(ruta, json={"pais": "X"}).status_code == 401
    token = cliente.post("/api/sesion", json={"contrasena": CONTRASENA}).json()["token"]
    cliente.headers["Authorization"] = f"Bearer {token}"
    con_sesion = cliente
    r = con_sesion.put(ruta, json={"pais": " Alemania|Occidental ", "bandera": "rfa"})
    assert r.status_code == 200
    assert {"etiqueta_pais": "Alemania|Occidental", "etiqueta_bandera": "rfa"}.items() <= r.json().items()
    moneda = next(m for m in con_sesion.get("/api/monedas").json()["monedas"] if m["grupo"]["id"] == grupo["id"])
    assert moneda["grupo"]["etiqueta_pais"] == "Alemania|Occidental"
    catalogo = next(g for g in con_sesion.get("/api/catalogos").json()["grupos"] if g["id"] == grupo["id"])
    assert catalogo["etiqueta_bandera"] == "rfa"
    r = con_sesion.put(ruta, json={"pais": "  ", "bandera": None})
    assert r.json()["etiqueta_pais"] is None and r.json()["etiqueta_bandera"] is None
    assert con_sesion.put("/api/grupos/9999/etiqueta", json={}).status_code == 404


def test_migracion_anade_etiquetas(tmp_path):
    import sqlite3
    ruta = tmp_path / "vieja.db"
    vieja = sqlite3.connect(ruta)
    for numero, sql in enumerate(db.MIGRACIONES[:2], start=1):
        vieja.executescript(f"BEGIN; {sql}; PRAGMA user_version = {numero}; COMMIT;")
    vieja.close()
    conn = db.conectar(ruta)
    columnas = {f["name"] for f in conn.execute("PRAGMA table_info(grupos)")}
    assert {"etiqueta_pais", "etiqueta_bandera"} <= columnas
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRACIONES)
    conn.close()
