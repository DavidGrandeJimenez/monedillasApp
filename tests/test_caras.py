"""La otra cara de las monedas y la migración de nombres originales."""
import io

from PIL import Image, ImageDraw

from monedas import db, imagenes, numista, otras_caras
from tests.test_api import con_sesion, cliente, anonimo, png_base64  # noqa: F401 (fixtures)


def cara(dibujo: str, tam=200, color="silver") -> bytes:
    """Una 'moneda' de prueba: un disco con una figura que la distingue de la otra cara."""
    img = Image.new("RGB", (tam, tam), "white")
    d = ImageDraw.Draw(img)
    d.ellipse([5, 5, tam - 5, tam - 5], fill=color)
    k = tam / 200  # formas grandes, como el relieve de una moneda (no rayas finas, que se confunden al reducir)
    if dibujo == "barras":
        d.pieslice([20 * k, 20 * k, 180 * k, 180 * k], 90, 270, fill="black")
        d.ellipse([120 * k, 40 * k, 160 * k, 80 * k], fill="dimgray")
    else:
        d.pieslice([20 * k, 20 * k, 180 * k, 180 * k], 270, 450, fill="black")
        d.rectangle([40 * k, 120 * k, 90 * k, 160 * k], fill="dimgray")
    salida = io.BytesIO()
    img.save(salida, "JPEG", quality=90)
    return salida.getvalue()


def test_huella_distingue_caras_y_aguanta_el_tamano():
    a, a_chica, b = (otras_caras.huella_de(cara("barras")), otras_caras.huella_de(cara("barras", 90)),
                     otras_caras.huella_de(cara("rayas")))
    assert otras_caras.distancia(a, a_chica) <= otras_caras.PARECIDA
    assert otras_caras.distancia(a, b) > otras_caras.PARECIDA + otras_caras.MARGEN
    assert otras_caras.elegir(a, a_chica, b)[0] == "reverso"  # la propia es el anverso: falta el reverso
    assert otras_caras.elegir(a, b, a_chica)[0] == "anverso"
    assert otras_caras.elegir(a, a_chica, a_chica)[0] is None  # dudosa
    assert otras_caras.elegir(a, None, b)[0] is None


def test_traer_otras_caras(tmp_path, monkeypatch):
    conn = db.conectar(tmp_path / "m.db")
    carpeta = tmp_path / "imagenes"
    propia = imagenes.guardar(cara("rayas"), carpeta)
    with conn:
        conn.execute("INSERT INTO categorias (nombre, orden) VALUES ('C', 0)")
        conn.execute("INSERT INTO paises (nombre, continente) VALUES ('Suecia', 'Europa')")
        conn.execute("INSERT INTO grupos (categoria_id, nombre, pais_id, orden) VALUES (1, 'Suecia', 1, 0)")
        for i, ref in enumerate((10, 11, None)):
            conn.execute("INSERT INTO monedas (grupo_id, titulo, numista_id, imagen, orden) VALUES (1, ?, ?, ?, ?)",
                         (f"m{i}", ref, propia, i))
    fotos = {"a10": cara("barras"), "r10": cara("rayas", 300), "a11": cara("rayas"), "r11": cara("rayas")}

    def tipo(conn, ref, cliente=None):
        return {k: {"imagen": f"https://numista.com/{k[0]}{ref}", "miniatura": f"https://numista.com/{k[0]}{ref}"}
                for k in ("anverso", "reverso")}

    monkeypatch.setattr(numista, "tipo", tipo)
    monkeypatch.setattr(numista, "descargar_imagen", lambda url, cliente=None: fotos[url.rsplit("/", 1)[1]])

    salida = io.StringIO()
    r = otras_caras.procesar(conn, carpeta, salida=salida)
    assert (r["revisadas"], r["guardadas"], r["dudosas"]) == (2, 1, 1)
    assert conn.execute("SELECT COUNT(*) FROM monedas WHERE imagen_otra IS NOT NULL").fetchone()[0] == 0

    otras_caras.procesar(conn, carpeta, confirmar=True, salida=salida)
    otra = conn.execute("SELECT imagen_otra FROM monedas WHERE numista_id = 10").fetchone()[0]
    assert otra == imagenes.guardar(fotos["a10"], carpeta)  # la propia era el reverso: se guarda el anverso
    assert "la otra cara es el anverso" in salida.getvalue()


def test_migracion_pone_nombres_originales(tmp_path):
    import sqlite3
    conn = sqlite3.connect(tmp_path / "v1.db")
    conn.executescript(f"BEGIN; {db.MIGRACIONES[0]}; PRAGMA user_version = 1; COMMIT;")
    conn.executescript("""
        INSERT INTO categorias (nombre, orden) VALUES ('C', 0);
        INSERT INTO paises (nombre, continente) VALUES ('Suecia', 'Europa'), ('Mónaco', 'Europa'), ('España', 'Europa'),
            ('Alemania', 'Europa');
        INSERT INTO grupos (categoria_id, nombre, pais_id, orden) VALUES (1, 'Suecia', 1, 0), (1, 'Mónaco', 2, 1),
            (1, 'España', 3, 2), (1, 'Alemania', 4, 3);
        INSERT INTO monedas (grupo_id, titulo, orden) VALUES (1, 's', 0), (2, 'm', 1), (3, 'e', 2), (4, 'a', 3);
        INSERT INTO unidades (moneda_id, anio, monarca, ceca, ceca_nombre) VALUES
            (1, 1980, 'Carlos XVI Gustavo', NULL, NULL), (2, 1950, 'Rainiero III', NULL, NULL),
            (3, 1980, 'Juan Carlos I', NULL, NULL), (4, 1970, NULL, 'F', 'Fráncfort');
    """)
    conn.close()
    conn = db.conectar(tmp_path / "v1.db")
    filas = [tuple(f) for f in conn.execute("SELECT monarca, ceca_nombre FROM unidades ORDER BY id")]
    assert filas == [("Carl XVI Gustaf", None), ("Rainier III", None), ("Juan Carlos I", None), (None, "Frankfurt")]


def test_otra_cara_en_la_api(con_sesion):  # noqa: F811
    grupo = con_sesion.get("/api/catalogos").json()["grupos"][0]["id"]
    m = con_sesion.post("/api/monedas", json={
        "grupo_id": grupo, "titulo": "Dos caras", "unidades": [{"anio": 1970}],
        "imagen": {"datos_base64": png_base64("red")}, "imagen_otra": {"datos_base64": png_base64("blue")}}).json()
    assert m["imagen"] and m["imagen_otra"] and m["imagen"] != m["imagen_otra"]

    vuelta = con_sesion.post(f"/api/monedas/{m['id']}/intercambiar-caras").json()
    assert (vuelta["imagen"], vuelta["imagen_otra"]) == (m["imagen_otra"], m["imagen"])

    nueva = con_sesion.put(f"/api/monedas/{m['id']}/imagen", params={"otra": "true"},
                           json={"datos_base64": png_base64("green")}).json()
    assert nueva["imagen"] == vuelta["imagen"] and nueva["imagen_otra"] not in (m["imagen"], m["imagen_otra"])

    sin = con_sesion.delete(f"/api/monedas/{m['id']}/imagen-otra").json()
    assert sin["imagen_otra"] is None
    assert con_sesion.post(f"/api/monedas/{m['id']}/intercambiar-caras").status_code == 409
