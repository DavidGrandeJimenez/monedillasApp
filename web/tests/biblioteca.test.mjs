import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  filtrarAnotaciones, fuenteDe, resumenApartado,
  FILTROS_VACIOS, busquedaDe, categoriasDe, cuantas, dominio, zonasDe, fechaLegible, filtrar, filtrarSitios, filtrosDesde,
  filtrarRecetas, fraseEstado, fraseReceta, lineasIngredientes, ordenar, ordenarRecetas, ordenarSitios, recuento,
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

test('en el orden por defecto, lo pendiente va al final y lo abandonado aún más abajo', () => {
  const mas = [
    ...obras,
    obra(6, 'pelicula', 'Abandonada con fecha', { estado: 'abandonado', fecha: '2026-01' }),
    obra(7, 'pelicula', 'Vista sin fecha'),
    obra(8, 'videojuego', 'Pendiente nuevo', { estado: 'pendiente' }),
  ]
  assert.deepEqual(titulos(ordenar(mas, 'recientes')), [
    'Twin Peaks', 'Pulp Fiction', 'El nombre de la rosa', 'Zelda', 'Vista sin fecha',
    'Pendiente nuevo', 'Cien años de soledad', 'Abandonada con fecha',
  ])
})

test('sitios: filtros por categoría y texto, orden y categorías', () => {
  const sitio = (id, nombre, categoria, extra = {}) => ({
    id, nombre, categoria, zona: '', direccion: '', observaciones: '', url: null, ...extra,
  })
  const sitios = [
    sitio(1, 'Casa Lucio', 'Restaurante', { direccion: 'Cava Baja, 35', zona: 'La Latina' }),
    sitio(2, 'Librería Bardón', 'Librería'),
    sitio(3, 'El Botín', 'restaurante', { observaciones: 'Cochinillo', zona: 'la latina' }),
  ]
  const nombres = (l) => l.map((s) => s.nombre)
  assert.deepEqual(nombres(filtrarSitios(sitios, { q: '', categoria: 'Restaurante' })), ['Casa Lucio', 'El Botín'])
  assert.deepEqual(nombres(filtrarSitios(sitios, { q: 'cochinillo', categoria: '' })), ['El Botín'])
  assert.deepEqual(nombres(filtrarSitios(sitios, { q: 'cava', categoria: '' })), ['Casa Lucio'])
  assert.deepEqual(nombres(ordenarSitios(sitios, 'nombre')), ['Casa Lucio', 'El Botín', 'Librería Bardón'])
  assert.deepEqual(nombres(ordenarSitios(sitios, 'categoria')), ['Librería Bardón', 'Casa Lucio', 'El Botín'])
  assert.deepEqual(nombres(ordenarSitios(sitios, 'anadidas')), ['El Botín', 'Librería Bardón', 'Casa Lucio'])
  assert.deepEqual(categoriasDe(sitios), [{ nombre: 'Librería', n: 1 }, { nombre: 'Restaurante', n: 2 }])
  assert.deepEqual(nombres(filtrarSitios(sitios, { q: '', categoria: '', zona: 'La Latina' })), ['Casa Lucio', 'El Botín'])
  assert.deepEqual(nombres(filtrarSitios(sitios, { q: 'latina', categoria: '' })), ['Casa Lucio', 'El Botín'])
  assert.deepEqual(zonasDe(sitios), [{ nombre: 'La Latina', n: 2 }])
  assert.equal(dominio('https://www.casalucio.es/carta'), 'www.casalucio.es')
})

test('recetas: filtros, orden, frase del estado e ingredientes', () => {
  const receta = (id, nombre, extra = {}) => ({
    id, nombre, ingredientes: '', elaboracion: '', categoria: '', observaciones: '', estado: 'pendiente', fecha: null, ...extra,
  })
  const recetas = [
    receta(1, 'Tortilla de patatas', { categoria: 'Huevos', estado: 'cocinada', fecha: '2025-11-02', ingredientes: '- 4 huevos\n• Patatas\n\n' }),
    receta(2, 'Gazpacho', { ingredientes: 'Tomate\nPepino' }),
    receta(3, 'Arroz con leche', { categoria: 'postre', estado: 'cocinada', fecha: '2026-01-10' }),
    receta(4, 'Crema catalana', { categoria: 'Postre', estado: 'cocinada' }),
  ]
  const nombres = (l) => l.map((r) => r.nombre)
  const f = (cambios) => nombres(filtrarRecetas(recetas, { q: '', categoria: '', estado: '', ...cambios }))
  assert.deepEqual(f({ categoria: 'Postre' }), ['Arroz con leche', 'Crema catalana'])
  assert.deepEqual(f({ estado: 'pendiente' }), ['Gazpacho'])
  assert.deepEqual(f({ q: 'pepino' }), ['Gazpacho'])
  assert.deepEqual(nombres(ordenarRecetas(recetas, 'nombre')), ['Arroz con leche', 'Crema catalana', 'Gazpacho', 'Tortilla de patatas'])
  assert.deepEqual(nombres(ordenarRecetas(recetas, 'cocinadas')), ['Arroz con leche', 'Tortilla de patatas', 'Crema catalana', 'Gazpacho'])
  assert.deepEqual(nombres(ordenarRecetas(recetas, 'categoria')), ['Tortilla de patatas', 'Arroz con leche', 'Crema catalana', 'Gazpacho'])
  assert.equal(fraseReceta(recetas[0]), 'Cocinada el 2 de noviembre de 2025')
  assert.equal(fraseReceta(recetas[3]), 'Cocinada')
  assert.equal(fraseReceta(recetas[1]), 'Sin cocinar todavía')
  assert.deepEqual(lineasIngredientes(recetas[0].ingredientes), ['4 huevos', 'Patatas'])
})

test('las anotaciones se buscan en todo su contenido y se resumen por lo que falta', () => {
  const regalo = (texto, hecho_el = null) => ({ texto, precio: '', ocasion: 'Navidad', hecho_el })
  const fichas = [
    { nombre: 'Zoe', apartados: [{ nombre: 'Le gusta', clase: 'texto', texto: 'El té\n\nLos jazmines', elementos: [] }] },
    { nombre: 'Ana', apartados: [{ nombre: 'Ideas', clase: 'regalos', texto: '', elementos: [regalo('Bufanda'), regalo('Libro', '2025-12-25')] }] },
  ]
  const nombres = (q) => filtrarAnotaciones(fichas, q).map((f) => f.nombre)
  assert.deepEqual(nombres(''), ['Ana', 'Zoe'])
  assert.deepEqual(nombres('te jazmines'), ['Zoe'])
  assert.deepEqual(nombres('navidad'), ['Ana'])
  assert.equal(resumenApartado(fichas[0].apartados[0]), 'El té, Los jazmines')
  assert.equal(resumenApartado(fichas[1].apartados[0]), 'Bufanda')
  assert.equal(fuenteDe('https://anilist.co/manga/1'), 'AniList')
})
