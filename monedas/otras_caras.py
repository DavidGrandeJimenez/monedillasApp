"""Trae de Numista la foto de la otra cara de las monedas que ya están en la colección.

Las fotos del Excel salieron de Numista, así que se sabe qué cara es cada una comparándola con el anverso y el
reverso de su ficha: la que no se parece es la otra. Si las dos se parecen o ninguna, se deja sin tocar y se avisa.

    python -m monedas.otras_caras               # informe: qué haría, sin guardar nada
    python -m monedas.otras_caras --confirmar   # guarda las fotos
    python -m monedas.otras_caras --limite 200  # solo las 200 primeras (la clave gratuita tiene cuota mensual)

Hace falta NUMISTA_API_KEY en el entorno o en .env. Las fichas de Numista quedan en caché 30 días: repetir no gasta
cuota.
"""
import argparse
import io
import sys

from dotenv import load_dotenv
from PIL import Image, ImageOps

from monedas import db, numista
from monedas.coleccion import cambiar_imagen

PARECIDA = 12  # diferencias (de 64) por debajo de las cuales dos fotos son la misma cara
MARGEN = 8  # lo que tiene que distar la otra cara más que la parecida


def huella(img: Image.Image) -> int:
    """dHash de 64 bits del centro de la foto en gris: aguanta cambios de tamaño, compresión y brillo."""
    img = ImageOps.exif_transpose(img).convert("L")
    lado = min(img.size)
    x, y = (img.width - lado) // 2, (img.height - lado) // 2
    img = img.crop((x, y, x + lado, y + lado))
    img = img.crop((lado // 8, lado // 8, lado - lado // 8, lado - lado // 8)).resize((9, 8), Image.LANCZOS)
    px = img.tobytes()
    bits = 0
    for fila in range(8):
        for col in range(8):
            bits = (bits << 1) | (px[fila * 9 + col] > px[fila * 9 + col + 1])
    return bits


def distancia(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def huella_de(datos: bytes) -> int:
    with Image.open(io.BytesIO(datos)) as img:
        return huella(img)


def elegir(propia: int, anverso: int | None, reverso: int | None) -> tuple[str | None, str]:
    """Qué cara de Numista es la otra ('anverso' o 'reverso') y por qué; None si no está claro."""
    if anverso is None or reverso is None:
        return None, "Numista no tiene foto de las dos caras"
    da, dr = distancia(propia, anverso), distancia(propia, reverso)
    cerca, lejos = min(da, dr), max(da, dr)
    if cerca > PARECIDA:
        return None, f"la foto no se parece a ninguna cara de Numista ({da}/{dr})"
    if lejos - cerca < MARGEN:
        return None, f"las dos caras se parecen a la foto ({da}/{dr})"
    return ("reverso" if da < dr else "anverso"), f"{da}/{dr}"


def procesar(conn, carpeta, confirmar=False, limite=None, cliente=None, salida=sys.stdout) -> dict:
    filas = conn.execute("""SELECT id, titulo, numista_id, imagen FROM monedas
                            WHERE numista_id IS NOT NULL AND imagen IS NOT NULL AND imagen_otra IS NULL
                            ORDER BY id""").fetchall()
    if limite:
        filas = filas[:limite]
    recuento = {"guardadas": 0, "dudosas": 0, "errores": 0, "revisadas": len(filas)}
    for f in filas:
        try:
            ficha = numista.tipo(conn, str(f["numista_id"]), cliente)
            with Image.open(carpeta / f"{f['imagen']}-m.webp") as img:
                propia = huella(img)
            caras = {k: ficha[k] for k in ("anverso", "reverso")}
            huellas = {k: huella_de(numista.descargar_imagen(c["miniatura"], cliente)) if c else None
                       for k, c in caras.items()}
            otra, motivo = elegir(propia, huellas["anverso"], huellas["reverso"])
            if not otra:
                recuento["dudosas"] += 1
                print(f"  ? {f['id']:>4} {f['titulo']}: {motivo}", file=salida)
                continue
            if confirmar:
                cambiar_imagen(conn, f["id"], numista.descargar_imagen(caras[otra]["imagen"], cliente), carpeta, otra=True)
            recuento["guardadas"] += 1
            print(f"  + {f['id']:>4} {f['titulo']}: la otra cara es el {otra} ({motivo})", file=salida)
        except (numista.ErrorNumista, LookupError, ValueError, OSError) as e:
            recuento["errores"] += 1
            print(f"  ! {f['id']:>4} {f['titulo']}: {e}", file=salida)
            if "cuota" in str(e) or "clave" in str(e):
                print("Se para aquí. Al volver a lanzarlo sigue con las que falten.", file=salida)
                break
    verbo = "guardadas" if confirmar else "que se guardarían (falta --confirmar)"
    print(f"\n{recuento['revisadas']} revisadas: {recuento['guardadas']} {verbo}, {recuento['dudosas']} dudosas,"
          f" {recuento['errores']} con error.", file=salida)
    return recuento


def main(argv=None):
    load_dotenv()
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--confirmar", action="store_true", help="guardar las fotos (sin esto solo informa)")
    p.add_argument("--limite", type=int, help="revisar como mucho este número de monedas")
    args = p.parse_args(argv)
    conn = db.conectar()
    procesar(conn, db.carpeta_imagenes(), args.confirmar, args.limite)


if __name__ == "__main__":
    main()
