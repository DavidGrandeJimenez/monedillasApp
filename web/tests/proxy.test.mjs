// Pruebas de la función de Pages que reenvía /api a la Pi. Ejecutar: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { onRequest } from '../functions/api/[[path]].js'

const ENV = {
  API_ORIGIN: 'https://raspberry.tail1234.ts.net:10000/',
  API_KEY: ' clave-secreta ',
  DOMINIO_WEB: 'https://monedillas.pages.dev',
}

let llamadas = []
let respuestaPi = () => Response.json({ ok: true })
globalThis.fetch = async (destino, init) => {
  llamadas.push({ url: String(destino), init })
  return respuestaPi()
}

async function pedir(ruta = '/api/monedas?q=peseta', { host = 'monedillas.pages.dev', env = ENV, ...init } = {}) {
  llamadas = []
  return onRequest({ request: new Request(`https://${host}${ruta}`, init), env })
}

test('reenvía a la Pi con la clave, sin que el navegador la conozca', async () => {
  const r = await pedir()
  assert.equal(r.status, 200)
  assert.equal(llamadas[0].url, 'https://raspberry.tail1234.ts.net:10000/api/monedas?q=peseta')
  assert.equal(llamadas[0].init.headers.get('X-Api-Key'), 'clave-secreta')
  assert.equal(r.headers.get('Cache-Control'), 'no-store')
})

test('reenvía la sesión, el cuerpo y la IP real; no otras cabeceras', async () => {
  await pedir('/api/monedas', {
    method: 'POST',
    body: '{"titulo":"x"}',
    headers: { Authorization: 'Bearer abc', 'Content-Type': 'application/json', Cookie: 'a=b', 'CF-Connecting-IP': '1.2.3.4' },
  })
  const { headers, body, method } = llamadas[0].init
  assert.equal(method, 'POST')
  assert.equal(headers.get('Authorization'), 'Bearer abc')
  assert.equal(headers.get('X-Cliente-Ip'), '1.2.3.4')
  assert.equal(headers.get('Cookie'), null)
  assert.equal(new TextDecoder().decode(body), '{"titulo":"x"}')
})

test('las imágenes conservan su caché permanente', async () => {
  respuestaPi = () => new Response('webp', { headers: { 'Cache-Control': 'public, max-age=31536000, immutable' } })
  const r = await pedir('/api/imagenes/0123456789abcdef0123-m.webp')
  assert.match(r.headers.get('Cache-Control'), /immutable/)
  respuestaPi = () => Response.json({ ok: true })
})

test('las fotos de Numista también se guardan en el navegador; el resto no', async () => {
  respuestaPi = () => new Response('jpg', { headers: { 'Content-Type': 'image/jpeg', 'Cache-Control': 'public, max-age=86400' } })
  const r = await pedir('/api/numista/foto?url=https%3A%2F%2Fen.numista.com%2Fa.jpg')
  assert.equal(r.headers.get('Cache-Control'), 'public, max-age=86400')
  respuestaPi = () => Response.json({ ok: true })
  assert.equal((await pedir('/api/numista/tipo?ref=1')).headers.get('Cache-Control'), 'no-store')
})

test('las vistas previas no llegan a la Pi', async () => {
  const r = await pedir('/api/monedas', { host: 'abc123.monedillas.pages.dev' })
  assert.equal(r.status, 403)
  assert.equal(llamadas.length, 0)
})

test('dice qué variables faltan, sin mostrar valores', async () => {
  const r = await pedir('/api/monedas', { env: { DOMINIO_WEB: 'monedillas.pages.dev' } })
  assert.equal(r.status, 500)
  assert.match((await r.json()).detail, /API_ORIGIN, API_KEY/)
})

test('si la Pi no responde, un 502 que lo explica', async () => {
  globalThis.fetch = async () => { throw new Error('conexión rechazada') }
  const r = await pedir()
  assert.equal(r.status, 502)
  assert.match((await r.json()).detail, /no responde/)
})
