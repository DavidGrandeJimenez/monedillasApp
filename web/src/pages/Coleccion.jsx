import { useEffect, useMemo, useState } from 'react'
import { useApp } from '../api'
import {
  FILTROS_VACIOS, ORDENES, busquedaDe, filtrar, filtrosDesde, nombreCeca, monarcasConPais, ordenarParaVista, plural,
  romano,
} from '../datos'
import Buscador from '../components/Buscador'
import Lamina, { Bandera } from '../components/Lamina'


function Campo({ etiqueta, children }) {
  return (
    <label className="campo">
      <span className="campo-etiqueta">{etiqueta}</span>
      {children}
    </label>
  )
}

function Indice({ filtros, cambiar, catalogos, monedas, abierto, setAbierto }) {
  const set = (clave) => (e) => cambiar({ ...filtros, [clave]: e.target.value })
  const poner = (clave) => (valor) => cambiar({ ...filtros, [clave]: valor })
  const opciones = useMemo(() => {
    const continentes = catalogos.continentes
    return {
      paises: [...catalogos.paises]
        .sort((a, b) => continentes.indexOf(a.continente) - continentes.indexOf(b.continente)
          || a.nombre.localeCompare(b.nombre, 'es'))
        .map((p) => ({ valor: p.id, texto: p.nombre, grupo: p.continente || 'Sin continente', nota: p.unidades })),
      monarcas: monarcasConPais(monedas).map((m) => ({ valor: m.nombre, texto: m.nombre, nota: m.unidades })),
      ejemplares: {
        uno: monedas.filter((m) => m.unidades.length === 1).length,
        varios: monedas.filter((m) => m.unidades.length > 1).length,
      },
      cecas: catalogos.cecas.map((c) => ({ valor: c.nombre, texto: nombreCeca(c.nombre, c.letra), nota: c.unidades })),
    }
  }, [catalogos, monedas])
  const activos = Object.entries(filtros).filter(
    ([k, v]) => !['orden', 'vista'].includes(k) && v !== FILTROS_VACIOS[k],
  ).length

  return (
    <aside className={`indice${abierto ? ' indice-abierto' : ''}`} aria-label="Índice y filtros">
      <button type="button" className="indice-conmutar" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
        Índice{activos ? ` (${activos} ${activos === 1 ? 'filtro' : 'filtros'})` : ''}
      </button>
      <div className="indice-cuerpo">
        <Campo etiqueta="Buscar">
          <input
            type="search"
            value={filtros.q}
            onChange={set('q')}
            placeholder="Título, país, monarca, ceca…"
          />
        </Campo>
        <Campo etiqueta="Categoría">
          <select value={filtros.categoria} onChange={set('categoria')}>
            <option value="">Todas</option>
            {catalogos.categorias.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </select>
        </Campo>
        <Campo etiqueta="Continente">
          <select value={filtros.continente} onChange={set('continente')}>
            <option value="">Todos</option>
            {catalogos.continentes.map((c) => <option key={c}>{c}</option>)}
          </select>
        </Campo>
        <Buscador etiqueta="País" valor={filtros.pais} opciones={opciones.paises} alCambiar={poner('pais')} />
        <Campo etiqueta="Siglo">
          <select value={filtros.siglo} onChange={set('siglo')}>
            <option value="">Todos</option>
            {catalogos.siglos.map((s) => <option key={s.siglo} value={s.siglo}>Siglo {romano(s.siglo)}</option>)}
          </select>
        </Campo>
        <div className="campo-doble">
          <Campo etiqueta="Desde el año">
            <input type="number" inputMode="numeric" value={filtros.desde} onChange={set('desde')}
              placeholder={catalogos.anios.min} min="1" max="2100" />
          </Campo>
          <Campo etiqueta="Hasta">
            <input type="number" inputMode="numeric" value={filtros.hasta} onChange={set('hasta')}
              placeholder={catalogos.anios.max} min="1" max="2100" />
          </Campo>
        </div>
        <Buscador etiqueta="Monarca" valor={filtros.monarca} opciones={opciones.monarcas} alCambiar={poner('monarca')} />
        <Buscador etiqueta="Ceca" valor={filtros.ceca} opciones={opciones.cecas} alCambiar={poner('ceca')} todos="Todas" />
        <Campo etiqueta="Ejemplares">
          <select value={filtros.ejemplares} onChange={set('ejemplares')}>
            <option value="">Todas las monedas</option>
            <option value="1">Solo uno ({opciones.ejemplares.uno})</option>
            <option value="varios">Más de uno ({opciones.ejemplares.varios})</option>
          </select>
        </Campo>
        <label className="casilla">
          <input
            type="checkbox"
            checked={filtros.replicas !== '0'}
            onChange={(e) => cambiar({ ...filtros, replicas: e.target.checked ? '1' : '0' })}
          />
          Incluir réplicas
        </label>
        {activos > 0 && (
          <button type="button" className="enlace-boton"
            onClick={() => cambiar({ ...FILTROS_VACIOS, orden: filtros.orden, vista: filtros.vista })}>
            Quitar los filtros
          </button>
        )}
      </div>
    </aside>
  )
}

/** Agrupa monedas seguidas del mismo grupo (columna del Excel) en entradas de enciclopedia. */
function enEntradas(monedas, porPais) {
  const entradas = []
  for (const m of monedas) {
    const clave = porPais ? `p${m.pais.id}` : `g${m.grupo.id}`
    const ultima = entradas.at(-1)
    if (ultima?.clave === clave) ultima.monedas.push(m)
    else entradas.push({ clave, moneda: m, monedas: [m] })
  }
  return entradas
}

export default function Coleccion({ busqueda }) {
  const { monedas, catalogos } = useApp()
  const [filtros, setFiltros] = useState(() => filtrosDesde(busqueda))
  const [indiceAbierto, setIndiceAbierto] = useState(false)

  useEffect(() => {
    setFiltros(filtrosDesde(busqueda))
  }, [busqueda])

  // Los filtros van en la dirección (para compartir o volver), sin recargar ni subir la página
  const cambiar = (nuevos) => {
    setFiltros(nuevos)
    window.history.replaceState(null, '', `#/coleccion${busquedaDe(nuevos)}`)
  }

  const lista = useMemo(() => ordenarParaVista(filtrar(monedas, filtros), filtros), [monedas, filtros])
  const ejemplares = lista.reduce((n, m) => n + m.unidades.length, 0)
  const conEntradas = filtros.vista === 'entradas'
  // Como en el Excel o por categoría, una entrada por columna del Excel; con los demás órdenes, una por país
  const porPais = !['excel', 'categoria'].includes(filtros.orden)
  const entradas = useMemo(() => enEntradas(lista, porPais), [lista, porPais])
  const banderaPais = useMemo(() => Object.fromEntries(catalogos.paises.map((p) => [p.id, p.bandera])), [catalogos])
  const sufijo = busquedaDe(filtros)
  const primera = lista[0]?.pais.nombre
  const ultima = lista.at(-1)?.pais.nombre

  return (
    <div className="pagina pagina-coleccion">
      <header className="cabecera-pagina">
        <p className="titulillo">
          {primera && primera !== ultima ? `${primera} — ${ultima}` : primera || 'Colección'}
        </p>
        <h1 className="cabeza">Colección</h1>
        <p className="resumen">
          {plural(lista.length, 'moneda', 'monedas')} y {plural(ejemplares, 'ejemplar', 'ejemplares')}
          {lista.length !== monedas.length && ` de ${monedas.length.toLocaleString('es-ES')}`}
        </p>
        <div className="controles">
          <label className="campo campo-linea">
            <span className="campo-etiqueta">Orden</span>
            <select value={filtros.orden} onChange={(e) => cambiar({ ...filtros, orden: e.target.value })}>
              {ORDENES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
            </select>
          </label>
          <div className="selector" role="group" aria-label="Vista">
            {[['entradas', 'Entradas por país'], ['laminas', 'Solo láminas']].map(([v, t]) => (
              <button key={v} type="button" aria-pressed={filtros.vista === v}
                onClick={() => cambiar({ ...filtros, vista: v })}>{t}</button>
            ))}
          </div>
        </div>
      </header>

      <div className="coleccion">
        <Indice filtros={filtros} cambiar={cambiar} catalogos={catalogos} monedas={monedas}
          abierto={indiceAbierto} setAbierto={setIndiceAbierto} />
        <div className="coleccion-cuerpo">
          {!lista.length && (
            <div className="vacio">
              <p>Ninguna moneda cumple estos filtros.</p>
              <button type="button" className="boton"
                onClick={() => cambiar({ ...FILTROS_VACIOS, orden: filtros.orden, vista: filtros.vista })}>
                Ver toda la colección
              </button>
            </div>
          )}
          {conEntradas ? entradas.map((e) => (
            <section key={e.clave} className="entrada" aria-labelledby={`entrada-${e.clave}`}>
              <header className="entrada-cabeza">
                <Bandera nombre={porPais ? banderaPais[e.moneda.pais.id] || e.moneda.grupo.bandera : e.moneda.grupo.bandera}
                  tamano="entrada" />
                <div>
                  <h2 id={`entrada-${e.clave}`} className="entrada-nombre">
                    {porPais ? e.moneda.pais.nombre : e.moneda.grupo.nombre}
                  </h2>
                  <p className="entrada-def">
                    {!porPais && e.moneda.grupo.nombre !== e.moneda.pais.nombre && <>{e.moneda.pais.nombre}. </>}
                    {e.moneda.pais.continente}.{' '}
                    {[...new Set(e.monedas.map((m) => m.categoria.nombre))].join(', ')}.{' '}
                    {plural(e.monedas.length, 'moneda', 'monedas')}.
                  </p>
                </div>
              </header>
              <div className="laminas">
                {e.monedas.map((m) => <Lamina key={m.id} moneda={m} busqueda={sufijo} />)}
              </div>
            </section>
          )) : (
            <div className="laminas laminas-sueltas">
              {lista.map((m) => <Lamina key={m.id} moneda={m} busqueda={sufijo} conPais />)}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
