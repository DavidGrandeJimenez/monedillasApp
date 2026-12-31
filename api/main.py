"""API de Monedillas. Corre en la Raspberry Pi y es la única que toca el SQLite y las fotos.

Leer es público (con la API_KEY que pone la función de Cloudflare Pages); escribir exige además la sesión que se
obtiene con la contraseña. Ver api/acceso.py.

Arranque:  uvicorn api.main:app --host 127.0.0.1 --port 8002
"""
import base64
import logging
import binascii
import re
import sqlite3
from contextlib import asynccontextmanager
from typing import Literal
from urllib.parse import quote

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field, model_validator

from api import acceso, biblioteca
from api.acceso import Config, comprobar_clave, exigir_sesion
from biblioteca import db as biblioteca_db
from biblioteca.externo import ErrorExterno
from monedas import coleccion, db, etiquetas, imagenes, numista
from monedas.paises import CONTINENTES

MAX_IMAGEN = 10 * 1024 * 1024
NOMBRE_IMAGEN = re.compile(r"^[0-9a-f]{20}((-m)?\.webp|\.png)$")


@asynccontextmanager
async def ciclo_vida(_app):
    db.conectar().close()  # crea o migra el esquema
    biblioteca_db.conectar().close()
    yield


# La documentación interactiva solo en desarrollo: en la Pi la API está publicada en internet
app = FastAPI(
    title="Monedillas",
    lifespan=ciclo_vida,
    docs_url="/api/docs" if Config.desarrollo else None,
    openapi_url="/api/openapi.json" if Config.desarrollo else None,
    redoc_url=None,
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.include_router(biblioteca.rutas)


def bd():
    conn = db.conectar(crear=False)
    try:
        yield conn
    finally:
        conn.close()


@app.exception_handler(LookupError)
async def no_encontrado(_req, exc):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(ValueError)
async def no_valido(_req, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(FileExistsError)
async def ya_existe(_req, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(etiquetas.FaltaFuente)
async def falta_fuente(_req, exc):
    return JSONResponse({"detail": str(exc)}, status_code=503)


@app.exception_handler(numista.ErrorNumista)
async def fallo_numista(req, exc):
    # Que quede en journalctl el motivo, no solo el 502
    logging.getLogger("uvicorn.error").warning("Numista: %s (%s %s)", exc, req.method, req.url.path)
    return JSONResponse({"detail": str(exc)}, status_code=502)


@app.exception_handler(ErrorExterno)
async def fallo_externo(req, exc):
    # Open Library, AniList, TMDB o IGDB: que quede en journalctl el motivo
    logging.getLogger("uvicorn.error").warning("Biblioteca: %s (%s %s)", exc, req.method, req.url.path)
    return JSONResponse({"detail": str(exc)}, status_code=502)


@app.exception_handler(sqlite3.IntegrityError)
async def incoherente(_req, exc):
    detalle = "Ya existe uno con ese nombre" if "UNIQUE" in str(exc) else "Los datos no son coherentes"
    return JSONResponse({"detail": detalle}, status_code=409)


Lectura = [Depends(comprobar_clave)]
Escritura = [Depends(comprobar_clave), Depends(exigir_sesion)]


# ---------------------------------------------------------------- modelos


class UnidadEntrada(BaseModel):
    anio: int | None = Field(default=None, ge=1, le=2100)
    ceca: str | None = Field(default=None, max_length=3)
    ceca_nombre: str | None = Field(default=None, max_length=60)
    monarca: str | None = Field(default=None, max_length=80)


class ImagenEntrada(BaseModel):
    """La foto llega como URL de Numista (se descarga aquí) o como fichero subido en base64."""
    url: str | None = None
    datos_base64: str | None = None

    @model_validator(mode="after")
    def una_de_dos(self):
        if bool(self.url) == bool(self.datos_base64):
            raise ValueError("Indica la URL de la imagen o el fichero, uno de los dos")
        return self


class MonedaEntrada(BaseModel):
    grupo_id: int
    titulo: str = Field(min_length=1, max_length=200)
    descripcion: str = Field(default="", max_length=4000)
    numista_id: int | None = None
    enlace: str | None = Field(default=None, max_length=500)
    notas: str = Field(default="", max_length=2000)
    es_replica: bool = False
    unidades: list[UnidadEntrada] = Field(min_length=1, max_length=50)
    imagen: ImagenEntrada | None = None
    imagen_otra: ImagenEntrada | None = None  # la otra cara: si es Numista, la que no se eligió


class GrupoEntrada(BaseModel):
    categoria_id: int
    nombre: str = Field(min_length=1, max_length=100)
    pais_id: int | None = None
    pais_nombre: str | None = Field(default=None, max_length=100)
    continente: str | None = None


class GrupoCambio(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    pais_id: int


class EtiquetaGrupo(BaseModel):
    pais: str | None = Field(default=None, max_length=100)
    bandera: str | None = Field(default=None, max_length=100)


class BanderaEtiqueta(BaseModel):
    nombre: str = Field(min_length=1, max_length=60)
    datos_base64: str
    reemplazar: bool = False


class BanderaRenombrar(BaseModel):
    nombre: str = Field(min_length=1, max_length=60)


class Etiqueta(BaseModel):
    pais: str = Field(default="", max_length=60)
    bandera: str | None = Field(default=None, max_length=60)
    valor: str = Field(default="", max_length=30)
    unidad: str = Field(default="", max_length=40)
    año: str = Field(default="", max_length=30)
    copias: int = Field(default=1, ge=1, le=84)


class PedidoEtiquetas(BaseModel):
    nombre: str = Field(default="etiquetas", max_length=80)
    etiquetas: list[Etiqueta] = Field(min_length=1, max_length=840)


class PaisCambio(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    continente: str | None = None


class CategoriaEntrada(BaseModel):
    nombre: str = Field(min_length=1, max_length=60)


class SesionEntrada(BaseModel):
    contrasena: str = Field(min_length=1, max_length=200)


def _bytes_imagen(imagen: ImagenEntrada) -> bytes:
    if imagen.url:
        return numista.descargar_imagen(imagen.url)
    try:
        datos = base64.b64decode(imagen.datos_base64.split(",")[-1], validate=True)  # admite "data:image/...;base64,"
    except (binascii.Error, ValueError):
        raise ValueError("El fichero de la imagen no es válido")
    if len(datos) > MAX_IMAGEN:
        raise ValueError("La imagen pasa de 10 MB")
    return datos


# ---------------------------------------------------------------- públicas


@app.get("/api/salud")
def salud():
    return {"ok": True}


@app.get("/api/monedas", dependencies=Lectura)
def listar(
    conn=Depends(bd),
    categoria: int | None = None,
    pais: int | None = None,
    grupo: int | None = None,
    continente: str | None = None,
    siglo: int | None = None,
    anio_desde: int | None = None,
    anio_hasta: int | None = None,
    monarca: str | None = None,
    ceca: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    replicas: bool = True,
    orden: Literal[coleccion.ORDENES] = "excel",
    desc: bool = False,
):
    monedas = coleccion.filtrar(coleccion.todas(conn), categoria, pais, grupo, continente, siglo, anio_desde,
                                anio_hasta, monarca, ceca, q, replicas)
    monedas = coleccion.ordenar(monedas, orden, desc)
    return {"total": len(monedas), "unidades": sum(len(m["unidades"]) for m in monedas), "monedas": monedas}


@app.get("/api/monedas/{moneda_id}", dependencies=Lectura)
def ficha(moneda_id: int, conn=Depends(bd)):
    return coleccion.una(conn, moneda_id)


@app.get("/api/catalogos", dependencies=Lectura)
def catalogos(conn=Depends(bd)):
    return coleccion.catalogos(conn)


@app.get("/api/estadisticas", dependencies=Lectura)
def estadisticas(conn=Depends(bd)):
    return coleccion.estadisticas(conn)


@app.get("/api/imagenes/{nombre}", dependencies=Lectura)
def imagen(nombre: str):
    ruta = db.carpeta_imagenes() / nombre
    if not NOMBRE_IMAGEN.match(nombre) or not ruta.is_file():
        raise HTTPException(404, "No existe esa imagen")
    # El nombre es el hash del contenido: nunca cambia, así que se puede cachear para siempre
    return FileResponse(ruta, media_type="image/png" if nombre.endswith(".png") else "image/webp",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})


# ---------------------------------------------------------------- sesión


@app.post("/api/sesion", dependencies=Lectura)
def entrar(datos: SesionEntrada, request: Request):
    ip = acceso.ip_de(request)
    acceso.comprobar_intentos(ip)
    if not Config.desarrollo and not acceso.contrasena_correcta(datos.contrasena, Config.hash_contrasena):
        acceso.anotar_fallo(ip)
        raise HTTPException(401, "Contraseña incorrecta")
    token, caduca = acceso.crear_token()
    return {"token": token, "caduca": caduca}


@app.get("/api/sesion", dependencies=Lectura)
def estado_sesion(authorization: str = Header(default="")):
    return {"activa": acceso.sesion_activa(authorization)}


# ---------------------------------------------------------------- escritura


def _datos(entrada: MonedaEntrada) -> dict:
    return entrada.model_dump(exclude={"imagen", "imagen_otra"}) | {"unidades": [u.model_dump() for u in entrada.unidades]}


def _guardar_imagen(imagen: ImagenEntrada | None) -> str | None:
    if not imagen:
        return None
    try:
        return imagenes.guardar(_bytes_imagen(imagen), db.carpeta_imagenes())
    except OSError as e:
        raise ValueError("La imagen no se puede leer") from e


@app.post("/api/monedas", dependencies=Escritura, status_code=201)
def crear(entrada: MonedaEntrada, conn=Depends(bd)):
    return coleccion.crear(conn, _datos(entrada), _guardar_imagen(entrada.imagen), _guardar_imagen(entrada.imagen_otra))


@app.put("/api/monedas/{moneda_id}", dependencies=Escritura)
def actualizar(moneda_id: int, entrada: MonedaEntrada, conn=Depends(bd)):
    moneda = coleccion.actualizar(conn, moneda_id, _datos(entrada))
    for imagen, otra in ((entrada.imagen, False), (entrada.imagen_otra, True)):
        if imagen:
            moneda = coleccion.cambiar_imagen(conn, moneda_id, _bytes_imagen(imagen), db.carpeta_imagenes(), otra)
    return moneda


@app.put("/api/monedas/{moneda_id}/imagen", dependencies=Escritura)
def cambiar_imagen(moneda_id: int, entrada: ImagenEntrada, otra: bool = False, conn=Depends(bd)):
    """Con ?otra=true cambia la foto de la otra cara."""
    return coleccion.cambiar_imagen(conn, moneda_id, _bytes_imagen(entrada), db.carpeta_imagenes(), otra)


@app.delete("/api/monedas/{moneda_id}/imagen-otra", dependencies=Escritura)
def quitar_otra_cara(moneda_id: int, conn=Depends(bd)):
    return coleccion.quitar_otra_cara(conn, moneda_id)


@app.post("/api/monedas/{moneda_id}/intercambiar-caras", dependencies=Escritura)
def intercambiar_caras(moneda_id: int, conn=Depends(bd)):
    return coleccion.intercambiar_caras(conn, moneda_id)


@app.delete("/api/monedas/{moneda_id}", dependencies=Escritura, status_code=204)
def borrar(moneda_id: int, conn=Depends(bd)):
    coleccion.borrar(conn, moneda_id)


@app.post("/api/grupos", dependencies=Escritura, status_code=201)
def crear_grupo(entrada: GrupoEntrada, conn=Depends(bd)):
    return coleccion.crear_grupo(conn, entrada.categoria_id, entrada.nombre, entrada.pais_id, entrada.pais_nombre,
                                 entrada.continente)


@app.put("/api/grupos/{grupo_id}", dependencies=Escritura)
def actualizar_grupo(grupo_id: int, entrada: GrupoCambio, conn=Depends(bd)):
    return coleccion.actualizar_grupo(conn, grupo_id, entrada.nombre, entrada.pais_id)


@app.put("/api/grupos/{grupo_id}/etiqueta", dependencies=Escritura)
def cambiar_etiqueta_grupo(grupo_id: int, entrada: EtiquetaGrupo, conn=Depends(bd)):
    return coleccion.cambiar_etiqueta_grupo(conn, grupo_id, entrada.pais, entrada.bandera)


@app.put("/api/grupos/{grupo_id}/bandera", dependencies=Escritura)
def cambiar_bandera(grupo_id: int, entrada: ImagenEntrada, conn=Depends(bd)):
    if entrada.url:
        raise ValueError("Sube la bandera como fichero")
    return coleccion.cambiar_bandera(conn, grupo_id, _bytes_imagen(entrada), db.carpeta_imagenes())


# ---------------------------------------------------------------- etiquetas impresas


@app.get("/api/etiquetas/banderas", dependencies=Lectura)
def banderas_etiqueta(conn=Depends(bd)):
    return etiquetas.banderas(conn)


@app.post("/api/etiquetas/banderas", dependencies=Escritura, status_code=201)
def subir_bandera_etiqueta(entrada: BanderaEtiqueta, conn=Depends(bd)):
    datos = _bytes_imagen(ImagenEntrada(datos_base64=entrada.datos_base64))
    return etiquetas.subir_bandera(conn, entrada.nombre, datos, db.carpeta_imagenes(), entrada.reemplazar)


@app.put("/api/etiquetas/banderas/{nombre}", dependencies=Escritura)
def renombrar_bandera_etiqueta(nombre: str, entrada: BanderaRenombrar, conn=Depends(bd)):
    return etiquetas.renombrar_bandera(conn, nombre, entrada.nombre)


@app.delete("/api/etiquetas/banderas/{nombre}", dependencies=Escritura, status_code=204)
def borrar_bandera_etiqueta(nombre: str, conn=Depends(bd)):
    etiquetas.borrar_bandera(conn, nombre)


@app.post("/api/etiquetas/pdf", dependencies=Escritura)
def pdf_etiquetas(pedido: PedidoEtiquetas, conn=Depends(bd)):
    """Hojas A4 listas para imprimir. Las banderas que no están en el catálogo salen con el recuadro vacío y
    se dicen en la cabecera X-Banderas-Faltan (nombres separados por comas, en URL-encoding)."""
    if sum(e.copias for e in pedido.etiquetas) > 840:
        raise ValueError("Como mucho 10 hojas (840 etiquetas) de una vez")
    nombre = re.sub(r'[\\/:*?"<>|\n]+', " ", pedido.nombre).strip() or "etiquetas"
    pdf, faltan = etiquetas.generar_pdf(conn, nombre, [e.model_dump() for e in pedido.etiquetas], db.carpeta_imagenes())
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}.pdf",
        "X-Banderas-Faltan": ",".join(quote(f) for f in faltan),
    })


@app.put("/api/paises/{pais_id}", dependencies=Escritura)
def actualizar_pais(pais_id: int, entrada: PaisCambio, conn=Depends(bd)):
    return coleccion.actualizar_pais(conn, pais_id, entrada.nombre, entrada.continente)


@app.post("/api/categorias", dependencies=Escritura, status_code=201)
def crear_categoria(entrada: CategoriaEntrada, conn=Depends(bd)):
    return coleccion.crear_categoria(conn, entrada.nombre)


@app.get("/api/continentes", dependencies=Lectura)
def continentes():
    return CONTINENTES


# ---------------------------------------------------------------- Numista (solo con sesión: gasta cuota)


@app.get("/api/numista/buscar", dependencies=Escritura)
def numista_buscar(q: str = Query(max_length=100), pagina: int = Query(default=1, ge=1, le=50), conn=Depends(bd)):
    return numista.buscar(conn, q, pagina)


@app.get("/api/numista/tipo", dependencies=Escritura)
def numista_tipo(ref: str = Query(max_length=300), conn=Depends(bd)):
    return numista.tipo(conn, ref)


# Firmas de los formatos de imagen que sirve Numista
_FORMATOS = ((b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG", "image/png"), (b"GIF8", "image/gif"))


@app.get("/api/numista/foto", dependencies=Lectura)
def numista_foto(url: str = Query(max_length=500)):
    """Una foto de Numista servida desde aquí, para las miniaturas al elegir cara y en la búsqueda.

    El navegador no puede pedirla directamente: Cloudflare (delante de Numista) a veces responde a las fotos
    incrustadas en otra web con una comprobación anti-robots que las bloquea. Solo admite fotos de numista.com y no
    gasta cuota de la API. Sin sesión porque una <img> no envía la cabecera Authorization.
    """
    datos = numista.descargar_imagen(url)
    tipo = next((t for firma, t in _FORMATOS if datos.startswith(firma)), None)
    if tipo is None and datos[:4] == b"RIFF" and datos[8:12] == b"WEBP":
        tipo = "image/webp"
    if tipo is None:
        raise numista.ErrorNumista("Numista no ha devuelto una imagen")
    return Response(datos, media_type=tipo, headers={"Cache-Control": "public, max-age=86400"})
