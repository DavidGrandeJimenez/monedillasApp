"""Rutas de la Biblioteca (/api/biblioteca/...). Misma seguridad que las de monedas: leer es público (con la
API_KEY de la función de Pages) y cambiar exige la sesión. Las portadas se guardan junto a las fotos de monedas y
se sirven por /api/imagenes/."""
import base64
import binascii
import re
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, field_validator, model_validator

from api.acceso import comprobar_clave, exigir_sesion
from biblioteca import db as bdb
from biblioteca import externo, igdb, obras, openlibrary, sitios, tmdb
from monedas import db as mdb

MAX_IMAGEN = 10 * 1024 * 1024
FECHA = re.compile(r"^\d{4}(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?$")

Lectura = [Depends(comprobar_clave)]
Escritura = [Depends(comprobar_clave), Depends(exigir_sesion)]

rutas = APIRouter(prefix="/api/biblioteca")


def bd():
    conn = bdb.conectar(crear=False)
    try:
        yield conn
    finally:
        conn.close()


class PortadaEntrada(BaseModel):
    """La portada llega como URL de Open Library, TMDB o IGDB (se descarga aquí) o como fichero en base64."""
    url: str | None = Field(default=None, max_length=500)
    datos_base64: str | None = None

    @model_validator(mode="after")
    def una_de_dos(self):
        if bool(self.url) == bool(self.datos_base64):
            raise ValueError("Indica la URL de la portada o el fichero, uno de los dos")
        return self


class ObraEntrada(BaseModel):
    tipo: Literal[bdb.TIPOS]
    titulo: str = Field(min_length=1, max_length=200)
    titulo_original: str = Field(default="", max_length=200)
    anio: int | None = Field(default=None, ge=1, le=2100)
    autor: str = Field(default="", max_length=200)
    plataforma: str = Field(default="", max_length=100)
    temporadas: int | None = Field(default=None, ge=1, le=200)
    paginas: int | None = Field(default=None, ge=1, le=50000)
    descripcion: str = Field(default="", max_length=6000)
    notas: str = Field(default="", max_length=4000)
    estado: Literal[bdb.ESTADOS] = "terminado"
    fecha: str | None = None
    enlace: str | None = Field(default=None, max_length=500)
    generos: list[str] = Field(default=[], max_length=20)
    etiquetas: list[str] = Field(default=[], max_length=30)
    portada: PortadaEntrada | None = None
    quitar_portada: bool = False

    @field_validator("titulo", "titulo_original", "autor", "plataforma")
    @classmethod
    def sin_espacios(cls, v: str) -> str:
        v = " ".join(v.split())
        return v

    @field_validator("titulo")
    @classmethod
    def con_titulo(cls, v: str) -> str:
        if not v:
            raise ValueError("Falta el título")
        return v

    @field_validator("fecha")
    @classmethod
    def fecha_valida(cls, v: str | None) -> str | None:
        v = (v or "").strip() or None
        if v and not FECHA.match(v):
            raise ValueError("La fecha va como AAAA, AAAA-MM o AAAA-MM-DD")
        return v

    @field_validator("generos", "etiquetas")
    @classmethod
    def terminos_cortos(cls, v: list[str]) -> list[str]:
        if any(len(t) > 60 for t in v):
            raise ValueError("Cada género o etiqueta, como mucho 60 letras")
        return v

    @field_validator("enlace")
    @classmethod
    def enlace_web(cls, v: str | None) -> str | None:
        v = (v or "").strip() or None
        if v and not re.match(r"^https?://", v):
            raise ValueError("El enlace tiene que empezar por http:// o https://")
        return v


