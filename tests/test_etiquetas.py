import base64
import io
import re
from urllib.parse import unquote

import pytest
from PIL import Image

from monedas import etiquetas
from tests.test_api import CONTRASENA, anonimo, cliente, con_sesion  # noqa: F401  (fixtures)


def png(color="red", tam=(60, 40), modo="RGB") -> str:
    datos = io.BytesIO()
    Image.new(modo, tam, color).save(datos, "PNG")
    return base64.b64encode(datos.getvalue()).decode()


def paginas(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", pdf))


def test_catalogo_de_banderas(con_sesion):
    r = con_sesion.post("/api/etiquetas/banderas", json={"nombre": "Reino Unido.png", "datos_base64": png()})
    assert r.status_code == 201
    assert r.json() == {"nombre": "reino unido", "imagen": r.json()["imagen"], "escudo": False, "grupos": 0}
    imagen = con_sesion.get(f"/api/imagenes/{r.json()['imagen']}.png")
    assert imagen.status_code == 200 and imagen.headers["content-type"] == "image/png"
    # La imagen se guarda tal cual, sin redimensionar
    assert Image.open(io.BytesIO(imagen.content)).size == (60, 40)

    assert con_sesion.post("/api/etiquetas/banderas", json={"nombre": "reino unido", "datos_base64": png("blue")}).status_code == 409
    r = con_sesion.post("/api/etiquetas/banderas", json={"nombre": "reino unido", "datos_base64": png("blue"), "reemplazar": True})
    assert r.status_code == 201

    escudo = con_sesion.post("/api/etiquetas/banderas", json={
        "nombre": "Escudo", "datos_base64": png((0, 0, 0, 0), (50, 60), "RGBA")})
    assert escudo.json()["escudo"] is True
    assert [b["nombre"] for b in con_sesion.get("/api/etiquetas/banderas").json()] == ["escudo", "reino unido"]


def test_renombrar_arrastra_los_grupos_y_borrar(con_sesion):
    con_sesion.post("/api/etiquetas/banderas", json={"nombre": "rfa", "datos_base64": png()})
    grupo = con_sesion.get("/api/monedas").json()["monedas"][0]["grupo"]["id"]
    assert con_sesion.put(f"/api/grupos/{grupo}/etiqueta", json={"bandera": " RFA "}).json()["etiqueta_bandera"] == "rfa"
    assert con_sesion.get("/api/etiquetas/banderas").json()[0]["grupos"] == 1
    r = con_sesion.put("/api/etiquetas/banderas/rfa", json={"nombre": "Alemania Occidental"})
    assert r.json()["nombre"] == "alemania occidental" and r.json()["grupos"] == 1
    catalogo = next(g for g in con_sesion.get("/api/catalogos").json()["grupos"] if g["id"] == grupo)
    assert catalogo["etiqueta_bandera"] == "alemania occidental"
    assert con_sesion.delete("/api/etiquetas/banderas/alemania occidental").status_code == 204
    assert con_sesion.get("/api/etiquetas/banderas").json() == []
    assert con_sesion.delete("/api/etiquetas/banderas/nada").status_code == 404


@pytest.mark.skipif(not etiquetas.ruta_fuente().exists(), reason="sin Times New Roman Negrita")
def test_pdf(cliente):
    pedido = {"nombre": "hornada 1", "etiquetas": [
        {"pais": "Bulgaria", "valor": "10", "unidad": "Stotinki", "año": "1906", "copias": 80},
        {"pais": "Hong Kong|Británico", "bandera": "hong kong", "valor": "20", "unidad": "Cents", "año": "1979"},
        {"pais": "Nepal", "valor": "1", "unidad": "Paisa", "año": "2004|(1947)", "copias": 4},
    ]}
    assert cliente.post("/api/etiquetas/pdf", json=pedido).status_code == 401
    token = cliente.post("/api/sesion", json={"contrasena": CONTRASENA}).json()["token"]
    cliente.headers["Authorization"] = f"Bearer {token}"
    cliente.post("/api/etiquetas/banderas", json={"nombre": "bulgaria", "datos_base64": png()})
    r = cliente.post("/api/etiquetas/pdf", json=pedido)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert "hornada%201.pdf" in r.headers["content-disposition"]
    assert paginas(r.content) == 2  # 85 etiquetas: 84 en la primera hoja
    assert [unquote(f) for f in r.headers["x-banderas-faltan"].split(",")] == ["hong kong", "nepal"]


def test_dibujo_de_una_etiqueta():
    if not etiquetas.ruta_fuente().exists():
        pytest.skip("sin Times New Roman Negrita")
    bandera = Image.new("RGB", (60, 40), "red")
    im = etiquetas.etiqueta("España|Franquista", "10", "Céntimos", "1945", bandera)
    assert im.size == (etiquetas.ANCHO * etiquetas.ESCALA_SALIDA, etiquetas.ALTO * etiquetas.ESCALA_SALIDA)
    # La bandera ocupa su caja con marco: el centro es rojo
    x0, y0, x1, y1 = (v * etiquetas.ESCALA_SALIDA for v in etiquetas.CAJA_BANDERA)
    assert im.getpixel(((x0 + x1) // 2, (y0 + y1) // 2)) == (255, 0, 0)


def test_nombres():
    assert etiquetas.nombre_valido("  Países   Bajos.PNG ") == "paises bajos"
    assert etiquetas.normalizar("Danmark Øre") == "danmark øre"  # como el script: solo quita tildes
    assert etiquetas.clave_bandera({"pais": "España|Franquista"}) == "espana franquista"
    with pytest.raises(ValueError):
        etiquetas.nombre_valido("_catalogo.png")
