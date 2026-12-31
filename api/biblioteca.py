"""Rutas de la Biblioteca (/api/biblioteca/...). Misma seguridad que las de monedas: leer es público (con la
API_KEY de la función de Pages) y cambiar exige la sesión. Las anotaciones son privadas: también leerlas la exige. Las portadas se guardan junto a las fotos de monedas y
se sirven por /api/imagenes/."""
import base64
import binascii
import re
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, field_validator, model_validator

from api.acceso import comprobar_clave, exigir_sesion
from biblioteca import db as bdb
from biblioteca import anilist, anotaciones, externo, igdb, obras, openlibrary, recetas, sitios, tmdb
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
    """La portada llega como URL de Open Library, AniList, TMDB o IGDB (se descarga aquí) o como fichero en base64."""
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


def _decodificar(datos_base64: str, que: str) -> bytes:
    try:
        datos = base64.b64decode(datos_base64.split(",")[-1], validate=True)
    except (binascii.Error, ValueError):
        raise ValueError(f"El fichero de {que} no es válido")
    if len(datos) > MAX_IMAGEN:
        raise ValueError(f"{que[0].upper()}{que[1:]} pasa de 10 MB")
    return datos


def _portada(p: PortadaEntrada | None) -> str | None:
    if not p:
        return None
    datos = externo.descargar_portada(p.url) if p.url else _decodificar(p.datos_base64, "la portada")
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


# Recetas: también aparte de las obras, con su propia tabla. La foto del plato solo se sube desde un fichero.


