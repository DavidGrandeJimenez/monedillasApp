// Service worker: permite instalar la enciclopedia como app y hojearla sin conexión.
// - Páginas y archivos: red primero, con copia; sin red, la copia.
// - Fotos (/api/imagenes/...): no cambian nunca (el nombre es su huella), así que primero la copia.
// - Resto de GET /api/...: red primero; sin conexión con la Raspberry, la última respuesta guardada.
// - Cambios (POST, PUT, DELETE): siempre a la red.
const CACHE = 'monedillas-v1'
const FOTOS = 'monedillas-fotos-v1'

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(['/', '/manifest.webmanifest', '/iconos/icono.svg'])))
  self.skipWaiting()
})

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((claves) => Promise.all(claves.filter((k) => k !== CACHE && k !== FOTOS).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  )
})

async function redYCopia(peticion, clave = peticion) {
  const cache = await caches.open(CACHE)
  try {
    const respuesta = await fetch(peticion)
    if (respuesta.ok) cache.put(clave, respuesta.clone())
    return respuesta
  } catch (error) {
    const copia = await cache.match(clave)
    if (!copia) throw error
    return copia
  }
}

async function fotoConCopia(peticion) {
  const cache = await caches.open(FOTOS)
  const copia = await cache.match(peticion)
  if (copia) return copia
  const respuesta = await fetch(peticion)
  if (respuesta.ok) cache.put(peticion, respuesta.clone())
  return respuesta
}

async function apiConCopia(peticion) {
  const cache = await caches.open(CACHE)
  let fallo = null
  try {
    const respuesta = await fetch(peticion)
    if (respuesta.ok) cache.put(peticion, respuesta.clone())
    // 502 = la función de Pages no llega a la Raspberry: mejor la copia que un error
    if (respuesta.status !== 502) return respuesta
    fallo = respuesta
  } catch {
    // sin red: se intenta la copia
  }
  const copia = await cache.match(peticion)
  if (!copia) return fallo || Response.json({ detail: 'Sin conexión a internet y sin copia guardada de esta página.' }, { status: 503 })
  const cabeceras = new Headers(copia.headers)
  cabeceras.set('X-Desde-Cache', '1')
  return new Response(copia.body, { status: copia.status, headers: cabeceras })
}

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || url.origin !== self.location.origin) return
  // Con sesión, las respuestas dependen del token: no se guardan
  if (e.request.headers.has('Authorization')) return
  if (url.pathname.startsWith('/api/imagenes/')) {
    e.respondWith(fotoConCopia(e.request))
  } else if (url.pathname.startsWith('/api/')) {
    e.respondWith(apiConCopia(e.request))
  } else if (e.request.mode === 'navigate') {
    e.respondWith(redYCopia(e.request, '/'))
  } else {
    e.respondWith(redYCopia(e.request))
  }
})
