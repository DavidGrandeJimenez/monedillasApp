import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import '@fontsource/courier-prime/400.css'
import '@fontsource/courier-prime/700.css'
import './biblioteca.css'
import { api, useApp } from '../api'
import Fichero from './Fichero'
import FichaObra from './FichaObra'
import EditorObra from './EditorObra'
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
 * La app de la Biblioteca: #/biblioteca, #/biblioteca/obra/5, #/biblioteca/anadir, #/biblioteca/editar/5.
 * Se queda montada mientras se navega por dentro, así que las obras se cargan una sola vez.
 */
export default function Biblioteca({ sub, id, busqueda }) {
  const [estado, setEstado] = useState({ obras: null, error: null })

  const recargar = useCallback(async () => {
    try {
      const r = await api('/biblioteca/obras')
      setEstado({ obras: r.obras, error: null })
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
  } else {
    pagina = <Fichero busqueda={busqueda} />
  }

  return (
    <ContextoBiblioteca.Provider value={{ obras: estado.obras, recargar }}>
      <div className="bib">{pagina}</div>
    </ContextoBiblioteca.Provider>
  )
}
