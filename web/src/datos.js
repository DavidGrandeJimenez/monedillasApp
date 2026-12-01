// Filtros, orden y textos de la colección. La colección entera (unas mil monedas) se carga una vez y se
// filtra aquí, con las mismas reglas que la API (monedas/coleccion.py): así cambiar un filtro es instantáneo.

export const normalizar = (texto) =>
  (texto || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim()

const ROMANOS = ['', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII', 'XIII', 'XIV', 'XV',
  'XVI', 'XVII', 'XVIII', 'XIX', 'XX', 'XXI', 'XXII']

export const siglo = (anio) => (anio ? Math.floor((anio - 1) / 100) + 1 : null)
export const romano = (n) => ROMANOS[n] || String(n)

export const ORDENES = [
  ['excel', 'Como en el Excel'],
  ['anio', 'Por año'],
  ['pais', 'Por país'],
  ['categoria', 'Por categoría'],
  ['titulo', 'Por título'],
  ['recientes', 'Últimas añadidas'],
]

export const FILTROS_VACIOS = {
  q: '', categoria: '', continente: '', pais: '', siglo: '', monarca: '', ceca: '', desde: '', hasta: '',
  ejemplares: '', // '1': solo las que tienes una vez; 'varios': las que tienes repetidas
  replicas: '1', orden: 'excel', vista: 'entradas',
}

function textoBusqueda(m) {
  if (!m._texto) {
    m._texto = normalizar([
      m.titulo, m.descripcion, m.notas, m.grupo.nombre, m.pais.nombre, m.categoria.nombre,
      ...m.unidades.map((u) => `${u.monarca || ''} ${u.ceca_nombre || ''} ${u.anio || ''}`),
    ].join(' '))
  }
  return m._texto
}

/** Los filtros de ejemplar (siglo, años, monarca, ceca) los tiene que cumplir un mismo ejemplar. */
export function filtrar(monedas, f) {
  const palabras = normalizar(f.q).split(' ').filter(Boolean)
  const num = (v) => (v === '' || v == null ? null : Number(v))
  const [cat, pais, sig, desde, hasta] = [num(f.categoria), num(f.pais), num(f.siglo), num(f.desde), num(f.hasta)]
  const porEjemplar = sig != null || desde != null || hasta != null || f.monarca || f.ceca
  const ejemplarVale = (u, m) =>
    (sig == null || siglo(u.anio) === sig)
    && (desde == null || (u.anio != null && u.anio >= desde))
    && (hasta == null || (u.anio != null && u.anio <= hasta))
    && (!f.monarca || monarcaDe(u, m) === f.monarca || u.monarca === f.monarca)
    && (!f.ceca || u.ceca_nombre === f.ceca)
  return monedas.filter((m) =>
    (cat == null || m.categoria.id === cat)
    && (pais == null || m.pais.id === pais)
    && (!f.continente || m.pais.continente === f.continente)
    && (f.replicas !== '0' || !m.es_replica)
    && (f.ejemplares !== '1' || m.unidades.length === 1)
    && (f.ejemplares !== 'varios' || m.unidades.length > 1)
    && (!porEjemplar || m.unidades.some((u) => ejemplarVale(u, m)))
    && (!palabras.length || palabras.every((p) => textoBusqueda(m).includes(p))))
}

const comparar = (a, b) => (a < b ? -1 : a > b ? 1 : 0)

export function ordenar(monedas, orden) {
  const anio = (m) => m.anio_min ?? 9999
  const claves = {
    excel: (m) => [m.categoria.id, m.orden, m.id],
    anio: (m) => [anio(m), normalizar(m.pais.nombre), m.id],
    pais: (m) => [normalizar(m.pais.nombre), anio(m), m.id],
    categoria: (m) => [m.categoria.id, normalizar(m.pais.nombre), anio(m)],
    titulo: (m) => [normalizar(m.titulo), m.id],
    recientes: (m) => [m.creada, m.id],
  }
  const clave = claves[orden] || claves.excel
  const lista = [...monedas].sort((a, b) => {
    const [ka, kb] = [clave(a), clave(b)]
    for (let i = 0; i < ka.length; i += 1) {
      const c = comparar(ka[i], kb[i])
      if (c) return c
    }
    return 0
  })
  return orden === 'recientes' ? lista.reverse() : lista
}

/** Órdenes que ya dejan juntas las monedas de cada columna del Excel o de cada país. */
export const ORDENES_AGRUPADOS = ['excel', 'categoria', 'pais']

/**
 * El orden en que se ven las monedas. En «Entradas por país» con un orden que las desperdiga (año, título,
 * recientes) se agrupan por país, de la A a la Z, y dentro de cada país siguen el orden elegido.
 */
export function ordenarParaVista(monedas, filtros) {
  const lista = ordenar(monedas, filtros.orden)
  if (filtros.vista !== 'entradas' || ORDENES_AGRUPADOS.includes(filtros.orden)) return lista
  return lista.sort((a, b) => comparar(normalizar(a.pais.nombre), normalizar(b.pais.nombre))) // sort es estable
}

/** "1950 y 1984", "1993, 1995 y 2016" */
export function listaAnios(unidades) {
  const anios = unidades.map((u) => u.anio ?? '¿?')
  if (anios.length < 2) return String(anios[0] ?? '¿?')
  return `${anios.slice(0, -1).join(', ')} y ${anios.at(-1)}`
}

/** La ceca con su letra, como va en la moneda: «Frankfurt (F)». */
export const nombreCeca = (nombre, letra) => (letra && nombre && nombre !== letra ? `${nombre} (${letra})` : nombre || letra)

/** «Juan Carlos I (España)»; si el nombre ya lleva paréntesis, el país va dentro: «Hirohito (era Shōwa, Japón)». */
export function nombreMonarca(nombre, pais) {
  if (!nombre || !pais) return nombre
  return nombre.endsWith(')') ? `${nombre.slice(0, -1)}, ${pais})` : `${nombre} (${pais})`
}

/**
 * El monarca de un ejemplar con el país de la moneda. Es lo que se filtra y se cuenta: así Isabel II de España
 * y la del Reino Unido, que se llaman igual, quedan separadas.
 */
export const monarcaDe = (u, m) => nombreMonarca(u.monarca, m.pais.nombre)

/** [{ nombre: 'Juan Carlos I (España)', unidades }] ordenados por nombre. */
export function monarcasConPais(monedas) {
  const cuentas = new Map()
  for (const m of monedas) {
    for (const u of m.unidades) if (u.monarca) cuentas.set(monarcaDe(u, m), (cuentas.get(monarcaDe(u, m)) || 0) + 1)
  }
  return [...cuentas].map(([nombre, unidades]) => ({ nombre, unidades })).sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'))
}

export const plural = (n, uno, varios) => `${n.toLocaleString('es-ES')} ${n === 1 ? uno : varios}`

/** Lee y escribe los filtros en la parte ?... del hash: #/coleccion?pais=3&siglo=20 */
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
