import { useMemo, useState } from 'react'
import { api, useApp } from '../api'
import { ir } from '../App'
import { useAccionBiblioteca, useBiblioteca } from './Biblioteca'
import { dominio, enlaceMapa, filtrarSitios, filtrosDesde, ordenarSitios } from './datos'

/** Una línea de la ficha: «Zona/Estación: La Latina». */
function Linea({ etiqueta, children }) {
  return <p className="bib-linea"><span className="bib-linea-etiqueta">{etiqueta}:</span> {children}</p>
}

/** Un sitio abierto, con todos sus datos, como las fichas de las obras y las recetas. */
export default function FichaSitio({ id, busqueda }) {
  const { sitios } = useBiblioteca()
  const { conSesion } = useApp()
  const accion = useAccionBiblioteca()
  const [confirmando, setConfirmando] = useState(false)
  const sufijo = busqueda ? `?${busqueda}` : '?tipo=sitio'

  // Anterior y siguiente dentro de la tabla desde la que se llegó, con sus filtros y orden
  const lista = useMemo(() => {
    const f = filtrosDesde(busqueda)
    return ordenarSitios(filtrarSitios(sitios, f), f.orden)
  }, [sitios, busqueda])
  const sitio = sitios.find((s) => s.id === id)

  if (!sitio) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Este sitio no está en la Biblioteca</h1>
        <p><a href="#/biblioteca?tipo=sitio">Volver a los sitios</a></p>
      </section>
    )
  }

  const posicion = lista.findIndex((s) => s.id === id)
  const anterior = posicion > 0 ? lista[posicion - 1] : null
  const siguiente = posicion >= 0 && posicion < lista.length - 1 ? lista[posicion + 1] : null
  const filtro = (clave, valor) => `#/biblioteca?tipo=sitio&${clave}=${encodeURIComponent(valor)}`

  const borrar = async () => {
    const hecho = await accion(() => api(`/biblioteca/sitios/${id}`, { method: 'DELETE' }), 'Sitio borrado')
    if (hecho !== undefined) ir(`/biblioteca${sufijo}`)
  }

  return (
    <article className="pagina bib-pagina">
      <p className="bib-migas">
        <a href="#/biblioteca">Biblioteca</a>{' / '}<a href={`#/biblioteca${sufijo}`}>Sitios</a>
      </p>

      <div className="bib-ficha bib-ficha-grande">
        <div className="bib-ficha-cabeza">
          <span>Sitio</span>
          <a href={filtro('categoria', sitio.categoria)}>{sitio.categoria}</a>
        </div>
        <div className="bib-ficha-cuerpo">
          <div className="bib-ficha-texto">
            <h1 className="bib-ficha-titulo">{sitio.nombre}</h1>
            {sitio.zona && <Linea etiqueta="Zona/Estación"><a href={filtro('zona', sitio.zona)}>{sitio.zona}</a></Linea>}
            {sitio.direccion && (
              <Linea etiqueta="Dirección">
                <a href={enlaceMapa(sitio.direccion)} target="_blank" rel="noopener noreferrer">{sitio.direccion}</a>
              </Linea>
            )}
            {sitio.url && (
              <Linea etiqueta="Web">
                <a href={sitio.url} target="_blank" rel="noopener noreferrer">{dominio(sitio.url)}</a>
              </Linea>
            )}
          </div>
        </div>
        {sitio.observaciones && (
          <p className="bib-ficha-notas"><span className="bib-linea-etiqueta">Observaciones:</span> {sitio.observaciones}</p>
        )}
        <span className="bib-ficha-agujero" aria-hidden="true" />
      </div>

      {conSesion && (
        <div className="acciones bib-acciones">
          <a className="boton" href={`#/biblioteca/editar-sitio/${id}${sufijo}`}>Editar</a>
          {confirmando ? (
            <>
              <button type="button" className="boton boton-peligro" onClick={borrar}>Sí, borrar el sitio</button>
              <button type="button" className="enlace-boton" onClick={() => setConfirmando(false)}>Cancelar</button>
            </>
          ) : (
            <button type="button" className="enlace-boton" onClick={() => setConfirmando(true)}>Borrar…</button>
          )}
        </div>
      )}

      <nav className="pasar-pagina" aria-label="Otros sitios">
        {anterior ? (
          <a href={`#/biblioteca/sitio/${anterior.id}${sufijo}`} className="pasar-anterior">
            <span className="pasar-etiqueta">Sitio anterior</span>
            <span className="pasar-titulo">{anterior.nombre}</span>
          </a>
        ) : <span />}
        <a href={`#/biblioteca${sufijo}`} className="pasar-volver">Volver a los sitios</a>
        {siguiente ? (
          <a href={`#/biblioteca/sitio/${siguiente.id}${sufijo}`} className="pasar-siguiente">
            <span className="pasar-etiqueta">Sitio siguiente</span>
            <span className="pasar-titulo">{siguiente.nombre}</span>
          </a>
        ) : <span />}
      </nav>
    </article>
  )
}
