"""Guarda fotos de monedas y banderas en WebP, en dos tamaños.

El nombre es el hash del contenido original: la misma foto se guarda una sola vez y, como el nombre cambia si
cambia la foto, el navegador puede cachearla para siempre.
  <hash>.webp     hasta 800 px, para la ficha
  <hash>-m.webp   hasta 300 px, para listas y cuadrículas
"""
import hashlib
import io
from pathlib import Path

from PIL import Image

TAMANOS = {"": 800, "-m": 300}


def _webp(img: Image.Image, lado: int) -> bytes:
    copia = img.copy()
    copia.thumbnail((lado, lado))
    salida = io.BytesIO()
    copia.save(salida, "WEBP", quality=82, method=4)
    return salida.getvalue()


def guardar(datos: bytes, carpeta: Path) -> str:
    """Guarda la imagen y devuelve su nombre base (sin sufijo ni extensión). Lanza OSError si está dañada."""
    nombre = hashlib.sha256(datos).hexdigest()[:20]
    carpeta.mkdir(parents=True, exist_ok=True)
    if all((carpeta / f"{nombre}{sufijo}.webp").exists() for sufijo in TAMANOS):
        return nombre
    with Image.open(io.BytesIO(datos)) as img:
        img.load()
        # Las transparencias se conservan (WebP las admite); el resto, a RGB
        img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
        for sufijo, lado in TAMANOS.items():
            (carpeta / f"{nombre}{sufijo}.webp").write_bytes(_webp(img, lado))
    return nombre
