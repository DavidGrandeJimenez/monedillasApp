import { useId, useState } from 'react'

// Gráficas de una sola serie (sin leyenda: el título dice qué se cuenta), con aviso al pasar por cada marca,
// vista de tabla y, si se indica, un enlace por barra que abre la colección filtrada.

const fmt = (n) => n.toLocaleString('es-ES')

function Conmutador({ tabla, setTabla, id }) {
  return (
    <button type="button" className="enlace-boton grafica-conmutar" aria-controls={id} onClick={() => setTabla(!tabla)}>
      {tabla ? 'Ver como gráfica' : 'Ver como tabla'}
    </button>
  )
}

function Tabla({ filas, medida, id }) {
  return (
    <table className="tabla" id={id}>
      <thead><tr><th scope="col">&nbsp;</th><th scope="col" className="num">{medida}</th></tr></thead>
      <tbody>
        {filas.map((f) => (
          <tr key={f.clave}>
            <th scope="row">{f.enlace ? <a href={f.enlace}>{f.nombre}</a> : f.nombre}</th>
            <td className="num">{fmt(f.valor)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/** Barras horizontales ordenadas: para categorías con nombres largos (países, monarcas...). */
export function Barras({ titulo, filas, medida, limite, enTabla = false }) {
  const [tabla, setTabla] = useState(enTabla)
  const [todas, setTodas] = useState(false)
  const id = useId()
  const visibles = limite && !todas ? filas.slice(0, limite) : filas
  const max = Math.max(1, ...filas.map((f) => f.valor))
  return (
    <figure className="grafica">
      <figcaption className="grafica-titulo">
        <span>{titulo}</span>
        <Conmutador tabla={tabla} setTabla={setTabla} id={id} />
      </figcaption>
      {tabla ? <Tabla filas={visibles} medida={medida} id={id} /> : (
        <ol className="barras" id={id}>
          {visibles.map((f) => {
            const contenido = (
              <>
                <span className="barra-nombre">{f.nombre}</span>
                <span className="barra-pista">
                  <span className="barra" style={{ width: `${(f.valor / max) * 100}%` }} />
                </span>
                <span className="barra-valor">{fmt(f.valor)}</span>
              </>
            )
            const ayuda = `${f.nombre}: ${fmt(f.valor)} ${medida.toLowerCase()}`
            return (
              <li key={f.clave} title={ayuda}>
                {f.enlace ? <a className="barra-fila" href={f.enlace} aria-label={ayuda}>{contenido}</a>
                  : <span className="barra-fila">{contenido}</span>}
              </li>
            )
          })}
        </ol>
      )}
      {limite && filas.length > limite && (
        <button type="button" className="enlace-boton" onClick={() => setTodas(!todas)}>
          {todas ? `Ver solo los ${limite} primeros` : `Ver los ${filas.length}`}
        </button>
      )}
    </figure>
  )
}

/** Columnas en el tiempo (décadas): eje x ordenado, una sola escala. */
export function Columnas({ titulo, filas, medida }) {
  const [tabla, setTabla] = useState(false)
  const [activa, setActiva] = useState(null)
  const id = useId()
  const max = Math.max(1, ...filas.map((f) => f.valor))
  const paso = max > 200 ? 100 : max > 100 ? 50 : max > 40 ? 20 : max > 20 ? 10 : 5
  const techo = Math.ceil(max / paso) * paso
  const [ancho, alto, izq, abajo] = [720, 240, 36, 28]
  const anchoCol = (ancho - izq) / filas.length
  const y = (v) => alto - abajo - (v / techo) * (alto - abajo - 10)
  const lineas = Array.from({ length: techo / paso + 1 }, (_, i) => i * paso)
  const cada = Math.ceil(filas.length / 9) // etiquetas del eje x sin amontonarse

  return (
    <figure className="grafica grafica-columnas">
      <figcaption className="grafica-titulo">
        <span>{titulo}</span>
        <Conmutador tabla={tabla} setTabla={setTabla} id={id} />
      </figcaption>
      {tabla ? <Tabla filas={filas} medida={medida} id={id} /> : (
        <div className="columnas" id={id}>
          <svg viewBox={`0 0 ${ancho} ${alto}`} role="img" aria-label={`${titulo}. Máximo ${fmt(max)} ${medida.toLowerCase()}.`}>
            {lineas.map((v) => (
              <g key={v}>
                <line x1={izq} x2={ancho} y1={y(v)} y2={y(v)} className={v ? 'eje-guia' : 'eje-base'} />
                <text x={izq - 6} y={y(v) + 4} textAnchor="end" className="eje-texto">{fmt(v)}</text>
              </g>
            ))}
            {filas.map((f, i) => {
              const x = izq + i * anchoCol
              const h = Math.max(0, y(0) - y(f.valor))
              const anchoBarra = Math.max(2, anchoCol - 4)
              return (
                <a key={f.clave} href={f.enlace} aria-label={`${f.nombre}: ${fmt(f.valor)} ${medida.toLowerCase()}`}
                  onPointerEnter={() => setActiva(i)} onPointerLeave={() => setActiva(null)}
                  onFocus={() => setActiva(i)} onBlur={() => setActiva(null)}>
                  <rect x={x} y={10} width={anchoCol} height={alto - abajo - 10} className="columna-zona" />
                  {f.valor > 0 && (h >= 4 && anchoBarra >= 8 ? (
                    <path className={`columna${activa === i ? ' columna-activa' : ''}`}
                      d={`M${x + 2},${y(0)} v${-(h - 4)} q0,-4 4,-4 h${anchoBarra - 8} q4,0 4,4 v${h - 4} z`} />
                  ) : (
                    <rect className={`columna${activa === i ? ' columna-activa' : ''}`}
                      x={x + 2} y={y(0) - Math.max(h, 1.5)} width={anchoBarra} height={Math.max(h, 1.5)} />
                  ))}
                  {i % cada === 0 && (
                    <text x={x + anchoCol / 2} y={alto - 8} textAnchor="middle" className="eje-texto">{f.nombre}</text>
                  )}
                </a>
              )
            })}
          </svg>
          {activa != null && (
            <div className="aviso-grafica" role="status"
              style={{ left: `${((izq + (activa + 0.5) * anchoCol) / ancho) * 100}%` }}>
              <b>{filas[activa].nombre}</b> {fmt(filas[activa].valor)} {medida.toLowerCase()}
            </div>
          )}
        </div>
      )}
    </figure>
  )
}
