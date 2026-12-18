import { useMemo, useState } from 'react'
import { api, leerFichero, urlImagen, useApp } from '../api'
import { ir } from '../App'
import { useAccionBiblioteca, useBiblioteca } from './Biblioteca'
import { categoriasDe } from './datos'

const VACIO = {
  nombre: '', ingredientes: '', elaboracion: '', estado: '', fecha: '', categoria: '', url: '', observaciones: '',
}

const hoy = () => new Date().toLocaleDateString('sv-SE') // AAAA-MM-DD en la hora de aquí

/**
 * Añadir o editar una receta. Nombre, ingredientes, elaboración y si ya se ha cocinado son obligatorios; la fecha
 * solo se pide si está cocinada. La categoría es libre, con las que ya hay de sugerencia, como en los sitios.
 */
export default function EditorReceta({ id, busqueda }) {
  const { recetas } = useBiblioteca()
  const { conSesion } = useApp()
  const accion = useAccionBiblioteca()
  const existente = id ? recetas.find((r) => r.id === id) : null
  const [form, setForm] = useState(() => (existente
    ? { ...VACIO, ...existente, fecha: existente.fecha || '', url: existente.url || '' }
    : VACIO))
  const [foto, setFoto] = useState(null) // { datos } recién subida
  const [quitarFoto, setQuitarFoto] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [confirmando, setConfirmando] = useState(false)
  const categorias = useMemo(() => categoriasDe(recetas).map((c) => c.nombre), [recetas])
  const sufijo = busqueda ? `?${busqueda}` : '?tipo=receta'
  const volver = existente ? `/biblioteca/receta/${existente.id}${sufijo}` : `/biblioteca${sufijo}`

  if (!conSesion) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Hace falta entrar</h1>
        <p>Para añadir o editar recetas, entra con la contraseña.</p>
        <a className="boton" href="#/biblioteca/entrar">Entrar</a>
      </section>
    )
  }
  if (id && !existente) {
    return <section className="pagina pagina-vacia"><h1 className="cabeza">Esta receta no está en la Biblioteca</h1></section>
  }

  const set = (clave) => (e) => setForm({ ...form, [clave]: e.target.value })
  // Al marcarla como cocinada se propone la fecha de hoy, si no tenía
  const ponerEstado = (e) => setForm({
    ...form, estado: e.target.value, fecha: e.target.value === 'cocinada' ? form.fecha || hoy() : form.fecha,
  })
  const completo = form.nombre.trim() && form.ingredientes.trim() && form.elaboracion.trim() && form.estado

  const subirFoto = async (e) => {
    const fichero = e.target.files?.[0]
    e.target.value = ''
    if (fichero) {
      setFoto({ datos: await leerFichero(fichero) })
      setQuitarFoto(false)
    }
  }

  const guardar = async (e) => {
    e.preventDefault()
    if (!completo) return
    setGuardando(true)
    const cuerpo = {
      nombre: form.nombre.trim(), ingredientes: form.ingredientes, elaboracion: form.elaboracion, estado: form.estado,
      fecha: form.estado === 'cocinada' ? form.fecha || null : null, categoria: form.categoria.trim(),
      url: form.url.trim() || null, observaciones: form.observaciones,
      foto_base64: foto?.datos || null, quitar_foto: quitarFoto,
    }
    const r = await accion(() => (existente
      ? api(`/biblioteca/recetas/${existente.id}`, { method: 'PUT', body: cuerpo })
      : api('/biblioteca/recetas', { method: 'POST', body: cuerpo })), existente ? 'Cambios guardados' : 'Receta añadida')
    setGuardando(false)
    if (r) ir(`/biblioteca/receta/${r.id}${sufijo}`)
  }

  const borrar = async () => {
    const hecho = await accion(() => api(`/biblioteca/recetas/${existente.id}`, { method: 'DELETE' }), 'Receta borrada')
    if (hecho !== undefined) ir(`/biblioteca${sufijo}`)
  }

  const vista = foto ? foto.datos : !quitarFoto && existente?.foto ? urlImagen(existente.foto, true) : null

  return (
    <div className="pagina bib-pagina">
      <p className="bib-migas">
        <a href="#/biblioteca">Biblioteca</a>{' / '}<a href={`#/biblioteca${sufijo}`}>Recetas</a>
        {existente && <>{' / '}<a href={`#${volver}`}>{existente.nombre}</a></>}
      </p>
      <h1 className="cabeza bib-titulo">{existente ? 'Editar la receta' : 'Añadir una receta'}</h1>

      <form className="bib-editor" onSubmit={guardar}>
        <div className="bib-ficha bib-ficha-grande bib-ficha-formulario">
          <div className="bib-editor-rejilla">
            <div className="bib-editor-portada">
              <label className="bib-portada-subir bib-receta-subir">
                {vista ? <img key={vista} src={vista} alt="" /> : <span className="bib-portada-vacia">Sin foto</span>}
                <span className="enlace-boton">{vista ? 'Cambiar la foto' : 'Subir una foto del plato'}</span>
                <input type="file" accept="image/*" className="visualmente-oculto" onChange={subirFoto} />
              </label>
              {foto && (
                <button type="button" className="enlace-boton" onClick={() => setFoto(null)}>
                  {existente?.foto ? 'Dejar la que tenía' : 'No usar esta foto'}
                </button>
              )}
              {!foto && existente?.foto && (
                <button type="button" className="enlace-boton" onClick={() => setQuitarFoto(!quitarFoto)}>
                  {quitarFoto ? 'Mantener la foto' : 'Quitar la foto'}
                </button>
              )}
            </div>

            <div className="bib-editor-datos">
              <label className="campo">
                <span className="campo-etiqueta">Nombre</span>
                <input value={form.nombre} onChange={set('nombre')} required maxLength={200} />
              </label>
              <label className="campo">
                <span className="campo-etiqueta">Categoría <span className="bib-opcional">(opcional)</span></span>
                <input value={form.categoria} onChange={set('categoria')} maxLength={60} list="bib-categorias-recetas"
                  placeholder="Postre, arroz, legumbres…" autoComplete="off" />
                <datalist id="bib-categorias-recetas">
                  {categorias.map((c) => <option key={c} value={c} />)}
                </datalist>
              </label>

              <fieldset className="bib-estados">
                <legend className="campo-etiqueta">¿La has cocinado ya?</legend>
                {[['cocinada', 'Sí, cocinada'], ['pendiente', 'Todavía no']].map(([v, t]) => (
                  <label key={v} className="bib-estado-opcion">
                    <input type="radio" name="estado" value={v} checked={form.estado === v} onChange={ponerEstado} required />
                    {t}
                  </label>
                ))}
              </fieldset>

              {form.estado === 'cocinada' && (
                <label className="campo bib-receta-fecha">
                  <span className="campo-etiqueta">Cuándo <span className="bib-opcional">(opcional)</span></span>
                  <input type="date" value={form.fecha} onChange={set('fecha')} max={hoy()} />
                </label>
              )}
            </div>
          </div>

          <label className="campo">
            <span className="campo-etiqueta">Ingredientes</span>
            <textarea rows={7} value={form.ingredientes} onChange={set('ingredientes')} required maxLength={8000}
              placeholder={'Uno por renglón:\n4 huevos\n3 patatas\nAceite de oliva'} />
          </label>
          <label className="campo">
            <span className="campo-etiqueta">Elaboración</span>
            <textarea rows={9} value={form.elaboracion} onChange={set('elaboracion')} required maxLength={20000}
              placeholder="Los pasos, en orden" />
          </label>
          <label className="campo">
            <span className="campo-etiqueta">De dónde la sacaste <span className="bib-opcional">(opcional)</span></span>
            <input type="url" value={form.url} onChange={set('url')} maxLength={500} placeholder="https://…" />
          </label>
          <label className="campo">
            <span className="campo-etiqueta">Observaciones <span className="bib-opcional">(opcional)</span></span>
            <textarea rows={4} value={form.observaciones} onChange={set('observaciones')} maxLength={4000}
              placeholder="Qué cambiarías, para cuántos da, trucos…" />
          </label>
          <span className="bib-ficha-agujero" aria-hidden="true" />
        </div>

        <div className="acciones bib-acciones">
          <button type="submit" className="boton" disabled={!completo || guardando}>
            {guardando ? 'Guardando…' : existente ? 'Guardar los cambios' : 'Añadir la receta'}
          </button>
          <a className="enlace-discreto" href={`#${volver}`}>Cancelar</a>
          {existente && (confirmando ? (
            <>
              <button type="button" className="boton boton-peligro" onClick={borrar}>Sí, borrar la receta</button>
              <button type="button" className="enlace-boton" onClick={() => setConfirmando(false)}>No borrar</button>
            </>
          ) : (
            <button type="button" className="enlace-boton" onClick={() => setConfirmando(true)}>Borrar…</button>
          ))}
        </div>
      </form>
    </div>
  )
}
