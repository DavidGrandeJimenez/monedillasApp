import { useMemo } from 'react'
import { useBiblioteca } from './Biblioteca'
import { busquedaDe, filtrarAnotaciones, resumenApartado } from './datos'

/** Una ficha en el fichero: el nombre y qué hay en cada apartado. */
function TarjetaAnotacion({ ficha, busqueda }) {
  return (
    <a className="bib-ficha" href={`#/biblioteca/anotacion/${ficha.id}${busqueda}`}>
      <span className="bib-ficha-cabeza"><span>Anotaciones</span></span>
      <span className="bib-ficha-cuerpo">
        <span className="bib-ficha-texto">
          <span className="bib-ficha-titulo">{ficha.nombre}</span>
          {ficha.apartados.slice(0, 5).map((a) => (
            <span key={a.id}>
              {a.nombre}{resumenApartado(a) && <span className="bib-ficha-generos">: {resumenApartado(a)}</span>}
            </span>
          ))}
        </span>
      </span>
      <span className="bib-ficha-agujero" aria-hidden="true" />
    </a>
  )
}

/** Las anotaciones, solo con la sesión abierta: una ficha por persona o tema, con un buscador en todo su contenido. */
export default function Anotaciones({ filtros, cambiar }) {
  const { anotaciones } = useBiblioteca()
  const lista = useMemo(() => filtrarAnotaciones(anotaciones, filtros.q), [anotaciones, filtros.q])
  const sufijo = busquedaDe(filtros)

  if (!anotaciones.length) {
    return (
      <div className="vacio">
        <p>Aún no hay anotaciones: ideas de regalo, gustos de alguien, listas… Solo se ven con la sesión abierta.</p>
        <a className="boton" href={`#/biblioteca/anadir-anotacion${sufijo}`}>Crear la primera ficha</a>
      </div>
    )
  }

  return (
    <>
      <div className="bib-filtros">
        <label className="campo bib-filtro bib-filtro-buscar">
          <span className="campo-etiqueta">Buscar</span>
          <input type="search" value={filtros.q} onChange={(e) => cambiar({ ...filtros, q: e.target.value })}
            placeholder="Nombre, regalo, gusto…" autoComplete="off" />
        </label>
      </div>
      {!lista.length ? (
        <div className="vacio">
          <p>Ninguna ficha tiene ese texto.</p>
          <button type="button" className="boton" onClick={() => cambiar({ ...filtros, q: '' })}>Ver todas las fichas</button>
        </div>
      ) : (
        <div className="bib-fichas">
          {lista.map((f) => <TarjetaAnotacion key={f.id} ficha={f} busqueda={sufijo} />)}
        </div>
      )}
    </>
  )
}

