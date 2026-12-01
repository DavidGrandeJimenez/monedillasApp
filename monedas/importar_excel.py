"""Importa "Monedillas2.xlsx" a la base de datos. Sin --confirmar solo enseña el informe.

Uso:
    venv/Scripts/python -m monedas.importar_excel "C:/Users/davis/Downloads/Monedillas2.xlsx"
    venv/Scripts/python -m monedas.importar_excel "...Monedillas2.xlsx" --html informe.html   # con fotos, para revisar
    venv/Scripts/python -m monedas.importar_excel "...Monedillas2.xlsx" --todo                # cada moneda en la terminal
    venv/Scripts/python -m monedas.importar_excel "...Monedillas2.xlsx" --confirmar           # guarda
"""
import argparse
import base64
import html
import io
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

from monedas import db, excel, imagenes


def informe(libro: excel.Libro, todo: bool) -> str:
    lineas = []
    escribe = lineas.append
    escribe(f"Pestañas que no se importan: {', '.join(libro.ignoradas) or 'ninguna'}\n")

    cabecera = f"{'Categoría':<22}{'grupos':>7}{'banderas':>9}{'monedas':>8}{'unidades':>9}{'con foto':>9}{'enlace':>7}{'ID':>6}"
    escribe(cabecera)
    escribe("-" * len(cabecera))
    categorias = list(dict.fromkeys(g.categoria for g in libro.grupos))
    filas = []
    for cat in categorias + [None]:
        gs = [g for g in libro.grupos if cat is None or g.categoria == cat]
        ms = [m for m in libro.monedas if cat is None or m.categoria == cat]
        filas.append((cat or "TOTAL", len(gs), sum(bool(g.bandera) for g in gs), len(ms), sum(len(m.anios) for m in ms),
                      sum(bool(m.imagen) for m in ms), sum(bool(m.enlace) for m in ms), sum(bool(m.numista_id) for m in ms)))
    for i, f in enumerate(filas):
        if i == len(filas) - 1:
            escribe("-" * len(cabecera))
        escribe(f"{f[0]:<22}{f[1]:>7}{f[2]:>9}{f[3]:>8}{f[4]:>9}{f[5]:>9}{f[6]:>7}{f[7]:>6}")

    anios = [a for m in libro.monedas for a in m.anios if a]
    if anios:
        siglos = Counter(f"s. {(a - 1) // 100 + 1}" for a in anios)
        escribe(f"\nAños: de {min(anios)} a {max(anios)}. Unidades sin año: "
                f"{sum(a is None for m in libro.monedas for a in m.anios)}")
        escribe("Por siglo: " + ", ".join(f"{s}: {n}" for s, n in sorted(siglos.items())))
    varias = [m for m in libro.monedas if len(m.anios) > 1]
    escribe(f"Monedas con varias unidades: {len(varias)} (suman {sum(len(m.anios) for m in varias)} unidades)")
    paises = sorted({g.pais for g in libro.grupos})
    escribe(f"Países distintos: {len(paises)}")
    por_continente = Counter()
    for m in libro.monedas:
        continente = next((g.continente for g in libro.grupos if g.categoria == m.categoria and g.nombre == m.grupo), None)
        por_continente[continente or "sin continente"] += len(m.unidades)
    escribe("Unidades por continente: " + ", ".join(f"{c}: {n}" for c, n in por_continente.most_common()))

    por_monarca = defaultdict(Counter)
    for m in libro.monedas:
        for u in m.unidades:
            if u.monarca:
                por_monarca[m.pais][u.monarca] += 1
    if por_monarca:
        escribe("\nUnidades por monarca:")
        for pais, cuenta in por_monarca.items():
            escribe(f"  {pais}: " + ", ".join(f"{n} {k}" for n, k in cuenta.items()))
    por_ceca = Counter(f"{u.ceca} {u.ceca_nombre}" for m in libro.monedas for u in m.unidades if u.ceca)
    if por_ceca:
        escribe("Unidades por ceca: " + ", ".join(f"{c}: {n}" for c, n in sorted(por_ceca.items())))

    repetidos = Counter(m.numista_id for m in libro.monedas if m.numista_id)
    repetidos = {i: n for i, n in repetidos.items() if n > 1}
    if repetidos:
        escribe(f"\nMismo ID de Numista en varias monedas ({len(repetidos)}). Bien si es la misma moneda de otro año;"
                " si son valores distintos, el enlace se copió mal:")
        for i in sorted(repetidos):
            escribe(f"  {i}: " + " | ".join(f"{m.categoria} {m.celda} '{m.titulo}'" for m in libro.monedas if m.numista_id == i))

    tipos = defaultdict(list)
    for m in libro.monedas:
        for aviso in m.avisos:
            tipo, _, detalle = aviso.partition(" · ")
            tipos[tipo].append((m, detalle))
    escribe("\nAvisos por moneda:")
    for tipo, casos in sorted(tipos.items(), key=lambda t: -len(t[1])):
        escribe(f"  {tipo} ({len(casos)})")
        for m, detalle in casos:
            escribe(f"     {m.categoria} {m.celda} · {m.grupo} · '{m.titulo}'" + (f" — {detalle}" if detalle else ""))
    if libro.avisos:
        escribe("\nOtros avisos:")
        for aviso in libro.avisos:
            escribe(f"  {aviso}")

    notas = [m for m in libro.monedas if m.notas]
    if notas:
        escribe("\nTextos sueltos tomados como nota de la moneda de encima:")
        for m in notas:
            escribe(f"  {m.categoria} {m.celda} '{m.titulo}' ← {'; '.join(m.notas)}")

    if todo:
        escribe("\nTodas las monedas:")
        for m in libro.monedas:
            escribe(f"  {m.categoria} {m.celda} · {m.pais} · {m.titulo} · [{describir_unidades(m)}] · "
                    f"Numista {m.numista_id or '-'} · {'foto' if m.imagen else 'SIN FOTO'}")
    return "\n".join(lineas)


