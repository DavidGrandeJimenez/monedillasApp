// Etiquetas impresas: de las monedas elegidas al JSON que lee generar_etiquetas.py
// ({"nombre", "etiquetas": [{pais, bandera, valor, unidad, año, copias}]}). Aquí solo lógica pura; la selección
// se guarda en el navegador (pages/Etiquetas.jsx).

import { normalizar } from './datos.js'

/** Texto del país en la etiqueta: el guardado en el grupo o su nombre sin el paréntesis final ("(hasta 1997)"). */
export const paisEtiqueta = (grupo) =>
  (grupo.etiqueta_pais || grupo.nombre.replace(/\s*\([^)]*\)\s*$/, '')).trim()

/** Nombre del fichero de banderas/ (sin .png): el guardado en el grupo o el país sin tildes, como hace el script. */
export const banderaEtiqueta = (grupo, pais = paisEtiqueta(grupo)) =>
  grupo.etiqueta_bandera || normalizar(pais.replace(/\|/g, ' '))

const NUMERO = /^(\d+([.,/]\d+)?[½¼¾]?|[½¼¾])$/
const mayuscula = (p) => (p ? p[0].toUpperCase() + p.slice(1) : '')

/**
 * Valor y unidad desde el título libre: "10 pesetas Sarasate (1994)" → 10 / Pesetas; "Quarter dollar (2008) Oklahoma"
 * → Quarter / Dollar. Fuera paréntesis, lo que va antes de ":" (el monarca) y letras de ceca sueltas ("1 cent D").
 */
export function separarTitulo(titulo) {
  let t = (titulo || '').replace(/\([^)]*\)/g, ' ')
  if (t.includes(':')) t = t.slice(t.lastIndexOf(':') + 1)
  const palabras = t.split(/\s+/).filter((p) => p && !/^[A-Z]$/.test(p))
  if (!palabras.length) return { valor: '', unidad: '' }
  if (NUMERO.test(palabras[0])) return { valor: palabras[0], unidad: mayuscula(palabras[1]) }
  return { valor: mayuscula(palabras[0]), unidad: mayuscula(palabras[1]) }
}

const CAMPOS = ['pais', 'bandera', 'valor', 'unidad', 'año']

/**
 * Una fila por ejemplar elegido (en el orden en que se eligieron), con las correcciones a mano aplicadas.
 * Las filas idénticas se juntan y suman copias. `cambios[idUnidad]` = {pais?, bandera?, valor?, unidad?, año?, copias?}.
 */
export function filasDe(monedas, seleccion, cambios = {}) {
  const porUnidad = new Map()
  for (const m of monedas) for (const u of m.unidades) porUnidad.set(u.id, { moneda: m, unidad: u })
  const filas = []
  const porClave = new Map()
  for (const id of seleccion) {
    const encontrado = porUnidad.get(id)
    if (!encontrado) continue // moneda borrada desde que se eligió
    const { moneda, unidad } = encontrado
    const c = cambios[id] || {}
    const pais = c.pais ?? paisEtiqueta(moneda.grupo)
    const separado = separarTitulo(moneda.titulo)
    const fila = {
      pais,
      bandera: c.bandera ?? banderaEtiqueta(moneda.grupo, pais),
      valor: c.valor ?? separado.valor,
      unidad: c.unidad ?? separado.unidad,
      año: c.año ?? (unidad.anio ? String(unidad.anio) : 's/f'),
    }
    const copias = c.copias ?? 1
    const clave = JSON.stringify(CAMPOS.map((k) => fila[k]))
    const existente = porClave.get(clave)
    if (existente) {
      existente.copias += copias
      existente.unidades.push(id)
    } else {
      const nueva = { ...fila, copias, unidades: [id], moneda }
      porClave.set(clave, nueva)
      filas.push(nueva)
    }
  }
  return filas.filter((f) => f.copias > 0)
}

/** El objeto que se descarga como JSON. */
export const jsonEtiquetas = (nombre, filas) => ({
  nombre,
  etiquetas: filas.map((f) => ({
    pais: f.pais, bandera: f.bandera, valor: f.valor, unidad: f.unidad, año: f.año,
    ...(f.copias > 1 ? { copias: f.copias } : {}),
  })),
})

/** "hornada 15" → "hornada 16"; sin número, lo deja igual. */
export const siguienteHornada = (nombre) =>
  nombre ? nombre.replace(/(\d+)(?!.*\d)/, (n) => String(Number(n) + 1)) : 'hornada 1'
