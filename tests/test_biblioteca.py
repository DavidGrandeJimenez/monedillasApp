import base64

import httpx
import pytest

from biblioteca import db as bdb
from biblioteca import externo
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


@pytest.fixture
def fuentes(monkeypatch):
    """Open Library, TMDB y RAWG de mentira: guarda cada petición (URL y cabeceras)."""
    llamadas = []
    png = base64.b64decode(png_base64("yellow"))

    def responder(peticion: httpx.Request):
        llamadas.append(peticion)
        host, ruta = peticion.url.host, peticion.url.path
        if host in ("covers.openlibrary.org", "image.tmdb.org", "media.rawg.io"):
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
        if host == "api.rawg.io":
            if peticion.url.params.get("key") != "clave-rawg":
                return httpx.Response(401)
            if ruta == "/api/games":
                return httpx.Response(200, json={"results": [
                    {"id": 22511, "name": "Zelda BOTW", "released": "2017-03-03", "background_image": "https://media.rawg.io/z.jpg",
                     "platforms": [{"platform": {"name": "Nintendo Switch"}}, {"platform": {"name": "Wii U"}}]}]})
            if ruta == "/api/games/22511":
                return httpx.Response(200, json={
                    "name": "Zelda BOTW", "slug": "zelda-botw", "released": "2017-03-03", "description_raw": "Link wakes up.",
                    "developers": [{"name": "Nintendo"}], "genres": [{"name": "Action"}, {"name": "Open World"}],
                    "platforms": [{"platform": {"name": "Nintendo Switch"}}], "background_image": "https://media.rawg.io/z.jpg"})
        return httpx.Response(404)

    clase_real = httpx.Client
    monkeypatch.setattr(externo.httpx, "Client",
                        lambda **kw: clase_real(transport=httpx.MockTransport(responder), **kw))
    monkeypatch.setenv("TMDB_TOKEN", "token-tmdb")
    monkeypatch.setenv("RAWG_API_KEY", "clave-rawg")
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


def test_videojuegos_en_rawg_sin_guardar_la_clave(con_sesion, fuentes):
    [zelda] = buscar(con_sesion, "videojuego", "zelda")
    assert zelda["plataforma"] == "Nintendo Switch, Wii U" and zelda["anio"] == 2017
    ficha = detalle(con_sesion, "videojuego", "22511")
    assert ficha["autor"] == "Nintendo" and ficha["generos"] == ["Acción", "Open World"]
    assert ficha["enlace"] == "https://rawg.io/games/zelda-botw"
    # La clave va en la petición, pero no en la caché de la base de datos
    conn = bdb.conectar()
    assert not [c for (c,) in conn.execute("SELECT clave FROM cache") if "clave-rawg" in c]
    conn.close()


def test_sin_claves_lo_dice(con_sesion, fuentes, monkeypatch):
    monkeypatch.delenv("TMDB_TOKEN")
    monkeypatch.delenv("RAWG_API_KEY")
    r = con_sesion.get("/api/biblioteca/buscar", params={"tipo": "serie", "q": "twin"})
    assert r.status_code == 502 and "TMDB_TOKEN" in r.json()["detail"]
    r = con_sesion.get("/api/biblioteca/buscar", params={"tipo": "videojuego", "q": "zelda"})
    assert r.status_code == 502 and "RAWG_API_KEY" in r.json()["detail"]
    monkeypatch.setenv("TMDB_TOKEN", "otro")
    r = con_sesion.get("/api/biblioteca/buscar", params={"tipo": "serie", "q": "twin"})
    assert r.status_code == 502 and "no acepta la clave" in r.json()["detail"]


def test_buscar_exige_sesion_y_tipo(cliente, con_sesion):
    assert con_sesion.get("/api/biblioteca/buscar", params={"tipo": "comic", "q": "x"}).status_code == 422
    del con_sesion.headers["Authorization"]
    assert cliente.get("/api/biblioteca/buscar", params={"tipo": "libro", "q": "dune"}).status_code == 401


def test_portada_solo_de_las_fuentes(con_sesion):
    r = con_sesion.post("/api/biblioteca/obras", json=LIBRO | {"portada": {"url": "https://media.rawg.io.evil.com/x.jpg"}})
    assert r.status_code == 409
