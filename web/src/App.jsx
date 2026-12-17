import { useCallback, useEffect, useMemo, useState } from 'react'
import { Contexto, api, sesion as almacen } from './api'
import Portada from './pages/Portada'
import Coleccion from './pages/Coleccion'
import Ficha from './pages/Ficha'
import Paises from './pages/Paises'
import Estadisticas from './pages/Estadisticas'
import Etiquetas from './pages/Etiquetas'
import BanderasEtiqueta from './pages/BanderasEtiqueta'
import Editor from './pages/Editor'
import Entrar from './pages/Entrar'
import Biblioteca from './biblioteca/Biblioteca'

// Rutas con hash (#/coleccion?pais=3): funcionan en Cloudflare Pages sin reglas de reescritura
function leerRuta() {
  const hash = window.location.hash.replace(/^#\/?/, '')
  const [camino, busqueda = ''] = hash.split('?')
  const [seccion = '', param, param2] = camino.split('/')
  return { seccion, param, param2, busqueda }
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

// La Biblioteca tiene su propio lomo, de roble en vez de piel, con la vuelta a Monedillas
const SECCIONES_BIBLIOTECA = [
  { ruta: 'biblioteca', nombre: 'Fichero' },
  { ruta: '', nombre: 'Monedillas' },
]

function Lomo({ actual, conSesion, biblioteca = false }) {
  let secciones = biblioteca ? SECCIONES_BIBLIOTECA : SECCIONES
  if (conSesion) {
    secciones = biblioteca
      ? [secciones[0], { ruta: 'biblioteca/anadir', nombre: 'Añadir' }, ...secciones.slice(1)]
      : [...secciones, { ruta: 'anadir', nombre: 'Añadir' }]
  }
  const entrar = biblioteca ? 'biblioteca/entrar' : 'entrar'
  return (
    <nav className={`lomo${biblioteca ? ' lomo-biblioteca' : ''}`} aria-label="Secciones">
      <a className="lomo-titulo" href={biblioteca ? '#/biblioteca' : '#/'} aria-label={biblioteca ? 'Biblioteca, fichero' : 'Monedillas, portada'}>
        <span>{biblioteca ? 'Biblioteca' : 'Monedillas'}</span>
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
          <a href={`#/${entrar}`} aria-current={actual === entrar ? 'page' : undefined}>{conSesion ? 'Sesión' : 'Entrar'}</a>
        </li>
      </ul>
      <a className="lomo-sesion" href={`#/${entrar}`}>{conSesion ? 'Sesión abierta' : 'Entrar'}</a>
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

  const enBiblioteca = ruta.seccion === 'biblioteca'
  let pagina
  if (enBiblioteca) {
    // La Biblioteca no necesita las monedas: carga sus propios datos
    pagina = <Biblioteca sub={ruta.param} id={Number(ruta.param2)} busqueda={ruta.busqueda} />
  } else if (datos.error && !datos.monedas) {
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
      case 'etiquetas': pagina = ruta.param === 'banderas' ? <BanderasEtiqueta /> : <Etiquetas />; break
      default: pagina = <Portada />
    }
  }

  return (
    <Contexto.Provider value={contexto}>
      <div className={`libro${enBiblioteca ? ' libro-biblioteca' : ''}`}>
        <Lomo conSesion={conSesion} biblioteca={enBiblioteca}
          actual={enBiblioteca ? ['biblioteca', ...(['anadir', 'entrar'].includes(ruta.param) ? [ruta.param] : [])].join('/') : ruta.seccion} />
        <main className="hoja">{pagina}</main>
      </div>
      <Avisos avisos={avisos} />
    </Contexto.Provider>
  )
}