def describir_unidades(m: excel.Moneda) -> str:
    """ "1950 F Stuttgart · Federico IX, 1984 J Hamburgo" """
    partes = []
    for u in m.unidades:
        texto = str(u.anio or "?")
        if u.ceca:
            texto += f" {u.ceca} {u.ceca_nombre}"
        if u.monarca:
            texto += f" · {u.monarca}"
        partes.append(texto)
    return ", ".join(partes)


def miniatura(datos: bytes, lado: int) -> bytes:
    """JPEG de como mucho `lado` píxeles. Lanza OSError si la imagen está dañada."""
    with Image.open(io.BytesIO(datos)) as img:
        img.thumbnail((lado, lado))
        if img.mode not in ("RGB", "L"):
            fondo = Image.new("RGB", img.size, "white")
            fondo.paste(img, mask=img.convert("RGBA").split()[-1])
            img = fondo
        salida = io.BytesIO()
        img.convert("RGB").save(salida, "JPEG", quality=80)
    return salida.getvalue()


def comprobar_imagenes(libro: excel.Libro, ruta_excel: str, lado: int = 260) -> dict:
    """Abre todas las imágenes. Devuelve {ruta: miniatura} y anota las dañadas como aviso."""
    zf = zipfile.ZipFile(ruta_excel)
    miniaturas = {}
    for cosa in [*libro.grupos, *libro.monedas]:
        ruta = cosa.bandera if isinstance(cosa, excel.Grupo) else cosa.imagen
        if not ruta or ruta in miniaturas:
            continue
        try:
            miniaturas[ruta] = miniatura(zf.read(ruta), lado)
        except OSError as error:
            miniaturas[ruta] = None
            if isinstance(cosa, excel.Grupo):
                libro.avisos.append(f"{cosa.categoria}: la bandera de '{cosa.nombre}' está dañada ({error})")
            else:
                cosa.avisos.append(f"imagen dañada · {ruta.rsplit('/', 1)[-1]}: {error}")
    return miniaturas


def _img(miniaturas: dict, ruta: str | None) -> str:
    if not miniaturas.get(ruta):
        return ""
    return f'<img src="data:image/jpeg;base64,{base64.b64encode(miniaturas[ruta]).decode()}" alt="">'


def informe_html(libro: excel.Libro, miniaturas: dict, destino: str) -> None:
    """Página con cada grupo (y su bandera) y cada moneda con su foto, para revisar a ojo el emparejamiento."""
    e = html.escape
    partes = ["""<!DOCTYPE html><html lang="es"><meta charset="utf-8"><title>Monedillas · informe de importación</title>
<style>
body{font:14px/1.4 system-ui,sans-serif;margin:24px;color:#222;background:#faf8f3}
h1{font-size:22px}h2{margin-top:40px;border-bottom:2px solid #b08d3c}
.grupo{margin:18px 0 6px;display:flex;align-items:center;gap:10px}.grupo img{height:44px;border:1px solid #ddd}
.grupo h3{margin:0;font-size:16px}.grupo small{color:#777}
.monedas{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px}
.m{background:#fff;border:1px solid #e3ddd0;border-radius:8px;padding:8px;font-size:12.5px}
.m img{width:100%;height:130px;object-fit:contain}
.m .sin{height:130px;display:grid;place-items:center;background:#f3efe6;color:#a33}
.t{font-weight:600}.c{color:#888;font-size:11px}.av{color:#a33;font-size:11.5px}.no{color:#555;font-style:italic}
a{color:#2c5d8a}
</style><h1>Monedillas · informe de importación</h1>
<p>Nada se ha guardado todavía. Revisa que cada foto corresponda a su moneda y que la imagen junto a cada país sea su bandera o escudo.</p>"""]
    categoria = None
    for g in libro.grupos:
        if g.categoria != categoria:
            categoria = g.categoria
            partes.append(f"<h2>{e(categoria)}</h2>")
        pais = f" <small>· país: {e(g.pais)}</small>" if g.pais != g.nombre else ""
        partes.append(f'<div class="grupo">{_img(miniaturas, g.bandera) or "<small>(sin bandera)</small>"}'
                      f"<h3>{e(g.nombre)}</h3>{pais}</div><div class='monedas'>")
        for m in (m for m in libro.monedas if m.categoria == g.categoria and m.grupo == g.nombre):
            foto = _img(miniaturas, m.imagen) or '<div class="sin">sin foto</div>'
            anios = describir_unidades(m)
            enlace = (f'<a href="{e(m.enlace)}" target="_blank">Numista {m.numista_id or "(sin ID)"}</a>'
                      if m.enlace else "sin enlace")
            partes.append(
                f'<div class="m">{foto}<div class="t">{e(m.titulo)}</div>'
                f"<div>{len(m.anios)} ud. · {e(anios)}</div><div>{enlace}</div>"
                + "".join(f'<div class="no">{e(n)}</div>' for n in m.notas)
                + "".join(f'<div class="av">⚠ {e(a)}</div>' for a in m.avisos)
                + f'<div class="c">{e(m.celda)}</div></div>'
            )
        partes.append("</div>")
    with open(destino, "w", encoding="utf-8") as f:
        f.write("\n".join(partes))


