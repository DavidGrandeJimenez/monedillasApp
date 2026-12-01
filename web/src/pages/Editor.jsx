import { useEffect, useMemo, useState } from 'react'
import { api, fotoNumista, leerFichero, urlImagen, useAccion, useApp } from '../api'
import { ir } from '../App'

/**
 * Una foto de Numista: primero directa desde Numista y, si el navegador no puede cargarla (Cloudflare a veces
 * bloquea las fotos incrustadas en otra web), a través de la Raspberry.
 */
function ImagenNumista({ src, ...resto }) {
  const [viaPi, setViaPi] = useState(false)
  useEffect(() => setViaPi(false), [src])
  return <img src={viaPi ? fotoNumista(src) : src} onError={() => setViaPi(true)} {...resto} />
}

const pareceEnlace = (t) => /^\d+$/.test(t.trim()) || /numista\.com/i.test(t)

function Paso({ numero, titulo, children, activo = true }) {
  return (
    <section className={`paso${activo ? '' : ' paso-inactivo'}`} aria-labelledby={`paso-${numero}`}>
      <h2 id={`paso-${numero}`} className="paso-titulo"><span className="paso-numero">{numero}</span> {titulo}</h2>
      {activo && children}
    </section>
  )
}

/** Paso 1: la moneda en Numista, pegando su enlace o buscándola. */
function BuscarNumista({ alElegir, alSaltar }) {
  const [texto, setTexto] = useState('')
  const [resultados, setResultados] = useState(null)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')

  const leerTipo = async (ref) => {
    setOcupado(true)
    setError('')
    try {
      alElegir(await api(`/numista/tipo?ref=${encodeURIComponent(ref)}`))
    } catch (e) {
      setError(e.message)
    } finally {
      setOcupado(false)
    }
  }

  const enviar = async () => {
    if (!texto.trim() || ocupado) return
    if (pareceEnlace(texto)) return leerTipo(texto)
    setOcupado(true)
    setError('')
    try {
      setResultados(await api(`/numista/buscar?q=${encodeURIComponent(texto)}`))
    } catch (err) {
      setError(err.message)
    } finally {
      setOcupado(false)
    }
  }

  return (
    <>
      {/* No es un <form>: va dentro del formulario de la moneda, y un formulario dentro de otro hace que el
          navegador recargue la página en vez de consultar Numista. Intro y el botón llaman a enviar(). */}
      <div className="buscar-numista" role="search">
        <label className="campo">
          <span className="campo-etiqueta">Enlace de Numista o texto para buscar</span>
          <input value={texto} onChange={(e) => setTexto(e.target.value)} autoFocus
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); enviar() } }}
            placeholder="https://es.numista.com/catalogue/pieces1234.html o «5 pesetas 1957»" />
        </label>
        <button type="button" className="boton" disabled={ocupado} onClick={enviar}>
          {ocupado ? 'Consultando Numista…' : pareceEnlace(texto) ? 'Leer la ficha' : 'Buscar'}
        </button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {resultados && (
        <div className="resultados">
          <p className="resumen">
            {resultados.total ? `${resultados.total.toLocaleString('es-ES')} resultados en Numista` : 'Numista no encuentra nada con ese texto.'}
          </p>
          <ul>
            {resultados.resultados.map((r) => (
              <li key={r.numista_id}>
                <button type="button" className="resultado" onClick={() => leerTipo(String(r.numista_id))}>
                  {r.anverso ? <ImagenNumista src={r.anverso} alt="" loading="lazy" /> : <span className="lamina-sinfoto">Sin foto</span>}
                  <span><b>{r.titulo}</b><br />{r.emisor}{r.anio_min && `, ${r.anio_min}${r.anio_max && r.anio_max !== r.anio_min ? `–${r.anio_max}` : ''}`}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <p><button type="button" className="enlace-boton" onClick={alSaltar}>Añadirla a mano, sin Numista</button></p>
    </>
  )
}

const OPUESTA = { anverso: 'reverso', reverso: 'anverso' }

/** La foto propia de la otra cara, para cuando no viene de Numista. */
function SubirOtraCara({ otraCara, setOtraCara }) {
  const subir = async (e) => {
    const fichero = e.target.files?.[0]
    if (fichero) setOtraCara({ tipo: 'fichero', datos: await leerFichero(fichero), nombre: fichero.name })
  }
  return (
    <p className="otra-cara">
      {otraCara && <img src={otraCara.datos} alt="" className="foto-actual" />}
      <label className="enlace-boton">
        {otraCara ? `Otra cara: ${otraCara.nombre}. Cambiarla` : 'Subir también la foto de la otra cara'}
        <input type="file" accept="image/*" onChange={subir} className="visualmente-oculto" />
      </label>
      {otraCara && <> <button type="button" className="enlace-boton" onClick={() => setOtraCara(null)}>No subirla</button></>}
    </p>
  )
}

/** Paso 2: anverso, reverso o una foto propia. */
function ElegirCara({ tipo, cara, setCara }) {
  const subir = async (e) => {
    const fichero = e.target.files?.[0]
    if (fichero) setCara({ tipo: 'fichero', datos: await leerFichero(fichero), nombre: fichero.name })
  }
  const caras = [['anverso', 'Anverso'], ['reverso', 'Reverso']].filter(([k]) => tipo?.[k])
  return (
    <div className="caras">
      {caras.map(([k, nombre]) => (
        <label key={k} className={`cara-opcion${cara?.tipo === k ? ' cara-elegida' : ''}`}>
          <input type="radio" name="cara" checked={cara?.tipo === k}
            onChange={() => setCara({ tipo: k, url: tipo[k].imagen })} />
          <ImagenNumista src={tipo[k].miniatura} alt="" />
          <span className="cara-nombre">{nombre}</span>
          {tipo[k].copyright && <span className="cara-autor">Foto: {tipo[k].copyright}</span>}
        </label>
      ))}
      <label className={`cara-opcion cara-subir${cara?.tipo === 'fichero' ? ' cara-elegida' : ''}`}>
        {cara?.tipo === 'fichero' ? <img src={cara.datos} alt="" /> : <span className="cara-hueco">Tu foto</span>}
        <span className="cara-nombre">{cara?.tipo === 'fichero' ? cara.nombre : 'Subir una foto'}</span>
        <input type="file" accept="image/*" onChange={subir} className="visualmente-oculto" />
      </label>
    </div>
  )
}

function formularioVacio() {
  return {
    titulo: '', descripcion: '', notas: '', es_replica: false, categoria_id: '', grupo_id: '',
    nuevoGrupo: { nombre: '', continente: '' }, unidades: [{ anio: '', ceca: '', monarca: '' }],
    numista_id: null, enlace: null,
  }
}

function desdeMoneda(m) {
  return {
    ...formularioVacio(),
    titulo: m.titulo, descripcion: m.descripcion, notas: m.notas, es_replica: m.es_replica,
    categoria_id: String(m.categoria.id), grupo_id: String(m.grupo.id),
    unidades: m.unidades.map((u) => ({ anio: u.anio ?? '', ceca: u.ceca ?? '', monarca: u.monarca ?? '' })),
    numista_id: m.numista_id, enlace: m.enlace,
  }
}

/** Paso 3: los datos de la moneda y sus ejemplares. */
function Datos({ form, setForm, catalogos }) {
  const set = (clave) => (e) => setForm({ ...form, [clave]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const grupos = catalogos.grupos.filter((g) => String(g.categoria_id) === form.categoria_id)
  const pais = (id) => catalogos.paises.find((p) => p.id === id)?.nombre
  const setUnidad = (i, clave, valor) =>
    setForm({ ...form, unidades: form.unidades.map((u, j) => (j === i ? { ...u, [clave]: valor } : u)) })

  return (
    <div className="datos">
      <label className="campo">
        <span className="campo-etiqueta">Título</span>
        <input value={form.titulo} onChange={set('titulo')} required maxLength={200} />
      </label>
      <div className="campo-doble">
        <label className="campo">
          <span className="campo-etiqueta">Categoría</span>
          <select value={form.categoria_id} onChange={(e) => setForm({ ...form, categoria_id: e.target.value, grupo_id: '' })} required>
            <option value="">Elige…</option>
            {catalogos.categorias.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
          </select>
        </label>
        <label className="campo">
          <span className="campo-etiqueta">País o época</span>
          <select value={form.grupo_id} onChange={set('grupo_id')} required disabled={!form.categoria_id}>
            <option value="">Elige…</option>
            {grupos.map((g) => (
              <option key={g.id} value={g.id}>{g.nombre}{pais(g.pais_id) !== g.nombre ? ` (${pais(g.pais_id)})` : ''}</option>
            ))}
            <option value="nuevo">Otro país o época nuevo…</option>
          </select>
        </label>
      </div>
      {form.grupo_id === 'nuevo' && (
        <div className="campo-doble nuevo-grupo">
          <label className="campo">
            <span className="campo-etiqueta">Nombre (como columna nueva)</span>
            <input value={form.nuevoGrupo.nombre} required
              onChange={(e) => setForm({ ...form, nuevoGrupo: { ...form.nuevoGrupo, nombre: e.target.value } })} />
          </label>
          <label className="campo">
            <span className="campo-etiqueta">Continente, si el país es nuevo</span>
            <select value={form.nuevoGrupo.continente}
              onChange={(e) => setForm({ ...form, nuevoGrupo: { ...form.nuevoGrupo, continente: e.target.value } })}>
              <option value="">Ya existe en la colección</option>
              {catalogos.continentes.map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
          <div className="campo bandera-nueva">
            <span className="campo-etiqueta">Bandera o escudo (opcional)</span>
            <p className="otra-cara">
              {form.nuevoGrupo.bandera && <img src={form.nuevoGrupo.bandera.datos} alt="" className="bandera bandera-entrada" />}
              <label className="enlace-boton">
                {form.nuevoGrupo.bandera ? `${form.nuevoGrupo.bandera.nombre}. Cambiarla` : 'Subir la imagen'}
                <input type="file" accept="image/*" className="visualmente-oculto" onChange={async (e) => {
                  const fichero = e.target.files?.[0]
                  if (fichero) {
                    const datos = await leerFichero(fichero)
                    setForm((f) => ({ ...f, nuevoGrupo: { ...f.nuevoGrupo, bandera: { datos, nombre: fichero.name } } }))
                  }
                }} />
              </label>
            </p>
          </div>
        </div>
      )}

      <fieldset className="ejemplares">
        <legend>Ejemplares</legend>
        <p className="ayuda">Uno por cada moneda que tienes. El monarca se calcula solo con el año si lo dejas vacío.</p>
        {form.unidades.map((u, i) => (
          // eslint-disable-next-line react/no-array-index-key
          <div key={i} className="ejemplar">
            <label className="campo">
              <span className="campo-etiqueta">Año</span>
              <input type="number" inputMode="numeric" min="1" max="2100" value={u.anio}
                onChange={(e) => setUnidad(i, 'anio', e.target.value)} />
            </label>
            <label className="campo campo-corto">
              <span className="campo-etiqueta">Ceca</span>
              <input value={u.ceca} maxLength={3} onChange={(e) => setUnidad(i, 'ceca', e.target.value.toUpperCase())}
                placeholder="A, D…" />
            </label>
            <label className="campo">
              <span className="campo-etiqueta">Monarca</span>
              <input value={u.monarca} maxLength={80} onChange={(e) => setUnidad(i, 'monarca', e.target.value)}
                placeholder="Automático" />
            </label>
            {form.unidades.length > 1 && (
              <button type="button" className="enlace-boton" aria-label={`Quitar el ejemplar ${i + 1}`}
                onClick={() => setForm({ ...form, unidades: form.unidades.filter((_, j) => j !== i) })}>Quitar</button>
            )}
          </div>
        ))}
        <button type="button" className="enlace-boton"
          onClick={() => setForm({ ...form, unidades: [...form.unidades, { anio: '', ceca: '', monarca: '' }] })}>
          Añadir otro ejemplar
        </button>
      </fieldset>

      <label className="campo">
        <span className="campo-etiqueta">Descripción</span>
        <textarea rows={3} value={form.descripcion} onChange={set('descripcion')} maxLength={4000} />
      </label>
      <label className="campo">
        <span className="campo-etiqueta">Notas</span>
        <input value={form.notas} onChange={set('notas')} maxLength={2000} />
      </label>
      <label className="casilla">
        <input type="checkbox" checked={form.es_replica} onChange={set('es_replica')} /> Es una réplica
      </label>
    </div>
  )
}

function descripcionDe(tipo) {
  return [tipo.valor && `Valor: ${tipo.valor}.`, tipo.composicion && `Composición: ${tipo.composicion}.`]
    .filter(Boolean).join(' ')
}

export default function Editor({ id }) {
  const { monedas, catalogos, conSesion, recargar } = useApp()
  const accion = useAccion()
  const existente = id ? monedas.find((m) => m.id === id) : null
  const [tipo, setTipo] = useState(null) // ficha de Numista
  const [aMano, setAMano] = useState(false)
  const [cara, setCara] = useState(null)
  const [otraCara, setOtraCara] = useState(null) // foto propia de la otra cara
  const [form, setForm] = useState(() => (existente ? desdeMoneda(existente) : formularioVacio()))
  const [guardando, setGuardando] = useState(false)

  useEffect(() => {
    if (existente) setForm(desdeMoneda(existente))
  }, [existente?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const alElegirTipo = (t) => {
    setTipo(t)
    setCara(t.anverso ? { tipo: 'anverso', url: t.anverso.imagen } : null)
    const grupo = catalogos.grupos.find((g) => g.id === t.propuesta?.grupo_id)
    setForm({
      ...formularioVacio(),
      titulo: t.titulo || '',
      descripcion: descripcionDe(t),
      categoria_id: grupo ? String(grupo.categoria_id) : '',
      grupo_id: grupo ? String(grupo.id) : '',
      unidades: [{ anio: t.anio_min && t.anio_min === t.anio_max ? t.anio_min : '', ceca: '', monarca: '' }],
      numista_id: t.numista_id,
      enlace: t.enlace,
    })
  }

  const listo = useMemo(() => form.titulo.trim() && form.grupo_id
    && (form.grupo_id !== 'nuevo' || form.nuevoGrupo.nombre.trim()), [form])

  if (!conSesion) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Hace falta entrar</h1>
        <p>Para añadir o editar monedas, entra con la contraseña.</p>
        <a className="boton" href="#/entrar">Entrar</a>
      </section>
    )
  }
  if (id && !existente) {
    return <section className="pagina pagina-vacia"><h1 className="cabeza">Esta moneda no está en la colección</h1></section>
  }

  const guardar = async (e) => {
    e.preventDefault()
    setGuardando(true)
    const resultado = await accion(async () => {
      let grupoId = Number(form.grupo_id)
      if (form.grupo_id === 'nuevo') {
        const g = await api('/grupos', { method: 'POST', body: {
          categoria_id: Number(form.categoria_id), nombre: form.nuevoGrupo.nombre,
          continente: form.nuevoGrupo.continente || null } })
        grupoId = g.id
        // El país ya existe aunque luego falle la moneda: que el formulario lo use al reintentar, sin duplicarlo
        setForm((f) => ({ ...f, grupo_id: String(g.id), nuevoGrupo: formularioVacio().nuevoGrupo }))
        if (form.nuevoGrupo.bandera) {
          await api(`/grupos/${g.id}/bandera`, { method: 'PUT', body: { datos_base64: form.nuevoGrupo.bandera.datos } })
        }
        await recargar()
      }
      const imagen = cara?.tipo === 'fichero' ? { datos_base64: cara.datos } : cara?.url ? { url: cara.url } : null
      // La otra cara: la foto subida o, si la principal es de Numista, la cara de Numista que no se eligió
      const opuesta = tipo?.[OPUESTA[cara?.tipo]]
      const imagen_otra = otraCara ? { datos_base64: otraCara.datos } : opuesta ? { url: opuesta.imagen } : null
      const cuerpo = {
        grupo_id: grupoId, titulo: form.titulo.trim(), descripcion: form.descripcion, notas: form.notas,
        es_replica: form.es_replica, numista_id: form.numista_id, enlace: form.enlace,
        unidades: form.unidades.map((u) => ({
          anio: u.anio === '' ? null : Number(u.anio), ceca: u.ceca || null, monarca: u.monarca.trim() || null })),
        imagen,
        imagen_otra,
      }
      return existente
        ? api(`/monedas/${existente.id}`, { method: 'PUT', body: cuerpo })
        : api('/monedas', { method: 'POST', body: cuerpo })
    }, existente ? 'Cambios guardados' : 'Moneda añadida')
    setGuardando(false)
    if (resultado) ir(`/moneda/${resultado.id}`)
  }

  const conDatos = existente || tipo || aMano
  return (
    <div className="pagina pagina-editor">
      <header className="cabecera-pagina">
        <p className="titulillo">{existente ? existente.pais.nombre : 'Nueva entrada'}</p>
        <h1 className="cabeza">{existente ? `Editar «${existente.titulo}»` : 'Añadir una moneda'}</h1>
      </header>
      <form onSubmit={guardar}>
        {!existente && (
          <Paso numero={1} titulo="La moneda en Numista">
            {tipo ? (
              <p className="elegido">
                <b>{tipo.titulo}</b>, {tipo.emisor}.{' '}
                <a href={tipo.enlace} target="_blank" rel="noopener noreferrer">Ver en Numista</a>.{' '}
                <button type="button" className="enlace-boton" onClick={() => { setTipo(null); setAMano(false) }}>Elegir otra</button>
              </p>
            ) : aMano ? (
              <p className="elegido">Sin Numista. <button type="button" className="enlace-boton" onClick={() => setAMano(false)}>Buscarla en Numista</button></p>
            ) : <BuscarNumista alElegir={alElegirTipo} alSaltar={() => setAMano(true)} />}
          </Paso>
        )}
        <Paso numero={existente ? 1 : 2} titulo={existente ? 'Foto' : 'La cara que se verá'} activo={Boolean(conDatos)}>
          {existente && !cara && (
            <p className="ayuda">
              {existente.imagen && <img className="foto-actual" src={urlImagen(existente.imagen, true)} alt="Foto actual" />}
              Se queda la foto actual salvo que elijas otra.
            </p>
          )}
          <ElegirCara tipo={tipo} cara={cara} setCara={setCara} />
          {tipo?.[OPUESTA[cara?.tipo]] ? (
            <p className="ayuda">La otra cara de Numista se guarda también, para verla al girar la moneda.</p>
          ) : <SubirOtraCara otraCara={otraCara} setOtraCara={setOtraCara} />}
          {existente?.imagen_otra && (
            <div className="otra-cara">
              <img className="foto-actual" src={urlImagen(existente.imagen_otra, true)} alt="Otra cara guardada" />
              <button type="button" className="enlace-boton"
                onClick={() => accion(() => api(`/monedas/${existente.id}/intercambiar-caras`, { method: 'POST' }), 'Caras intercambiadas')}>
                Poner esta cara como principal
              </button>
              <button type="button" className="enlace-boton"
                onClick={() => accion(() => api(`/monedas/${existente.id}/imagen-otra`, { method: 'DELETE' }), 'Otra cara quitada')}>
                Quitar la otra cara
              </button>
            </div>
          )}
          {existente?.numista_id && !tipo && (
            <button type="button" className="enlace-boton"
              onClick={async () => { try { setTipo(await api(`/numista/tipo?ref=${existente.numista_id}`)) } catch (err) { /* el aviso lo da la API */ } }}>
              Ver las caras en Numista
            </button>
          )}
        </Paso>
        <Paso numero={existente ? 2 : 3} titulo="Datos" activo={Boolean(conDatos)}>
          <Datos form={form} setForm={setForm} catalogos={catalogos} />
          <div className="acciones">
            <button type="submit" className="boton" disabled={!listo || guardando}>
              {guardando ? 'Guardando…' : existente ? 'Guardar cambios' : 'Añadir a la colección'}
            </button>
            <a className="enlace-discreto" href={existente ? `#/moneda/${existente.id}` : '#/coleccion'}>Cancelar</a>
          </div>
        </Paso>
      </form>
    </div>
  )
}
