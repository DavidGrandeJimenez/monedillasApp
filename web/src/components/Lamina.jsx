import { urlImagen } from '../api'
import { listaAnios } from '../datos'

// Una figura de la enciclopedia: la foto impresa sobre el papel (el fondo blanco se funde con él) y su pie.
// Al pasar el puntero se inclina hacia él y un brillo recorre el metal.

function inclinar(e) {
  const caja = e.currentTarget.getBoundingClientRect()
  const px = (e.clientX - caja.left) / caja.width
  const py = (e.clientY - caja.top) / caja.height
  e.currentTarget.style.setProperty('--rx', `${(0.5 - py) * 14}deg`)
  e.currentTarget.style.setProperty('--ry', `${(px - 0.5) * 18}deg`)
  e.currentTarget.style.setProperty('--px', `${px * 100}%`)
  e.currentTarget.style.setProperty('--py', `${py * 100}%`)
}

function enderezar(e) {
  e.currentTarget.style.setProperty('--rx', '0deg')
  e.currentTarget.style.setProperty('--ry', '0deg')
}

export default function Lamina({ moneda, busqueda = '', conPais = false }) {
  const imagen = urlImagen(moneda.imagen, true)
  return (
    <figure className="lamina">
      <a
        className="lamina-placa"
        href={`#/moneda/${moneda.id}${busqueda}`}
        onPointerMove={(e) => e.pointerType === 'mouse' && inclinar(e)}
        onPointerLeave={enderezar}
        aria-label={`${moneda.titulo}, ${moneda.pais.nombre}`}
      >
        {imagen
          ? <img src={imagen} alt="" loading="lazy" decoding="async" width="300" height="300" />
          : <span className="lamina-sinfoto">Sin foto</span>}
        <span className="lamina-brillo" aria-hidden="true" />
      </a>
      <figcaption>
        <span className="lamina-fig">Fig. {moneda.id}.</span>{' '}
        <span className="lamina-titulo">{moneda.titulo}</span>
        <span className="lamina-datos">
          {conPais && <>{moneda.pais.nombre}, </>}
          {moneda.unidades.length > 1
            ? `${moneda.unidades.length} ejemplares: ${listaAnios(moneda.unidades)}`
            : listaAnios(moneda.unidades)}
          {moneda.es_replica && ', réplica'}
        </span>
      </figcaption>
    </figure>
  )
}

export function Bandera({ nombre, alt = '', tamano = 'normal' }) {
  if (!nombre) return <span className={`bandera bandera-${tamano} bandera-vacia`} aria-hidden="true" />
  return (
    <img
      className={`bandera bandera-${tamano}`}
      src={urlImagen(nombre, true)}
      alt={alt}
      loading="lazy"
      decoding="async"
    />
  )
}
