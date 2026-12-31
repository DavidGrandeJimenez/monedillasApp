import base64
import json
from datetime import date

import httpx
import pytest

from biblioteca import db as bdb
from biblioteca import externo, igdb
from tests.test_api import anonimo, cliente, con_sesion, png_base64  # noqa: F401 (fixtures)

LIBRO = {
    "tipo": "libro", "titulo": "  El   nombre de la rosa ", "autor": "Umberto Eco", "anio": 1980, "paginas": 512,
    "estado": "terminado", "fecha": "2019-08", "generos": ["Novela histórica", "Misterio", "misterio", " "],
    "etiquetas": ["Verano"],
}


def test_leer_es_publico_y_escribir_exige_sesion(cliente):
    assert cliente.get("/api/biblioteca/obras").json() == {"total": 0, "obras": []}
    assert cliente.post("/api/biblioteca/obras", json=LIBRO).status_code == 401
    del cliente.headers["X-Api-Key"]
    assert cliente.get("/api/biblioteca/obras").status_code == 401


def test_alta_cambio_y_borrado(con_sesion):
    r = con_sesion.post("/api/biblioteca/obras", json=LIBRO | {"portada": {"datos_base64": png_base64("blue")}})
    assert r.status_code == 201, r.text
    obra = r.json()
    assert obra["titulo"] == "El nombre de la rosa"
    assert obra["generos"] == ["Novela histórica", "Misterio"] and obra["etiquetas"] == ["Verano"]
    assert obra["portada"] and con_sesion.get(f"/api/imagenes/{obra['portada']}-m.webp").status_code == 200

    cambio = LIBRO | {"estado": "abandonado", "generos": [], "notas": "Me aburrió el latín"}
    obra2 = con_sesion.put(f"/api/biblioteca/obras/{obra['id']}", json=cambio).json()
    assert obra2["estado"] == "abandonado" and obra2["generos"] == [] and obra2["portada"] == obra["portada"]
    obra3 = con_sesion.put(f"/api/biblioteca/obras/{obra['id']}", json=cambio | {"quitar_portada": True}).json()
    assert obra3["portada"] is None

    assert con_sesion.delete(f"/api/biblioteca/obras/{obra['id']}").status_code == 204
    assert con_sesion.get(f"/api/biblioteca/obras/{obra['id']}").status_code == 404
    # Las monedas siguen ahí: es otra base de datos
    assert con_sesion.get("/api/monedas").json()["total"] > 0


@pytest.mark.parametrize("cambio", [
    {"tipo": "comic"}, {"titulo": "   "}, {"estado": "visto"}, {"fecha": "agosto"}, {"fecha": "2019-13"},
    {"enlace": "javascript:alert(1)"}, {"portada": {"url": "https://example.com/x.jpg"}},
])
def test_datos_no_validos(con_sesion, cambio):
    assert con_sesion.post("/api/biblioteca/obras", json=LIBRO | cambio).status_code in (409, 422)


SITIO = {"nombre": "  Casa   Lucio ", "categoria": " Restaurante ", "zona": " La  Latina ", "direccion": "Cava Baja, 35, Madrid",
         "url": "https://www.casalucio.es", "observaciones": "Huevos rotos"}


def test_sitios_alta_cambio_y_borrado(con_sesion):
    assert con_sesion.get("/api/biblioteca/sitios").json() == {"total": 0, "sitios": []}
    r = con_sesion.post("/api/biblioteca/sitios", json=SITIO)
    assert r.status_code == 201, r.text
    sitio = r.json()
    assert sitio["nombre"] == "Casa Lucio" and sitio["categoria"] == "Restaurante" and sitio["zona"] == "La Latina"

    # Solo nombre y categoría son obligatorios
    otro = con_sesion.post("/api/biblioteca/sitios", json={"nombre": "Mirador", "categoria": "Paseo"}).json()
    assert otro["zona"] == "" and otro["direccion"] == "" and otro["url"] is None and otro["observaciones"] == ""

    cambio = con_sesion.put(f"/api/biblioteca/sitios/{sitio['id']}", json=SITIO | {"url": ""}).json()
    assert cambio["url"] is None
    assert con_sesion.get("/api/biblioteca/sitios").json()["total"] == 2
    # Los sitios no son obras
    assert con_sesion.get("/api/biblioteca/obras").json()["total"] == 0

    assert con_sesion.delete(f"/api/biblioteca/sitios/{sitio['id']}").status_code == 204
    assert con_sesion.delete(f"/api/biblioteca/sitios/{sitio['id']}").status_code == 404
    assert con_sesion.put(f"/api/biblioteca/sitios/{sitio['id']}", json=SITIO).status_code == 404


