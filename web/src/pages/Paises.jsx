import { useMemo, useState } from 'react'
import { api, leerFichero, useAccion, useApp } from '../api'
import { normalizar, plural } from '../datos'
import { Bandera } from '../components/Lamina'

export default function Paises() {
  const { catalogos, conSesion } = useApp()
  const accion = useAccion()
  const [continente, setContinente] = useState('')
  const [orden, setOrden] = useState('nombre')
  const [buscar, setBuscar] = useState('')

  const paises = useMemo(() => {
    const q = normalizar(buscar)
    const lista = catalogos.paises.filter((p) => p.monedas > 0 && (!continente || p.continente === continente)
      && (!q || normalizar(p.nombre).includes(q)))
    return orden === 'nombre'
      ? lista
      : [...lista].sort((a, b) => b.unidades - a.unidades || normalizar(a.nombre).localeCompare(normalizar(b.nombre)))
  }, [catalogos, continente, orden, buscar])

  // Por orden alfabético, con la letra de cada bloque como en un diccionario
  const bloques = useMemo(() => {
    if (orden !== 'nombre') return [{ letra: null, paises }]
    const porLetra = []
    for (const p of paises) {
      const letra = normalizar(p.nombre)[0]?.toUpperCase() || '#'
      if (porLetra.at(-1)?.letra !== letra) porLetra.push({ letra, paises: [] })
      porLetra.at(-1).paises.push(p)
    }
    return porLetra
  }, [paises, orden])

  const cambiarContinente = (p, nuevo) =>
    accion(() => api(`/paises/${p.id}`, { method: 'PUT', body: { nombre: p.nombre, continente: nuevo } }),
      `${p.nombre}: ${nuevo}`)

  // La bandera es de cada columna (grupo). Se cambia en las que no tienen y en las que llevan la que se ve en el
  // índice; así no se tocan las de otras épocas del mismo país (p. ej. las de España).
  const subirBandera = async (p, e) => {
    const fichero = e.target.files?.[0]
    e.target.value = ''
    if (!fichero) return
    const datos = await leerFichero(fichero)
    const grupos = catalogos.grupos.filter((g) => g.pais_id === p.id && (!g.bandera || g.bandera === p.bandera))
    accion(async () => {
      for (const g of grupos) await api(`/grupos/${g.id}/bandera`, { method: 'PUT', body: { datos_base64: datos } })
    }, `Bandera de ${p.nombre} guardada`)
  }

  const visibles = catalogos.paises.filter((p) => p.monedas > 0)
  return (
    <div className="pagina pagina-paises">
      <header className="cabecera-pagina">
        <p className="titulillo">
          {paises.length > 1 ? `${paises[0].nombre} — ${paises.at(-1).nombre}` : paises[0]?.nombre || 'Países'}
        </p>
        <h1 className="cabeza">Índice de países</h1>
        <p className="resumen">
          {plural(paises.length, 'país', 'países')}{continente && ` en ${continente}`}{buscar.trim() && ` con «${buscar.trim()}»`}
        </p>
        {conSesion && <p className="ayuda">Pulsa una bandera para subirla o cambiarla.</p>}
        <div className="controles">
          <label className="campo campo-linea paises-buscar">
            <span className="campo-etiqueta">Buscar</span>
            <input type="search" value={buscar} onChange={(e) => setBuscar(e.target.value)}
              placeholder="Nombre del país…" autoComplete="off" />
          </label>
          <div className="selector" role="group" aria-label="Continente">
            <button type="button" aria-pressed={!continente} onClick={() => setContinente('')}>
              Todos <span className="selector-num">{visibles.length}</span>
            </button>
            {catalogos.continentes.map((c) => {
              const n = visibles.filter((p) => p.continente === c).length
              return n ? (
                <button key={c} type="button" aria-pressed={continente === c} onClick={() => setContinente(c)}>
                  {c} <span className="selector-num">{n}</span>
                </button>
              ) : null
            })}
          </div>
          <div className="selector" role="group" aria-label="Orden">
            <button type="button" aria-pressed={orden === 'nombre'} onClick={() => setOrden('nombre')}>De la A a la Z</button>
            <button type="button" aria-pressed={orden === 'cantidad'} onClick={() => setOrden('cantidad')}>Por ejemplares</button>
          </div>
        </div>
      </header>

      {!paises.length && <p className="vacio">Ningún país con «{buscar.trim()}».</p>}
      {bloques.map((b) => (
        <section key={b.letra || 'todos'} className="bloque-letra" aria-label={b.letra ? `Letra ${b.letra}` : undefined}>
          {b.letra && <h2 className="letra-capital" aria-hidden="true">{b.letra}</h2>}
          <ul className="paises">
            {b.paises.map((p) => (
              <li key={p.id} className="pais">
                {conSesion && (
                  <label className="pais-bandera-subir" title={p.bandera ? 'Cambiar la bandera' : 'Subir la bandera'}>
                    <Bandera nombre={p.bandera} tamano="pais" />
                    <input type="file" accept="image/*" className="visualmente-oculto"
                      aria-label={`${p.bandera ? 'Cambiar' : 'Subir'} la bandera de ${p.nombre}`} onChange={(e) => subirBandera(p, e)} />
                  </label>
                )}
                <a href={`#/coleccion?pais=${p.id}`} className="pais-enlace">
                  {!conSesion && <Bandera nombre={p.bandera} tamano="pais" />}
                  <span className="pais-nombre">{p.nombre}</span>
                  <span className="pais-cuenta">
                    {plural(p.monedas, 'moneda', 'monedas')}
                    {p.unidades !== p.monedas && `, ${plural(p.unidades, 'ejemplar', 'ejemplares')}`}
                  </span>
                </a>
                {conSesion ? (
                  <select
                    className="pais-continente"
                    aria-label={`Continente de ${p.nombre}`}
                    value={p.continente || ''}
                    onChange={(e) => cambiarContinente(p, e.target.value)}
                  >
                    {!p.continente && <option value="">Sin continente</option>}
                    {catalogos.continentes.map((c) => <option key={c}>{c}</option>)}
                  </select>
                ) : (
                  <span className="pais-continente">{p.continente}</span>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
