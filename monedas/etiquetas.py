"""Etiquetas impresas: el catálogo de banderas de etiqueta y el PDF A4 listo para imprimir.

El dibujo es el de generar_etiquetas.py (carpeta «imagen etiqueta» del PC), con las mismas medidas, pero sin
escribir cada etiqueta como PNG: se dibujan en memoria y van directas al PDF.

Las banderas de etiqueta no son las de la enciclopedia: son las recortadas de las etiquetas antiguas (y escudos
con fondo transparente, que se colocan sin marco). Se guardan tal cual, en PNG, en la carpeta de imágenes
(<hash>.png) y se buscan por nombre («uk», «actual», «franquismo»), sin tildes ni mayúsculas.

Fuente: Times New Roman Negrita. En la Pi, del paquete ttf-mscorefonts-installer, o copiando el timesbd.ttf de
Windows a data/fuentes/ (o a la ruta de MONEDAS_FUENTE_ETIQUETAS); no va en el repositorio.
"""
import hashlib
import io
import os
import re
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from monedas.db import RAIZ

# ---------------------------------------------------------------- medidas de la etiqueta
# Coordenadas en píxeles de las etiquetas originales (507 x 130 a 120 ppp).
# Se dibuja a ESCALA x para que la impresión salga nítida.
ESCALA = 4          # resolución de dibujo
ESCALA_SALIDA = 2   # resolución de la imagen que va al PDF (~550 ppp impreso)
ANCHO, ALTO, PPP = 507, 130, 120

# País: siempre ocupa el mismo ancho (se ensancha o se comprime), como en las originales
PAIS_X, PAIS_ANCHO = 9, 125
PAIS_BASE, PAIS_MAYUS = 31, 26                       # una línea
SUBRAYADO_Y, SUBRAYADO_GROSOR = 36, 3
PAIS_2_BASES, PAIS_2_MAYUS = (16, 38), 12            # dos líneas
SUBRAYADO_2 = ((19, 2), (41, 3))                     # (y, grosor) bajo cada línea

CAJA_BANDERA = (14, 45, 132, 112)                    # x0, y0, x1, y1 (con marco)
CAJA_ESCUDO = (14, 41, 132, 127)                     # escudos: centrados, sin marco

TEXTO_X, TEXTO_BASE, TEXTO_MAYUS = 150, 112, 62
TEXTO_2_BASES, TEXTO_2_MAYUS = (76, 114), 33         # campos en dos líneas
ESTRECHO_2 = 0.85                                    # condensado en dos líneas
ESTRECHO = 0.51                                      # condensado horizontal de la letra
HUECO_VALOR_UNIDAD, HUECO_MIN_ANTES_ANYO, ANYO_DERECHA = 22, 25, 499

# ---------------------------------------------------------------- hoja A4 (en cm)
HOJA_COLUMNAS, HOJA_FILAS = 4, 21
ETIQ_ANCHO, ETIQ_ALTO = 4.531, 0.970                 # tamaño impreso de la imagen (128,4 x 27,5 pt)
MARGEN_MARCO = 0.051                                 # hueco blanco entre imagen y marco (1,45 pt)
PASO_X, PASO_Y = 4.772, 1.2875                       # distancia entre etiquetas (de origen a origen)
MARGEN_IZQ, MARGEN_SUP = 1.083, 1.296                # posición del marco de la primera etiqueta
GROSOR_MARCO_PT = 0.1                                # línea finísima, como en los originales
POR_HOJA = HOJA_COLUMNAS * HOJA_FILAS


class FaltaFuente(RuntimeError):
    pass


