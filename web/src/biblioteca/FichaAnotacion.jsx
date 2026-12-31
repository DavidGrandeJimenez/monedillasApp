import { useState } from 'react'
import { api, useApp } from '../api'
import { ir } from '../App'
import { useAccionBiblioteca, useBiblioteca } from './Biblioteca'
import { dominio, esLista, fechaLegible } from './datos'

const NUEVO = { texto: '', enlace: '', precio: '', ocasion: '' }

/** Apuntar algo al final de una lista. En los regalos se pueden poner además el enlace, el precio y la ocasión. */
function Apuntar({ apartado, hacer }) {
  const [nuevo, setNuevo] = useState(NUEVO)
  const [ocupado, setOcupado] = useState(false)
  const set = (clave) => (e) => setNuevo({ ...nuevo, [clave]: e.target.value })
  const regalos = apartado.clase === 'regalos'

  const apuntar = async (e) => {
    e.preventDefault()
    if (!nuevo.texto.trim() || ocupado) return
    setOcupado(true)
    const hecho = await hacer(() => api(`/biblioteca/anotaciones/apartados/${apartado.id}/elementos`,
      { method: 'POST', body: { ...nuevo, enlace: nuevo.enlace.trim() || null } }))
    setOcupado(false)
    if (hecho) setNuevo(NUEVO)
  }

  return (
    <form className="bib-apuntar" onSubmit={apuntar}>
      <div className="bib-apuntar-linea">
        <input value={nuevo.texto} onChange={set('texto')} maxLength={500} autoComplete="off"
          aria-label={`Añadir a ${apartado.nombre}`} placeholder={regalos ? 'Otra idea…' : 'Añadir a la lista…'} />
        <button type="submit" className="boton" disabled={ocupado || !nuevo.texto.trim()}>Añadir</button>
      </div>
      {regalos && nuevo.texto.trim() && (
        <div className="bib-regalo-datos">
          <input value={nuevo.precio} onChange={set('precio')} maxLength={40} aria-label="Precio" placeholder="Precio (opcional)" />
          <input value={nuevo.ocasion} onChange={set('ocasion')} maxLength={60} aria-label="Ocasión" placeholder="Ocasión (opcional)" />
          <input type="url" value={nuevo.enlace} onChange={set('enlace')} maxLength={1000} aria-label="Enlace" placeholder="https://… (opcional)" />
        </div>
      )}
    </form>
  )
}

function Casilla({ elemento, regalos, hacer }) {
  const [ocupado, setOcupado] = useState(false)
  const marcar = async (e) => {
    const hecho = e.target.checked
    setOcupado(true)
    await hacer(() => api(`/biblioteca/anotaciones/elementos/${elemento.id}/hecho`, { method: 'PUT', body: { hecho } }))
    setOcupado(false)
  }
  const datos = [elemento.precio, elemento.ocasion].filter(Boolean).join(', ')
  return (
    <li className={elemento.hecho_el ? 'bib-casilla-hecha' : undefined}>
      <label>
        <input type="checkbox" checked={Boolean(elemento.hecho_el)} disabled={ocupado} onChange={marcar} />
        <span className="bib-casilla-texto">{elemento.texto}</span>
      </label>
      {(datos || elemento.enlace || (regalos && elemento.hecho_el)) && (
        <span className="bib-casilla-datos">
          {datos}
          {elemento.enlace && (
            <>{datos && ' · '}<a href={elemento.enlace} target="_blank" rel="noopener noreferrer">{dominio(elemento.enlace)}</a></>
          )}
          {regalos && elemento.hecho_el && (
            <>{(datos || elemento.enlace) && ' · '}Regalado el {fechaLegible(elemento.hecho_el)}</>
          )}
        </span>
      )}
    </li>
  )
}

/** Una ficha abierta: sus apartados, con las casillas que se marcan y se añaden aquí mismo. */
export default function FichaAnotacion({ id, busqueda }) {
  const { anotaciones, ponerAnotacion } = useBiblioteca()
  const { avisar } = useApp()
  const accion = useAccionBiblioteca()
  const [confirmando, setConfirmando] = useState(false)
  const sufijo = busqueda ? `?${busqueda}` : '?tipo=anotacion'
  const ficha = anotaciones.find((f) => f.id === id)

  if (!ficha) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Esta ficha no está en las Anotaciones</h1>
        <p><a href="#/biblioteca?tipo=anotacion">Volver a las anotaciones</a></p>
      </section>
    )
  }

  // La API devuelve la ficha ya cambiada: no hace falta recargar toda la Biblioteca por una casilla
  const hacer = async (peticion) => {
    try {
      ponerAnotacion(await peticion())
      return true
    } catch (e) {
      avisar(e.message, true)
      return false
    }
  }

  const borrar = async () => {
    const hecho = await accion(() => api(`/biblioteca/anotaciones/${id}`, { method: 'DELETE' }), 'Ficha borrada')
    if (hecho !== undefined) ir(`/biblioteca${sufijo}`)
  }

  return (
    <article className="pagina bib-pagina">
      <p className="bib-migas">
        <a href="#/biblioteca">Biblioteca</a>{' / '}<a href={`#/biblioteca${sufijo}`}>Anotaciones</a>
      </p>

      <div className="bib-ficha bib-ficha-grande">
        <div className="bib-ficha-cabeza"><span>Anotaciones</span><span>Privada</span></div>
        <h1 className="bib-ficha-titulo">{ficha.nombre}</h1>
        {!ficha.apartados.length && <p className="bib-ficha-notas">Sin apartados todavía. Añádelos con «Editar».</p>}
        {ficha.apartados.map((a) => (
          <section key={a.id}>
            <h2 className="bib-receta-apartado">{a.nombre}</h2>
            {esLista(a) ? (
              <>
                {a.elementos.length > 0 && (
                  <ul className="bib-casillas">
                    {/* Lo pendiente primero; lo marcado baja al final */}
                    {[...a.elementos].sort((x, y) => Boolean(x.hecho_el) - Boolean(y.hecho_el)).map((e) => (
                      <Casilla key={e.id} elemento={e} regalos={a.clase === 'regalos'} hacer={hacer} />
                    ))}
                  </ul>
                )}
                <Apuntar apartado={a} hacer={hacer} />
              </>
            ) : (
              <p className="bib-ficha-notas bib-receta-texto">
                {a.texto || <span className="bib-linea-etiqueta">Nada apuntado.</span>}
              </p>
            )}
          </section>
        ))}
        <span className="bib-ficha-agujero" aria-hidden="true" />
      </div>

      <div className="acciones bib-acciones">
        <a className="boton" href={`#/biblioteca/editar-anotacion/${id}${sufijo}`}>Editar</a>
        {confirmando ? (
          <>
            <button type="button" className="boton boton-peligro" onClick={borrar}>Sí, borrar la ficha</button>
            <button type="button" className="enlace-boton" onClick={() => setConfirmando(false)}>Cancelar</button>
          </>
        ) : (
          <button type="button" className="enlace-boton" onClick={() => setConfirmando(true)}>Borrar…</button>
        )}
      </div>
    </article>
  )
}
