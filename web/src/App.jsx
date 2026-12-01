import { useCallback, useEffect, useMemo, useState } from 'react'
import { Contexto, api, sesion as almacen } from './api'
import Portada from './pages/Portada'
import Coleccion from './pages/Coleccion'
import Ficha from './pages/Ficha'
import Paises from './pages/Paises'
import Estadisticas from './pages/Estadisticas'
import Editor from './pages/Editor'
import Entrar from './pages/Entrar'

// Rutas con hash (#/coleccion?pais=3): funcionan en Cloudflare Pages sin reglas de reescritura
function leerRuta() {
  const hash = window.location.hash.replace(/^#\/?/, '')
  const [camino, busqueda = ''] = hash.split('?')
  const [seccion = '', param] = camino.split('/')
  return { seccion, param, busqueda }
}

export const ir = (ruta) => {
  window.location.hash = ruta
}

const SECCIONES = [
  { ruta: '', nombre: 'Portada' },
  { ruta: 'coleccion', nombre: 'Colección' },
  { ruta: 'paises', nombre: 'Países' },
  { ruta: 'estadisticas', nombre: 'Estadísticas' },
]

function Lomo({ actual, conSesion }) {
  const secciones = conSesion ? [...SECCIONES, { ruta: 'anadir', nombre: 'Añadir' }] : SECCIONES
  return (
    <nav className="lomo" aria-label="Secciones">
      <a className="lomo-titulo" href="#/" aria-label="Monedillas, portada">
        <span>Monedillas</span>
      </a>
      <ul>
        {secciones.map((s) => (
          <li key={s.ruta}>
            <a href={`#/${s.ruta}`} aria-current={actual === s.ruta ? 'page' : undefined}>
              {s.nombre}
            </a>
          </li>
        ))}
        {/* En el móvil la barra no tiene sitio para el pie del lomo: la sesión va como una sección más */}
        <li className="lomo-solo-movil">
          <a href="#/entrar" aria-current={actual === 'entrar' ? 'page' : undefined}>{conSesion ? 'Sesión' : 'Entrar'}</a>
        </li>
      </ul>
      <a className="lomo-sesion" href="#/entrar">{conSesion ? 'Sesión abierta' : 'Entrar'}</a>
    </nav>
  )
}

function Avisos({ avisos }) {
  return (
    <div className="avisos" role="status" aria-live="polite">
      {avisos.map((a) => (
        <p key={a.id} className={a.error ? 'aviso aviso-error' : 'aviso'}>{a.texto}</p>
      ))}
    </div>
  )
}

export default function App() {
  const [ruta, setRuta] = useState(leerRuta)
  const [datos, setDatos] = useState({ monedas: null, catalogos: null, error: null })
  const [conSesion, setConSesion] = useState(Boolean(almacen.token()))
  const [avisos, setAvisos] = useState([])

  useEffect(() => {
    const alCambiar = () => {
      setRuta(leerRuta())
      window.scrollTo({ top: 0 })
    }
    window.addEventListener('hashchange', alCambiar)
    return () => window.removeEventListener('hashchange', alCambiar)
  }, [])

  const avisar = useCallback((texto, error = false) => {
    const id = Math.random()
    setAvisos((a) => [...a, { id, texto, error }])
    setTimeout(() => setAvisos((a) => a.filter((x) => x.id !== id)), error ? 7000 : 3500)
  }, [])

  const recargar = useCallback(async () => {
    try {
      const [lista, catalogos] = await Promise.all([api('/monedas'), api('/catalogos')])
      setDatos({ monedas: lista.monedas, catalogos, error: null })
    } catch (error) {
      setDatos((d) => ({ ...d, error }))
    }
  }, [])

  useEffect(() => {
    recargar()
  }, [recargar])

  // Comprueba si la sesión guardada sigue valiendo (caduca a los 30 días)
  useEffect(() => {
    if (!almacen.token()) return
    api('/sesion').then((r) => {
      if (!r.activa) almacen.borrar()
      setConSesion(r.activa)
    }).catch(() => {})
  }, [])

  useEffect(() => {
    const caducada = () => {
      setConSesion(false)
      avisar('La sesión ha caducado. Vuelve a entrar para hacer cambios.', true)
    }
    window.addEventListener('sesion-caducada', caducada)
    return () => window.removeEventListener('sesion-caducada', caducada)
  }, [avisar])

  const contexto = useMemo(() => ({
    ...datos,
    recargar,
    avisar,
    conSesion,
    entrar: (token) => {
      almacen.guardar(token)
      setConSesion(true)
    },
    salir: () => {
      almacen.borrar()
      setConSesion(false)
    },
  }), [datos, recargar, avisar, conSesion])

  let pagina
  if (datos.error && !datos.monedas) {
    pagina = (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">La colección no se puede abrir</h1>
        <p>{datos.error.message}</p>
        <button type="button" className="boton" onClick={recargar}>Volver a intentarlo</button>
      </section>
    )
  } else if (!datos.monedas) {
    pagina = <section className="pagina pagina-vacia"><p className="cargando">Abriendo el tomo…</p></section>
  } else {
    switch (ruta.seccion) {
      case 'coleccion': pagina = <Coleccion busqueda={ruta.busqueda} />; break
      case 'moneda': pagina = <Ficha id={Number(ruta.param)} busqueda={ruta.busqueda} />; break
      case 'paises': pagina = <Paises />; break
      case 'estadisticas': pagina = <Estadisticas />; break
      case 'anadir': pagina = <Editor />; break
      case 'editar': pagina = <Editor id={Number(ruta.param)} />; break
      case 'entrar': pagina = <Entrar />; break
      default: pagina = <Portada />
    }
  }

  return (
    <Contexto.Provider value={contexto}>
      <div className="libro">
        <Lomo actual={ruta.seccion} conSesion={conSesion} />
        <main className="hoja">{pagina}</main>
      </div>
      <Avisos avisos={avisos} />
    </Contexto.Provider>
  )
}