def guardar(libro: excel.Libro, ruta_excel: str, conn, carpeta: Path, reemplazar: bool = False) -> dict:
    """Escribe el libro en la base de datos, en una sola transacción. Devuelve los recuentos."""
    ya = conn.execute("SELECT COUNT(*) FROM monedas").fetchone()[0]
    if ya and not reemplazar:
        raise SystemExit(f"La base de datos ya tiene {ya} monedas. Usa --reemplazar para borrarlas e importar de nuevo.")
    zf = zipfile.ZipFile(ruta_excel)
    imagenes_guardadas = {}

    def imagen(ruta: str | None) -> str | None:
        if not ruta:
            return None
        if ruta not in imagenes_guardadas:
            try:
                imagenes_guardadas[ruta] = imagenes.guardar(zf.read(ruta), carpeta)
            except OSError:
                imagenes_guardadas[ruta] = None  # dañada: ya sale en el informe
        return imagenes_guardadas[ruta]

    with conn:
        if reemplazar:
            for tabla in ("unidades", "monedas", "grupos", "paises", "categorias"):
                conn.execute(f"DELETE FROM {tabla}")
        categorias, paises_id, grupos_id = {}, {}, {}
        for orden, g in enumerate(libro.grupos):
            if g.categoria not in categorias:
                categorias[g.categoria] = conn.execute(
                    "INSERT INTO categorias (nombre, orden) VALUES (?, ?)", (g.categoria, len(categorias))).lastrowid
            if g.pais not in paises_id:
                paises_id[g.pais] = conn.execute(
                    "INSERT INTO paises (nombre, continente) VALUES (?, ?)", (g.pais, g.continente)).lastrowid
            grupos_id[(g.categoria, g.nombre)] = conn.execute(
                "INSERT INTO grupos (categoria_id, nombre, pais_id, bandera, orden) VALUES (?, ?, ?, ?, ?)",
                (categorias[g.categoria], g.nombre, paises_id[g.pais], imagen(g.bandera), orden)).lastrowid
        for orden, m in enumerate(libro.monedas):
            replica = any(a.startswith("es una réplica") for a in m.avisos)
            moneda_id = conn.execute(
                "INSERT INTO monedas (grupo_id, titulo, numista_id, enlace, imagen, notas, es_replica, orden)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (grupos_id[(m.categoria, m.grupo)], m.titulo, m.numista_id, m.enlace, imagen(m.imagen),
                 "; ".join(m.notas), int(replica), orden)).lastrowid
            conn.executemany(
                "INSERT INTO unidades (moneda_id, anio, ceca, ceca_nombre, monarca) VALUES (?, ?, ?, ?, ?)",
                [(moneda_id, u.anio, u.ceca, u.ceca_nombre, u.monarca) for u in m.unidades])

    cuenta = lambda tabla: conn.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]
    return {t: cuenta(t) for t in ("categorias", "paises", "grupos", "monedas", "unidades")} | {
        "imagenes": sum(1 for n in imagenes_guardadas.values() if n)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("excel")
    parser.add_argument("--html", help="escribe además una página con las fotos para revisar")
    parser.add_argument("--todo", action="store_true", help="lista cada moneda en la terminal")
    parser.add_argument("--confirmar", action="store_true", help="guarda en la base de datos (data/monedas.db)")
    parser.add_argument("--reemplazar", action="store_true", help="con --confirmar: borra lo que haya y vuelve a importar")
    args = parser.parse_args()

    libro = excel.leer(args.excel)
    miniaturas = comprobar_imagenes(libro, args.excel)
    print(informe(libro, args.todo))
    if args.html:
        informe_html(libro, miniaturas, args.html)
        print(f"\nInforme con fotos: {args.html}")
    if not args.confirmar:
        print("\nModo informe: no se ha guardado nada. Para guardar, añade --confirmar.")
        return
    conn = db.conectar()
    recuentos = guardar(libro, args.excel, conn, db.carpeta_imagenes(), args.reemplazar)
    print(f"\nGuardado en {db.ruta_bd()}: " + ", ".join(f"{n} {t}" for t, n in recuentos.items()))


if __name__ == "__main__":
    main()