def test_sitios_exigen_sesion(cliente):
    assert cliente.get("/api/biblioteca/sitios").status_code == 200
    assert cliente.post("/api/biblioteca/sitios", json=SITIO).status_code == 401


@pytest.mark.parametrize("cambio", [
    {"nombre": "   "}, {"categoria": "  "}, {"categoria": None}, {"url": "javascript:alert(1)"},
])
def test_sitios_no_validos(con_sesion, cambio):
    assert con_sesion.post("/api/biblioteca/sitios", json=SITIO | cambio).status_code in (409, 422)


@pytest.fixture
def fuentes(monkeypatch):
    """Open Library, AniList, TMDB, IGDB y Twitch de mentira: guarda cada petición (URL y cabeceras)."""
    class Llamadas(list):
        pass

    llamadas, tokens = Llamadas(), []
    token_valido = ["token-1"]
    png = base64.b64decode(png_base64("yellow"))

    def responder(peticion: httpx.Request):
        llamadas.append(peticion)
        host, ruta = peticion.url.host, peticion.url.path
        if host in ("covers.openlibrary.org", "image.tmdb.org", "images.igdb.com", "s4.anilist.co"):
            return httpx.Response(200, content=png)
        if host == "openlibrary.org" and ruta == "/search.json":
            return httpx.Response(200, json={"docs": [
                {"key": "/works/OL1W", "title": "Dune", "author_name": ["Frank Herbert"], "first_publish_year": 1965,
                 "cover_i": 42, "number_of_pages_median": 600},
                {"title": "Sin clave"},
            ]})
        if host == "openlibrary.org" and ruta == "/works/OL1W.json":
            return httpx.Response(200, json={"description": {"value": "Arena.\n----------\nFuente: x"},
                                             "subjects": ["Ciencia ficción", 7], "covers": [42]})
        if host == "api.themoviedb.org":
            if peticion.headers.get("Authorization") != "Bearer token-tmdb":
                return httpx.Response(401)
            if ruta == "/3/search/movie":
                return httpx.Response(200, json={"results": [
                    {"id": 680, "title": "Pulp Fiction", "original_title": "Pulp Fiction", "release_date": "1994-09-10",
                     "poster_path": "/p.jpg"}]})
            if ruta == "/3/movie/680":
                return httpx.Response(200, json={
                    "title": "Pulp Fiction", "original_title": "Pulp Fiction", "release_date": "1994-09-10",
                    "overview": "Dos sicarios.", "genres": [{"name": "Crimen"}], "poster_path": "/p.jpg",
                    "credits": {"crew": [{"job": "Director", "name": "Quentin Tarantino"}, {"job": "Writer", "name": "X"}]}})
            if ruta == "/3/tv/1920":
                return httpx.Response(200, json={
                    "name": "Twin Peaks", "original_name": "Twin Peaks", "first_air_date": "1990-04-08",
                    "number_of_seasons": 2, "created_by": [{"name": "David Lynch"}, {"name": "Mark Frost"}],
                    "genres": [{"name": "Misterio"}], "overview": "", "poster_path": None})
        if host == "graphql.anilist.co":
            variables = json.loads(peticion.content)["variables"]
            if variables == {"id": 87216}:
                return httpx.Response(200, json={"data": {"Media": {
                    "id": 87216, "genres": ["Action", "Rakugo"], "siteUrl": "https://anilist.co/manga/87216",
                    "description": "Tanjirou &amp; Nezuko.<br><br>\n~!Muere.!~<i>Fin</i><br>\n(Source: VIZ)<br><i>Note: x</i>",
                    "coverImage": {"extraLarge": "https://s4.anilist.co/file/g.png"}}}})
            if "id" in variables:
                return httpx.Response(404, json={"data": {"Media": None}})
            if variables["q"] == "cerrado":
                return httpx.Response(403)
            return httpx.Response(200, json={"data": {"Page": {"media": [
                {"id": 87216, "title": {"romaji": "Kimetsu no Yaiba", "english": "Demon Slayer"},
                 "synonyms": ["KnY", "Guardianes de la Noche"], "startDate": {"year": 2016},
                 "coverImage": {"large": "https://s4.anilist.co/file/m.png"},
                 "staff": {"edges": [{"role": "Story & Art", "node": {"name": {"full": "Koyoharu Gotouge"}}},
                                     {"role": "Assistant", "node": {"name": {"full": "X"}}},
                                     {"role": "Art Assistant", "node": {"name": {"full": "Y"}}}]}},
                {"id": 2, "title": {"romaji": None, "english": None}, "synonyms": []}]}}})
        if host == "id.twitch.tv":
            tokens.append(peticion.url.params.get("client_id"))
            if peticion.url.params.get("client_secret") != "secreto-igdb":
                return httpx.Response(400, json={"message": "invalid client secret"})
            return httpx.Response(200, json={"access_token": f"token-{len(tokens)}", "expires_in": 5000000})
        if host == "api.igdb.com":
            if peticion.headers.get("Client-ID") != "id-igdb" or peticion.headers.get("Authorization") != f"Bearer {token_valido[0]}":
                return httpx.Response(401)
            consulta = peticion.content.decode()
            if consulta.startswith('search "zelda'):
                return httpx.Response(200, json=[
                    {"id": 7346, "name": "The Legend of Zelda: Breath of the Wild", "first_release_date": 1488499200,
                     "cover": {"image_id": "co3p2d"}, "platforms": [{"name": "Nintendo Switch"}, {"name": "Wii U"}]}])
            if "where id = 7346;" in consulta:
                return httpx.Response(200, json=[{
                    "id": 7346, "name": "The Legend of Zelda: Breath of the Wild", "first_release_date": 1488499200,
                    "summary": "Link wakes up.", "url": "https://www.igdb.com/games/the-legend-of-zelda-breath-of-the-wild",
                    "cover": {"image_id": "co3p2d"}, "genres": [{"name": "Adventure"}, {"name": "Open World"}],
                    "platforms": [{"name": "Nintendo Switch"}],
                    "involved_companies": [{"developer": True, "company": {"name": "Nintendo EPD"}},
                                           {"developer": False, "company": {"name": "Nintendo"}}]}])
            if "where id = 1;" in consulta:
                return httpx.Response(200, json=[])
        return httpx.Response(404)

    clase_real = httpx.Client
    monkeypatch.setattr(externo.httpx, "Client",
                        lambda **kw: clase_real(transport=httpx.MockTransport(responder), **kw))
    monkeypatch.setenv("TMDB_TOKEN", "token-tmdb")
    monkeypatch.setenv("IGDB_CLIENT_ID", "id-igdb")
    monkeypatch.setenv("IGDB_CLIENT_SECRET", "secreto-igdb")
    monkeypatch.setattr(igdb, "_token", {"valor": None, "caduca": 0.0})
    llamadas.tokens, llamadas.token_valido = tokens, token_valido
    return llamadas


