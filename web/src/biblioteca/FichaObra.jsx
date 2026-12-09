import { useMemo, useState } from 'react'
import { api, urlImagen, useApp } from '../api'
import { ir } from '../App'
import { useAccionBiblioteca, useBiblioteca } from './Biblioteca'
import { ImagenPortada } from './Tarjeta'
import { TIPOS, filtrar, filtrosDesde, fraseEstado, fuenteDe, ordenar } from './datos'

/** Una línea de la ficha: «Dirección: Quentin Tarantino». */
function Linea({ etiqueta, children }) {
  return <p className="bib-linea"><span className="bib-linea-etiqueta">{etiqueta}:</span> {children}</p>
}

export default function FichaObra({ id, busqueda }) {
  const { obras } = useBiblioteca()
  const { conSesion } = useApp()
  const accion = useAccionBiblioteca()
  const [confirmando, setConfirmando] = useState(false)
  const sufijo = busqueda ? `?${busqueda}` : ''

  // Anterior y siguiente dentro de la lista desde la que se llegó, con sus filtros y orden
  const lista = useMemo(() => {
    const f = filtrosDesde(busqueda)
    return ordenar(filtrar(obras, f), f.orden)
  }, [obras, busqueda])
  const obra = obras.find((o) => o.id === id)

  if (!obra) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Esta ficha no está en la Biblioteca</h1>
        <p><a href="#/biblioteca">Volver al fichero</a></p>
      </section>
    )
  }

  const posicion = lista.findIndex((o) => o.id === id)
  const anterior = posicion > 0 ? lista[posicion - 1] : null
  const siguiente = posicion >= 0 && posicion < lista.length - 1 ? lista[posicion + 1] : null
  const tipo = TIPOS[obra.tipo]
  const portada = urlImagen(obra.portada)
  const filtro = (clave, valor) => `#/biblioteca?tipo=${obra.tipo}&${clave}=${encodeURIComponent(valor)}`

  const borrar = async () => {
    const hecho = await accion(() => api(`/biblioteca/obras/${id}`, { method: 'DELETE' }), 'Ficha borrada')
    if (hecho !== undefined) ir(`/biblioteca${sufijo}`)
  }

  return (
    <article className="pagina bib-pagina">
      <p className="bib-migas">
        <a href={`#/biblioteca${sufijo}`}>Biblioteca</a>
        {' / '}
        <a href={`#/biblioteca?tipo=${obra.tipo}`}>{tipo.varios}</a>
      </p>

      <div className="bib-ficha bib-ficha-grande">
        <div className="bib-ficha-cabeza">
          <span>{tipo.uno}</span>
          {obra.anio && <span>{obra.anio}</span>}
        </div>
        <div className="bib-ficha-cuerpo">
          {portada && <ImagenPortada className="bib-ficha-portada" src={portada} alt={`Portada de ${obra.titulo}`} />}
          <div className="bib-ficha-texto">
            <h1 className="bib-ficha-titulo">{obra.titulo}</h1>
            {obra.titulo_original && obra.titulo_original !== obra.titulo && (
              <Linea etiqueta="Título original">{obra.titulo_original}</Linea>
            )}
            {obra.autor && <Linea etiqueta={tipo.autor}>{obra.autor}</Linea>}
            {obra.plataforma && <Linea etiqueta="Plataforma">{obra.plataforma}</Linea>}
            {obra.temporadas && <Linea etiqueta="Temporadas">{obra.temporadas}</Linea>}
            {obra.paginas && <Linea etiqueta="Páginas">{obra.paginas}</Linea>}
            <p className={`bib-linea bib-estado bib-estado-${obra.estado}`}>{fraseEstado(obra)}.</p>
            {obra.generos.length > 0 && (
              <Linea etiqueta="Géneros">
                {obra.generos.map((g, i) => <span key={g}>{i > 0 && ', '}<a href={filtro('genero', g)}>{g}</a></span>)}
              </Linea>
            )}
            {obra.etiquetas.length > 0 && (
              <Linea etiqueta="Etiquetas">
                {obra.etiquetas.map((g, i) => <span key={g}>{i > 0 && ', '}<a href={filtro('etiqueta', g)}>{g}</a></span>)}
              </Linea>
            )}
          </div>
        </div>
        {obra.descripcion && <p className="bib-ficha-descripcion">{obra.descripcion}</p>}
        {obra.notas && (
          <p className="bib-ficha-notas"><span className="bib-linea-etiqueta">Notas:</span> {obra.notas}</p>
        )}
        {obra.enlace && (
          <p className="bib-linea">
            <a href={obra.enlace} target="_blank" rel="noopener noreferrer">
              {fuenteDe(obra.enlace) ? `Ficha en ${fuenteDe(obra.enlace)}` : 'Más información'}
            </a>
          </p>
        )}
        <span className="bib-ficha-agujero" aria-hidden="true" />
      </div>

      {conSesion && (
        <div className="acciones bib-acciones">
          <a className="boton" href={`#/biblioteca/editar/${id}${sufijo}`}>Editar</a>
          {confirmando ? (
            <>
              <button type="button" className="boton boton-peligro" onClick={borrar}>Sí, borrar la ficha</button>
              <button type="button" className="enlace-boton" onClick={() => setConfirmando(false)}>Cancelar</button>
            </>
          ) : (
            <button type="button" className="enlace-boton" onClick={() => setConfirmando(true)}>Borrar…</button>
          )}
        </div>
      )}

      <nav className="pasar-pagina" aria-label="Otras fichas">
        {anterior ? (
          <a href={`#/biblioteca/obra/${anterior.id}${sufijo}`} className="pasar-anterior">
            <span className="pasar-etiqueta">Ficha anterior</span>
            <span className="pasar-titulo">{anterior.titulo}</span>
          </a>
        ) : <span />}
        <a href={`#/biblioteca${sufijo}`} className="pasar-volver">Volver al fichero</a>
        {siguiente ? (
          <a href={`#/biblioteca/obra/${siguiente.id}${sufijo}`} className="pasar-siguiente">
            <span className="pasar-etiqueta">Ficha siguiente</span>
            <span className="pasar-titulo">{siguiente.titulo}</span>
          </a>
        ) : <span />}
      </nav>
    </article>
  )
}
