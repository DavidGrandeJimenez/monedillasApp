import { useMemo, useState } from 'react'
import { useApp } from '../api'
import { ir } from '../App'
import { plural } from '../datos'
import { useBiblioteca } from './Biblioteca'
import { Selector } from './Fichero'
import {
  FILTROS_VACIOS, ORDENES_SITIOS, busquedaDe, categoriasDe, dominio, enlaceMapa, filtrarSitios, ordenarSitios,
  zonasDe,
} from './datos'

/**
 * Los sitios, en una tabla con buscar, categoría y orden. En el móvil cada fila se apila como una tarjetita
 * (cada celda con su nombre delante), porque cinco columnas no caben. Pulsar en cualquier parte de la fila abre la
 * ficha del sitio, salvo en sus enlaces y botones, que hacen lo suyo.
 */
export default function Sitios({ filtros, cambiar }) {
  const { sitios } = useBiblioteca()
  const { conSesion } = useApp()
  const [filtrosAbiertos, setFiltrosAbiertos] = useState(false)
  const poner = (clave) => (valor) => cambiar({ ...filtros, [clave]: valor })

  const categorias = useMemo(() => categoriasDe(sitios), [sitios])
  const zonas = useMemo(() => zonasDe(sitios), [sitios])
  const orden = ORDENES_SITIOS.some(([v]) => v === filtros.orden) ? filtros.orden : 'nombre'
  const lista = useMemo(() => ordenarSitios(filtrarSitios(sitios, filtros), orden), [sitios, filtros, orden])
  const sufijo = busquedaDe(filtros)
  const plegados = (filtros.categoria ? 1 : 0) + (filtros.zona ? 1 : 0) + (orden !== 'nombre' ? 1 : 0)
  const activos = (filtros.categoria ? 1 : 0) + (filtros.zona ? 1 : 0) + (filtros.q ? 1 : 0)
  const abrir = (e, s) => {
    if (e.target.closest('a, button') || window.getSelection()?.toString()) return
    ir(`/biblioteca/sitio/${s.id}${sufijo}`)
  }
  const limpiar = () => cambiar({ ...FILTROS_VACIOS, tipo: filtros.tipo, orden: filtros.orden, vista: filtros.vista })

  if (!sitios.length) {
    return (
      <div className="vacio">
        <p>Aún no hay sitios apuntados: restaurantes, tiendas, museos, miradores…</p>
        {conSesion
          ? <a className="boton" href={`#/biblioteca/anadir-sitio${sufijo}`}>Añadir el primer sitio</a>
          : <a className="boton" href="#/biblioteca/entrar">Entrar para añadir sitios</a>}
      </div>
    )
  }

  return (
    <>
      <div className="bib-filtros" data-abiertos={filtrosAbiertos}>
        <label className="campo bib-filtro bib-filtro-buscar">
          <span className="campo-etiqueta">Buscar</span>
          <input type="search" value={filtros.q} onChange={(e) => poner('q')(e.target.value)}
            placeholder="Nombre, zona, dirección, observaciones…" autoComplete="off" />
        </label>
        <button type="button" className="bib-filtros-conmutar" aria-expanded={filtrosAbiertos}
          onClick={() => setFiltrosAbiertos(!filtrosAbiertos)}>
          Filtros y orden{plegados ? ` (${plegados})` : ''}
        </button>
        <div className="bib-filtros-mas">
          <Selector etiqueta="Categoría" valor={filtros.categoria} alCambiar={poner('categoria')} todos="Todas"
            opciones={categorias.map((c) => [c.nombre, `${c.nombre} (${c.n})`])} />
          {zonas.length > 0 && (
            <Selector etiqueta="Zona/Estación" valor={filtros.zona} alCambiar={poner('zona')} todos="Todas"
              opciones={zonas.map((z) => [z.nombre, `${z.nombre} (${z.n})`])} />
          )}
          <label className="campo bib-filtro">
            <span className="campo-etiqueta">Orden</span>
            <select value={orden} onChange={(e) => poner('orden')(e.target.value)}>
              {ORDENES_SITIOS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
            </select>
          </label>
        </div>
      </div>

      {activos > 0 && (
        <p className="bib-recuento">
          {plural(lista.length, 'sitio', 'sitios')} de {sitios.length}.{' '}
          <button type="button" className="enlace-boton" onClick={limpiar}>Quitar los filtros</button>
        </p>
      )}

      {!lista.length ? (
        <div className="vacio">
          <p>Ningún sitio cumple estos filtros.</p>
          <button type="button" className="boton" onClick={limpiar}>Ver todos los sitios</button>
        </div>
      ) : (
        <div className="bib-sitios">
          <table className="bib-sitios-tabla">
            <thead>
              <tr>
                <th scope="col">Nombre</th>
                <th scope="col">Categoría</th>
                <th scope="col">Zona/Estación</th>
                <th scope="col">Dirección</th>
                <th scope="col">Web</th>
                <th scope="col">Observaciones</th>
                {conSesion && <th scope="col"><span className="visualmente-oculto">Editar</span></th>}
              </tr>
            </thead>
            <tbody>
              {lista.map((s) => (
                <tr key={s.id} className="bib-sitio-fila" onClick={(e) => abrir(e, s)}>
                  <th scope="row" className="bib-sitio-nombre">
                    <a href={`#/biblioteca/sitio/${s.id}${sufijo}`}>{s.nombre}</a>
                  </th>
                  <td data-campo="Categoría">
                    <button type="button" className="bib-sitio-categoria" title={`Ver solo «${s.categoria}»`}
                      onClick={() => poner('categoria')(s.categoria)}>
                      {s.categoria}
                    </button>
                  </td>
                  <td data-campo="Zona/Estación" data-vacio={!s.zona || undefined}>
                    {s.zona && (
                      <button type="button" className="enlace-boton bib-sitio-zona" title={`Ver solo «${s.zona}»`}
                        onClick={() => poner('zona')(s.zona)}>
                        {s.zona}
                      </button>
                    )}
                  </td>
                  <td data-campo="Dirección" data-vacio={!s.direccion || undefined}>
                    {s.direccion && (
                      <a href={enlaceMapa(s.direccion)} target="_blank" rel="noopener noreferrer">{s.direccion}</a>
                    )}
                  </td>
                  <td data-campo="Web" data-vacio={!s.url || undefined}>
                    {s.url && <a href={s.url} target="_blank" rel="noopener noreferrer">{dominio(s.url)}</a>}
                  </td>
                  <td data-campo="Observaciones" data-vacio={!s.observaciones || undefined} className="bib-sitio-obs">
                    {s.observaciones}
                  </td>
                  {conSesion && (
                    <td className="bib-sitio-editar">
                      <a href={`#/biblioteca/editar-sitio/${s.id}${sufijo}`} aria-label={`Editar ${s.nombre}`}>Editar</a>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
