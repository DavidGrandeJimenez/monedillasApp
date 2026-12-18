import { useMemo, useState } from 'react'
import { api, urlImagen, useApp } from '../api'
import { ir } from '../App'
import { useAccionBiblioteca, useBiblioteca } from './Biblioteca'
import { dominio, filtrarRecetas, filtrosDesde, fraseReceta, lineasIngredientes, ordenarRecetas } from './datos'

/** Una receta abierta: la foto, los ingredientes en lista, la elaboración y las observaciones. */
export default function FichaReceta({ id, busqueda }) {
  const { recetas } = useBiblioteca()
  const { conSesion } = useApp()
  const accion = useAccionBiblioteca()
  const [confirmando, setConfirmando] = useState(false)
  const sufijo = busqueda ? `?${busqueda}` : '?tipo=receta'

  // Anterior y siguiente dentro de la lista desde la que se llegó, con sus filtros y orden
  const lista = useMemo(() => {
    const f = filtrosDesde(busqueda)
    return ordenarRecetas(filtrarRecetas(recetas, f), f.orden)
  }, [recetas, busqueda])
  const receta = recetas.find((r) => r.id === id)

  if (!receta) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Esta receta no está en la Biblioteca</h1>
        <p><a href="#/biblioteca?tipo=receta">Volver a las recetas</a></p>
      </section>
    )
  }

  const posicion = lista.findIndex((r) => r.id === id)
  const anterior = posicion > 0 ? lista[posicion - 1] : null
  const siguiente = posicion >= 0 && posicion < lista.length - 1 ? lista[posicion + 1] : null
  const foto = urlImagen(receta.foto)
  const ingredientes = lineasIngredientes(receta.ingredientes)

  const borrar = async () => {
    const hecho = await accion(() => api(`/biblioteca/recetas/${id}`, { method: 'DELETE' }), 'Receta borrada')
    if (hecho !== undefined) ir(`/biblioteca${sufijo}`)
  }

  return (
    <article className="pagina bib-pagina">
      <p className="bib-migas">
        <a href="#/biblioteca">Biblioteca</a>{' / '}<a href={`#/biblioteca${sufijo}`}>Recetas</a>
      </p>

      <div className="bib-ficha bib-ficha-grande bib-ficha-receta">
        <div className="bib-ficha-cabeza">
          <span>Receta</span>
          {receta.categoria && (
            <a href={`#/biblioteca?tipo=receta&categoria=${encodeURIComponent(receta.categoria)}`}>{receta.categoria}</a>
          )}
        </div>
        <div className="bib-ficha-cuerpo">
          {foto && <img className="bib-ficha-portada bib-receta-foto" src={foto} alt={`Foto de ${receta.nombre}`} />}
          <div className="bib-ficha-texto">
            <h1 className="bib-ficha-titulo">{receta.nombre}</h1>
            <p className={`bib-linea bib-estado bib-estado-${receta.estado}`}>{fraseReceta(receta)}.</p>
            {receta.url && (
              <p className="bib-linea">
                <span className="bib-linea-etiqueta">Sacada de:</span>{' '}
                <a href={receta.url} target="_blank" rel="noopener noreferrer">{dominio(receta.url)}</a>
              </p>
            )}
          </div>
        </div>

        <h2 className="bib-receta-apartado">Ingredientes</h2>
        <ul className="bib-receta-ingredientes-lista">
          {ingredientes.map((l, i) => <li key={i}>{l}</li>)}
        </ul>

        <h2 className="bib-receta-apartado">Elaboración</h2>
        <p className="bib-ficha-descripcion bib-receta-texto">{receta.elaboracion}</p>

        {receta.observaciones && (
          <>
            <h2 className="bib-receta-apartado">Observaciones</h2>
            <p className="bib-ficha-notas bib-receta-texto">{receta.observaciones}</p>
          </>
        )}
        <span className="bib-ficha-agujero" aria-hidden="true" />
      </div>

      {conSesion && (
        <div className="acciones bib-acciones">
          <a className="boton" href={`#/biblioteca/editar-receta/${id}${sufijo}`}>Editar</a>
          {confirmando ? (
            <>
              <button type="button" className="boton boton-peligro" onClick={borrar}>Sí, borrar la receta</button>
              <button type="button" className="enlace-boton" onClick={() => setConfirmando(false)}>Cancelar</button>
            </>
          ) : (
            <button type="button" className="enlace-boton" onClick={() => setConfirmando(true)}>Borrar…</button>
          )}
        </div>
      )}

      <nav className="pasar-pagina" aria-label="Otras recetas">
        {anterior ? (
          <a href={`#/biblioteca/receta/${anterior.id}${sufijo}`} className="pasar-anterior">
            <span className="pasar-etiqueta">Receta anterior</span>
            <span className="pasar-titulo">{anterior.nombre}</span>
          </a>
        ) : <span />}
        <a href={`#/biblioteca${sufijo}`} className="pasar-volver">Volver a las recetas</a>
        {siguiente ? (
          <a href={`#/biblioteca/receta/${siguiente.id}${sufijo}`} className="pasar-siguiente">
            <span className="pasar-etiqueta">Receta siguiente</span>
            <span className="pasar-titulo">{siguiente.nombre}</span>
          </a>
        ) : <span />}
      </nav>
    </article>
  )
}
