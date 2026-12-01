"""País canónico y continente de cada grupo (columna) del Excel.

El país junta el mismo Estado aunque cambie de régimen o de nombre (República Socialista Búlgara -> Bulgaria,
Reino de Italia -> Italia, RDA/RFA/II Reich -> Alemania) para que las estadísticas por país cuenten bien. Lo que
no tiene un único sucesor (URSS, Checoslovaquia, Yugoslavia, Austria-Hungría, Antillas Neerlandesas...) se queda
aparte. El nombre del grupo tal cual del Excel se guarda igualmente.
"""
import unicodedata

EUROPA, ASIA, AMERICA, AFRICA, OCEANIA = "Europa", "Asia", "América", "África", "Oceanía"
CONTINENTES = [EUROPA, ASIA, AMERICA, AFRICA, OCEANIA]

# Pestañas en las que todas las columnas son épocas del mismo país
CATEGORIAS_DE_UN_PAIS = {"espana": ("España", EUROPA)}

GRUPOS = {
    # Europa
    "espana": ("España", EUROPA),
    "alemania": ("Alemania", EUROPA),
    "republica democratica alemana": ("Alemania", EUROPA),
    "alemania occidental": ("Alemania", EUROPA),
    "imperio aleman (ii reich)": ("Alemania", EUROPA),
    "estonia": ("Estonia", EUROPA),
    "finlandia": ("Finlandia", EUROPA),
    "francia": ("Francia", EUROPA),
    "francia de vichy": ("Francia", EUROPA),
    "grecia": ("Grecia", EUROPA),
    "reino de grecia": ("Grecia", EUROPA),
    "irlanda": ("Irlanda", EUROPA),
    "italia": ("Italia", EUROPA),
    "reino de italia": ("Italia", EUROPA),
    "portugal": ("Portugal", EUROPA),
    "albania": ("Albania", EUROPA),
    "bosnia y herzegovina": ("Bosnia y Herzegovina", EUROPA),
    "bulgaria": ("Bulgaria", EUROPA),
    "republica socialista bulgara": ("Bulgaria", EUROPA),
    "chequia": ("Chequia", EUROPA),
    "dinamarca": ("Dinamarca", EUROPA),
    "islandia": ("Islandia", EUROPA),
    "noruega": ("Noruega", EUROPA),
    "suecia": ("Suecia", EUROPA),
    "hungria": ("Hungría", EUROPA),
    "republica socialista hungara": ("Hungría", EUROPA),
    "macedonia del norte": ("Macedonia del Norte", EUROPA),
    "moldavia": ("Moldavia", EUROPA),
    "polonia": ("Polonia", EUROPA),
    "republica socialista polaca": ("Polonia", EUROPA),
    "rumania": ("Rumanía", EUROPA),
    "republica socialista rumana": ("Rumanía", EUROPA),
    "rusia": ("Rusia", EUROPA),
    "serbia": ("Serbia", EUROPA),
    "suiza": ("Suiza", EUROPA),
    "transnistria": ("Transnistria", EUROPA),
    "ucrania": ("Ucrania", EUROPA),
    "uk": ("Reino Unido", EUROPA),
    "uk ultramar": ("Reino Unido", EUROPA),
    "isla de man": ("Isla de Man", EUROPA),
    "guernsey": ("Guernsey", EUROPA),
    "jersey": ("Jersey", EUROPA),
    "gibraltar": ("Gibraltar", EUROPA),
    "republica socialista checoslovaca": ("Checoslovaquia", EUROPA),
    "checoslovaquia": ("Checoslovaquia", EUROPA),
    "republica socialista de yugoslavia": ("Yugoslavia", EUROPA),
    "cccp": ("URSS", EUROPA),
    "austria": ("Austria", EUROPA),
    "imperio astrohungaro": ("Austria-Hungría", EUROPA),
    "belgica": ("Bélgica", EUROPA),
    "chipre": ("Chipre", EUROPA),
    "croacia": ("Croacia", EUROPA),
    "eslovenia": ("Eslovenia", EUROPA),
    "letonia": ("Letonia", EUROPA),
    "lituania": ("Lituania", EUROPA),
    "luxemburgo": ("Luxemburgo", EUROPA),
    "malta": ("Malta", EUROPA),
    "monaco": ("Mónaco", EUROPA),
    "nederland": ("Países Bajos", EUROPA),
    "slovakia": ("Eslovaquia", EUROPA),
    "san marino": ("San Marino", EUROPA),
    # Asia (Cáucaso y Turquía incluidos)
    "armenia": ("Armenia", ASIA),
    "azerbaiyan": ("Azerbaiyán", ASIA),
    "georgia": ("Georgia", ASIA),
    "nagorno karabaj": ("Nagorno Karabaj", ASIA),
    "turquia": ("Turquía", ASIA),
    "turquia (lira antigua)": ("Turquía", ASIA),
    "iran": ("Irán", ASIA),
    "israel": ("Israel", ASIA),
    "butan": ("Bután", ASIA),
    "china": ("China", ASIA),
    "hong kong": ("Hong Kong", ASIA),
    "hong kong britanico (hasta 1997)": ("Hong Kong", ASIA),
    "macao": ("Macao", ASIA),
    "macao portugues (hasta 1999)": ("Macao", ASIA),
    "corea del sur": ("Corea del Sur", ASIA),
    "filipinas": ("Filipinas", ASIA),
    "japon": ("Japón", ASIA),
    "kazajistan": ("Kazajistán", ASIA),
    "nepal": ("Nepal", ASIA),
    "singapur": ("Singapur", ASIA),
    "taiwan": ("Taiwán", ASIA),
    "uzbequistan": ("Uzbequistán", ASIA),
    "vietnam": ("Vietnam", ASIA),
    "vietnam del sur (hasta 1975)": ("Vietnam del Sur", ASIA),
    # América
    "argentina": ("Argentina", AMERICA),
    "aruba": ("Aruba", AMERICA),
    "bahamas": ("Bahamas", AMERICA),
    "barbados": ("Barbados", AMERICA),
    "caribe oriental": ("Caribe Oriental", AMERICA),
    "chile": ("Chile", AMERICA),
    "colombia": ("Colombia", AMERICA),
    "canada": ("Canadá", AMERICA),
    "ecuador": ("Ecuador", AMERICA),
    "ee.uu.": ("Estados Unidos", AMERICA),
    "islas caiman": ("Islas Caimán", AMERICA),
    "jamaica": ("Jamaica", AMERICA),
    "mexico": ("México", AMERICA),
    "nicaragua": ("Nicaragua", AMERICA),
    "panama": ("Panamá", AMERICA),
    "peru": ("Perú", AMERICA),
    "venezuela": ("Venezuela", AMERICA),
    "antillas neerlandesas (hasta 2010)": ("Antillas Neerlandesas", AMERICA),
    # África
    "africa occidental": ("África Occidental", AFRICA),
    "tunez": ("Túnez", AFRICA),
    # Oceanía
    "australia": ("Australia", OCEANIA),
    "nueva zelanda": ("Nueva Zelanda", OCEANIA),
    "fiyi": ("Fiyi", OCEANIA),
}


def normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


def pais_de(categoria: str, grupo: str) -> tuple[str, str] | None:
    """(país, continente) de un grupo, o None si no está en la tabla."""
    return CATEGORIAS_DE_UN_PAIS.get(normalizar(categoria)) or GRUPOS.get(normalizar(grupo))
