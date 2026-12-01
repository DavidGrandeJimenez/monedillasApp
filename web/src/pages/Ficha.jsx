import { useMemo, useState } from 'react'
import { api, useAccion, useApp } from '../api'
import { filtrar, filtrosDesde, nombreCeca, ordenarParaVista, plural, romano, siglo } from '../datos'
import { ir } from '../App'
import Moneda3D from '../components/Moneda3D'
import { Bandera } from '../components/Lamina'

export default function Ficha({ id, busqueda }) {
  const { monedas, conSesion } = useApp()
  const accion = useAccion()
  const [confirmando, setConfirmando] = useState(false)

  // Anterior y siguiente dentro de la misma lista desde la que se llegó (con sus filtros y orden)
  const lista = useMemo(() => {
    const f = filtrosDesde(busqueda)
    return ordenarParaVista(filtrar(monedas, f), f)
  }, [monedas, busqueda])
  const posicion = lista.findIndex((m) => m.id === id)
  const moneda = monedas.find((m) => m.id === id)
  const sufijo = busqueda ? `?${busqueda}` : ''

  if (!moneda) {
    return (
      <section className="pagina pagina-vacia">
        <h1 className="cabeza">Esta moneda no está en la colección</h1>
        <p><a href="#/coleccion">Volver a la colección</a></p>
      </section>
    )
  }

  const anterior = posicion > 0 ? lista[posicion - 1] : null
  const siguiente = posicion >= 0 && posicion < lista.length - 1 ? lista[posicion + 1] : null
  const n = moneda.unidades.length
  const siglos = [...new Set(moneda.unidades.map((u) => siglo(u.anio)).filter(Boolean))]
  const conCeca = moneda.unidades.some((u) => u.ceca)
  const conMonarca = moneda.unidades.some((u) => u.monarca)

  const borrar = async () => {
    const hecho = await accion(() => api(`/monedas/${id}`, { method: 'DELETE' }), 'Moneda borrada')
    if (hecho !== undefined) ir(`/coleccion${sufijo}`)
  }

  return (
    <article className="pagina pagina-ficha">
      <header className="cabecera-pagina">
        <p className="titulillo">
          <a href={`#/coleccion?pais=${moneda.pais.id}`}>{moneda.pais.nombre}</a>
          {' — '}
          <a href={`#/coleccion?categoria=${moneda.categoria.id}`}>{moneda.categoria.nombre}</a>
        </p>
      </header>

      <div className="ficha">
        <div className="ficha-moneda">
          <Moneda3D moneda={moneda} diametro={340} />
          <p className="ficha-pista">
            Arrastra para girarla. Pulsa para ver {moneda.imagen_otra ? 'la otra cara' : 'el reverso grabado con sus datos'}.
          </p>
        </div>

        <div className="ficha-texto">
          <h1 className="cabeza ficha-titulo">{moneda.titulo}</h1>
          <p className="ficha-def">
            <span className="ficha-fig">Fig. {moneda.id}.</span>{' '}
            Moneda de <a href={`#/coleccion?pais=${moneda.pais.id}`}>{moneda.pais.nombre}</a>
            {moneda.grupo.nombre !== moneda.pais.nombre && <> ({moneda.grupo.nombre})</>}
            {moneda.pais.continente && <>, en {moneda.pais.continente}</>}
            {siglos.length > 0 && <>, del siglo {siglos.map(romano).join(' y ')}</>}.
            {' '}En la colección hay {plural(n, 'ejemplar', 'ejemplares')}.
            {moneda.es_replica && ' Es una réplica.'}
          </p>

          {moneda.descripcion && <p className="ficha-descripcion">{moneda.descripcion}</p>}

          <table className="tabla tabla-ejemplares">
            <caption>Ejemplares</caption>
            <thead>
              <tr>
                <th scope="col">Año</th>
                {conCeca && <th scope="col">Ceca</th>}
                {conMonarca && <th scope="col">Monarca</th>}
              </tr>
            </thead>
            <tbody>
              {moneda.unidades.map((u) => (
                <tr key={u.id}>
                  <td className="num">{u.anio ?? '¿?'}</td>
                  {conCeca && <td>{u.ceca ? nombreCeca(u.ceca_nombre, u.ceca) : 'Sin marca'}</td>}
                  {conMonarca && <td>{u.monarca || 'Sin monarca'}</td>}
                </tr>
              ))}
            </tbody>
          </table>

          {moneda.notas && <p className="ficha-notas"><i>Nota.</i> {moneda.notas}</p>}

          <p className="ficha-grupo">
            <Bandera nombre={moneda.grupo.bandera} tamano="pequena" />
            <a href={`#/coleccion?pais=${moneda.pais.id}`}>
              Todas las monedas de {moneda.pais.nombre}
            </a>
          </p>
          {moneda.enlace && (
            <p className="ficha-numista">
              <a href={moneda.enlace} target="_blank" rel="noopener noreferrer">
                Ficha en Numista{moneda.numista_id ? ` (n.º ${moneda.numista_id})` : ''}
              </a>
            </p>
          )}

          {conSesion && (
            <div className="acciones">
              <button type="button" className="boton" onClick={() => ir(`/editar/${id}`)}>Editar</button>
              {confirmando ? (
                <>
                  <button type="button" className="boton boton-peligro" onClick={borrar}>Sí, borrar la moneda</button>
                  <button type="button" className="enlace-boton" onClick={() => setConfirmando(false)}>Cancelar</button>
                </>
              ) : (
                <button type="button" className="enlace-boton" onClick={() => setConfirmando(true)}>Borrar…</button>
              )}
            </div>
          )}
        </div>
      </div>

      <nav className="pasar-pagina" aria-label="Otras entradas">
        {anterior ? (
          <a href={`#/moneda/${anterior.id}${sufijo}`} className="pasar-anterior">
            <span className="pasar-etiqueta">Entrada anterior</span>
            <span className="pasar-titulo">{anterior.titulo}</span>
          </a>
        ) : <span />}
        <a href={`#/coleccion${sufijo}`} className="pasar-volver">Volver a la lista</a>
        {siguiente ? (
          <a href={`#/moneda/${siguiente.id}${sufijo}`} className="pasar-siguiente">
            <span className="pasar-etiqueta">Entrada siguiente</span>
            <span className="pasar-titulo">{siguiente.titulo}</span>
          </a>
        ) : <span />}
      </nav>
    </article>
  )
}
