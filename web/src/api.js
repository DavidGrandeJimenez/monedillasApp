import { createContext, useCallback, useContext } from 'react'

export const Contexto = createContext(null)
export const useApp = () => useContext(Contexto)

export class ErrorApi extends Error {
  constructor(mensaje, estado) {
    super(mensaje)
    this.estado = estado
  }
}

const CLAVE_TOKEN = 'monedillas-sesion'

export const sesion = {
  token: () => localStorage.getItem(CLAVE_TOKEN),
  guardar: (token) => localStorage.setItem(CLAVE_TOKEN, token),
  borrar: () => localStorage.removeItem(CLAVE_TOKEN),
}

function mensajeDeError(datos, estado) {
  let detalle = datos?.detail
  if (Array.isArray(detalle)) {
    detalle = detalle.map((e) => String(e.msg).replace(/^Value error, /, '')).join('. ')
  }
  return detalle || `La API ha respondido con el error ${estado}.`
}

export async function api(ruta, { method = 'GET', body } = {}) {
  const cabeceras = {}
  if (body !== undefined) cabeceras['Content-Type'] = 'application/json'
  const token = sesion.token()
  if (token) cabeceras.Authorization = `Bearer ${token}`
  let respuesta
  try {
    respuesta = await fetch(`/api${ruta}`, {
      method,
      headers: cabeceras,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ErrorApi('Sin conexión con la Raspberry Pi. Revisa la conexión y vuelve a intentarlo.', 0)
  }
  if (respuesta.status === 204) return null
  const datos = await respuesta.json().catch(() => null)
  if (respuesta.status === 401 && token && method !== 'GET') {
    sesion.borrar()
    window.dispatchEvent(new Event('sesion-caducada'))
  }
  if (!respuesta.ok) throw new ErrorApi(mensajeDeError(datos, respuesta.status), respuesta.status)
  return datos
}

/** Una foto de Numista a través de la Raspberry (el navegador no siempre puede pedirla directamente). */
export const fotoNumista = (url) => (url ? `/api/numista/foto?url=${encodeURIComponent(url)}` : null)

export const urlImagen = (nombre, miniatura = false) =>
  nombre ? `/api/imagenes/${nombre}${miniatura ? '-m' : ''}.webp` : null

/** Ejecuta un cambio, avisa del resultado y recarga la colección. */
export function useAccion() {
  const { recargar, avisar } = useApp()
  return useCallback(
    async (accion, mensajeOk) => {
      try {
        const r = await accion()
        if (mensajeOk) avisar(mensajeOk)
        await recargar()
        return r
      } catch (e) {
        avisar(e.message, true)
        return undefined
      }
    },
    [recargar, avisar],
  )
}

/** Lee un fichero elegido por el usuario como base64 (para subir fotos y banderas). */
export function leerFichero(fichero) {
  return new Promise((resolver, rechazar) => {
    const lector = new FileReader()
    lector.onload = () => resolver(String(lector.result))
    lector.onerror = () => rechazar(new Error('No se ha podido leer el fichero'))
    lector.readAsDataURL(fichero)
  })
}