def _portada(p: PortadaEntrada | None) -> str | None:
    if not p:
        return None
    if p.url:
        datos = externo.descargar_portada(p.url)
    else:
        try:
            datos = base64.b64decode(p.datos_base64.split(",")[-1], validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("El fichero de la portada no es válido")
        if len(datos) > MAX_IMAGEN:
            raise ValueError("La portada pasa de 10 MB")
    return obras.guardar_portada(datos, mdb.carpeta_imagenes())


def _datos(e: ObraEntrada) -> dict:
    return e.model_dump(exclude={"portada", "quitar_portada"})


@rutas.get("/obras", dependencies=Lectura)
def listar(conn=Depends(bd)):
    lista = obras.todas(conn)
    return {"total": len(lista), "obras": lista}


@rutas.get("/obras/{obra_id}", dependencies=Lectura)
def ficha(obra_id: int, conn=Depends(bd)):
    return obras.una(conn, obra_id)


@rutas.post("/obras", dependencies=Escritura, status_code=201)
def crear(entrada: ObraEntrada, conn=Depends(bd)):
    return obras.crear(conn, _datos(entrada), _portada(entrada.portada))


@rutas.put("/obras/{obra_id}", dependencies=Escritura)
def actualizar(obra_id: int, entrada: ObraEntrada, conn=Depends(bd)):
    obras.una(conn, obra_id)  # que no se guarde la portada de una obra que no existe
    return obras.actualizar(conn, obra_id, _datos(entrada), _portada(entrada.portada), entrada.quitar_portada)


@rutas.delete("/obras/{obra_id}", dependencies=Escritura, status_code=204)
def borrar(obra_id: int, conn=Depends(bd)):
    obras.borrar(conn, obra_id)


# Sitios: restaurantes, tiendas, museos... Van aparte de las obras, en su propia tabla.


class SitioEntrada(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    categoria: str = Field(min_length=1, max_length=60)
    observaciones: str = Field(default="", max_length=4000)
    zona: str = Field(default="", max_length=100)
    direccion: str = Field(default="", max_length=300)
    url: str | None = Field(default=None, max_length=500)

    @field_validator("nombre", "categoria", "zona", "direccion")
    @classmethod
    def sin_espacios(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("nombre")
    @classmethod
    def con_nombre(cls, v: str) -> str:
        if not v:
            raise ValueError("Falta el nombre")
        return v

    @field_validator("categoria")
    @classmethod
    def con_categoria(cls, v: str) -> str:
        if not v:
            raise ValueError("Falta la categoría")
        return v

    @field_validator("observaciones")
    @classmethod
    def recortar(cls, v: str) -> str:
        return v.strip()

    @field_validator("url")
    @classmethod
    def url_web(cls, v: str | None) -> str | None:
        v = (v or "").strip() or None
        if v and not re.match(r"^https?://", v):
            raise ValueError("La web tiene que empezar por http:// o https://")
        return v


@rutas.get("/sitios", dependencies=Lectura)
def listar_sitios(conn=Depends(bd)):
    lista = sitios.todos(conn)
    return {"total": len(lista), "sitios": lista}


@rutas.post("/sitios", dependencies=Escritura, status_code=201)
def crear_sitio(entrada: SitioEntrada, conn=Depends(bd)):
    return sitios.crear(conn, entrada.model_dump())


@rutas.put("/sitios/{sitio_id}", dependencies=Escritura)
def actualizar_sitio(sitio_id: int, entrada: SitioEntrada, conn=Depends(bd)):
    return sitios.actualizar(conn, sitio_id, entrada.model_dump())


@rutas.delete("/sitios/{sitio_id}", dependencies=Escritura, status_code=204)
def borrar_sitio(sitio_id: int, conn=Depends(bd)):
    sitios.borrar(conn, sitio_id)


# Buscar fichas fuera para rellenarlas: libros en Open Library, películas y series en TMDB, videojuegos en IGDB.
# Solo con sesión, para que nadie use la Raspberry (y sus claves) como buscador.


@rutas.get("/buscar", dependencies=Escritura)
def buscar(tipo: Literal[bdb.TIPOS], q: str = Query(max_length=150), conn=Depends(bd)):
    q = q.strip()
    if len(q) < 2:
        raise ValueError("Escribe al menos dos letras para buscar")
    if tipo == "libro":
        resultados = openlibrary.buscar(conn, q)
    elif tipo == "videojuego":
        resultados = igdb.buscar(conn, q)
    else:
        resultados = tmdb.buscar(conn, tipo, q)
    return {"resultados": resultados}


@rutas.get("/detalle", dependencies=Escritura)
def detalle(tipo: Literal[bdb.TIPOS], ref: str = Query(max_length=40), conn=Depends(bd)):
    """Lo que la búsqueda no trae (descripción, géneros, dirección...). La web lo junta con el resultado elegido."""
    if tipo == "libro":
        return openlibrary.detalle(conn, ref)
    if tipo == "videojuego":
        return igdb.detalle(conn, ref)
    return tmdb.detalle(conn, tipo, ref)
