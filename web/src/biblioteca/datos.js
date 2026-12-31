// Tipos, estados, filtros y orden de la Biblioteca. Toda la Biblioteca se carga una vez y se filtra aquí,
// como la colección de monedas: cambiar un filtro es instantáneo.
import { normalizar } from '../datos.js'

export const TIPOS = {
  pelicula: { uno: 'Película', varios: 'Películas', autor: 'Dirección', sexo: 'f' },
  serie: { uno: 'Serie', varios: 'Series', autor: 'Creación', sexo: 'f' },
  videojuego: { uno: 'Videojuego', varios: 'Videojuegos', autor: 'Estudio', sexo: 'm' },
  libro: { uno: 'Libro', varios: 'Libros', autor: 'Autor', sexo: 'm' },
}
export const CLAVES_TIPO = Object.keys(TIPOS)

// Cómo se dice cada estado según el tipo de obra
const NOMBRES_ESTADO = {
  pelicula: { terminado: 'Vista', en_curso: 'A medias', abandonado: 'Abandonada', pendiente: 'Pendiente' },
  serie: { terminado: 'Vista', en_curso: 'Viéndola', abandonado: 'Abandonada', pendiente: 'Pendiente' },
  videojuego: { terminado: 'Terminado', en_curso: 'Jugando', abandonado: 'Abandonado', pendiente: 'Pendiente' },
  libro: { terminado: 'Leído', en_curso: 'Leyendo', abandonado: 'Abandonado', pendiente: 'Pendiente' },
}
export const ESTADOS = ['terminado', 'en_curso', 'abandonado', 'pendiente']
export const ESTADOS_EN_GENERAL = { terminado: 'Terminadas', en_curso: 'En curso', abandonado: 'Abandonadas', pendiente: 'Pendientes' }
export const nombreEstado = (tipo, estado) => NOMBRES_ESTADO[tipo]?.[estado] || estado

const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre',
  'noviembre', 'diciembre']

/** «2019» → «2019»; «2019-08» → «agosto de 2019»; «2019-08-03» → «3 de agosto de 2019». */
export function fechaLegible(fecha) {
  if (!fecha) return ''
  const [a, m, d] = fecha.split('-')
  if (!m) return a
  const mes = `${MESES[Number(m) - 1]} de ${a}`
  return d ? `${Number(d)} de ${mes}` : mes
}

/** «Vista en agosto de 2019», «Leyendo desde 2024», «Pendiente». */
export function fraseEstado(obra) {
  const estado = nombreEstado(obra.tipo, obra.estado)
  if (!obra.fecha || obra.estado === 'pendiente') return estado
  const fecha = fechaLegible(obra.fecha)
  const enDia = obra.fecha.length === 10
  if (obra.estado === 'en_curso') return `${estado} desde ${enDia ? 'el ' : ''}${fecha}`
  return `${estado} ${enDia ? 'el' : 'en'} ${fecha}`
}

export const FILTROS_VACIOS = {
  tipo: '', q: '', estado: '', genero: '', etiqueta: '', cuando: '', categoria: '', zona: '', orden: 'recientes', vista: 'fichas',
}

export const ORDENES = [
  ['recientes', 'Lo último visto o leído'],
  ['anadidas', 'Últimas añadidas'],
  ['titulo', 'Por título'],
  ['anio', 'Por año de la obra'],
]

function texto(o) {
  if (!o._texto) {
    o._texto = normalizar([o.titulo, o.titulo_original, o.autor, o.plataforma, o.descripcion, o.notas,
      ...o.generos, ...o.etiquetas].join(' '))
  }
  return o._texto
}

const anioDe = (fecha) => (fecha ? fecha.slice(0, 4) : '')

export function filtrar(obras, f) {
  const palabras = normalizar(f.q).split(' ').filter(Boolean)
  return obras.filter((o) =>
    (!f.tipo || o.tipo === f.tipo)
    && (!f.estado || o.estado === f.estado)
    && (!f.genero || o.generos.includes(f.genero))
    && (!f.etiqueta || o.etiquetas.includes(f.etiqueta))
    && (!f.cuando || anioDe(o.fecha) === f.cuando)
    && (!palabras.length || palabras.every((p) => texto(o).includes(p))))
}

function grupoReciente(o) {
  if (o.estado === 'abandonado') return 3
  if (o.estado === 'pendiente') return 2
  return o.fecha ? 0 : 1
}

const comparar = (a, b) => (a < b ? -1 : a > b ? 1 : 0)

export function ordenar(obras, orden) {
  const titulo = (o) => normalizar(o.titulo).replace(/^(el|la|los|las|un|una|the|a|an) /, '')
  const claves = {
    // Lo más reciente primero; después lo terminado o en curso sin fecha; luego lo pendiente y, al final del
    // todo, lo abandonado. Dentro de cada grupo sin fecha, de lo último añadido a lo primero.
    recientes: (o) => [grupoReciente(o), invertir(o.fecha || ''), -o.id],
    anadidas: (o) => [-o.id],
    titulo: (o) => [titulo(o), o.id],
    anio: (o) => [o.anio ?? 9999, titulo(o)],
  }
  const clave = claves[orden] || claves.recientes
  return [...obras].sort((a, b) => {
    const [ka, kb] = [clave(a), clave(b)]
    for (let i = 0; i < ka.length; i += 1) {
      const c = comparar(ka[i], kb[i])
      if (c) return c
    }
    return 0
  })
}