def buscar(cliente, tipo, q):
    r = cliente.get("/api/biblioteca/buscar", params={"tipo": tipo, "q": q})
    assert r.status_code == 200, r.text
    return r.json()["resultados"]


def detalle(cliente, tipo, ref):
    r = cliente.get("/api/biblioteca/detalle", params={"tipo": tipo, "ref": ref})
    assert r.status_code == 200, r.text
    return r.json()


def test_libros_en_open_library_con_cache(con_sesion, fuentes):
    [dune] = buscar(con_sesion, "libro", "dune")
    assert dune["autor"] == "Frank Herbert" and dune["portada"] == "https://covers.openlibrary.org/b/id/42-L.jpg"
    buscar(con_sesion, "libro", "dune")
    assert len(fuentes) == 1

    ficha = detalle(con_sesion, "libro", dune["ref"])
    assert ficha["descripcion"] == "Arena." and ficha["temas"] == ["Ciencia ficción"]
    assert con_sesion.get("/api/biblioteca/detalle", params={"tipo": "libro", "ref": "../x"}).status_code == 409

    obra = con_sesion.post("/api/biblioteca/obras", json=LIBRO | {"portada": {"url": dune["portada"]}}).json()
    assert obra["portada"]


def test_mangas_en_anilist_con_el_titulo_en_espanol(con_sesion, fuentes):
    [manga] = buscar(con_sesion, "manga", "guardianes de la noche")
    assert manga == {"ref": "87216", "titulo": "Guardianes de la Noche", "titulo_original": "Kimetsu no Yaiba",
                     "autor": "Koyoharu Gotouge", "anio": 2016, "miniatura": "https://s4.anilist.co/file/m.png"}
    assert buscar(con_sesion, "manga", "kimetsu")[0]["titulo"] == "Demon Slayer"
    ficha = detalle(con_sesion, "manga", "87216")
    assert ficha["descripcion"] == "Tanjirou & Nezuko.\n\nFin"
    assert ficha["generos"] == ["Acción", "Rakugo"] and ficha["etiquetas"] == ["Manga"]
    n = len(fuentes)
    detalle(con_sesion, "manga", "87216")
    assert len(fuentes) == n  # de la caché

    for ref, estado in (("9", 404), ("x", 409)):
        assert con_sesion.get("/api/biblioteca/detalle", params={"tipo": "manga", "ref": ref}).status_code == estado
    r = con_sesion.get("/api/biblioteca/buscar", params={"tipo": "manga", "q": "cerrado"})
    assert r.status_code == 502 and "AniList no admite" in r.json()["detail"]

    # Se guarda como libro; «manga» no es un tipo de obra
    entrada = LIBRO | {"titulo": manga["titulo"], "etiquetas": ficha["etiquetas"], "portada": {"url": ficha["portada"]}}
    assert con_sesion.post("/api/biblioteca/obras", json=entrada).json()["portada"]
    assert con_sesion.post("/api/biblioteca/obras", json=entrada | {"tipo": "manga"}).status_code == 422


