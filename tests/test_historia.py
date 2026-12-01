from monedas.excel import normalizar, unidades_de
from monedas.historia import cecas, monarca, nombrados


def letras(texto, tabla="alemania"):
    crudas, _ = unidades_de(texto)
    return cecas(tabla, crudas, texto)[0]


def test_cecas():
    assert letras("1 Mark (1950 F y 1984 J)") == ["F", "J"]
    assert letras("2 pfennig F (1962 y 1963) Stuttgard") == ["F", "F"]
    assert letras("10 pfennig D (1981) 10 pfennig F (1978) 10 pfennig G (1950)") == ["D", "F", "G"]
    assert letras("5 Mark (Balthasar Neumann 1978 F)") == ["F"]
    assert letras("50 pfennig (1921 J y 1921 A)") == ["J", "A"]
    assert letras("5 Mark (1969) XX aniversario DDR") == [None]
    assert letras("5 Cents Jefferson P (Philadelphia 2017)", "estados unidos") == ["P"]
    assert letras("1 cent (2013, 15 y 18)", "estados unidos") == [None, None, None]
    texto = "5 Cents (1940) Denver o Philadelphia"
    assert cecas("estados unidos", unidades_de(texto)[0], texto)[1] == ["ceca dudosa · el título duda entre dos cecas"]


def test_monarca_por_anio():
    assert monarca("reino unido", 1995, "", set())[0] == "Isabel II"
    assert monarca("espana", 1957, "", set())[0] is None  # Franco no es monarca
    assert monarca("imperio aleman", 1919, "", set())[0] is None


def test_monarca_desempata_con_el_titulo_o_la_columna():
    heisei = nombrados("japon", "era heisei: 1 yen (1992)")
    assert monarca("japon", 1989, "5 yenes (1989 y 2007)", heisei)[0] == "Akihito (era Heisei)"
    assert monarca("espana", 1868, normalizar("½ céntimo (1868) España Reinado Isabel II"), set())[0] == "Isabel II"
    assert monarca("espana", 1975, normalizar("1 peseta (1975) España transición"), set())[0] == "Juan Carlos I"


def test_monarca_que_no_cuadra():
    nombre, avisos = monarca("austria-hungria", 1914, normalizar("Carlos I: WW I: 2 Heller (1914)"), set())
    assert nombre == "Francisco José I"
    assert avisos[0].startswith("monarca no cuadra con el año")
    # "carlos i" no se confunde con "carlos iii"
    assert not nombrados("austria-hungria", "carlos iii")