// Para ordenar fechas de texto de más nueva a más vieja con el mismo comparador ascendente.
// «2019» va detrás de «2019-08»: sin mes, se toma como el principio del año.
function invertir(fecha) {
  const completa = (fecha + '-00-00').slice(0, 10)
  return [...completa].map((c) => (c >= '0' && c <= '9' ? String(9 - Number(c)) : c)).join('')
}

/** Los géneros o etiquetas que hay, con cuántas obras llevan cada uno, de más a menos usados. */
export function recuento(obras, campo) {
  const cuentas = new Map()
  for (const o of obras) for (const t of o[campo]) cuentas.set(t, (cuentas.get(t) || 0) + 1)
  return [...cuentas].map(([nombre, n]) => ({ nombre, n }))
    .sort((a, b) => b.n - a.n || a.nombre.localeCompare(b.nombre, 'es'))
}

export function filtrosDesde(busqueda) {
  const p = new URLSearchParams(busqueda)
  const f = { ...FILTROS_VACIOS }
  for (const k of Object.keys(f)) if (p.has(k)) f[k] = p.get(k)
  return f
}

export function busquedaDe(filtros) {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(filtros)) if (v !== '' && v !== FILTROS_VACIOS[k]) p.set(k, v)
  const s = p.toString()
  return s ? `?${s}` : ''
}

/** «una película», «3 libros» */
export function cuantas(n, tipo) {
  const t = TIPOS[tipo]
  if (n === 1) return `${t.sexo === 'f' ? 'una' : 'un'} ${t.uno.toLowerCase()}`
  return `${n.toLocaleString('es-ES')} ${t.varios.toLowerCase()}`
}

/** El nombre de la web de un enlace, si es una de las fuentes: «TMDB», «IGDB», «Open Library», «AniList». */
export function fuenteDe(enlace) {
  if (/themoviedb\.org/.test(enlace || '')) return 'TMDB'
  if (/igdb\.com/.test(enlace || '')) return 'IGDB'
  if (/rawg\.io/.test(enlace || '')) return 'RAWG'
  if (/openlibrary\.org/.test(enlace || '')) return 'Open Library'
  if (/anilist\.co/.test(enlace || '')) return 'AniList'
  return null
}

// ---------------------------------------------------------------- sitios
// Restaurantes, tiendas, museos...: no son obras. Tienen su pestaña («?tipo=sitio»), van en una tabla y no
// cuentan en «Todo».

export const SITIO = 'sitio'

export const ORDENES_SITIOS = [
  ['nombre', 'Por nombre'],
  ['categoria', 'Por categoría'],
  ['anadidas', 'Últimos añadidos'],
]

function textoSitio(s) {
  if (!s._texto) s._texto = normalizar([s.nombre, s.categoria, s.zona, s.direccion, s.observaciones, s.url].join(' '))
  return s._texto
}

export function filtrarSitios(sitios, f) {
  const palabras = normalizar(f.q).split(' ').filter(Boolean)
  return sitios.filter((s) =>
    (!f.categoria || s.categoria.toLowerCase() === f.categoria.toLowerCase())
    && (!f.zona || (s.zona || '').toLowerCase() === f.zona.toLowerCase())
    && (!palabras.length || palabras.every((p) => textoSitio(s).includes(p))))
}

export function ordenarSitios(sitios, orden) {
  const nombre = (s) => normalizar(s.nombre)
  const claves = {
    nombre: (s) => [nombre(s), s.id],
    categoria: (s) => [normalizar(s.categoria), nombre(s), s.id],
    anadidas: (s) => [-s.id],
  }
  const clave = claves[orden] || claves.nombre
  return [...sitios].sort((a, b) => {
    const [ka, kb] = [clave(a), clave(b)]
    for (let i = 0; i < ka.length; i += 1) {
      const c = comparar(ka[i], kb[i])
      if (c) return c
    }
    return 0
  })
}

/** Las categorías que hay (sin distinguir mayúsculas), con cuántos sitios tiene cada una, por orden alfabético. */
export const categoriasDe = (sitios) => valoresDe(sitios, 'categoria')

/** Las zonas o estaciones que hay, igual que las categorías; los sitios sin zona no cuentan. */
export const zonasDe = (sitios) => valoresDe(sitios, 'zona')

function valoresDe(sitios, campo) {
  const cuentas = new Map()
  for (const s of sitios) {
    if (!s[campo]) continue
    const k = s[campo].toLowerCase()
    const c = cuentas.get(k) || { nombre: s[campo], n: 0 }
    c.n += 1
    cuentas.set(k, c)
  }
  return [...cuentas.values()].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'))
}

