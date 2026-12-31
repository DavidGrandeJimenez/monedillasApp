import { useId, useMemo, useState } from 'react'
import { api, leerFichero, urlImagen, useApp } from '../api'
import { ir } from '../App'
import { useAccionBiblioteca, useBiblioteca } from './Biblioteca'
import { ImagenPortada } from './Tarjeta'
import { CLAVES_TIPO, ESTADOS, TIPOS, nombreEstado, recuento } from './datos'

const MESES = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre',
  'Noviembre', 'Diciembre']

function vacio(tipo = 'pelicula') {
  return {
    tipo, titulo: '', titulo_original: '', anio: '', autor: '', plataforma: '', temporadas: '', paginas: '',
    descripcion: '', notas: '', estado: 'terminado', anioFecha: '', mes: '', dia: '', enlace: '', generos: [], etiquetas: [],
  }
}

function desdeObra(o) {
  const [anioFecha = '', mes = '', dia = ''] = (o.fecha || '').split('-')
  return {
    ...vacio(o.tipo), ...o,
    anio: o.anio ?? '', temporadas: o.temporadas ?? '', paginas: o.paginas ?? '', enlace: o.enlace || '',
    anioFecha, mes: mes ? String(Number(mes)) : '', dia: dia ? String(Number(dia)) : '',
  }
}

const dos = (n) => String(n).padStart(2, '0')

function fechaDe(f) {
  if (!f.anioFecha) return null
  if (!f.mes) return f.anioFecha
  return `${f.anioFecha}-${dos(f.mes)}${f.dia ? `-${dos(f.dia)}` : ''}`
}

const numero = (v) => (v === '' || v == null ? null : Number(v))

/** Géneros o etiquetas: se escriben y se añaden con Intro o con una coma; con sugerencias de las que ya hay. */
function Terminos({ etiqueta, ayuda, valores, setValores, sugerencias }) {
  const id = useId()
  const [texto, setTexto] = useState('')
  const anadir = (t) => {
    const limpio = t.trim().replace(/,$/, '').trim()
    if (limpio && !valores.some((v) => v.toLowerCase() === limpio.toLowerCase())) setValores([...valores, limpio])
    setTexto('')
  }
  const libres = sugerencias.filter((s) => !valores.includes(s)).slice(0, 12)
  return (
    <div className="campo bib-terminos">
      <label className="campo-etiqueta" htmlFor={id}>{etiqueta}</label>
      {valores.length > 0 && (
        <ul className="bib-chapas">
          {valores.map((v) => (
            <li key={v}>
              {v}
              <button type="button" aria-label={`Quitar ${v}`} onClick={() => setValores(valores.filter((x) => x !== v))}>×</button>
            </li>
          ))}
        </ul>
      )}
      <input id={id} value={texto} maxLength={60} autoComplete="off" placeholder={ayuda}
        onChange={(e) => (e.target.value.endsWith(',') ? anadir(e.target.value) : setTexto(e.target.value))}
        onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); anadir(texto) } }}
        onBlur={() => texto.trim() && anadir(texto)} />
      {libres.length > 0 && (
        <p className="bib-sugerencias">
          {libres.map((s) => (
            <button key={s} type="button" className="enlace-boton" onClick={() => anadir(s)}>{s}</button>
          ))}
        </p>
      )}
    </div>
  )
}

// De dónde se rellena cada tipo de ficha
const FUENTES = {
  libro: { nombre: 'Open Library', etiqueta: 'Título o autor', ejemplo: '«El nombre de la rosa» o «Umberto Eco»' },
  manga: { nombre: 'AniList', etiqueta: 'Título', ejemplo: '«Guardianes de la noche»' },
  pelicula: { nombre: 'TMDB', etiqueta: 'Título', ejemplo: '«El viaje de Chihiro»' },
  serie: { nombre: 'TMDB', etiqueta: 'Título', ejemplo: '«Twin Peaks»' },
  videojuego: { nombre: 'IGDB', etiqueta: 'Título', ejemplo: '«Breath of the Wild»' },
}

