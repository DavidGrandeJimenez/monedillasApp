import { useMemo, useState } from 'react'
import { urlImagen, useApp } from '../api'
import { plural } from '../datos'
import { useBiblioteca } from './Biblioteca'
import { Selector } from './Fichero'
import {
  ESTADOS_RECETA, FILTROS_VACIOS, ORDENES_RECETAS, busquedaDe, categoriasDe, filtrarRecetas, fraseReceta,
  lineasIngredientes, ordenarRecetas,
} from './datos'

/** Una receta en el fichero: la foto del plato, el nombre, si se ha cocinado y los primeros ingredientes. */
function TarjetaReceta({ receta, busqueda }) {
  const foto = urlImagen(receta.foto, true)
  return (
    <a className="bib-ficha bib-ficha-receta" href={`#/biblioteca/receta/${receta.id}${busqueda}`}>
      <span className="bib-ficha-cabeza">
        <span>Receta</span>
        {receta.categoria && <span>{receta.categoria}</span>}
      </span>
      <span className="bib-ficha-cuerpo">
        {foto && <img className="bib-ficha-portada bib-receta-foto" src={foto} alt="" loading="lazy" decoding="async" />}
        <span className="bib-ficha-texto">
          <span className="bib-ficha-titulo">{receta.nombre}</span>
          <span className={`bib-estado bib-estado-${receta.estado}`}>{fraseReceta(receta)}</span>
          <span className="bib-ficha-generos bib-receta-ingredientes">{lineasIngredientes(receta.ingredientes).join(', ')}</span>
        </span>
      </span>
      <span className="bib-ficha-agujero" aria-hidden="true" />
    </a>
  )
}

/** Las recetas, en fichas, con buscar, categoría, si se han cocinado y orden. */
export default function Recetas({ filtros, cambiar }) {
  const { recetas } = useBiblioteca()
  const { conSesion } = useApp()
  const [filtrosAbiertos, setFiltrosAbiertos] = useState(false)
  const poner = (clave) => (valor) => cambiar({ ...filtros, [clave]: valor })

  const categorias = useMemo(() => categoriasDe(recetas), [recetas])
  const orden = ORDENES_RECETAS.some(([v]) => v === filtros.orden) ? filtros.orden : 'nombre'
  const estado = ESTADOS_RECETA.some(([v]) => v === filtros.estado) ? filtros.estado : ''
  const lista = useMemo(() => ordenarRecetas(filtrarRecetas(recetas, { ...filtros, estado }), orden),
    [recetas, filtros, estado, orden])
  const sufijo = busquedaDe(filtros)
  const plegados = (filtros.categoria ? 1 : 0) + (estado ? 1 : 0) + (orden !== 'nombre' ? 1 : 0)
  const activos = (filtros.categoria ? 1 : 0) + (estado ? 1 : 0) + (filtros.q ? 1 : 0)
  const limpiar = () => cambiar({ ...FILTROS_VACIOS, tipo: filtros.tipo, orden: filtros.orden, vista: filtros.vista })

  if (!recetas.length) {
    return (
      <div className="vacio">
        <p>Aún no hay recetas apuntadas.</p>
        {conSesion
          ? <a className="boton" href={`#/biblioteca/anadir-receta${sufijo}`}>Añadir la primera receta</a>
          : <a className="boton" href="#/biblioteca/entrar">Entrar para añadir recetas</a>}
      </div>
    )
  }

  return (
    <>
      <div className="bib-filtros" data-abiertos={filtrosAbiertos}>
        <label className="campo bib-filtro bib-filtro-buscar">
          <span className="campo-etiqueta">Buscar</span>
          <input type="search" value={filtros.q} onChange={(e) => poner('q')(e.target.value)}
            placeholder="Nombre, ingrediente, observaciones…" autoComplete="off" />
        </label>
        <button type="button" className="bib-filtros-conmutar" aria-expanded={filtrosAbiertos}
          onClick={() => setFiltrosAbiertos(!filtrosAbiertos)}>
          Filtros y orden{plegados ? ` (${plegados})` : ''}
        </button>
        <div className="bib-filtros-mas">
          {categorias.length > 0 && (
            <Selector etiqueta="Categoría" valor={filtros.categoria} alCambiar={poner('categoria')} todos="Todas"
              opciones={categorias.map((c) => [c.nombre, `${c.nombre} (${c.n})`])} />
          )}
          <Selector etiqueta="Estado" valor={estado} alCambiar={poner('estado')} todos="Todas"
            opciones={ESTADOS_RECETA} />
          <label className="campo bib-filtro">
            <span className="campo-etiqueta">Orden</span>
            <select value={orden} onChange={(e) => poner('orden')(e.target.value)}>
              {ORDENES_RECETAS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
            </select>
          </label>
        </div>
      </div>

      {activos > 0 && (
        <p className="bib-recuento">
          {plural(lista.length, 'receta', 'recetas')} de {recetas.length}.{' '}
          <button type="button" className="enlace-boton" onClick={limpiar}>Quitar los filtros</button>
        </p>
      )}

      {!lista.length ? (
        <div className="vacio">
          <p>Ninguna receta cumple estos filtros.</p>
          <button type="button" className="boton" onClick={limpiar}>Ver todas las recetas</button>
        </div>
      ) : (
        <div className="bib-fichas">
          {lista.map((r) => <TarjetaReceta key={r.id} receta={r} busqueda={sufijo} />)}
        </div>
      )}
    </>
  )
}