/** «www.casalucio.es» de «https://www.casalucio.es/carta». */
export function dominio(url) {
  try {
    return new URL(url).hostname
  } catch {
    return url
  }
}

/** Para abrir la dirección en el mapa del móvil o del ordenador. */
export const enlaceMapa = (direccion) =>
  `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(direccion)}`

// ---------------------------------------------------------------- recetas
// Tampoco son obras: su pestaña («?tipo=receta») va aparte, como la de los sitios, y no cuentan en «Todo».

export const RECETA = 'receta'

export const ESTADOS_RECETA = [['cocinada', 'Cocinadas'], ['pendiente', 'Sin cocinar']]

export const ORDENES_RECETAS = [
  ['nombre', 'Por nombre'],
  ['cocinadas', 'Lo último cocinado'],
  ['categoria', 'Por categoría'],
  ['anadidas', 'Últimas añadidas'],
]

/** «Cocinada el 2 de noviembre de 2025», «Cocinada», «Sin cocinar todavía». */
export function fraseReceta(r) {
  if (r.estado !== 'cocinada') return 'Sin cocinar todavía'
  if (!r.fecha) return 'Cocinada'
  return `Cocinada ${r.fecha.length === 10 ? 'el' : 'en'} ${fechaLegible(r.fecha)}`
}

/** Los ingredientes, uno por renglón y sin las viñetas que se hayan escrito delante («- », «• », «* »). */
export const lineasIngredientes = (texto) =>
  (texto || '').split('\n').map((l) => l.trim().replace(/^[-•*·]\s*/, '')).filter(Boolean)

function textoReceta(r) {
  if (!r._texto) {
    r._texto = normalizar([r.nombre, r.categoria, r.ingredientes, r.elaboracion, r.observaciones].join(' '))
  }
  return r._texto
}

export function filtrarRecetas(recetas, f) {
  const palabras = normalizar(f.q).split(' ').filter(Boolean)
  return recetas.filter((r) =>
    (!f.categoria || (r.categoria || '').toLowerCase() === f.categoria.toLowerCase())
    && (!f.estado || r.estado === f.estado)
    && (!palabras.length || palabras.every((p) => textoReceta(r).includes(p))))
}

export function ordenarRecetas(recetas, orden) {
  const nombre = (r) => normalizar(r.nombre)
  const claves = {
    nombre: (r) => [nombre(r), r.id],
    // Lo cocinado con fecha, de lo más nuevo a lo más viejo; luego lo cocinado sin fecha y al final lo pendiente
    cocinadas: (r) => [r.estado !== 'cocinada' ? 2 : r.fecha ? 0 : 1, invertir(r.fecha || ''), nombre(r)],
    // Las que no tienen categoría, al final
    categoria: (r) => [r.categoria ? 0 : 1, normalizar(r.categoria || ''), nombre(r), r.id],
    anadidas: (r) => [-r.id],
  }
  const clave = claves[orden] || claves.nombre
  return [...recetas].sort((a, b) => {
    const [ka, kb] = [clave(a), clave(b)]
    for (let i = 0; i < ka.length; i += 1) {
      const c = comparar(ka[i], kb[i])
      if (c) return c
    }
    return 0
  })
}

// ---------------------------------------------------------------- anotaciones
// Fichas privadas (una persona, un tema) con apartados. Su pestaña («?tipo=anotacion») solo sale con la sesión abierta.

export const ANOTACION = 'anotacion'

export const CLASES_APARTADO = [['texto', 'Texto'], ['lista', 'Casillas'], ['regalos', 'Ideas de regalo']]
export const esLista = (apartado) => apartado.clase !== 'texto'

export const PLANTILLAS = {
  persona: {
    nombre: 'Una persona',
    apartados: [['Ideas de regalo', 'regalos'], ['Le gusta', 'texto'], ['No le gusta', 'texto'], ['Notas', 'texto']],
  },
  blanco: { nombre: 'En blanco', apartados: [['Notas', 'texto']] },
}

/** Lo que se ve de un apartado en la tarjeta: el texto en un renglón, o lo que queda sin marcar. */
export function resumenApartado(a) {
  if (!esLista(a)) return a.texto.split('\n').map((l) => l.trim()).filter(Boolean).join(', ')
  const pendientes = a.elementos.filter((e) => !e.hecho_el)
  if (!pendientes.length) return a.elementos.length ? 'todo marcado' : ''
  return pendientes.map((e) => e.texto).join(', ')
}

/** Busca en el nombre y en todo lo apuntado, sin tildes; las fichas salen por orden alfabético. */
export function filtrarAnotaciones(fichas, q) {
  const palabras = normalizar(q).split(' ').filter(Boolean)
  const texto = (f) => normalizar([f.nombre, ...f.apartados.flatMap((a) => [a.nombre, a.texto,
    ...a.elementos.flatMap((e) => [e.texto, e.precio, e.ocasion])])].join(' '))
  return fichas.filter((f) => palabras.every((p) => texto(f).includes(p)))
    .sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'))
}
