import { useEffect, useMemo, useState } from 'react'
import { api, urlImagen, useAccion, useApp } from '../api'
import { normalizar, plural } from '../datos'
import { banderaEtiqueta, filasDe, jsonEtiquetas, paisEtiqueta, siguienteHornada } from '../etiquetas'

// Monedas elegidas para imprimir etiquetas. Se guardan en este navegador (no en la base): ids de ejemplar, en el
// orden en que se eligieron, y las correcciones a mano de cada uno.
const CLAVE = 'monedillas-etiquetas'
const CLAVE_HORNADA = 'monedillas-hornada'

function leer() {
  try {
    const d = JSON.parse(localStorage.getItem(CLAVE)) || {}
    return { seleccion: d.seleccion || [], cambios: d.cambios || {} }
  } catch {
    return { seleccion: [], cambios: {} }
  }
}

export function useEtiquetas() {
  const [estado, setEstado] = useState(leer)
  const guardar = (cambio) => setEstado((e) => {
    const nuevo = cambio(e)
    localStorage.setItem(CLAVE, JSON.stringify(nuevo))
    return nuevo
  })
  const sinCambios = (cambios, ids) => Object.fromEntries(Object.entries(cambios).filter(([k]) => !ids.includes(Number(k))))
  const quitar = (ids) => guardar((e) => ({
    seleccion: e.seleccion.filter((id) => !ids.includes(id)), cambios: sinCambios(e.cambios, ids),
  }))
  const elegidos = new Set(estado.seleccion)

  return {
    ...estado,
    elegida: (moneda) => moneda.unidades.some((u) => elegidos.has(u.id)),
    /** Marca todos los ejemplares de la moneda, o los desmarca si ya estaba. */
    alternar: (moneda) => {
      const ids = moneda.unidades.map((u) => u.id)
      if (ids.some((id) => elegidos.has(id))) quitar(ids)
      else guardar((e) => ({ ...e, seleccion: [...e.seleccion, ...ids] }))
    },
    quitar,
    /** Cambia un campo de una fila (todos sus ejemplares). Las copias van al primero y el resto queda a 0. */
    cambiar: (ids, campo, valor) => guardar((e) => {
      const cambios = { ...e.cambios }
      ids.forEach((id, i) => {
        const v = campo === 'copias' ? (i === 0 ? Math.max(1, Number(valor) || 1) : 0) : valor
        cambios[id] = { ...cambios[id], [campo]: v }
      })
      return { ...e, cambios }
    }),
    olvidar: (ids, campos) => guardar((e) => {
      const cambios = { ...e.cambios }
      for (const id of ids) {
        if (!cambios[id]) continue
        cambios[id] = Object.fromEntries(Object.entries(cambios[id]).filter(([k]) => !campos.includes(k)))
      }
      return { ...e, cambios }
    }),
    vaciar: () => guardar(() => ({ seleccion: [], cambios: {} })),
  }
}

function descargar(fichero, blob) {
  const enlace = document.createElement('a')
  enlace.href = URL.createObjectURL(blob)
  enlace.download = fichero
  enlace.click()
  setTimeout(() => URL.revokeObjectURL(enlace.href), 1000)
}

export const urlBanderaEtiqueta = (imagen) => `/api/imagenes/${imagen}.png`

/** El catálogo de banderas de etiqueta: { nombre: {nombre, imagen, escudo, grupos} } y cómo recargarlo. */
export function useBanderasEtiqueta() {
  const [banderas, setBanderas] = useState(null)
  const recargar = () => api('/etiquetas/banderas')
    .then((lista) => setBanderas(Object.fromEntries(lista.map((b) => [b.nombre, b]))))
    .catch(() => setBanderas({}))
  useEffect(() => {
    recargar()
  }, [])
  return [banderas, recargar]
}

const COLUMNAS = [
  ['pais', 'País', 'Usa | para partir en dos líneas'],
  ['bandera', 'Bandera', 'Nombre del fichero de banderas/, sin .png'],
  ['valor', 'Valor'],
  ['unidad', 'Unidad'],
  ['año', 'Año'],
]

