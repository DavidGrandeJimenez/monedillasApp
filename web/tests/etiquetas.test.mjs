import assert from 'node:assert/strict'
import { test } from 'node:test'
import { banderaEtiqueta, filasDe, jsonEtiquetas, paisEtiqueta, separarTitulo, siguienteHornada } from '../src/etiquetas.js'

test('valor y unidad salen del título', () => {
  const casos = {
    '10 pesetas Sarasate (1994)': ['10', 'Pesetas'],
    '1 cent D (2016)': ['1', 'Cent'],
    'Quarter dollar (2008) Oklahoma': ['Quarter', 'Dollar'],
    '5 Mark (Balthasar Neumann 1978 F)': ['5', 'Mark'],
    '2½ Cents (1960)': ['2½', 'Cents'],
    '1/4 Anna (1940)': ['1/4', 'Anna'],
    'Victor Emmanuel III: 5 Centesimi (1921)': ['5', 'Centesimi'],
    '10 Stotinki (2 unidades 1999)': ['10', 'Stotinki'],
    '20 Kroner Fortaleza Akershus (1999)': ['20', 'Kroner'],
    '': ['', ''],
  }
  for (const [titulo, [valor, unidad]] of Object.entries(casos)) {
    assert.deepEqual(separarTitulo(titulo), { valor, unidad }, titulo)
  }
})

test('país y bandera: lo guardado en el grupo o deducido del nombre', () => {
  const hk = { nombre: 'Hong Kong británico (hasta 1997)' }
  assert.equal(paisEtiqueta(hk), 'Hong Kong británico')
  assert.equal(banderaEtiqueta(hk), 'hong kong britanico')
  const fijado = { ...hk, etiqueta_pais: 'Hong Kong|Británico', etiqueta_bandera: 'hong kong' }
  assert.equal(paisEtiqueta(fijado), 'Hong Kong|Británico')
  assert.equal(banderaEtiqueta(fijado), 'hong kong')
  assert.equal(banderaEtiqueta({ nombre: 'España|Franquista' }), 'espana franquista')
})

const moneda = (id, titulo, anios, grupo = { id: 1, nombre: 'Bulgaria' }) => ({
  id, titulo, grupo, unidades: anios.map((anio, i) => ({ id: id * 10 + i, anio })),
})
const monedas = [
  moneda(1, '10 Stotinki (2 unidades 1999)', [1999, 1999]),
  moneda(2, '2 Leva (1981)', [1981]),
  moneda(3, 'Sin fecha', [null]),
]

test('una fila por ejemplar; los iguales suman copias', () => {
  const filas = filasDe(monedas, [20, 10, 11, 99])
  assert.deepEqual(filas.map((f) => [f.valor, f.año, f.copias]), [['2', '1981', 1], ['10', '1999', 2]])
  assert.deepEqual(filas[1].unidades, [10, 11])
  assert.equal(filasDe(monedas, [30])[0].año, 's/f')
})

test('las correcciones a mano mandan y se exporta el formato del script', () => {
  const filas = filasDe(monedas, [10, 11, 20], { 10: { copias: 3 }, 11: { copias: 0 }, 20: { unidad: 'Leva|Oro' } })
  assert.deepEqual(jsonEtiquetas('hornada 16', filas), {
    nombre: 'hornada 16',
    etiquetas: [
      { pais: 'Bulgaria', bandera: 'bulgaria', valor: '10', unidad: 'Stotinki', año: '1999', copias: 3 },
      { pais: 'Bulgaria', bandera: 'bulgaria', valor: '2', unidad: 'Leva|Oro', año: '1981' },
    ],
  })
})

test('nombre de la siguiente hornada', () => {
  assert.equal(siguienteHornada('hornada 15'), 'hornada 16')
  assert.equal(siguienteHornada(''), 'hornada 1')
  assert.equal(siguienteHornada('regalos'), 'regalos')
})