def normalizar(s: str) -> str:
    """Como el script y la web (normalizar de datos.js): sin tildes, minúsculas y espacios simples."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


# ---------------------------------------------------------------- fuente


def ruta_fuente() -> Path:
    if os.environ.get("MONEDAS_FUENTE_ETIQUETAS"):
        return Path(os.environ["MONEDAS_FUENTE_ETIQUETAS"])
    propia = RAIZ / "data" / "fuentes" / "timesbd.ttf"
    candidatas = [
        propia,
        # Paquete ttf-mscorefonts-installer de Debian / Raspberry Pi OS
        Path("/usr/share/fonts/truetype/msttcorefonts/timesbd.ttf"),
        Path("/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman_Bold.ttf"),
        Path("C:/Windows/Fonts/timesbd.ttf"),
    ]
    return next((p for p in candidatas if p.exists()), propia)


_fuentes: dict = {}
_proporcion: list = []


def fuente(tam: int) -> ImageFont.FreeTypeFont:
    if tam not in _fuentes:
        try:
            _fuentes[tam] = ImageFont.truetype(str(ruta_fuente()), tam)
        except OSError as e:
            raise FaltaFuente("Falta la fuente Times New Roman Negrita: instala ttf-mscorefonts-installer "
                              f"en la Pi o copia C:/Windows/Fonts/timesbd.ttf a {ruta_fuente()}") from e
    return _fuentes[tam]


def proporcion_mayus() -> float:
    """Altura de la H respecto al tamaño de la letra."""
    if not _proporcion:
        caja = fuente(1000).getbbox("H", anchor="ls")
        _proporcion.append((caja[3] - caja[1]) / 1000.0)
    return _proporcion[0]


# ---------------------------------------------------------------- texto


def texto(t, mayus, estrecho):
    """Devuelve (máscara L, base_y) del texto: altura de mayúscula = mayus px (ya escalados),
    comprimido en horizontal por `estrecho`. La máscara está recortada a la tinta en horizontal."""
    tam = max(1, round(mayus / proporcion_mayus()))
    f = fuente(tam)
    asc, desc = f.getmetrics()
    ancho = int(f.getlength(t)) + tam
    m = Image.new("L", (ancho, asc + desc + 4), 0)
    ImageDraw.Draw(m).text((tam // 4, asc + 2), t, font=f, fill=255, anchor="ls")
    caja = m.getbbox()
    if not caja:
        return Image.new("L", (1, m.height), 0), asc + 2
    m = m.crop((caja[0], 0, caja[2], m.height))
    m = m.resize((max(1, round(m.width * estrecho)), m.height), Image.LANCZOS)
    return m, asc + 2


def bloque(t, mayus, mayus2, estrecho):
    """Texto de 1 o 2 líneas (separadas por \\n). Devuelve lista de (máscara, base_y, dx, línea) y ancho."""
    lineas = [linea.strip() for linea in str(t).split("\n") if linea.strip()]
    if len(lineas) <= 1:
        m, b = texto(lineas[0] if lineas else "", mayus, estrecho)
        return [(m, b, 0, None)], m.width
    piezas = [texto(linea, mayus2, ESTRECHO_2) for linea in lineas[:2]]
    ancho = max(m.width for m, _ in piezas)
    return [(m, b, (ancho - m.width) // 2, i) for i, (m, b) in enumerate(piezas)], ancho


def pegar(lienzo, piezas, x, base, bases2, k=1.0):
    for m, b, dx, i in piezas:
        if k != 1.0:
            m = m.resize((max(1, round(m.width * k)), m.height), Image.LANCZOS)
            dx = round(dx * k)
        by = base if i is None else bases2[i]
        lienzo.paste((0, 0, 0, 255), (round(x + dx), round(by - b)), m)


# ---------------------------------------------------------------- bandera


def es_escudo(img: Image.Image) -> bool:
    return img.mode in ("RGBA", "LA", "P") and img.convert("RGBA").getextrema()[3][0] < 250


def poner_bandera(lienzo, img):
    S = ESCALA
    d = ImageDraw.Draw(lienzo)
    if img is None:
        x0, y0, x1, y1 = [v * S for v in CAJA_BANDERA]
        d.rectangle((x0, y0, x1, y1), outline=(0, 0, 0, 255), width=S)
        return
    if es_escudo(img):
        x0, y0, x1, y1 = [v * S for v in CAJA_ESCUDO]
        img = img.convert("RGBA")
        k = min((x1 - x0) / img.width, (y1 - y0) / img.height)
        e = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
        lienzo.alpha_composite(e, (x0 + (x1 - x0 - e.width) // 2, y0 + (y1 - y0 - e.height) // 2))
        return
    x0, y0, x1, y1 = [v * S for v in CAJA_BANDERA]
    img = img.convert("RGB")
    proporcion = img.width / img.height
    if not 1.3 <= proporcion <= 2.4:  # bandera cuadrada o rara: sin deformar, centrada
        k = min((x1 - x0) / img.width, (y1 - y0) / img.height)
        w, h = round(img.width * k), round(img.height * k)
        x0, y0 = x0 + (x1 - x0 - w) // 2, y0 + (y1 - y0 - h) // 2
        x1, y1 = x0 + w, y0 + h
    b = img.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    lienzo.paste(b, (x0, y0))
    d.rectangle((x0, y0, x1 - 1, y1 - 1), outline=(0, 0, 0, 255), width=S)


# ---------------------------------------------------------------- etiqueta


def etiqueta(pais, valor, unidad, anyo, bandera_img) -> Image.Image:
    """La etiqueta a ESCALA_SALIDA. "|" o salto de línea parten en dos líneas país, valor, unidad o año."""
    pais, valor, unidad, anyo = (str(v).replace("|", "\n") for v in (pais, valor, unidad, anyo))
    S = ESCALA
    im = Image.new("RGBA", (ANCHO * S, ALTO * S), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)

    # --- país (mayúsculas, subrayado, ancho fijo). Con \n en dos líneas centradas.
    negro = (0, 0, 0, 255)
    lineas = [linea.strip() for linea in pais.upper().split("\n") if linea.strip()] or [" "]
    if len(lineas) == 1:
        m, b = texto(lineas[0], PAIS_MAYUS * S, 1.0)
        m = m.resize((PAIS_ANCHO * S, m.height), Image.LANCZOS)
        im.paste(negro, (PAIS_X * S, PAIS_BASE * S - b), m)
        d.rectangle((PAIS_X * S, SUBRAYADO_Y * S, (PAIS_X + PAIS_ANCHO) * S - 1,
                     (SUBRAYADO_Y + SUBRAYADO_GROSOR) * S - 1), fill=negro)
    else:
        piezas = [texto(linea, PAIS_2_MAYUS * S, 1.0) for linea in lineas[:2]]
        k = PAIS_ANCHO * S / max(p.width for p, _ in piezas)
        for (p, b), base, (uy, ug) in zip(piezas, PAIS_2_BASES, SUBRAYADO_2):
            p = p.resize((max(1, round(p.width * k)), p.height), Image.LANCZOS)
            x = PAIS_X * S + (PAIS_ANCHO * S - p.width) // 2
            im.paste(negro, (x, base * S - b), p)
            d.rectangle((x, uy * S, x + p.width - 1, (uy + ug) * S - 1), fill=negro)

    # --- bandera / escudo
    poner_bandera(im, bandera_img)

    # --- valor, unidad y año
    args = (TEXTO_MAYUS * S, TEXTO_2_MAYUS * S, ESTRECHO)
    pv, wv = bloque(valor, *args)
    pu, wu = bloque(unidad, *args)
    pa, wa = bloque(anyo, *args)
    bases2 = [v * S for v in TEXTO_2_BASES]
    xa = ANYO_DERECHA * S - wa
    hueco = HUECO_VALOR_UNIDAD * S if valor.strip() and unidad.strip() else 0
    disponible = xa - HUECO_MIN_ANTES_ANYO * S - TEXTO_X * S
    k = min(1.0, disponible / max(1, wv + hueco + wu))
    pegar(im, pv, TEXTO_X * S, TEXTO_BASE * S, bases2, k)
    xu = TEXTO_X * S + (wv + hueco) * k
    if not valor.strip():  # sin valor: la unidad va centrada en el hueco
        xu = TEXTO_X * S + max(0, (disponible - wu * k) / 2)
    pegar(im, pu, xu, TEXTO_BASE * S, bases2, k)
    pegar(im, pa, xa, TEXTO_BASE * S, bases2)
    return im.convert("RGB").resize((ANCHO * ESCALA_SALIDA, ALTO * ESCALA_SALIDA), Image.LANCZOS)


# ---------------------------------------------------------------- PDF


def hacer_pdf(imagenes: list[Image.Image], titulo: str) -> bytes:
    """Hojas A4 de 4 x 21 etiquetas con su marco. La misma imagen repetida (copias) se incrusta una vez."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    alto_hoja = A4[1] / cm
    caja_w = ETIQ_ANCHO + 2 * MARGEN_MARCO
    caja_h = ETIQ_ALTO + 2 * MARGEN_MARCO
    salida = io.BytesIO()
    c = canvas.Canvas(salida, pagesize=A4)
    c.setTitle(titulo)
    c.setLineWidth(GROSOR_MARCO_PT)
    lectores: dict[int, ImageReader] = {}
    for i, img in enumerate(imagenes):
        if i and i % POR_HOJA == 0:
            c.showPage()
            c.setLineWidth(GROSOR_MARCO_PT)
        j = i % POR_HOJA
        col, fila = j % HOJA_COLUMNAS, j // HOJA_COLUMNAS
        x = MARGEN_IZQ + col * PASO_X
        y = alto_hoja - (MARGEN_SUP + fila * PASO_Y) - caja_h  # reportlab mide desde abajo
        c.rect(x * cm, y * cm, caja_w * cm, caja_h * cm)
        lector = lectores.setdefault(id(img), ImageReader(img))
        c.drawImage(lector, (x + MARGEN_MARCO) * cm, (y + MARGEN_MARCO) * cm, ETIQ_ANCHO * cm, ETIQ_ALTO * cm)
    c.save()
    return salida.getvalue()