def test_peliculas_y_series_en_tmdb(con_sesion, fuentes):
    [pulp] = buscar(con_sesion, "pelicula", "pulp")
    assert pulp == {"ref": "680", "titulo": "Pulp Fiction", "titulo_original": "Pulp Fiction", "anio": 1994,
                    "miniatura": "https://image.tmdb.org/t/p/w185/p.jpg"}
    assert fuentes[-1].url.params["language"] == "es-ES"
    ficha = detalle(con_sesion, "pelicula", "680")
    assert ficha["autor"] == "Quentin Tarantino" and ficha["generos"] == ["Crimen"]
    assert ficha["enlace"] == "https://www.themoviedb.org/movie/680"
    serie = detalle(con_sesion, "serie", "1920")
    assert serie["autor"] == "David Lynch, Mark Frost" and serie["temporadas"] == 2 and serie["portada"] is None
    obra = con_sesion.post("/api/biblioteca/obras", json={"tipo": "pelicula", "titulo": "Pulp Fiction",
                                                          "portada": {"url": ficha["portada"]}})
    assert obra.status_code == 201 and obra.json()["portada"]


def test_videojuegos_en_igdb_con_caratula_y_token_de_twitch(con_sesion, fuentes):
    [zelda] = buscar(con_sesion, "videojuego", "zelda")
    assert zelda["plataforma"] == "Nintendo Switch, Wii U" and zelda["anio"] == 2017
    assert zelda["miniatura"] == "https://images.igdb.com/igdb/image/upload/t_cover_small_2x/co3p2d.jpg"
    ficha = detalle(con_sesion, "videojuego", "7346")
    assert ficha["autor"] == "Nintendo EPD" and ficha["generos"] == ["Aventura", "Open World"]
    assert ficha["portada"] == "https://images.igdb.com/igdb/image/upload/t_cover_big_2x/co3p2d.jpg"
    assert ficha["enlace"] == "https://www.igdb.com/games/the-legend-of-zelda-breath-of-the-wild"
    assert fuentes.tokens == ["id-igdb"]  # un solo token para las dos consultas
    assert con_sesion.get("/api/biblioteca/detalle", params={"tipo": "videojuego", "ref": "1"}).status_code == 404
    obra = con_sesion.post("/api/biblioteca/obras", json={"tipo": "videojuego", "titulo": "Zelda",
                                                          "portada": {"url": ficha["portada"]}})
    assert obra.status_code == 201 and obra.json()["portada"]
    # Ni el secreto ni el token quedan en la caché de la base de datos
    conn = bdb.conectar()
    assert not [c for (c,) in conn.execute("SELECT clave FROM cache") if "secreto" in c or "token-" in c]
    conn.close()


