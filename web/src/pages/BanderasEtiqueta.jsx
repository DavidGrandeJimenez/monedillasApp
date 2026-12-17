import { useState } from 'react'
import { api, leerFichero, useApp } from '../api'
import { normalizar, plural } from '../datos'
import { urlBanderaEtiqueta, useBanderasEtiqueta } from './Etiquetas'

// Catálogo de banderas de las etiquetas impresas (no son las de la enciclopedia). Se buscan por nombre: el que
// pone cada grupo en «Bandera en las etiquetas» o, si no pone nada, su texto sin tildes.

function Tarjeta({ bandera, conSesion, recargar, avisar }) {
  const [nombre, setNombre] = useState(null) // null: sin editar

  const renombrar = async (e) => {
    e.preventDefault()
    try {
      await api(`/etiquetas/banderas/${encodeURIComponent(bandera.nombre)}`, { method: 'PUT', body: { nombre } })
      setNombre(null)
      await recargar()
    } catch (error) {
      avisar(error.message, true)
    }
  }

  const borrar = async () => {
    const usos = bandera.grupos ? ` La usan ${plural(bandera.grupos, 'grupo', 'grupos')}.` : ''
    if (!window.confirm(`¿Quitar la bandera «${bandera.nombre}» del catálogo?${usos}`)) return
    try {
      await api(`/etiquetas/banderas/${encodeURIComponent(bandera.nombre)}`, { method: 'DELETE' })
      await recargar()
    } catch (error) {
      avisar(error.message, true)
    }
  }

  return (
    <figure className="bandera-etiqueta">
      <div className={`bandera-etiqueta-caja${bandera.escudo ? ' bandera-etiqueta-escudo' : ''}`}>
        <img src={urlBanderaEtiqueta(bandera.imagen)} alt="" loading="lazy" />
      </div>
      <figcaption>
        {nombre === null ? (
          <>
            <span className="bandera-etiqueta-nombre">{bandera.nombre}</span>
            <span className="bandera-etiqueta-datos">
              {[bandera.escudo && 'escudo', bandera.grupos && plural(bandera.grupos, 'grupo', 'grupos')].filter(Boolean).join(' · ')}
            </span>
            {conSesion && (
              <span className="bandera-etiqueta-acciones">
                <button type="button" className="enlace-boton" onClick={() => setNombre(bandera.nombre)}>Renombrar</button>
                <button type="button" className="enlace-boton enlace-discreto" onClick={borrar}>Quitar</button>
              </span>
            )}
          </>
        ) : (
          <form onSubmit={renombrar} className="bandera-etiqueta-renombrar">
            <input value={nombre} onChange={(e) => setNombre(e.target.value)} required maxLength={60} autoFocus
              aria-label={`Nuevo nombre de ${bandera.nombre}`} />
            <button type="submit" className="enlace-boton">Guardar</button>
            <button type="button" className="enlace-boton enlace-discreto" onClick={() => setNombre(null)}>Cancelar</button>
          </form>
        )}
      </figcaption>
    </figure>
  )
}

export default function BanderasEtiqueta() {
  const { conSesion, avisar } = useApp()
  const [banderas, recargar] = useBanderasEtiqueta()
  const [reemplazar, setReemplazar] = useState(false)
  const [subiendo, setSubiendo] = useState(null) // "3 de 117"
  const [filtro, setFiltro] = useState('')

  // Cada fichero se llama como su bandera: «uk.png» → «uk». Uno a uno, para no mandar todo de golpe a la Pi.
  const subir = async (e) => {
    // Los que empiezan por _ no son banderas (_catalogo.png, el índice de la carpeta del PC)
    const ficheros = [...e.target.files].filter((f) => !f.name.startsWith('_'))
    e.target.value = ''
    let nuevas = 0
    const repetidas = []
    const fallidas = []
    for (const [i, fichero] of ficheros.entries()) {
      setSubiendo(`${i + 1} de ${ficheros.length}`)
      try {
        await api('/etiquetas/banderas', {
          method: 'POST', body: { nombre: fichero.name, datos_base64: await leerFichero(fichero), reemplazar },
        })
        nuevas += 1
      } catch (error) {
        if (error.estado === 409 && error.message.startsWith('Ya hay')) repetidas.push(fichero.name)
        else fallidas.push(`${fichero.name} (${error.message})`)
      }
    }
    setSubiendo(null)
    await recargar()
    avisar(`${plural(nuevas, 'bandera subida', 'banderas subidas')}${repetidas.length
      ? `; ${plural(repetidas.length, 'ya existía', 'ya existían')} y no se ha${repetidas.length > 1 ? 'n' : ''} tocado` : ''}`)
    if (fallidas.length) avisar(`No se han podido subir: ${fallidas.join(', ')}`, true)
  }

  const lista = Object.values(banderas || {}).filter((b) => b.nombre.includes(normalizar(filtro)))

  return (
    <div className="pagina pagina-banderas-etiqueta">
      <header className="cabecera-pagina">
        <p className="titulillo"><a href="#/etiquetas">Etiquetas</a></p>
        <h1 className="cabeza">Banderas de etiqueta</h1>
        <p className="resumen">
          {banderas ? plural(Object.keys(banderas).length, 'bandera', 'banderas') : 'Cargando…'}. Una etiqueta usa la
          que nombra su grupo en «Bandera en las etiquetas» o, si no, la que se llama como su país sin tildes. Los
          escudos (PNG con fondo transparente) van centrados y sin marco.
        </p>
        <div className="controles">
          <label className="campo campo-linea">
            <span className="campo-etiqueta">Buscar</span>
            <input value={filtro} onChange={(e) => setFiltro(e.target.value)} />
          </label>
          {conSesion && (
            <>
              <label className="boton">
                {subiendo ? `Subiendo ${subiendo}…` : 'Subir banderas'}
                <input type="file" accept="image/*" multiple onChange={subir} disabled={Boolean(subiendo)} hidden />
              </label>
              <label className="casilla">
                <input type="checkbox" checked={reemplazar} onChange={(e) => setReemplazar(e.target.checked)} />
                Sustituir las que ya existan
              </label>
            </>
          )}
        </div>
        {conSesion && <p className="etiquetas-nota">Cada fichero toma su nombre: «uk.png» será la bandera «uk». Puedes elegir muchos a la vez.</p>}
      </header>
      <div className="banderas-etiqueta">
        {lista.map((b) => <Tarjeta key={b.nombre} bandera={b} conSesion={conSesion} recargar={recargar} avisar={avisar} />)}
      </div>
    </div>
  )
}
