import { useMemo, useState } from 'react'
import { api, useApp } from '../api'
import { ir } from '../App'
import { useAccionBiblioteca, useBiblioteca } from './Biblioteca'
import { categoriasDe, zonasDe } from './datos'

const VACIO = { nombre: '', categoria: '', zona: '', direccion: '', url: '', observaciones: '' }

/** Añadir o editar un sitio: nombre y categoría (libre, con las que ya hay de sugerencia) son obligatorios. */
export default function EditorSitio({ id, busqueda }) {
  const { sitios } = useBiblioteca()
  const { conSesion } = useApp()
  const accion = useAccionBiblioteca()
  const existente = id ? sitios.find((s) => s.id === id) : null
  const [form, setForm] = useState(() => (existente
    ? { ...VACIO, ...existente, zona: existente.zona || '', url: existente.url || '' }
    : VACIO))
  const [guardando, setGuardando] = useState(false)
  const [confirmando, setConfirmando] = useState(false)
  const categorias = useMemo(() => categoriasDe(sitios).map((c) => c.nombre), [sitios])
  const zonas = useMemo(() => zonasDe(sitios).map((z) => z.nombre), [sitios])
  // Se vuelve a la ficha del sitio (o a la tabla, si es nuevo o se borra) con los filtros con los que se salió
  const sufijo = busqueda ? `?${busqueda}` : '?tipo=sitio'
  const tabla = `/biblioteca${sufijo}`
  const volver = existente ? `/biblioteca/sitio/${existente.id}${sufijo}` : tabla

  if (!conSesion) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Hace falta entrar</h1>
        <p>Para añadir o editar sitios, entra con la contraseña.</p>
        <a className="boton" href="#/biblioteca/entrar">Entrar</a>
      </section>
    )
  }
  if (id && !existente) {
    return <section className="pagina pagina-vacia"><h1 className="cabeza">Este sitio no está en la Biblioteca</h1></section>
  }

  const set = (clave) => (e) => setForm({ ...form, [clave]: e.target.value })
  const completo = form.nombre.trim() && form.categoria.trim()

  const guardar = async (e) => {
    e.preventDefault()
    if (!completo) return
    setGuardando(true)
    const cuerpo = {
      nombre: form.nombre.trim(), categoria: form.categoria.trim(), zona: form.zona.trim(), direccion: form.direccion.trim(),
      url: form.url.trim() || null, observaciones: form.observaciones,
    }
    const r = await accion(() => (existente
      ? api(`/biblioteca/sitios/${existente.id}`, { method: 'PUT', body: cuerpo })
      : api('/biblioteca/sitios', { method: 'POST', body: cuerpo })), existente ? 'Cambios guardados' : 'Sitio añadido')
    setGuardando(false)
    if (r) ir(`/biblioteca/sitio/${r.id}${sufijo}`)
  }

  const borrar = async () => {
    const hecho = await accion(() => api(`/biblioteca/sitios/${existente.id}`, { method: 'DELETE' }), 'Sitio borrado')
    if (hecho !== undefined) ir(tabla)
  }

  return (
    <div className="pagina bib-pagina">
      <p className="bib-migas">
        <a href="#/biblioteca">Biblioteca</a>{' / '}<a href={`#${tabla}`}>Sitios</a>
        {existente && <>{' / '}<a href={`#${volver}`}>{existente.nombre}</a></>}
      </p>
      <h1 className="cabeza bib-titulo">{existente ? 'Editar el sitio' : 'Añadir un sitio'}</h1>

      <form className="bib-editor" onSubmit={guardar}>
        <div className="bib-ficha bib-ficha-grande bib-ficha-formulario bib-sitio-formulario">
          <div className="campo-doble">
            <label className="campo">
              <span className="campo-etiqueta">Nombre</span>
              <input value={form.nombre} onChange={set('nombre')} required maxLength={200} />
            </label>
            <label className="campo">
              <span className="campo-etiqueta">Categoría</span>
              <input value={form.categoria} onChange={set('categoria')} required maxLength={60} list="bib-categorias"
                placeholder="Restaurante, librería, museo…" autoComplete="off" />
              <datalist id="bib-categorias">
                {categorias.map((c) => <option key={c} value={c} />)}
              </datalist>
            </label>
          </div>
          <div className="campo-doble">
            <label className="campo">
              <span className="campo-etiqueta">Zona/Estación <span className="bib-opcional">(opcional)</span></span>
              <input value={form.zona} onChange={set('zona')} maxLength={100} list="bib-zonas"
                placeholder="Malasaña, Metro Sol…" autoComplete="off" />
              <datalist id="bib-zonas">
                {zonas.map((z) => <option key={z} value={z} />)}
              </datalist>
            </label>
            <label className="campo">
              <span className="campo-etiqueta">Dirección <span className="bib-opcional">(opcional)</span></span>
              <input value={form.direccion} onChange={set('direccion')} maxLength={300} placeholder="Calle, número, ciudad" />
            </label>
          </div>
          <label className="campo">
            <span className="campo-etiqueta">Web <span className="bib-opcional">(opcional)</span></span>
            <input type="url" value={form.url} onChange={set('url')} maxLength={500} placeholder="https://…" />
          </label>
          <label className="campo">
            <span className="campo-etiqueta">Observaciones <span className="bib-opcional">(opcional)</span></span>
            <textarea rows={4} value={form.observaciones} onChange={set('observaciones')} maxLength={4000}
              placeholder="Qué pedir, con quién fuiste, horarios…" />
          </label>
          <span className="bib-ficha-agujero" aria-hidden="true" />
        </div>

        <div className="acciones bib-acciones">
          <button type="submit" className="boton" disabled={!completo || guardando}>
            {guardando ? 'Guardando…' : existente ? 'Guardar los cambios' : 'Añadir el sitio'}
          </button>
          <a className="enlace-discreto" href={`#${volver}`}>Cancelar</a>
          {existente && (confirmando ? (
            <>
              <button type="button" className="boton boton-peligro" onClick={borrar}>Sí, borrar el sitio</button>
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