def test_igdb_renueva_el_token_si_lo_rechaza(con_sesion, fuentes):
    buscar(con_sesion, "videojuego", "zelda")
    fuentes.token_valido[0] = "token-2"  # Twitch ha dado por caducado el primero
    assert detalle(con_sesion, "videojuego", "7346")["autor"] == "Nintendo EPD"
    assert len(fuentes.tokens) == 2


def test_sin_claves_lo_dice(con_sesion, fuentes, monkeypatch):
    monkeypatch.delenv("TMDB_TOKEN")
    monkeypatch.delenv("IGDB_CLIENT_ID")
    r = con_sesion.get("/api/biblioteca/buscar", params={"tipo": "serie", "q": "twin"})
    assert r.status_code == 502 and "TMDB_TOKEN" in r.json()["detail"]
    r = con_sesion.get("/api/biblioteca/buscar", params={"tipo": "videojuego", "q": "zelda"})
    assert r.status_code == 502 and "IGDB_CLIENT_ID" in r.json()["detail"]
    monkeypatch.setenv("IGDB_CLIENT_ID", "id-igdb")
    monkeypatch.setenv("IGDB_CLIENT_SECRET", "otro")
    r = con_sesion.get("/api/biblioteca/buscar", params={"tipo": "videojuego", "q": "zelda"})
    assert r.status_code == 502 and "Twitch no acepta" in r.json()["detail"]
    monkeypatch.setenv("TMDB_TOKEN", "otro")
    r = con_sesion.get("/api/biblioteca/buscar", params={"tipo": "serie", "q": "twin"})
    assert r.status_code == 502 and "no acepta la clave" in r.json()["detail"]


def test_buscar_exige_sesion_y_tipo(cliente, con_sesion):
    assert con_sesion.get("/api/biblioteca/buscar", params={"tipo": "comic", "q": "x"}).status_code == 422
    del con_sesion.headers["Authorization"]
    assert cliente.get("/api/biblioteca/buscar", params={"tipo": "libro", "q": "dune"}).status_code == 401


def test_portada_solo_de_las_fuentes(con_sesion):
    r = con_sesion.post("/api/biblioteca/obras", json=LIBRO | {"portada": {"url": "https://images.igdb.com.evil.com/x.jpg"}})
    assert r.status_code == 409


RECETA = {"nombre": "  Tortilla  de patatas ", "ingredientes": "4 huevos\n3 patatas\n", "elaboracion": " Freír y cuajar. ",
          "estado": "cocinada", "fecha": "2025-11-02", "categoria": " Huevos ", "url": "https://example.com/tortilla"}