def clave_bandera(e: dict) -> str:
    """El nombre de bandera que pide una etiqueta: el suyo o el país, sin tildes ni mayúsculas."""
    return normalizar((e.get("bandera") or e.get("pais", "")).replace("|", " ").replace("\n", " "))


def generar_pdf(conn, nombre: str, etiquetas: list[dict], carpeta: Path) -> tuple[bytes, list[str]]:
    """Devuelve el PDF y los nombres de bandera que no están en el catálogo (esas llevan el recuadro vacío)."""
    catalogo = {f["nombre"]: f["imagen"] for f in conn.execute("SELECT nombre, imagen FROM banderas_etiqueta")}
    cargadas: dict[str, Image.Image | None] = {}
    faltan: list[str] = []
    imagenes = []
    for e in etiquetas:
        clave = clave_bandera(e)
        if clave not in cargadas:
            ruta = carpeta / f"{catalogo[clave]}.png" if clave in catalogo else None
            cargadas[clave] = Image.open(ruta) if ruta and ruta.is_file() else None
            if cargadas[clave] is None:
                faltan.append(clave)
        im = etiqueta(e.get("pais", ""), e.get("valor", ""), e.get("unidad", ""), e.get("año", ""), cargadas[clave])
        imagenes += [im] * max(1, int(e.get("copias") or 1))
    return hacer_pdf(imagenes, nombre), faltan


