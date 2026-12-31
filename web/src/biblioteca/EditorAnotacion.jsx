import { useState } from 'react'
import { api } from '../api'
import { ir } from '../App'
import { useAccionBiblioteca, useBiblioteca } from './Biblioteca'
import { CLASES_APARTADO, PLANTILLAS, esLista } from './datos'

// Los apartados y casillas nuevos aún no tienen id: cada uno lleva una clave propia para React
let ultima = 0
const conClave = (x) => ({ ...x, clave: (ultima += 1) })
const elementoNuevo = () => conClave({ texto: '', enlace: '', precio: '', ocasion: '', hecho_el: null })
const apartadoNuevo = (nombre = '', clase = 'texto') => conClave({ nombre, clase, texto: '', elementos: [] })
const dePlantilla = (clave) => PLANTILLAS[clave].apartados.map(([nombre, clase]) => apartadoNuevo(nombre, clase))

const desdeFicha = (f) => ({
  nombre: f.nombre,
  apartados: f.apartados.map((a) => conClave({
    ...a, elementos: a.elementos.map((e) => conClave({ ...e, enlace: e.enlace || '' })),
  })),
})

function EditorElemento({ elemento, regalos, cambiar, quitar }) {
  const set = (clave) => (e) => cambiar({ ...elemento, [clave]: e.target.value })
  return (
    <li>
      <div className="bib-apuntar-linea">
        <input value={elemento.texto} onChange={set('texto')} maxLength={500} aria-label="Qué" placeholder={regalos ? 'Idea de regalo' : 'Qué'} />
        <button type="button" className="enlace-boton" onClick={quitar} aria-label={`Quitar ${elemento.texto || 'esta casilla'}`}>Quitar</button>
      </div>
      {regalos && (
        <div className="bib-regalo-datos">
          <input value={elemento.precio} onChange={set('precio')} maxLength={40} aria-label="Precio" placeholder="Precio" />
          <input value={elemento.ocasion} onChange={set('ocasion')} maxLength={60} aria-label="Ocasión" placeholder="Ocasión" />
          <input type="url" value={elemento.enlace} onChange={set('enlace')} maxLength={1000} aria-label="Enlace" placeholder="https://…" />
          {elemento.hecho_el && (
            <label className="bib-regalado">
              Regalado el{' '}
              <input type="date" value={elemento.hecho_el} required onChange={set('hecho_el')} />
            </label>
          )}
        </div>
      )}
    </li>
  )
}

/**
 * Crear o editar una ficha de Anotaciones: su nombre y los apartados, que se añaden, renombran, ordenan y quitan.
 * Al crearla se elige una plantilla (persona o en blanco).
 */