class RecetaEntrada(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    ingredientes: str = Field(min_length=1, max_length=8000)
    elaboracion: str = Field(min_length=1, max_length=20000)
    estado: Literal[bdb.ESTADOS_RECETA]
    fecha: str | None = None
    categoria: str = Field(default="", max_length=60)
    observaciones: str = Field(default="", max_length=4000)
    url: str | None = Field(default=None, max_length=500)
    foto_base64: str | None = None
    quitar_foto: bool = False

    @field_validator("nombre", "categoria")
    @classmethod
    def sin_espacios(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("ingredientes", "elaboracion", "observaciones")
    @classmethod
    def recortar(cls, v: str) -> str:
        return v.strip()

    @field_validator("fecha")
    @classmethod
    def fecha_valida(cls, v: str | None) -> str | None:
        v = (v or "").strip() or None
        if v and not FECHA.match(v):
            raise ValueError("La fecha va como AAAA, AAAA-MM o AAAA-MM-DD")
        return v

    @field_validator("url")
    @classmethod
    def url_web(cls, v: str | None) -> str | None:
        v = (v or "").strip() or None
        if v and not re.match(r"^https?://", v):
            raise ValueError("La URL tiene que empezar por http:// o https://")
        return v

    @model_validator(mode="after")
    def completa(self):
        for campo, nombre in (("nombre", "el nombre"), ("ingredientes", "los ingredientes"),
                              ("elaboracion", "la elaboración")):
            if not getattr(self, campo):
                raise ValueError(f"Falta {nombre}")
        if self.estado != "cocinada":
            self.fecha = None  # la fecha solo tiene sentido si ya se ha cocinado
        return self


def _foto(e: RecetaEntrada) -> str | None:
    if not e.foto_base64:
        return None
    return obras.guardar_portada(_decodificar(e.foto_base64, "la foto"), mdb.carpeta_imagenes())


def _datos_receta(e: RecetaEntrada) -> dict:
    return e.model_dump(exclude={"foto_base64", "quitar_foto"})


@rutas.get("/recetas", dependencies=Lectura)
def listar_recetas(conn=Depends(bd)):
    lista = recetas.todas(conn)
    return {"total": len(lista), "recetas": lista}


@rutas.get("/recetas/{receta_id}", dependencies=Lectura)
def ficha_receta(receta_id: int, conn=Depends(bd)):
    return recetas.una(conn, receta_id)


@rutas.post("/recetas", dependencies=Escritura, status_code=201)
def crear_receta(entrada: RecetaEntrada, conn=Depends(bd)):
    return recetas.crear(conn, _datos_receta(entrada), _foto(entrada))


@rutas.put("/recetas/{receta_id}", dependencies=Escritura)
def actualizar_receta(receta_id: int, entrada: RecetaEntrada, conn=Depends(bd)):
    recetas.una(conn, receta_id)  # que no se guarde la foto de una receta que no existe
    return recetas.actualizar(conn, receta_id, _datos_receta(entrada), _foto(entrada), entrada.quitar_foto)


@rutas.delete("/recetas/{receta_id}", dependencies=Escritura, status_code=204)
def borrar_receta(receta_id: int, conn=Depends(bd)):
    recetas.borrar(conn, receta_id)


# Anotaciones: fichas de personas o temas, con apartados. Son privadas (regalos, gustos de la gente...), así que
# TODAS sus rutas, también las de leer, van con Escritura.

DIA = re.compile(r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")


class ElementoEntrada(BaseModel):
    texto: str = Field(min_length=1, max_length=500)
    enlace: str | None = Field(default=None, max_length=1000)
    precio: str = Field(default="", max_length=40)
    ocasion: str = Field(default="", max_length=60)
    hecho_el: str | None = None

    @field_validator("texto", "precio", "ocasion")
    @classmethod
    def sin_espacios(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("texto")
    @classmethod
    def con_texto(cls, v: str) -> str:
        if not v:
            raise ValueError("Hay una casilla sin texto")
        return v

    @field_validator("enlace")
    @classmethod
    def enlace_web(cls, v: str | None) -> str | None:
        v = (v or "").strip() or None
        if v and not re.match(r"^https?://", v):
            raise ValueError("El enlace tiene que empezar por http:// o https://")
        return v

    @field_validator("hecho_el")
    @classmethod
    def dia_valido(cls, v: str | None) -> str | None:
        v = (v or "").strip() or None
        if v and not DIA.match(v):
            raise ValueError("La fecha va como AAAA-MM-DD")
        return v


class ApartadoEntrada(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    clase: Literal[bdb.CLASES_APARTADO]
    texto: str = Field(default="", max_length=10000)
    elementos: list[ElementoEntrada] = Field(default=[], max_length=500)

    @field_validator("nombre")
    @classmethod
    def con_nombre(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Hay un apartado sin nombre")
        return v

    @field_validator("texto")
    @classmethod
    def recortar(cls, v: str) -> str:
        return v.strip()


class AnotacionEntrada(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    apartados: list[ApartadoEntrada] = Field(default=[], max_length=40)

    @field_validator("nombre")
    @classmethod
    def con_nombre(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Falta el nombre")
        return v


class AnotacionCambio(AnotacionEntrada):
    version: int


class Marca(BaseModel):
    hecho: bool


@rutas.get("/anotaciones", dependencies=Escritura)
def listar_anotaciones(conn=Depends(bd)):
    lista = anotaciones.todas(conn)
    return {"total": len(lista), "anotaciones": lista}


@rutas.post("/anotaciones", dependencies=Escritura, status_code=201)
def crear_anotacion(entrada: AnotacionEntrada, conn=Depends(bd)):
    return anotaciones.crear(conn, entrada.model_dump())


@rutas.put("/anotaciones/{anotacion_id}", dependencies=Escritura)
def actualizar_anotacion(anotacion_id: int, entrada: AnotacionCambio, conn=Depends(bd)):
    return anotaciones.actualizar(conn, anotacion_id, entrada.model_dump(), entrada.version)


@rutas.delete("/anotaciones/{anotacion_id}", dependencies=Escritura, status_code=204)
def borrar_anotacion(anotacion_id: int, conn=Depends(bd)):
    anotaciones.borrar(conn, anotacion_id)


@rutas.post("/anotaciones/apartados/{apartado_id}/elementos", dependencies=Escritura, status_code=201)
def anadir_elemento(apartado_id: int, entrada: ElementoEntrada, conn=Depends(bd)):
    return anotaciones.anadir_elemento(conn, apartado_id, entrada.model_dump())


@rutas.put("/anotaciones/elementos/{elemento_id}/hecho", dependencies=Escritura)
def marcar_elemento(elemento_id: int, entrada: Marca, conn=Depends(bd)):
    return anotaciones.marcar(conn, elemento_id, entrada.hecho)


# Buscar fichas fuera para rellenarlas: libros en Open Library, mangas en AniList, películas y series en TMDB, videojuegos en IGDB.
# Solo con sesión, para que nadie use la Raspberry (y sus claves) como buscador.
# «manga» solo vale para buscar: la ficha se guarda como libro.

TipoBusqueda = Literal[(*bdb.TIPOS, "manga")]


@rutas.get("/buscar", dependencies=Escritura)
def buscar(tipo: TipoBusqueda, q: str = Query(max_length=150), conn=Depends(bd)):
    q = q.strip()
    if len(q) < 2:
        raise ValueError("Escribe al menos dos letras para buscar")
    if tipo == "libro":
        resultados = openlibrary.buscar(conn, q)
    elif tipo == "manga":
        resultados = anilist.buscar(conn, q)
    elif tipo == "videojuego":
        resultados = igdb.buscar(conn, q)
    else:
        resultados = tmdb.buscar(conn, tipo, q)
    return {"resultados": resultados}


@rutas.get("/detalle", dependencies=Escritura)
def detalle(tipo: TipoBusqueda, ref: str = Query(max_length=40), conn=Depends(bd)):
    """Lo que la búsqueda no trae (descripción, géneros, dirección...). La web lo junta con el resultado elegido."""
    if tipo == "libro":
        return openlibrary.detalle(conn, ref)
    if tipo == "manga":
        return anilist.detalle(conn, ref)
    if tipo == "videojuego":
        return igdb.detalle(conn, ref)
    return tmdb.detalle(conn, tipo, ref)