# ---------------------------------------------------------------- catálogo de banderas


def _fila(f) -> dict:
    return {"nombre": f["nombre"], "imagen": f["imagen"], "escudo": bool(f["escudo"]), "grupos": f["grupos"]}


SQL_CATALOGO = """
    SELECT b.nombre, b.imagen, b.escudo,
           (SELECT COUNT(*) FROM grupos g WHERE g.etiqueta_bandera = b.nombre) AS grupos
    FROM banderas_etiqueta b
"""


def banderas(conn) -> list[dict]:
    return [_fila(f) for f in conn.execute(SQL_CATALOGO + " ORDER BY b.nombre")]


def _una(conn, nombre: str) -> dict:
    f = conn.execute(SQL_CATALOGO + " WHERE b.nombre = ?", (nombre,)).fetchone()
    if not f:
        raise LookupError("No existe esa bandera")
    return _fila(f)


def nombre_valido(nombre: str) -> str:
    limpio = normalizar(re.sub(r"\.(png|jpe?g|gif|bmp|webp)$", "", nombre.strip(), flags=re.I))
    if not limpio or limpio.startswith("_"):
        raise ValueError("Pon un nombre a la bandera")
    return limpio


def guardar_png(datos: bytes, carpeta: Path) -> tuple[str, bool]:
    """Guarda la imagen en PNG sin tocarla (sin redimensionar ni comprimir con pérdida). Devuelve (hash, escudo)."""
    try:
        with Image.open(io.BytesIO(datos)) as img:
            img.load()
            escudo = es_escudo(img)
            salida = io.BytesIO()
            img.save(salida, "PNG")
    except OSError as e:
        raise ValueError("La imagen no se puede leer") from e
    png = salida.getvalue()
    nombre = hashlib.sha256(png).hexdigest()[:20]
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{nombre}.png"
    if not ruta.exists():
        ruta.write_bytes(png)
    return nombre, escudo


def subir_bandera(conn, nombre: str, datos: bytes, carpeta: Path, reemplazar: bool = False) -> dict:
    nombre = nombre_valido(nombre)
    existe = conn.execute("SELECT 1 FROM banderas_etiqueta WHERE nombre = ?", (nombre,)).fetchone()
    if existe and not reemplazar:
        raise FileExistsError(f"Ya hay una bandera «{nombre}»")
    imagen, escudo = guardar_png(datos, carpeta)
    with conn:
        conn.execute("INSERT INTO banderas_etiqueta (nombre, imagen, escudo) VALUES (?, ?, ?) "
                     "ON CONFLICT(nombre) DO UPDATE SET imagen = excluded.imagen, escudo = excluded.escudo",
                     (nombre, imagen, int(escudo)))
    return _una(conn, nombre)


def renombrar_bandera(conn, nombre: str, nuevo: str) -> dict:
    _una(conn, nombre)
    nuevo = nombre_valido(nuevo)
    if nuevo == nombre:
        return _una(conn, nombre)
    with conn:  # si ya existe otra con ese nombre, el UNIQUE lo impide (409)
        conn.execute("UPDATE banderas_etiqueta SET nombre = ? WHERE nombre = ?", (nuevo, nombre))
        conn.execute("UPDATE grupos SET etiqueta_bandera = ? WHERE etiqueta_bandera = ?", (nuevo, nombre))
    return _una(conn, nuevo)


def borrar_bandera(conn, nombre: str) -> None:
    """La imagen se queda en la carpeta (las copias de seguridad son incrementales y no estorba)."""
    _una(conn, nombre)
    with conn:
        conn.execute("DELETE FROM banderas_etiqueta WHERE nombre = ?", (nombre,))