/**
 * Buscar la obra fuera (Open Library, AniList, TMDB o IGDB) y rellenar la ficha con lo que tenga. Los mangas son
 * libros, pero se buscan en otra fuente: se elige aquí.
 */
function BuscarFuera({ tipo, alElegir }) {
  const [manga, setManga] = useState(false)
  const origen = tipo === 'libro' && manga ? 'manga' : tipo
  const fuente = FUENTES[origen]
  const [texto, setTexto] = useState('')
  const [resultados, setResultados] = useState(null)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')

  const consultar = async (ruta, alTerminar) => {
    setOcupado(true)
    setError('')
    try {
      alTerminar(await api(ruta))
    } catch (e) {
      setError(e.message)
    } finally {
      setOcupado(false)
    }
  }

  const buscar = () => {
    if (texto.trim().length < 2 || ocupado) return
    consultar(`/biblioteca/buscar?tipo=${origen}&q=${encodeURIComponent(texto)}`, (r) => setResultados(r.resultados))
  }

  const elegir = (r) => consultar(`/biblioteca/detalle?tipo=${origen}&ref=${encodeURIComponent(r.ref)}`, (d) => {
    alElegir(r, d)
    setResultados(null)
    setTexto('')
  })

  const cambiarManga = (valor) => {
    setManga(valor)
    setResultados(null)
    setError('')
  }

  return (
    <section className="bib-buscar" aria-labelledby="bib-buscar-titulo">
      <h2 id="bib-buscar-titulo" className="bib-seccion">Rellenarla desde {fuente.nombre}</h2>
      {tipo === 'libro' && (
        <fieldset className="bib-estados bib-buscar-que">
          <legend className="visualmente-oculto">Qué buscas</legend>
          {[[false, 'Libro'], [true, 'Manga']].map(([v, t]) => (
            <label key={t} className="bib-estado-opcion">
              <input type="radio" name="que-buscas" checked={manga === v} disabled={ocupado} onChange={() => cambiarManga(v)} />
              {t}
            </label>
          ))}
        </fieldset>
      )}
      {/* No es un <form>: va dentro del formulario de la ficha. Intro y el botón llaman a buscar(). */}
      <div className="buscar-numista" role="search">
        <label className="campo">
          <span className="campo-etiqueta">{fuente.etiqueta}</span>
          <input value={texto} onChange={(e) => setTexto(e.target.value)} placeholder={fuente.ejemplo}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); buscar() } }} />
        </label>
        <button type="button" className="boton" disabled={ocupado || texto.trim().length < 2} onClick={buscar}>
          {ocupado ? 'Buscando…' : 'Buscar'}
        </button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {resultados && (
        resultados.length ? (
          <ul className="bib-resultados">
            {resultados.map((r) => (
              <li key={r.ref}>
                <button type="button" className="bib-resultado" onClick={() => elegir(r)} disabled={ocupado}>
                  {r.miniatura ? <img src={r.miniatura} alt="" loading="lazy" /> : <span className="bib-resultado-sin" />}
                  <span>
                    <b>{r.titulo}</b>
                    <br />
                    {[r.titulo_original !== r.titulo && r.titulo_original, r.autor || r.plataforma, r.anio]
                      .filter(Boolean).join(', ')}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        ) : <p className="ayuda">{fuente.nombre} no encuentra nada con ese texto. Prueba con otras palabras o rellénala a mano.</p>
      )}
    </section>
  )
}

export default function EditorObra({ id, busqueda }) {
  const { obras } = useBiblioteca()
  const { conSesion } = useApp()
  const accion = useAccionBiblioteca()
  const existente = id ? obras.find((o) => o.id === id) : null
  const [form, setForm] = useState(() => (existente ? desdeObra(existente) : vacio()))
  const [portada, setPortada] = useState(null) // { datos } subida o { url } de Open Library, AniList, TMDB o IGDB
  const [quitarPortada, setQuitarPortada] = useState(false)
  const [temas, setTemas] = useState([])
  const [guardando, setGuardando] = useState(false)
  const sufijo = busqueda ? `?${busqueda}` : ''

  const sugerencias = useMemo(() => ({
    generos: [...new Set([...temas, ...recuento(obras.filter((o) => o.tipo === form.tipo), 'generos').map((g) => g.nombre)])],
    etiquetas: recuento(obras, 'etiquetas').map((g) => g.nombre),
  }), [obras, form.tipo, temas])

  if (!conSesion) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Hace falta entrar</h1>
        <p>Para añadir o editar fichas, entra con la contraseña.</p>
        <a className="boton" href="#/biblioteca/entrar">Entrar</a>
      </section>
    )
  }
  if (id && !existente) {
    return <section className="pagina pagina-vacia"><h1 className="cabeza">Esta ficha no está en la Biblioteca</h1></section>
  }

  const set = (clave) => (e) => setForm({ ...form, [clave]: e.target.value })
  const tipo = TIPOS[form.tipo]

  // Junta el resultado elegido con su detalle (lo que traiga cada uno) y rellena la ficha
  const alElegirFuera = (resultado, detalle) => {
    const d = { ...resultado }
    for (const [k, v] of Object.entries(detalle)) {
      if (v != null && v !== '' && !(Array.isArray(v) && !v.length)) d[k] = v
    }
    setForm((f) => {
      // Si ya escribiste un título, se respeta; el de fuera pasa a original si es otro (Open Library suele dar el
      // original: «Il nome della rosa»)
      const escrito = f.titulo.trim()
      const titulo = escrito || d.titulo || ''
      let original = d.titulo_original || (escrito && d.titulo !== escrito ? d.titulo : '')
      if (original === titulo) original = ''
      return {
        ...f,
        titulo,
        titulo_original: original || f.titulo_original,
        anio: d.anio ?? f.anio,
        autor: d.autor || f.autor,
        plataforma: d.plataforma || f.plataforma,
        temporadas: d.temporadas ?? f.temporadas,
        paginas: d.paginas ?? f.paginas,
        descripcion: d.descripcion || f.descripcion,
        enlace: d.enlace || f.enlace,
        generos: [...f.generos, ...(d.generos || []).filter((g) => !f.generos.includes(g))],
        etiquetas: [...f.etiquetas, ...(d.etiquetas || [])
          .filter((t) => !f.etiquetas.some((x) => x.toLowerCase() === t.toLowerCase()))],
      }
    })
    setTemas(d.temas || [])
    if (d.portada) setPortada({ url: d.portada })
  }

  const subirPortada = async (e) => {
    const fichero = e.target.files?.[0]
    e.target.value = ''
    if (fichero) {
      setPortada({ datos: await leerFichero(fichero), nombre: fichero.name })
      setQuitarPortada(false)
    }
  }

  const guardar = async (e) => {
    e.preventDefault()
    setGuardando(true)
    const cuerpo = {
      tipo: form.tipo, titulo: form.titulo.trim(), titulo_original: form.titulo_original, anio: numero(form.anio),
      autor: form.autor, descripcion: form.descripcion, notas: form.notas, estado: form.estado, fecha: fechaDe(form),
      enlace: form.enlace.trim() || null, generos: form.generos, etiquetas: form.etiquetas,
      // Los datos propios de otro tipo no se guardan si se cambió el tipo
      plataforma: form.tipo === 'videojuego' ? form.plataforma : '',
      temporadas: form.tipo === 'serie' ? numero(form.temporadas) : null,
      paginas: form.tipo === 'libro' ? numero(form.paginas) : null,
      portada: portada ? (portada.url ? { url: portada.url } : { datos_base64: portada.datos }) : null,
      quitar_portada: quitarPortada,
    }
    const r = await accion(() => (existente
      ? api(`/biblioteca/obras/${existente.id}`, { method: 'PUT', body: cuerpo })
      : api('/biblioteca/obras', { method: 'POST', body: cuerpo })), existente ? 'Cambios guardados' : 'Ficha añadida')
    setGuardando(false)
    if (r) ir(`/biblioteca/obra/${r.id}${sufijo}`)
  }

  const vista = portada ? (portada.datos || portada.url) : !quitarPortada && existente?.portada ? urlImagen(existente.portada, true) : null
  const anioActual = new Date().getFullYear()

  return (
    <div className="pagina bib-pagina">
      <p className="bib-migas">
        <a href={`#/biblioteca${sufijo}`}>Biblioteca</a>
        {existente && <>{' / '}<a href={`#/biblioteca/obra/${existente.id}${sufijo}`}>{existente.titulo}</a></>}
      </p>
      <h1 className="cabeza bib-titulo">{existente ? 'Editar la ficha' : 'Añadir una ficha'}</h1>

      <form className="bib-editor" onSubmit={guardar}>
        <div className="bib-guias" role="radiogroup" aria-label="Tipo">
          {CLAVES_TIPO.map((t) => (
            <button key={t} type="button" role="radio" aria-checked={form.tipo === t}
              onClick={() => setForm({ ...form, tipo: t })}>
              {TIPOS[t].uno}
            </button>
          ))}
        </div>

        <div className="bib-ficha bib-ficha-grande bib-ficha-formulario">
          {!existente && <BuscarFuera key={form.tipo} tipo={form.tipo} alElegir={alElegirFuera} />}

          <div className="bib-editor-rejilla">
            <div className="bib-editor-portada">
              <label className="bib-portada-subir">
                {vista ? <ImagenPortada key={vista} src={vista} alt="" /> : <span className="bib-portada-vacia">Sin portada</span>}
                <span className="enlace-boton">{vista ? 'Cambiar la portada' : 'Subir una portada'}</span>
                <input type="file" accept="image/*" className="visualmente-oculto" onChange={subirPortada} />
              </label>
              {portada && (
                <button type="button" className="enlace-boton" onClick={() => setPortada(null)}>
                  {existente?.portada ? 'Dejar la que tenía' : 'No usar esta portada'}
                </button>
              )}
              {!portada && existente?.portada && (
                <button type="button" className="enlace-boton" onClick={() => setQuitarPortada(!quitarPortada)}>
                  {quitarPortada ? 'Mantener la portada' : 'Quitar la portada'}
                </button>
              )}
            </div>

            <div className="bib-editor-datos">
              <label className="campo">
                <span className="campo-etiqueta">Título</span>
                <input value={form.titulo} onChange={set('titulo')} required maxLength={200} />
              </label>
              <div className="campo-doble">
                <label className="campo">
                  <span className="campo-etiqueta">Título original</span>
                  <input value={form.titulo_original} onChange={set('titulo_original')} maxLength={200} placeholder="Si es otro" />
                </label>
                <label className="campo">
                  <span className="campo-etiqueta">Año</span>
                  <input type="number" inputMode="numeric" min="1" max="2100" value={form.anio} onChange={set('anio')} />
                </label>
              </div>
              <div className="campo-doble">
                <label className="campo">
                  <span className="campo-etiqueta">{tipo.autor}</span>
                  <input value={form.autor} onChange={set('autor')} maxLength={200} />
                </label>
                {form.tipo === 'videojuego' && (
                  <label className="campo">
                    <span className="campo-etiqueta">Plataforma</span>
                    <input value={form.plataforma} onChange={set('plataforma')} maxLength={100} placeholder="PC, Switch, PS5…" />
                  </label>
                )}
                {form.tipo === 'serie' && (
                  <label className="campo">
                    <span className="campo-etiqueta">Temporadas</span>
                    <input type="number" inputMode="numeric" min="1" max="200" value={form.temporadas} onChange={set('temporadas')} />
                  </label>
                )}
                {form.tipo === 'libro' && (
                  <label className="campo">
                    <span className="campo-etiqueta">Páginas</span>
                    <input type="number" inputMode="numeric" min="1" max="50000" value={form.paginas} onChange={set('paginas')} />
                  </label>
                )}
              </div>

              <fieldset className="bib-estados">
                <legend className="campo-etiqueta">Estado</legend>
                {ESTADOS.map((e) => (
                  <label key={e} className="bib-estado-opcion">
                    <input type="radio" name="estado" value={e} checked={form.estado === e} onChange={set('estado')} />
                    {nombreEstado(form.tipo, e)}
                  </label>
                ))}
              </fieldset>

              {form.estado !== 'pendiente' && (
                <fieldset className="bib-cuando">
                  <legend className="campo-etiqueta">
                    {form.estado === 'en_curso' ? 'Desde cuándo' : 'Cuándo'} <span className="bib-opcional">(opcional; basta el año)</span>
                  </legend>
                  <label className="campo">
                    <span className="visualmente-oculto">Año</span>
                    <input type="number" inputMode="numeric" min="1900" max={anioActual + 1} value={form.anioFecha}
                      placeholder="Año" onChange={(e) => setForm({ ...form, anioFecha: e.target.value, ...(e.target.value ? {} : { mes: '', dia: '' }) })} />
                  </label>
                  <label className="campo">
                    <span className="visualmente-oculto">Mes</span>
                    <select value={form.mes} disabled={!form.anioFecha}
                      onChange={(e) => setForm({ ...form, mes: e.target.value, ...(e.target.value ? {} : { dia: '' }) })}>
                      <option value="">Sin mes</option>
                      {MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
                    </select>
                  </label>
                  <label className="campo">
                    <span className="visualmente-oculto">Día</span>
                    <input type="number" inputMode="numeric" min="1" max="31" value={form.dia} disabled={!form.mes}
                      placeholder="Día" onChange={set('dia')} />
                  </label>
                </fieldset>
              )}
            </div>
          </div>

          <Terminos etiqueta="Géneros" ayuda="Escribe uno y pulsa Intro" valores={form.generos}
            setValores={(v) => setForm((f) => ({ ...f, generos: v }))} sugerencias={sugerencias.generos} />
          <Terminos etiqueta="Etiquetas" ayuda="Las tuyas: «con Alicia», «verano 2023», «releer»…" valores={form.etiquetas}
            setValores={(v) => setForm((f) => ({ ...f, etiquetas: v }))} sugerencias={sugerencias.etiquetas} />

          <label className="campo">
            <span className="campo-etiqueta">Descripción</span>
            <textarea rows={5} value={form.descripcion} onChange={set('descripcion')} maxLength={6000} />
          </label>
          <label className="campo">
            <span className="campo-etiqueta">Notas</span>
            <textarea rows={3} value={form.notas} onChange={set('notas')} maxLength={4000}
              placeholder="Lo que quieras recordar: con quién, dónde, qué te pareció…" />
          </label>
          <label className="campo">
            <span className="campo-etiqueta">Enlace</span>
            <input type="url" value={form.enlace} onChange={set('enlace')} maxLength={500} placeholder="https://…" />
          </label>
          <span className="bib-ficha-agujero" aria-hidden="true" />
        </div>

        <div className="acciones bib-acciones">
          <button type="submit" className="boton" disabled={!form.titulo.trim() || guardando}>
            {guardando ? 'Guardando…' : existente ? 'Guardar los cambios' : 'Añadir al fichero'}
          </button>
          <a className="enlace-discreto" href={existente ? `#/biblioteca/obra/${existente.id}${sufijo}` : `#/biblioteca${sufijo}`}>Cancelar</a>
        </div>
      </form>
    </div>
  )
}
