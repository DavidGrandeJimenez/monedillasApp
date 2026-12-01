import pytest

from monedas.excel import anios_de, celda, numista_id_de, titulo_de


@pytest.mark.parametrize("texto, esperado", [
    ("10 Groszy (1966)", [1966]),
    ("1 Stotinka (1974 y 1990)", [1974, 1990]),
    ("2 Koruny (1993, 95, 07, 08 y 2016)", [1993, 1995, 2007, 2008, 2016]),
    ("20 forint (93, 94 y 1995)", [1993, 1994, 1995]),
    ("1 cent \n(1970, 72, 75, 81, 82)", [1970, 1972, 1975, 1981, 1982]),
    ("Sha de Persia:\n10 Riales (1970 / 1349)", [1970]),
    ("1 Sen \nShowa (1940 / 15)", [1940]),
    ("1 Yuan \n(1984 / 73 y 1982 / 71)", [1984, 1982]),
    ("1 Paisa\n (1947 / 2004)", [1947]),
    ("1 Mark (1950 F y 1984 J)", [1950, 1984]),
    ("50 pfennig \n(1921 J y 1921 A)", [1921, 1921]),
    ("10 dracmas (1959)\n[2 unidades]", [1959, 1959]),
    ("10 Stotinki (2 unidades 1999)", [1999, 1999]),
    ("25 Øre (1966 y 67)\n[2 unidades]", [1966, 1967]),
    ("5 pesetas \nMundial Fútbol '82 (1980)", [1980]),
    ("1 Grivna \n(65th year II GM 2010)", [2010]),
    ("Louis II:\n1 Franc (s/f 1943)", [1943]),
    ("1 rupia (Monarquía)\n(2007 / 2064)", [2007]),
    ("10 pfennig D (1981) 10 pfennig F (1978)", [1981, 1978]),
])
def test_anios(texto, esperado):
    assert anios_de(texto)[0] == esperado


def test_anios_con_avisos():
    assert anios_de("1 peseta (1982-89)") == ([1982], ["rango de años · 1982-89: se toma 1982"])
    assert anios_de("1 peseta (1902?)")[1] == ["año dudoso · (1902?)"]
    assert anios_de("Réplica de la FNMT") == ([None], ["sin año entre paréntesis"])


@pytest.mark.parametrize("url, esperado", [
    ("https://es.numista.com/catalogue/pieces2626.html", 2626),
    ("https://es.numista.com/catalogue/pieces1113.htmll", 1113),
    ("https://es.numista.com/27234", 27234),
    ("https://es.numista.com/catalogue/exonumia363607.html", 363607),
    ("https://es.numista.com/catalogue/photos/espagne/208-original.jpg", None),
    ("https://es.numista.com/catalogue/index.php?e=islande&a=1981", None),
])
def test_numista_id(url, esperado):
    assert numista_id_de(url)[0] == esperado


def test_titulo_y_celda():
    assert titulo_de("25 Øre (1966 y 67)\n[2 unidades]") == "25 Øre (1966 y 67)"
    assert titulo_de("½ céntimo de Escudo (1868))") == "½ céntimo de Escudo (1868)"
    assert celda(0, 0) == "A1" and celda(3, 27) == "AB4" and celda(5, 65) == "BN6"
