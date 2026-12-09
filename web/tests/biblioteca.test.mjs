import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  FILTROS_VACIOS, busquedaDe, cuantas, fechaLegible, filtrar, filtrosDesde, fraseEstado, ordenar, recuento,
} from '../src/biblioteca/datos.js'

const obra = (id, tipo, titulo, extra = {}) => ({
  id, tipo, titulo, titulo_original: '', autor: '', plataforma: '', descripcion: '', notas: '', anio: null,
  estado: 'terminado', fecha: null, generos: [], etiquetas: [], ...extra,
})
const obras = [
  obra(1, 'libro', 'El nombre de la rosa', { autor: 'Umberto Eco', fecha: '2019-08', generos: ['Misterio'], anio: 1980 }),
  obra(2, 'pelicula', 'Pulp Fiction', { fecha: '2020-03-14', generos: ['Crimen'], anio: 1994 }),
  obra(3, 'libro', 'Cien años de soledad', { estado: 'pendiente', fecha: '2024' }),
  obra(4, 'serie', 'Twin Peaks', { estado: 'en_curso', fecha: '2025', generos: ['Misterio', 'Drama'], anio: 1990 }),
  obra(5, 'videojuego', 'Zelda', { fecha: '2019', etiquetas: ['Releer'] }),
]
const titulos = (lista) => lista.map((o) => o.titulo)

test('filtra por tipo, estado, género, etiqueta, año y texto sin tildes', () => {
  const f = (cambios) => titulos(filtrar(obras, { ...FILTROS_VACIOS, ...cambios }))
  assert.deepEqual(f({ tipo: 'libro' }), ['El nombre de la rosa', 'Cien años de soledad'])
  assert.deepEqual(f({ estado: 'en_curso' }), ['Twin Peaks'])
  assert.deepEqual(f({ genero: 'Misterio' }), ['El nombre de la rosa', 'Twin Peaks'])
  assert.deepEqual(f({ etiqueta: 'Releer' }), ['Zelda'])
  assert.deepEqual(f({ cuando: '2019' }), ['El nombre de la rosa', 'Zelda'])
  assert.deepEqual(f({ q: 'ANOS soledad' }), ['Cien años de soledad'])
  assert.deepEqual(f({ q: 'eco' }), ['El nombre de la rosa'])
})

test('lo último visto va primero; sin mes cuenta como el principio del año; lo pendiente, al final', () => {
  assert.deepEqual(titulos(ordenar(obras, 'recientes')),
    ['Twin Peaks', 'Pulp Fiction', 'El nombre de la rosa', 'Zelda', 'Cien años de soledad'])
  assert.deepEqual(titulos(ordenar(obras, 'titulo')),
    ['Cien años de soledad', 'El nombre de la rosa', 'Pulp Fiction', 'Twin Peaks', 'Zelda'])
  assert.deepEqual(titulos(ordenar(obras, 'anio')).slice(0, 3), ['El nombre de la rosa', 'Twin Peaks', 'Pulp Fiction'])
})

test('las fechas y los estados se dicen como en castellano y según el tipo', () => {
  assert.equal(fechaLegible('2019'), '2019')
  assert.equal(fechaLegible('2019-08'), 'agosto de 2019')
  assert.equal(fechaLegible('2020-03-04'), '4 de marzo de 2020')
  assert.equal(fraseEstado(obras[0]), 'Leído en agosto de 2019')
  assert.equal(fraseEstado(obras[1]), 'Vista el 14 de marzo de 2020')
  assert.equal(fraseEstado(obras[2]), 'Pendiente')
  assert.equal(fraseEstado(obras[3]), 'Viéndola desde 2025')
  assert.equal(fraseEstado(obra(9, 'videojuego', 'x', { estado: 'abandonado' })), 'Abandonado')
  assert.equal(cuantas(1, 'serie'), 'una serie')
  assert.equal(cuantas(3, 'libro'), '3 libros')
})

test('recuento de géneros y filtros en la dirección', () => {
  assert.deepEqual(recuento(obras, 'generos'), [{ nombre: 'Misterio', n: 2 }, { nombre: 'Crimen', n: 1 }, { nombre: 'Drama', n: 1 }])
  const f = { ...FILTROS_VACIOS, tipo: 'libro', genero: 'Novela histórica' }
  assert.equal(busquedaDe(f), '?tipo=libro&genero=Novela+hist%C3%B3rica')
  assert.deepEqual(filtrosDesde(busquedaDe(f).slice(1)), f)
})
