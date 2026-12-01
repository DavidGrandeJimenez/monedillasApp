import assert from 'node:assert/strict'
import { test } from 'node:test'
import { FILTROS_VACIOS, filtrar, monarcasConPais, nombreCeca, nombreMonarca, ordenarParaVista } from '../src/datos.js'

const moneda = (id, pais, monarca, anio) => ({
  id, titulo: `m${id}`, es_replica: false, categoria: { id: 1, nombre: 'C' }, grupo: { nombre: pais },
  pais: { id, nombre: pais, continente: 'Europa' }, anio_min: anio, anio_max: anio,
  unidades: [{ anio, monarca, ceca: null, ceca_nombre: null }],
})
const monedas = [moneda(1, 'España', 'Isabel II', 1868), moneda(2, 'Reino Unido', 'Isabel II', 1971),
  moneda(3, 'Japón', 'Hirohito (era Shōwa)', 1950)]

test('el monarca lleva su país y los homónimos no se mezclan', () => {
  assert.deepEqual(monarcasConPais(monedas).map((m) => m.nombre),
    ['Hirohito (era Shōwa, Japón)', 'Isabel II (España)', 'Isabel II (Reino Unido)'])
  const solo = (monarca) => filtrar(monedas, { ...FILTROS_VACIOS, monarca }).map((m) => m.id)
  assert.deepEqual(solo('Isabel II (España)'), [1])
  assert.deepEqual(solo('Hirohito (era Shōwa, Japón)'), [3])
  assert.deepEqual(solo('Isabel II'), [1, 2]) // enlaces antiguos, sin país
  assert.equal(nombreMonarca('Olav V', 'Noruega'), 'Olav V (Noruega)')
})

test('filtro por número de ejemplares', () => {
  const dos = { ...moneda(4, 'Suecia', null, 1950), unidades: [{ anio: 1950 }, { anio: 1960 }] }
  const lista = [...monedas, dos]
  const ids = (ejemplares) => filtrar(lista, { ...FILTROS_VACIOS, ejemplares }).map((m) => m.id)
  assert.deepEqual(ids('1'), [1, 2, 3])
  assert.deepEqual(ids('varios'), [4])
  assert.deepEqual(ids(''), [1, 2, 3, 4])
})

test('por año en entradas: agrupadas por país y por año dentro de cada uno', () => {
  const lista = [...monedas, moneda(5, 'España', null, 1990)]
  const ids = (vista) => ordenarParaVista(lista, { ...FILTROS_VACIOS, orden: 'anio', vista }).map((m) => m.id)
  assert.deepEqual(ids('laminas'), [1, 3, 2, 5])
  assert.deepEqual(ids('entradas'), [1, 5, 3, 2])
})

test('la ceca lleva su letra', () => {
  assert.equal(nombreCeca('Frankfurt', 'C'), 'Frankfurt (C)')
  assert.equal(nombreCeca(null, 'X'), 'X')
})
