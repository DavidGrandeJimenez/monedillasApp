import { useId, useMemo, useRef, useState } from 'react'
import { normalizar } from '../datos'

/**
 * Un desplegable en el que se puede escribir para buscar (combobox de ARIA).
 * opciones: [{ valor, texto, grupo?, nota? }]. Con grupo, la lista lleva encabezados (p. ej. continentes).
 * Se busca sin tildes ni mayúsculas en el texto y en el grupo. «siempre»: opciones que salen al final aunque no
 * casen con lo escrito (p. ej. «Otro país nuevo…»).
 */
export default function Buscador({ etiqueta, valor, opciones, alCambiar, todos = 'Todos', siempre = [] }) {
  const id = useId()
  const [texto, setTexto] = useState('')
  const [abierto, setAbierto] = useState(false)
  const [activa, setActiva] = useState(0)
  const lista = useRef(null)
  const elegida = [...opciones, ...siempre].find((o) => String(o.valor) === String(valor))

  const visibles = useMemo(() => {
    const q = normalizar(texto)
    return [...(q ? opciones.filter((o) => normalizar(`${o.texto} ${o.grupo || ''}`).includes(q)) : opciones), ...siempre]
  }, [opciones, siempre, texto])

  const elegir = (o) => {
    alCambiar(o ? String(o.valor) : '')
    setTexto('')
    setAbierto(false)
  }

  const mover = (paso) => {
    const n = Math.max(0, Math.min(visibles.length - 1, activa + paso))
    setActiva(n)
    lista.current?.querySelector(`[data-i="${n}"]`)?.scrollIntoView({ block: 'nearest' })
  }

  const alTeclear = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); if (!abierto) setAbierto(true); else mover(1) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); mover(-1) }
    else if (e.key === 'Enter' && abierto) { e.preventDefault(); if (visibles[activa]) elegir(visibles[activa]) }
    else if (e.key === 'Escape') { setAbierto(false); setTexto('') }
  }

  let grupoAnterior = null
  return (
    <div className="campo buscador">
      <label className="campo-etiqueta" htmlFor={`${id}-entrada`}>{etiqueta}</label>
      <div className="buscador-caja">
        <input
          id={`${id}-entrada`}
          role="combobox"
          aria-expanded={abierto}
          aria-controls={`${id}-lista`}
          aria-autocomplete="list"
          aria-activedescendant={abierto && visibles[activa] ? `${id}-${activa}` : undefined}
          autoComplete="off"
          value={abierto ? texto : elegida?.texto || ''}
          placeholder={abierto ? 'Escribe para buscar…' : todos}
          onFocus={() => { setAbierto(true); setActiva(0) }}
          onBlur={() => { setAbierto(false); setTexto('') }}
          onChange={(e) => { setTexto(e.target.value); setActiva(0); setAbierto(true) }}
          onKeyDown={alTeclear}
        />
        {valor && !abierto && (
          <button type="button" className="buscador-quitar" aria-label={`Quitar el filtro de ${etiqueta.toLowerCase()}`}
            onClick={() => elegir(null)}>×</button>
        )}
      </div>
      {abierto && (
        <ul className="buscador-lista" id={`${id}-lista`} role="listbox" ref={lista} aria-label={etiqueta}>
          {visibles.length === siempre.length && <li className="buscador-nada">Nada con «{texto}»</li>}
          {visibles.map((o, i) => {
            const cabecera = o.grupo && o.grupo !== grupoAnterior ? o.grupo : null
            grupoAnterior = o.grupo
            return [
              cabecera && <li key={`g-${cabecera}`} className="buscador-grupo" role="presentation">{cabecera}</li>,
              <li
                key={o.valor}
                id={`${id}-${i}`}
                data-i={i}
                role="option"
                aria-selected={String(o.valor) === String(valor)}
                className={`buscador-opcion${i === activa ? ' buscador-activa' : ''}`}
                // mousedown en vez de click: así se elige antes de que el campo pierda el foco
                onMouseDown={(e) => { e.preventDefault(); elegir(o) }}
                onMouseEnter={() => setActiva(i)}
              >
                <span>{o.texto}</span>
                {o.nota != null && <span className="buscador-nota">{o.nota}</span>}
              </li>,
            ]
          })}
        </ul>
      )}
    </div>
  )
}
