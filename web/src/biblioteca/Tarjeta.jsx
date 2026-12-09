import { useState } from 'react'
import { urlImagen } from '../api'
import { TIPOS, fraseEstado } from './datos'

/**
 * La imagen de una portada. Si es apaisada (las capturas que daba RAWG o una subida a mano), lleva la clase
 * «bib-apaisada» y se ve entera en su forma en vez de recortarse para llenar un hueco de carátula.
 */
export function ImagenPortada({ className = '', ...props }) {
  const [apaisada, setApaisada] = useState(false)
  return (
    <img {...props} className={`${className}${apaisada ? ' bib-apaisada' : ''}`.trim() || undefined}
      onLoad={(e) => setApaisada(e.currentTarget.naturalWidth > e.currentTarget.naturalHeight * 1.05)} />
  )
}

/** Una ficha de cartulina del fichero: cabecera con el tipo y el año, regla roja, datos a máquina y el agujero. */
export default function Tarjeta({ obra, busqueda = '' }) {
  const portada = urlImagen(obra.portada, true)
  return (
    <a className={`bib-ficha bib-ficha-${obra.tipo}`} href={`#/biblioteca/obra/${obra.id}${busqueda}`}>
      <span className="bib-ficha-cabeza">
        <span>{TIPOS[obra.tipo].uno}</span>
        {obra.anio && <span>{obra.anio}</span>}
      </span>
      <span className="bib-ficha-cuerpo">
        {portada && <ImagenPortada className="bib-ficha-portada" src={portada} alt="" loading="lazy" decoding="async" />}
        <span className="bib-ficha-texto">
          <span className="bib-ficha-titulo">{obra.titulo}</span>
          {obra.autor && <span>{obra.autor}</span>}
          <span className={`bib-estado bib-estado-${obra.estado}`}>{fraseEstado(obra)}</span>
          {obra.generos.length > 0 && <span className="bib-ficha-generos">{obra.generos.join(', ')}</span>}
        </span>
      </span>
      <span className="bib-ficha-agujero" aria-hidden="true" />
    </a>
  )
}

/** En la vista de portadas: la portada (o una ficha en blanco con el título) y el título debajo. */
export function Portada({ obra, busqueda = '' }) {
  const portada = urlImagen(obra.portada, true)
  return (
    <a className="bib-portada" href={`#/biblioteca/obra/${obra.id}${busqueda}`}>
      {portada
        ? <ImagenPortada src={portada} alt="" loading="lazy" decoding="async" />
        : <span className="bib-portada-vacia">{obra.titulo}</span>}
      <span className="bib-portada-pie">
        <span className="bib-portada-titulo">{obra.titulo}</span>
        <span className="bib-portada-datos">{TIPOS[obra.tipo].uno}{obra.anio ? `, ${obra.anio}` : ''}</span>
      </span>
    </a>
  )
}