def test_recetas_alta_cambio_y_borrado(con_sesion):
    assert con_sesion.get("/api/biblioteca/recetas").json() == {"total": 0, "recetas": []}
    r = con_sesion.post("/api/biblioteca/recetas", json=RECETA | {"foto_base64": png_base64("yellow")})
    assert r.status_code == 201, r.text
    receta = r.json()
    assert receta["nombre"] == "Tortilla de patatas" and receta["categoria"] == "Huevos"
    assert receta["ingredientes"] == "4 huevos\n3 patatas" and receta["elaboracion"] == "Freír y cuajar."
    assert receta["fecha"] == "2025-11-02" and receta["observaciones"] == ""
    assert receta["foto"] and con_sesion.get(f"/api/imagenes/{receta['foto']}-m.webp").status_code == 200

    # Sin cocinar no hay fecha, aunque llegue; la foto se queda si no se quita
    cambio = con_sesion.put(f"/api/biblioteca/recetas/{receta['id']}", json=RECETA | {"estado": "pendiente"}).json()
    assert cambio["estado"] == "pendiente" and cambio["fecha"] is None and cambio["foto"] == receta["foto"]
    sin_foto = con_sesion.put(f"/api/biblioteca/recetas/{receta['id']}", json=RECETA | {"quitar_foto": True}).json()
    assert sin_foto["foto"] is None

    # Sin categoría, URL ni observaciones también vale. Las recetas no son obras ni sitios
    minima = {"nombre": "Gazpacho", "ingredientes": "Tomate", "elaboracion": "Triturar", "estado": "pendiente"}
    assert con_sesion.post("/api/biblioteca/recetas", json=minima).status_code == 201
    assert con_sesion.get("/api/biblioteca/recetas").json()["total"] == 2
    assert con_sesion.get("/api/biblioteca/obras").json()["total"] == 0
    assert con_sesion.get("/api/biblioteca/sitios").json()["total"] == 0

    assert con_sesion.delete(f"/api/biblioteca/recetas/{receta['id']}").status_code == 204
    assert con_sesion.get(f"/api/biblioteca/recetas/{receta['id']}").status_code == 404
    assert con_sesion.put(f"/api/biblioteca/recetas/{receta['id']}", json=RECETA).status_code == 404


def test_recetas_exigen_sesion(cliente):
    assert cliente.get("/api/biblioteca/recetas").status_code == 200
    assert cliente.post("/api/biblioteca/recetas", json=RECETA).status_code == 401


@pytest.mark.parametrize("cambio", [
    {"nombre": "  "}, {"ingredientes": " \n "}, {"elaboracion": ""}, {"estado": "quemada"}, {"estado": None},
    {"fecha": "ayer"}, {"url": "ftp://example.com"}, {"foto_base64": "esto no es base64!"},
])
def test_recetas_no_validas(con_sesion, cambio):
    assert con_sesion.post("/api/biblioteca/recetas", json=RECETA | cambio).status_code in (409, 422)


ANOTACION = {"nombre": "  Mi   pareja ", "apartados": [
    {"nombre": "Ideas de regalo", "clase": "regalos", "elementos": [
        {"texto": " Bufanda  verde ", "enlace": "https://example.com/b", "precio": "25 €", "ocasion": "Navidad"},
        {"texto": "Entradas", "hecho_el": "2025-12-25"}]},
    {"nombre": "No le gusta", "clase": "texto", "texto": "El cilantro\n"}]}


