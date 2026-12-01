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
  const ejemplarVale = (u) =>
    (sig == null || siglo(u.anio) === sig)
    && (desde == null || (u.anio != null && u.anio >= desde))
    && (hasta == null || (u.anio != null && u.anio <= hasta))
    && (!f.monarca || u.monarca === f.monarca)
    && (!f.ceca || u.ceca_nombre === f.ceca)
  return monedas.filter((m) =>
    (cat == null || m.categoria.id === cat)
    && (pais == null || m.pais.id === pais)
    && (!f.continente || m.pais.continente === f.continente)
    && (f.replicas !== '0' || !m.es_replica)
    && (!porEjemplar || m.unidades.some(ejemplarVale))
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

/** "1950 y 1984", "1993, 1995 y 2016" */
export function listaAnios(unidades) {
  const anios = unidades.map((u) => u.anio ?? '¿?')
  if (anios.length < 2) return String(anios[0] ?? '¿?')
  return `${anios.slice(0, -1).join(', ')} y ${anios.at(-1)}`
}

/** La ceca con su letra, como va en la moneda: «Frankfurt (F)». */
export const nombreCeca = (nombre, letra) => (letra && nombre && nombre !== letra ? `${nombre} (${letra})` : nombre || letra)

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
