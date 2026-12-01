"""Seguridad de la API.

1. X-Api-Key en todas las rutas salvo /api/salud: la clave que solo conoce la función de Cloudflare Pages. Así
   nadie puede usar la Raspberry directamente aunque encuentre su dirección de Tailscale Funnel.
2. Para escribir (añadir, editar, borrar) hace falta además una sesión: Authorization: Bearer <token>. El token se
   obtiene con la contraseña (POST /api/sesion), caduca a los 30 días y va firmado con TOKEN_SECRET; cambiar el
   secreto cierra todas las sesiones.
3. Tras 5 contraseñas fallidas desde la misma IP en 15 minutos, esa IP espera.

Solo en desarrollo (MONEDAS_DESARROLLO=1) se entra sin clave ni sesión.

Para generar el hash de la contraseña:  python -m api.acceso
"""
import base64
import getpass
import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque

from dotenv import load_dotenv
from fastapi import Header, HTTPException, Request

DURACION_SESION = 30 * 24 * 3600
MAX_FALLOS, VENTANA_FALLOS = 5, 15 * 60


class Config:
    """Se lee del entorno al arrancar; los tests la cambian con monkeypatch."""
    desarrollo = False
    api_key = hash_contrasena = token_secret = ""

    @classmethod
    def recargar(cls):
        cls.desarrollo = os.getenv("MONEDAS_DESARROLLO") == "1"
        cls.api_key = (os.getenv("API_KEY") or "").strip()
        cls.hash_contrasena = (os.getenv("ADMIN_PASSWORD_HASH") or "").strip()
        cls.token_secret = (os.getenv("TOKEN_SECRET") or "").strip()

    @classmethod
    def faltan(cls) -> list[str]:
        valores = {"API_KEY": cls.api_key, "ADMIN_PASSWORD_HASH": cls.hash_contrasena, "TOKEN_SECRET": cls.token_secret}
        return [n for n, v in valores.items() if not v]


load_dotenv()
Config.recargar()


# ---------------------------------------------------------------- contraseña


def hash_de(contrasena: str, sal: bytes | None = None) -> str:
    """scrypt:<sal>:<hash>, en base64. Sin '$', que algunos lectores de .env intentan expandir."""
    sal = sal or secrets.token_bytes(16)
    clave = hashlib.scrypt(contrasena.encode(), salt=sal, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt:{base64.b64encode(sal).decode()}:{base64.b64encode(clave).decode()}"


def contrasena_correcta(contrasena: str, guardado: str) -> bool:
    try:
        tipo, sal, _ = guardado.split(":")
        if tipo != "scrypt":
            return False
        return hmac.compare_digest(hash_de(contrasena, base64.b64decode(sal)), guardado)
    except ValueError:
        return False


# ---------------------------------------------------------------- sesiones


def _firma(caduca: int) -> str:
    return hmac.new(Config.token_secret.encode(), f"sesion.{caduca}".encode(), hashlib.sha256).hexdigest()


def crear_token(ahora: float | None = None) -> tuple[str, int]:
    caduca = int((ahora or time.time()) + DURACION_SESION)
    return f"{caduca}.{_firma(caduca)}", caduca


def token_valido(token: str, ahora: float | None = None) -> bool:
    try:
        caduca_txt, firma = token.split(".")
        caduca = int(caduca_txt)
    except ValueError:
        return False
    return bool(Config.token_secret) and caduca > (ahora or time.time()) and hmac.compare_digest(firma, _firma(caduca))


# ---------------------------------------------------------------- intentos fallidos

_fallos: dict[str, deque] = defaultdict(deque)


def ip_de(request: Request) -> str:
    # La función de Pages reenvía la IP real del visitante; si no, la de la conexión
    return request.headers.get("x-cliente-ip") or (request.client.host if request.client else "?")


def comprobar_intentos(ip: str, ahora: float | None = None) -> None:
    ahora = ahora or time.time()
    fallos = _fallos[ip]
    while fallos and fallos[0] < ahora - VENTANA_FALLOS:
        fallos.popleft()
    if len(fallos) >= MAX_FALLOS:
        espera = int(fallos[0] + VENTANA_FALLOS - ahora) // 60 + 1
        raise HTTPException(429, f"Demasiados intentos. Prueba otra vez dentro de {espera} min")


def anotar_fallo(ip: str, ahora: float | None = None) -> None:
    _fallos[ip].append(ahora or time.time())


# ---------------------------------------------------------------- dependencias de FastAPI


def comprobar_clave(x_api_key: str = Header(default="")) -> None:
    if Config.desarrollo:
        return
    faltan = Config.faltan()
    if faltan:
        raise HTTPException(503, f"Falta configuración en el .env de la Raspberry Pi: {', '.join(faltan)}")
    if not hmac.compare_digest(x_api_key.encode(), Config.api_key.encode()):
        raise HTTPException(401, "Clave de API incorrecta")


def sesion_activa(authorization: str) -> bool:
    if Config.desarrollo:
        return True
    tipo, _, token = (authorization or "").partition(" ")
    return tipo.lower() == "bearer" and token_valido(token.strip())


def exigir_sesion(authorization: str = Header(default="")) -> None:
    if not sesion_activa(authorization):
        raise HTTPException(401, "Entra con la contraseña para hacer cambios")


if __name__ == "__main__":
    primera = getpass.getpass("Contraseña nueva: ")
    if len(primera) < 8 or primera != getpass.getpass("Repítela: "):
        raise SystemExit("No coinciden o tiene menos de 8 caracteres")
    print(f"ADMIN_PASSWORD_HASH={hash_de(primera)}")
    print(f"TOKEN_SECRET={secrets.token_urlsafe(32)}")