def test_anotaciones_alta_cambio_y_borrado(con_sesion):
    r = con_sesion.post("/api/biblioteca/anotaciones", json=ANOTACION)
    assert r.status_code == 201, r.text
    ficha = r.json()
    regalos, gustos = ficha["apartados"]
    assert ficha["nombre"] == "Mi pareja" and gustos["texto"] == "El cilantro"
    assert [e["texto"] for e in regalos["elementos"]] == ["Bufanda verde", "Entradas"]
    assert regalos["elementos"][0]["precio"] == "25 €" and regalos["elementos"][1]["hecho_el"] == "2025-12-25"

    # Apuntar y marcar sin abrir el editor
    ruta = "/api/biblioteca/anotaciones"
    f = con_sesion.post(f"{ruta}/apartados/{regalos['id']}/elementos", json={"texto": "Libro"}).json()
    libro = f["apartados"][0]["elementos"][-1]
    assert libro["texto"] == "Libro" and libro["hecho_el"] is None
    f = con_sesion.put(f"{ruta}/elementos/{libro['id']}/hecho", json={"hecho": True}).json()
    assert f["apartados"][0]["elementos"][-1]["hecho_el"] == date.today().isoformat()
    # Marcar lo ya marcado no cambia su fecha
    f = con_sesion.put(f"{ruta}/elementos/{regalos['elementos'][1]['id']}/hecho", json={"hecho": True}).json()
    assert f["apartados"][0]["elementos"][1]["hecho_el"] == "2025-12-25"
    f = con_sesion.put(f"{ruta}/elementos/{libro['id']}/hecho", json={"hecho": False}).json()
    assert f["apartados"][0]["elementos"][-1]["hecho_el"] is None
    assert con_sesion.post(f"{ruta}/apartados/{gustos['id']}/elementos", json={"texto": "x"}).status_code == 409
    assert con_sesion.post(f"{ruta}/apartados/999/elementos", json={"texto": "x"}).status_code == 404
    assert con_sesion.put(f"{ruta}/elementos/999/hecho", json={"hecho": True}).status_code == 404

    # Guardar con una versión vieja no pisa lo apuntado entretanto
    vieja = con_sesion.put(f"{ruta}/{ficha['id']}", json=ANOTACION | {"version": ficha["version"]})
    assert vieja.status_code == 409 and "otra pantalla" in vieja.json()["detail"]
    assert len(con_sesion.get(ruta).json()["anotaciones"][0]["apartados"][0]["elementos"]) == 3
    cambio = con_sesion.put(f"{ruta}/{ficha['id']}", json={
        "nombre": "Ana", "version": f["version"], "apartados": [ANOTACION["apartados"][1]]}).json()
    assert cambio["nombre"] == "Ana" and [a["nombre"] for a in cambio["apartados"]] == ["No le gusta"]

    assert con_sesion.delete(f"{ruta}/{ficha['id']}").status_code == 204
    assert con_sesion.delete(f"{ruta}/{ficha['id']}").status_code == 404
    conn = bdb.conectar()
    assert [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("apartados", "elementos")] == [0, 0]
    conn.close()


def test_anotaciones_son_privadas(cliente):
    """Al revés que el resto de la Biblioteca, sin sesión no se puede ni leer."""
    ruta = "/api/biblioteca/anotaciones"
    peticiones = [("GET", ruta, None), ("POST", ruta, ANOTACION), ("PUT", f"{ruta}/1", ANOTACION | {"version": 1}),
                  ("DELETE", f"{ruta}/1", None), ("POST", f"{ruta}/apartados/1/elementos", {"texto": "x"}),
                  ("PUT", f"{ruta}/elementos/1/hecho", {"hecho": True})]
    for metodo, url, cuerpo in peticiones:
        assert cliente.request(metodo, url, json=cuerpo).status_code == 401, (metodo, url)


@pytest.mark.parametrize("cambio", [
    {"nombre": "  "}, {"apartados": [{"nombre": " ", "clase": "texto"}]}, {"apartados": [{"nombre": "x", "clase": "otra"}]},
    {"apartados": [{"nombre": "x", "clase": "lista", "elementos": [{"texto": "  "}]}]},
    {"apartados": [{"nombre": "x", "clase": "regalos", "elementos": [{"texto": "x", "enlace": "javascript:alert(1)"}]}]},
    {"apartados": [{"nombre": "x", "clase": "lista", "elementos": [{"texto": "x", "hecho_el": "ayer"}]}]},
])
def test_anotaciones_no_validas(con_sesion, cambio):
    assert con_sesion.post("/api/biblioteca/anotaciones", json=ANOTACION | cambio).status_code in (409, 422)