export default function EditorAnotacion({ id, busqueda }) {
  const { anotaciones } = useBiblioteca()
  const accion = useAccionBiblioteca()
  // La versión que se abrió: si la ficha cambia mientras en otra pantalla, la API no deja guardar encima
  const [existente] = useState(() => (id ? anotaciones.find((f) => f.id === id) : null))
  const [plantilla, setPlantilla] = useState('persona')
  const [form, setForm] = useState(() => (existente ? desdeFicha(existente) : { nombre: '', apartados: dePlantilla('persona') }))
  const [guardando, setGuardando] = useState(false)
  const sufijo = busqueda ? `?${busqueda}` : '?tipo=anotacion'
  const volver = existente ? `/biblioteca/anotacion/${existente.id}${sufijo}` : `/biblioteca${sufijo}`

  if (id && !existente) {
    return <section className="pagina pagina-vacia"><h1 className="cabeza">Esta ficha no está en las Anotaciones</h1></section>
  }

  const conApartados = (apartados) => setForm((f) => ({ ...f, apartados }))
  const cambiarApartado = (nuevo) => conApartados(form.apartados.map((a) => (a.clave === nuevo.clave ? nuevo : a)))
  const mover = (i, paso) => {
    const lista = [...form.apartados]
    ;[lista[i], lista[i + paso]] = [lista[i + paso], lista[i]]
    conApartados(lista)
  }
  const tieneAlgo = (a) => a.texto.trim() || a.elementos.some((e) => e.texto.trim())
  const elegirPlantilla = (clave) => {
    setPlantilla(clave)
    // Lo que ya se haya escrito no se pierde al cambiar de plantilla
    const escritos = form.apartados.filter(tieneAlgo)
    conApartados([...escritos, ...dePlantilla(clave).filter((a) => !escritos.some((e) => e.nombre === a.nombre))])
  }
  // Un texto y una lista se convierten uno en otra, un renglón por casilla
  const cambiarClase = (a, clase) => {
    if (clase === 'texto' && esLista(a)) {
      const renglones = a.elementos.map((e) => [e.texto, e.precio, e.ocasion, e.enlace].filter(Boolean).join(', '))
      return cambiarApartado({ ...a, clase, texto: renglones.filter(Boolean).join('\n'), elementos: [] })
    }
    if (clase !== 'texto' && !esLista(a)) {
      const elementos = a.texto.split('\n').map((t) => t.trim()).filter(Boolean)
        .map((texto) => ({ ...elementoNuevo(), texto: texto.slice(0, 500) }))
      return cambiarApartado({ ...a, clase, texto: '', elementos })
    }
    return cambiarApartado({ ...a, clase })
  }

  const guardar = async (e) => {
    e.preventDefault()
    setGuardando(true)
    const cuerpo = {
      nombre: form.nombre,
      apartados: form.apartados.map((a) => ({
        nombre: a.nombre, clase: a.clase, texto: a.texto,
        // Las casillas vacías no se guardan
        elementos: a.elementos.filter((x) => x.texto.trim()).map((x) => ({
          texto: x.texto, enlace: x.enlace.trim() || null, precio: x.precio, ocasion: x.ocasion, hecho_el: x.hecho_el,
        })),
      })),
    }
    const r = await accion(() => (existente
      ? api(`/biblioteca/anotaciones/${existente.id}`, { method: 'PUT', body: { ...cuerpo, version: existente.version } })
      : api('/biblioteca/anotaciones', { method: 'POST', body: cuerpo })), existente ? 'Cambios guardados' : 'Ficha creada')
    setGuardando(false)
    if (r) ir(`/biblioteca/anotacion/${r.id}${sufijo}`)
  }

  return (
    <div className="pagina bib-pagina">
      <p className="bib-migas">
        <a href="#/biblioteca">Biblioteca</a>{' / '}<a href={`#/biblioteca${sufijo}`}>Anotaciones</a>
        {existente && <>{' / '}<a href={`#${volver}`}>{existente.nombre}</a></>}
      </p>
      <h1 className="cabeza bib-titulo">{existente ? 'Editar la ficha' : 'Nueva ficha de anotaciones'}</h1>

      <form className="bib-editor" onSubmit={guardar}>
        <div className="bib-ficha bib-ficha-grande bib-ficha-formulario">
          {!existente && (
            <fieldset className="bib-estados">
              <legend className="campo-etiqueta">Empezar con</legend>
              {Object.entries(PLANTILLAS).map(([clave, p]) => (
                <label key={clave} className="bib-estado-opcion">
                  <input type="radio" name="plantilla" checked={plantilla === clave} onChange={() => elegirPlantilla(clave)} />
                  {p.nombre}
                </label>
              ))}
            </fieldset>
          )}
          <label className="campo">
            <span className="campo-etiqueta">Nombre</span>
            <input value={form.nombre} onChange={(e) => setForm({ ...form, nombre: e.target.value })} required maxLength={120}
              placeholder={plantilla === 'persona' && !existente ? 'De quién es la ficha' : 'Persona o tema'} autoComplete="off" />
          </label>

          {form.apartados.map((a, i) => (
            <fieldset key={a.clave} className="bib-apartado-editor">
              <legend className="visualmente-oculto">Apartado {a.nombre || i + 1}</legend>
              <div className="campo-doble">
                <label className="campo">
                  <span className="campo-etiqueta">Apartado</span>
                  <input value={a.nombre} onChange={(e) => cambiarApartado({ ...a, nombre: e.target.value })} required maxLength={80} />
                </label>
                <label className="campo">
                  <span className="campo-etiqueta">Es de</span>
                  <select value={a.clase} onChange={(e) => cambiarClase(a, e.target.value)}>
                    {CLASES_APARTADO.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
                  </select>
                </label>
              </div>
              {esLista(a) ? (
                <>
                  <ul className="bib-elementos-editor">
                    {a.elementos.map((x) => (
                      <EditorElemento key={x.clave} elemento={x} regalos={a.clase === 'regalos'}
                        cambiar={(n) => cambiarApartado({ ...a, elementos: a.elementos.map((y) => (y.clave === n.clave ? n : y)) })}
                        quitar={() => cambiarApartado({ ...a, elementos: a.elementos.filter((y) => y.clave !== x.clave) })} />
                    ))}
                  </ul>
                  <button type="button" className="enlace-boton"
                    onClick={() => cambiarApartado({ ...a, elementos: [...a.elementos, elementoNuevo()] })}>
                    {a.clase === 'regalos' ? 'Añadir una idea' : 'Añadir una casilla'}
                  </button>
                </>
              ) : (
                <textarea rows={4} value={a.texto} aria-label={a.nombre || 'Texto'} maxLength={10000}
                  onChange={(e) => cambiarApartado({ ...a, texto: e.target.value })} />
              )}
              <p className="bib-apartado-botones">
                <button type="button" className="enlace-boton" disabled={i === 0} onClick={() => mover(i, -1)}>Subir</button>
                <button type="button" className="enlace-boton" disabled={i === form.apartados.length - 1} onClick={() => mover(i, 1)}>Bajar</button>
                <button type="button" className="enlace-boton"
                  onClick={() => conApartados(form.apartados.filter((x) => x.clave !== a.clave))}>Quitar el apartado</button>
              </p>
            </fieldset>
          ))}
          <p className="bib-apartado-botones">
            <button type="button" className="enlace-boton" onClick={() => conApartados([...form.apartados, apartadoNuevo()])}>
              Añadir un apartado
            </button>
          </p>
          <span className="bib-ficha-agujero" aria-hidden="true" />
        </div>

        <div className="acciones bib-acciones">
          <button type="submit" className="boton" disabled={!form.nombre.trim() || guardando}>
            {guardando ? 'Guardando…' : existente ? 'Guardar los cambios' : 'Crear la ficha'}
          </button>
          <a className="enlace-discreto" href={`#${volver}`}>Cancelar</a>
        </div>
      </form>
    </div>
  )
}