export default function Etiquetas() {
  const { monedas, conSesion, avisar } = useApp()
  const accion = useAccion()
  const [banderas] = useBanderasEtiqueta()
  const [generando, setGenerando] = useState(false)
  const etiquetas = useEtiquetas()
  const filas = useMemo(() => filasDe(monedas, etiquetas.seleccion, etiquetas.cambios),
    [monedas, etiquetas.seleccion, etiquetas.cambios])
  const [nombre, setNombre] = useState(() => siguienteHornada(localStorage.getItem(CLAVE_HORNADA) || ''))
  const total = filas.reduce((n, f) => n + f.copias, 0)
  const sinBandera = banderas ? filas.filter((f) => !banderas[normalizar(f.bandera)]) : []
  const limpio = nombre.trim() || 'etiquetas'

  const exportarJson = () => {
    descargar(`${limpio}.json`, new Blob([JSON.stringify(jsonEtiquetas(limpio, filas), null, 2)], { type: 'application/json' }))
    localStorage.setItem(CLAVE_HORNADA, limpio)
  }

  // En la Pi una hoja completa tarda unos segundos
  const exportarPdf = async () => {
    setGenerando(true)
    try {
      const r = await api('/etiquetas/pdf', { method: 'POST', body: jsonEtiquetas(limpio, filas), binario: true })
      descargar(`${limpio}.pdf`, await r.blob())
      localStorage.setItem(CLAVE_HORNADA, limpio)
      const faltan = (r.headers.get('X-Banderas-Faltan') || '').split(',').filter(Boolean).map(decodeURIComponent)
      if (faltan.length) avisar(`Sin bandera en el catálogo (recuadro vacío): ${faltan.join(', ')}`, true)
    } catch (e) {
      avisar(e.message, true)
    } finally {
      setGenerando(false)
    }
  }

  // Lo que está escrito en la fila pasa a ser lo de todo el grupo. La bandera que coincide con la deducida del
  // país no se guarda, para que siga a ese texto.
  const guardarEnGrupo = (f) => accion(async () => {
    const deducida = normalizar(f.pais.replace(/\|/g, ' '))
    await api(`/grupos/${f.moneda.grupo.id}/etiqueta`, {
      method: 'PUT', body: { pais: f.pais, bandera: f.bandera === deducida ? null : f.bandera },
    })
    etiquetas.olvidar(f.unidades, ['pais', 'bandera'])
  }, `Guardado para ${f.moneda.grupo.nombre}`)

  return (
    <div className="pagina pagina-etiquetas">
      <header className="cabecera-pagina">
        <p className="titulillo"><a href="#/coleccion">Colección</a></p>
        <h1 className="cabeza">Etiquetas</h1>
        <p className="resumen">
          {filas.length
            ? <>{plural(total, 'etiqueta', 'etiquetas')}{total !== filas.length && ` en ${plural(filas.length, 'fila', 'filas')}`}. Revisa los textos y descarga el PDF listo para imprimir (hojas A4 de 4 × 21).</>
            : <>No hay monedas elegidas. En la <a href="#/coleccion">Colección</a>, pulsa «Elegir para etiquetas».</>}
        </p>
        {filas.length > 0 && (
          <div className="controles">
            <label className="campo campo-linea">
              <span className="campo-etiqueta">Nombre</span>
              <input value={nombre} onChange={(e) => setNombre(e.target.value)} maxLength={80} />
            </label>
            {conSesion
              ? <button type="button" className="boton" onClick={exportarPdf} disabled={generando}>
                  {generando ? 'Generando el PDF…' : 'Descargar PDF'}
                </button>
              : <span className="etiquetas-nota">Para el PDF, <a href="#/entrar">entra</a> primero.</span>}
            <button type="button" className="enlace-boton" onClick={exportarJson}>Descargar JSON</button>
            <a className="enlace-boton" href="#/coleccion">Elegir más</a>
            <a className="enlace-boton" href="#/etiquetas/banderas">Banderas</a>
            <button type="button" className="enlace-boton enlace-discreto"
              onClick={() => window.confirm('¿Quitar todas las monedas elegidas?') && etiquetas.vaciar()}>
              Vaciar
            </button>
          </div>
        )}
      </header>

      {sinBandera.length > 0 && (
        <p className="etiquetas-aviso">
          {plural(sinBandera.length, 'fila tiene', 'filas tienen')} una bandera que no está en el{' '}
          <a href="#/etiquetas/banderas">catálogo</a>: saldría con el recuadro vacío. Elige otra o súbela.
        </p>
      )}
      <datalist id="banderas-etiqueta">
        {Object.keys(banderas || {}).map((b) => <option key={b} value={b} />)}
      </datalist>
      {filas.length > 0 && (
        <div className="etiquetas-tabla-marco">
          <table className="etiquetas-tabla">
            <thead>
              <tr>
                <th scope="col">Moneda</th>
                {COLUMNAS.map(([k, t, ayuda]) => <th key={k} scope="col" title={ayuda}>{t}</th>)}
                <th scope="col">Copias</th>
                <th scope="col"><span className="solo-lectores">Quitar</span></th>
              </tr>
            </thead>
            <tbody>
              {filas.map((f) => {
                const g = f.moneda.grupo
                const delGrupo = f.pais === paisEtiqueta(g) && f.bandera === banderaEtiqueta(g, f.pais)
                return (
                  <tr key={f.unidades[0]}>
                    <td className="etiquetas-moneda">
                      {f.moneda.imagen && <img src={urlImagen(f.moneda.imagen, true)} alt="" width="40" height="40" loading="lazy" />}
                      <a href={`#/moneda/${f.moneda.id}`}>{f.moneda.titulo}</a>
                      <span className="etiquetas-grupo">{g.nombre}</span>
                    </td>
                    {COLUMNAS.map(([k, t]) => {
                      const bandera = k === 'bandera' && banderas ? banderas[normalizar(f.bandera)] : null
                      const falta = k === 'bandera' && banderas && !bandera
                      return (
                      <td key={k} className={k === 'bandera' ? 'etiquetas-celda-bandera' : undefined}>
                        {k === 'bandera' && (bandera
                          ? <img src={urlBanderaEtiqueta(bandera.imagen)} alt="" className="etiquetas-miniatura" />
                          : <span className="etiquetas-miniatura etiquetas-miniatura-vacia" aria-hidden="true" />)}
                        <input value={f[k]} aria-label={`${t}, ${f.moneda.titulo}`}
                          className={`etiquetas-${k === 'año' ? 'anio' : k}${falta ? ' etiquetas-falta' : ''}`}
                          list={k === 'bandera' ? 'banderas-etiqueta' : undefined}
                          aria-invalid={falta || undefined} title={falta ? 'No está en el catálogo de banderas' : undefined}
                          onChange={(e) => etiquetas.cambiar(f.unidades, k, e.target.value)} />
                        {k === 'bandera' && conSesion && !delGrupo && (
                          <button type="button" className="enlace-boton etiquetas-guardar" onClick={() => guardarEnGrupo(f)}
                            title={`Usar este país y esta bandera en todas las etiquetas de ${g.nombre}`}>
                            Guardar para el grupo
                          </button>
                        )}
                      </td>
                      )
                    })}
                    <td>
                      <input type="number" min="1" max="99" value={f.copias} className="etiquetas-copias"
                        aria-label={`Copias, ${f.moneda.titulo}`}
                        onChange={(e) => etiquetas.cambiar(f.unidades, 'copias', e.target.value)} />
                    </td>
                    <td>
                      <button type="button" className="enlace-boton enlace-discreto" onClick={() => etiquetas.quitar(f.unidades)}
                        aria-label={`Quitar ${f.moneda.titulo}`}>Quitar</button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
