import { useEffect, useMemo, useState } from 'react'
import { useApp } from '../api'
import { plural } from '../datos'
import { Privado, useBiblioteca } from './Biblioteca'
import Tarjeta, { Portada } from './Tarjeta'
import Sitios from './Sitios'
import Recetas from './Recetas'
import Anotaciones from './Anotaciones'
import {
  ANOTACION, CLAVES_TIPO, ESTADOS, ESTADOS_EN_GENERAL, FILTROS_VACIOS, ORDENES, RECETA, SITIO, TIPOS, busquedaDe, cuantas,
  filtrar, filtrosDesde, nombreEstado, ordenar, recuento,
} from './datos'

export function Selector({ etiqueta, valor, alCambiar, todos, opciones }) {
  return (
    <label className="campo bib-filtro">
      <span className="campo-etiqueta">{etiqueta}</span>
      <select value={valor} onChange={(e) => alCambiar(e.target.value)}>
        <option value="">{todos}</option>
        {opciones.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
      </select>
    </label>
  )
}

export default function Fichero({ busqueda }) {
  const { obras, sitios, recetas, anotaciones } = useBiblioteca()
  const { conSesion } = useApp()
  const [filtros, setFiltros] = useState(() => filtrosDesde(busqueda))
  const [filtrosAbiertos, setFiltrosAbiertos] = useState(false)

  useEffect(() => {
    setFiltros(filtrosDesde(busqueda))
  }, [busqueda])

  // Los filtros van en la dirección (para volver a la misma lista desde una ficha), sin recargar
  const cambiar = (nuevos) => {
    setFiltros(nuevos)
    window.history.replaceState(null, '', `#/biblioteca${busquedaDe(nuevos)}`)
  }
  const poner = (clave) => (valor) => cambiar({ ...filtros, [clave]: valor })

  // Los géneros, etiquetas y años que se ofrecen son los del tipo elegido
  const delTipo = useMemo(() => (filtros.tipo ? obras.filter((o) => o.tipo === filtros.tipo) : obras), [obras, filtros.tipo])
  const opciones = useMemo(() => ({
    generos: recuento(delTipo, 'generos').map((g) => [g.nombre, `${g.nombre} (${g.n})`]),
    etiquetas: recuento(delTipo, 'etiquetas').map((g) => [g.nombre, `${g.nombre} (${g.n})`]),
    anios: [...new Set(delTipo.map((o) => o.fecha?.slice(0, 4)).filter(Boolean))].sort().reverse().map((a) => [a, a]),
  }), [delTipo])
  const lista = useMemo(() => ordenar(filtrar(obras, filtros), filtros.orden), [obras, filtros])
  const sufijo = busquedaDe(filtros)
  const plegados = ['estado', 'genero', 'etiqueta', 'cuando'].filter((k) => filtros[k] !== FILTROS_VACIOS[k]).length
  const activos = plegados + (filtros.q ? 1 : 0)
  const porTipo = Object.fromEntries(CLAVES_TIPO.map((t) => [t, obras.filter((o) => o.tipo === t).length]))

  const resumen = CLAVES_TIPO.filter((t) => porTipo[t]).map((t) => cuantas(porTipo[t], t))
  const enSitios = filtros.tipo === SITIO
  const enRecetas = filtros.tipo === RECETA
  const enAnotaciones = filtros.tipo === ANOTACION
  // Obras, sitios, recetas y anotaciones son cosas distintas: cada una con sus filtros y su orden
  const apartado = (tipo) => ([SITIO, RECETA, ANOTACION].includes(tipo) ? tipo : 'obras')
  // Cambiar de pestaña deja la búsqueda; los filtros y el orden de un apartado no valen para otro
  const aPestana = (tipo) => {
    if (apartado(tipo) !== apartado(filtros.tipo)) cambiar({ ...FILTROS_VACIOS, tipo, q: filtros.q, vista: filtros.vista })
    else cambiar({ ...filtros, tipo, genero: '', etiqueta: '' })
  }

  return (
    <div className="pagina bib-pagina">
      <header className="bib-cabecera">
        <div>
          <h1 className="cabeza bib-titulo">Biblioteca</h1>
          <p className="resumen">
            {obras.length
              ? `${resumen.slice(0, -1).join(', ')}${resumen.length > 1 ? ' y ' : ''}${resumen.at(-1)}.`
              : 'Películas, series, videojuegos y libros.'}
          </p>
        </div>
        {conSesion && (enSitios
          ? <a className="boton" href={`#/biblioteca/anadir-sitio${sufijo}`}>Añadir un sitio</a>
          : enRecetas
            ? <a className="boton" href={`#/biblioteca/anadir-receta${sufijo}`}>Añadir una receta</a>
            : enAnotaciones
              ? <a className="boton" href={`#/biblioteca/anadir-anotacion${sufijo}`}>Nueva ficha</a>
              : <a className="boton" href="#/biblioteca/anadir">Añadir una ficha</a>)}
      </header>

      <div className="bib-guias" role="group" aria-label="Tipo">
        <button type="button" aria-pressed={!filtros.tipo} onClick={() => aPestana('')}>
          Todo <span className="bib-guia-num">{obras.length}</span>
        </button>
        {CLAVES_TIPO.map((t) => (
          <button key={t} type="button" aria-pressed={filtros.tipo === t}
            onClick={() => aPestana(t)}>
            {TIPOS[t].varios} <span className="bib-guia-num">{porTipo[t]}</span>
          </button>
        ))}
        {/* Los sitios no son obras: van aparte, al final, y no cuentan en «Todo» */}
        <button type="button" className="bib-guia-aparte" aria-pressed={enSitios} onClick={() => aPestana(SITIO)}>
          Sitios <span className="bib-guia-num">{sitios.length}</span>
        </button>
        {/* Las recetas, igual: aparte de las obras y de los sitios */}
        <button type="button" className="bib-guia-aparte" aria-pressed={enRecetas} onClick={() => aPestana(RECETA)}>
          Recetas <span className="bib-guia-num">{recetas.length}</span>
        </button>
        {/* Las anotaciones son privadas: sin sesión ni siquiera sale la pestaña */}
        {conSesion && (
          <button type="button" className="bib-guia-aparte" aria-pressed={enAnotaciones} onClick={() => aPestana(ANOTACION)}>
            Anotaciones {anotaciones && <span className="bib-guia-num">{anotaciones.length}</span>}
          </button>
        )}
      </div>

      {enSitios ? <Sitios filtros={filtros} cambiar={cambiar} /> : enRecetas ? <Recetas filtros={filtros} cambiar={cambiar} />
        : enAnotaciones ? <Privado><Anotaciones filtros={filtros} cambiar={cambiar} /></Privado> : (<>

      <div className="bib-filtros" data-abiertos={filtrosAbiertos}>
        <label className="campo bib-filtro bib-filtro-buscar">
          <span className="campo-etiqueta">Buscar</span>
          <input type="search" value={filtros.q} onChange={(e) => poner('q')(e.target.value)}
            placeholder="Título, autor, género, notas…" autoComplete="off" />
        </label>
        <button type="button" className="bib-filtros-conmutar" aria-expanded={filtrosAbiertos}
          onClick={() => setFiltrosAbiertos(!filtrosAbiertos)}>
          Filtros y orden{plegados ? ` (${plegados})` : ''}
        </button>
        <div className="bib-filtros-mas">
          <Selector etiqueta="Estado" valor={filtros.estado} alCambiar={poner('estado')} todos="Todos"
            opciones={ESTADOS.map((e) => [e, filtros.tipo ? nombreEstado(filtros.tipo, e) : ESTADOS_EN_GENERAL[e]])} />
          {opciones.generos.length > 0 && (
            <Selector etiqueta="Género" valor={filtros.genero} alCambiar={poner('genero')} todos="Todos" opciones={opciones.generos} />
          )}
          {opciones.etiquetas.length > 0 && (
            <Selector etiqueta="Etiqueta" valor={filtros.etiqueta} alCambiar={poner('etiqueta')}
              todos="Todas" opciones={opciones.etiquetas} />
          )}
          {opciones.anios.length > 0 && (
            <Selector etiqueta="Cuándo" valor={filtros.cuando} alCambiar={poner('cuando')} todos="Cualquier año" opciones={opciones.anios} />
          )}
          <label className="campo bib-filtro">
            <span className="campo-etiqueta">Orden</span>
            <select value={filtros.orden} onChange={(e) => poner('orden')(e.target.value)}>
              {ORDENES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
            </select>
          </label>
          <div className="selector bib-vista" role="group" aria-label="Vista">
            {[['fichas', 'Fichas'], ['portadas', 'Portadas']].map(([v, t]) => (
              <button key={v} type="button" aria-pressed={filtros.vista === v} onClick={() => poner('vista')(v)}>{t}</button>
            ))}
          </div>
        </div>
      </div>

      {activos > 0 && (
        <p className="bib-recuento">
          {plural(lista.length, 'ficha', 'fichas')} de {delTipo.length}.{' '}
          <button type="button" className="enlace-boton"
            onClick={() => cambiar({ ...FILTROS_VACIOS, tipo: filtros.tipo, orden: filtros.orden, vista: filtros.vista })}>
            Quitar los filtros
          </button>
        </p>
      )}

      {!obras.length ? (
        <div className="vacio">
          <p>El cajón está vacío.</p>
          {conSesion
            ? <a className="boton" href="#/biblioteca/anadir">Añadir la primera ficha</a>
            : <a className="boton" href="#/biblioteca/entrar">Entrar para añadir fichas</a>}
        </div>
      ) : !lista.length ? (
        <div className="vacio">
          <p>Ninguna ficha cumple estos filtros.</p>
          <button type="button" className="boton" onClick={() => cambiar({ ...FILTROS_VACIOS, orden: filtros.orden, vista: filtros.vista })}>
            Ver todo el fichero
          </button>
        </div>
      ) : filtros.vista === 'portadas' ? (
        <div className="bib-portadas">
          {lista.map((o) => <Portada key={o.id} obra={o} busqueda={sufijo} />)}
        </div>
      ) : (
        <div className="bib-fichas">
          {lista.map((o) => <Tarjeta key={o.id} obra={o} busqueda={sufijo} />)}
        </div>
      )}

      <p className="bib-creditos">
        Datos y portadas de <a href="https://www.themoviedb.org" target="_blank" rel="noopener noreferrer">TMDB</a>,{' '}
        <a href="https://www.igdb.com" target="_blank" rel="noopener noreferrer">IGDB</a>,{' '}
        <a href="https://openlibrary.org" target="_blank" rel="noopener noreferrer">Open Library</a>,{' '}
        <a href="https://anilist.co" target="_blank" rel="noopener noreferrer">AniList</a> y, en algunas
        fichas, <a href="https://rawg.io" target="_blank" rel="noopener noreferrer">RAWG</a>.
        Esta web usa la API de TMDB, pero TMDB no la respalda ni la certifica.
      </p>
      </>)}
    </div>
  )
}
