import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import '@fontsource/courier-prime/400.css'
import '@fontsource/courier-prime/700.css'
import './biblioteca.css'
import { api, useApp } from '../api'
import Fichero from './Fichero'
import FichaObra from './FichaObra'
import EditorObra from './EditorObra'
import EditorSitio from './EditorSitio'
import FichaSitio from './FichaSitio'
import FichaReceta from './FichaReceta'
import EditorReceta from './EditorReceta'
import FichaAnotacion from './FichaAnotacion'
import EditorAnotacion from './EditorAnotacion'
import Entrar from '../pages/Entrar'

const ContextoBiblioteca = createContext(null)
export const useBiblioteca = () => useContext(ContextoBiblioteca)

/** Ejecuta un cambio, avisa del resultado y recarga la Biblioteca. Devuelve undefined si falla. */
export function useAccionBiblioteca() {
  const { avisar } = useApp()
  const { recargar } = useBiblioteca()
  return useCallback(async (accion, mensajeOk) => {
    try {
      const r = await accion()
      if (mensajeOk) avisar(mensajeOk)
      await recargar()
      return r
    } catch (e) {
      avisar(e.message, true)
      return undefined
    }
  }, [avisar, recargar])
}

/** Lo que solo se enseña con la sesión abierta y las anotaciones ya cargadas. */
export function Privado({ children }) {
  const { conSesion } = useApp()
  const { anotaciones, errorAnotaciones, recargar } = useBiblioteca()
  if (!conSesion) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Hace falta entrar</h1>
        <p>Las anotaciones son privadas: entra con la contraseña para verlas.</p>
        <a className="boton" href="#/biblioteca/entrar">Entrar</a>
      </section>
    )
  }
  if (anotaciones) return children
  if (!errorAnotaciones) return <section className="pagina pagina-vacia"><p className="cargando">Abriendo las anotaciones…</p></section>
  return (
    <section className="pagina pagina-vacia">
      <h1 className="cabeza">Las anotaciones no se pueden abrir</h1>
      <p>{errorAnotaciones.message}</p>
      <button type="button" className="boton" onClick={recargar}>Volver a intentarlo</button>
    </section>
  )
}

/**
 * La app de la Biblioteca: #/biblioteca, #/biblioteca/obra/5, #/biblioteca/anadir, #/biblioteca/editar/5,
 * #/biblioteca/sitio/5, #/biblioteca/anadir-sitio, #/biblioteca/editar-sitio/5, #/biblioteca/receta/5, #/biblioteca/anadir-receta,
 * #/biblioteca/editar-receta/5, #/biblioteca/anotacion/5, #/biblioteca/anadir-anotacion y #/biblioteca/editar-anotacion/5.
 * Se queda montada mientras se navega por dentro, así que las obras, los sitios y las recetas se cargan una sola vez.
 */
export default function Biblioteca({ sub, id, busqueda }) {
  const { conSesion } = useApp()
  const [estado, setEstado] = useState({ obras: null, sitios: null, recetas: null, error: null })
  const [privado, setPrivado] = useState({ anotaciones: null, error: null })

  // Aparte del resto y solo con sesión: si fallan, la Biblioteca se abre igual
  const recargarAnotaciones = useCallback(async () => {
    if (!conSesion) return
    try {
      const r = await api('/biblioteca/anotaciones')
      setPrivado({ anotaciones: r.anotaciones, error: null })
    } catch (error) {
      setPrivado((p) => ({ ...p, error }))
    }
  }, [conSesion])

  const ponerAnotacion = useCallback((ficha) => setPrivado((p) => ({
    ...p, anotaciones: p.anotaciones?.map((f) => (f.id === ficha.id ? ficha : f)) ?? null,
  })), [])

  const recargarObras = useCallback(async () => {
    try {
      const [o, s, r] = await Promise.all([api('/biblioteca/obras'), api('/biblioteca/sitios'), api('/biblioteca/recetas')])
      setEstado({ obras: o.obras, sitios: s.sitios, recetas: r.recetas, error: null })
    } catch (error) {
      setEstado((e) => ({ ...e, error }))
    }
  }, [])

  const recargar = useCallback(() => Promise.all([recargarObras(), recargarAnotaciones()]), [recargarObras, recargarAnotaciones])

  useEffect(() => {
    recargarObras()
  }, [recargarObras])

  useEffect(() => {
    if (!conSesion) setPrivado({ anotaciones: null, error: null }) // al salir no queda nada en memoria
    recargarAnotaciones()
  }, [conSesion, recargarAnotaciones])

  let pagina
  if (sub === 'entrar') {
    pagina = <Entrar biblioteca />
  } else if (estado.error && !estado.obras) {
    pagina = (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">La Biblioteca no se puede abrir</h1>
        <p>{estado.error.message}</p>
        <button type="button" className="boton" onClick={recargar}>Volver a intentarlo</button>
      </section>
    )
  } else if (!estado.obras) {
    pagina = <section className="pagina pagina-vacia"><p className="cargando">Abriendo el cajón…</p></section>
  } else if (sub === 'obra') {
    pagina = <FichaObra id={id} busqueda={busqueda} />
  } else if (sub === 'anadir' || sub === 'editar') {
    pagina = <EditorObra id={sub === 'editar' ? id : null} busqueda={busqueda} />
  } else if (sub === 'sitio') {
    pagina = <FichaSitio id={id} busqueda={busqueda} />
  } else if (sub === 'anadir-sitio' || sub === 'editar-sitio') {
    pagina = <EditorSitio key={sub + id} id={sub === 'editar-sitio' ? id : null} busqueda={busqueda} />
  } else if (sub === 'receta') {
    pagina = <FichaReceta id={id} busqueda={busqueda} />
  } else if (sub === 'anadir-receta' || sub === 'editar-receta') {
    pagina = <EditorReceta key={sub + id} id={sub === 'editar-receta' ? id : null} busqueda={busqueda} />
  } else if (sub === 'anotacion') {
    pagina = <Privado><FichaAnotacion key={id} id={id} busqueda={busqueda} /></Privado>
  } else if (sub === 'anadir-anotacion' || sub === 'editar-anotacion') {
    pagina = <Privado><EditorAnotacion key={sub + id} id={sub === 'editar-anotacion' ? id : null} busqueda={busqueda} /></Privado>
  } else {
    pagina = <Fichero busqueda={busqueda} />
  }

  return (
    <ContextoBiblioteca.Provider value={{
      obras: estado.obras, sitios: estado.sitios, recetas: estado.recetas, recargar, ponerAnotacion,
      anotaciones: conSesion ? privado.anotaciones : null, errorAnotaciones: privado.error,
    }}>
      <div className="bib">{pagina}</div>
    </ContextoBiblioteca.Provider>
  )
}
