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

/**
 * La app de la Biblioteca: #/biblioteca, #/biblioteca/obra/5, #/biblioteca/anadir, #/biblioteca/editar/5,
 * #/biblioteca/sitio/5, #/biblioteca/anadir-sitio, #/biblioteca/editar-sitio/5, #/biblioteca/receta/5, #/biblioteca/anadir-receta y
 * #/biblioteca/editar-receta/5.
 * Se queda montada mientras se navega por dentro, así que las obras, los sitios y las recetas se cargan una sola vez.
 */
export default function Biblioteca({ sub, id, busqueda }) {
  const [estado, setEstado] = useState({ obras: null, sitios: null, recetas: null, error: null })

  const recargar = useCallback(async () => {
    try {
      const [o, s, r] = await Promise.all([api('/biblioteca/obras'), api('/biblioteca/sitios'), api('/biblioteca/recetas')])
      setEstado({ obras: o.obras, sitios: s.sitios, recetas: r.recetas, error: null })
    } catch (error) {
      setEstado((e) => ({ ...e, error }))
    }
  }, [])

  useEffect(() => {
    recargar()
  }, [recargar])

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
  } else {
    pagina = <Fichero busqueda={busqueda} />
  }

  return (
    <ContextoBiblioteca.Provider value={{ obras: estado.obras, sitios: estado.sitios, recetas: estado.recetas, recargar }}>
      <div className="bib">{pagina}</div>
    </ContextoBiblioteca.Provider>
  )
}
