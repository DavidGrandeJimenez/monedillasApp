"""Un Excel pequeño con la misma forma que Monedillas2.xlsx: banderas, fotos, hipervínculos y fórmulas."""
import io

import openpyxl
import pytest
from openpyxl.drawing.image import Image as XlImagen
from PIL import Image


def _png(color) -> XlImagen:
    datos = io.BytesIO()
    Image.new("RGB", (40, 40), color).save(datos, "PNG")
    datos.seek(0)
    return XlImagen(datos)


@pytest.fixture
def libro_excel(tmp_path):
    wb = openpyxl.Workbook()
    euro = wb.active
    euro.title = "Euro"
    euro["A1"] = "España"

    hoja = wb.create_sheet("Pasadas y Muertas")
    hoja["A1"] = "Alemania Occidental"
    hoja.add_image(_png("black"), "A2")  # bandera
    hoja["A3"] = "Tengo:"
    hoja["A4"] = "1 Mark (1950 F y 1984 J)"
    hoja["A4"].hyperlink = "https://es.numista.com/catalogue/pieces300.html"
    hoja.add_image(_png("silver"), "A5")
    hoja["A6"] = '=HYPERLINK("https://es.numista.com/1000","10 pfennig G (1966)")'
    hoja.add_image(_png("gold"), "A7")
    hoja["B1"] = "Reino de Italia"
    hoja.add_image(_png("green"), "B2")
    hoja["B4"] = "Victor Emmanuel III: 5 Centesimi (1921)"
    hoja.add_image(_png("brown"), "B5")
    hoja["B6"] = "Réplica de la FNMT"
    hoja["C6"] = '=COUNTIF(A4:B60, "*(*")'

    ruta = tmp_path / "mini.xlsx"
    wb.save(ruta)
    return ruta


