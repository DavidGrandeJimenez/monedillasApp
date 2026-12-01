// Cloudflare Pages Function: reenvía /api/* a la API de la Raspberry Pi (publicada con Tailscale Funnel).
// El navegador solo habla con la web; la clave de la API se queda aquí, así que nadie puede usar la Pi
// directamente aunque conozca su dirección.
//
// La enciclopedia es pública para leer. Para cambiar algo hace falta la sesión que da la contraseña: se
// reenvía tal cual (Authorization) y la comprueba la Pi (api/acceso.py).
//
// Variables del proyecto de Pages:
//   API_ORIGIN    https://raspberry.tailXXXX.ts.net:10000   (dirección de Tailscale Funnel, puerto 10000)
//   API_KEY       la misma que en el .env de la Pi            (secreto)
//   DOMINIO_WEB   monedillas.pages.dev

const error = (estado, detalle) => Response.json({ detail: detalle }, { status: estado })

/** Quita https:// y barras finales que se cuelan al copiar las variables. */
function limpiarEnv(env) {
  return {
    ...env,
    DOMINIO_WEB: (env.DOMINIO_WEB || '').trim().replace(/^https?:\/\//, '').replace(/\/+$/, ''),
    API_ORIGIN: (env.API_ORIGIN || '').trim().replace(/\/+$/, ''),
    API_KEY: (env.API_KEY || '').trim(),
  }
}

export async function onRequest(contexto) {
  try {
    return await reenviar({ ...contexto, env: limpiarEnv(contexto.env) })
  } catch (e) {
    return error(500, `Error en la función de Pages: ${e?.message || e}`)
  }
}

async function reenviar({ request, env }) {
  const url = new URL(request.url)
  const faltan = ['DOMINIO_WEB', 'API_ORIGIN', 'API_KEY'].filter((n) => !env[n])
  if (faltan.length) return error(500, `Faltan variables en Cloudflare Pages: ${faltan.join(', ')}. Añádelas y vuelve a desplegar.`)

  // Las vistas previas (<hash>.monedillas.pages.dev) no reenvían nada a la Pi
  if (url.hostname !== env.DOMINIO_WEB) return error(403, 'Abre la web desde su dirección principal.')
  if (!/^https:\/\/[^/]+$/.test(env.API_ORIGIN)) {
    return error(500, `API_ORIGIN debe ser como https://raspberry.tailXXXX.ts.net:10000 (ahora vale "${env.API_ORIGIN}").`)
  }

  const destino = new URL(url.pathname + url.search, env.API_ORIGIN)
  const cabeceras = new Headers()
  for (const nombre of ['content-type', 'accept', 'authorization']) {
    const valor = request.headers.get(nombre)
    if (valor) cabeceras.set(nombre, valor)
  }
  cabeceras.set('X-Api-Key', env.API_KEY)
  // La IP real del visitante, para el límite de intentos de contraseña
  const ip = request.headers.get('CF-Connecting-IP')
  if (ip) cabeceras.set('X-Cliente-Ip', ip)

  const conCuerpo = !['GET', 'HEAD'].includes(request.method)
  let respuesta
  try {
    respuesta = await fetch(destino, {
      method: request.method,
      headers: cabeceras,
      body: conCuerpo ? await request.arrayBuffer() : undefined,
      redirect: 'manual',
    })
  } catch {
    return error(502, 'La Raspberry Pi no responde. Comprueba que está encendida y que Tailscale está activo.')
  }
  if (respuesta.status >= 500 && !(respuesta.headers.get('content-type') || '').includes('json')) {
    return error(502, `La API de la Raspberry Pi ha fallado (error ${respuesta.status}). Mira el registro en la Pi: journalctl -u monedillas-api -n 50`)
  }
  const salida = new Response(respuesta.body, respuesta)
  // Las fotos (las propias, que se llaman por su hash, y las de Numista) no cambian: que las guarde el navegador.
  // El resto, siempre fresco.
  const esFoto = url.pathname.startsWith('/api/imagenes/') || url.pathname === '/api/numista/foto'
  if (!(esFoto && respuesta.ok)) salida.headers.set('Cache-Control', 'no-store')
  return salida
}
