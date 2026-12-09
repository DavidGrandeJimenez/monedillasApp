import { useMemo, useState } from 'react'
import { useApp } from '../api'
import { normalizar, plural } from '../datos'
import Moneda3D from '../components/Moneda3D'

// El color de la piel de cada tomo; los que no estén aquí, verde
const TAPAS = { espana: 'roja', 'pasadas y muertas': 'gris', 'euro conmemorativas': 'azul' }

const azar = (lista) => lista[Math.floor(Math.random() * lista.length)]

export default function Portada() {
  const { monedas, catalogos } = useApp()
  const conFoto = useMemo(() => monedas.filter((m) => m.imagen), [monedas])
  const [elegida, setElegida] = useState(() => azar(conFoto))

  const ejemplares = monedas.reduce((n, m) => n + m.unidades.length, 0)
  const paises = new Set(monedas.map((m) => m.pais.id)).size
  const continentes = new Set(monedas.map((m) => m.pais.continente).filter(Boolean)).size
  const { min, max } = catalogos.anios
  const tomos = catalogos.categorias.filter((c) => c.monedas > 0)

  return (
    <div className="pagina pagina-portada">
      <section className="frontispicio">
        <div className="frontispicio-texto">
          <h1 className="portada-titulo">Monedillas</h1>
          <p className="portada-subtitulo">Enciclopedia de una colección de monedas</p>
          <div className="filete" aria-hidden="true" />
          <p className="portada-resumen">
            {plural(monedas.length, 'moneda', 'monedas')} y {plural(ejemplares, 'ejemplar', 'ejemplares')} de{' '}
            {plural(paises, 'país', 'países')} y {plural(continentes, 'continente', 'continentes')},
            acuñados entre {min} y {max}.
          </p>
          <p className="portada-acciones">
            <a className="boton" href="#/coleccion">Abrir la colección</a>
            <a className="enlace-discreto" href="#/paises">Índice de países</a>
          </p>
        </div>

        {elegida && (
          <figure className="frontispicio-moneda">
            <Moneda3D moneda={elegida} diametro={300} girar />
            <figcaption>
              <span className="lamina-fig">Al azar.</span>{' '}
              <a href={`#/moneda/${elegida.id}`}>{elegida.titulo}</a>, {elegida.pais.nombre}.{' '}
              <button type="button" className="enlace-boton" onClick={() => setElegida(azar(conFoto))}>
                Otra moneda
              </button>
            </figcaption>
          </figure>
        )}
      </section>

      <section className="estante" aria-labelledby="titulo-tomos">
        <h2 id="titulo-tomos" className="estante-titulo">Los tomos</h2>
        <div className="estante-balda">
          {tomos.map((c, i) => (
            <a key={c.id} className={`tomo tomo-${i % 4} tapa-${TAPAS[normalizar(c.nombre)] || 'verde'}`} href={`#/coleccion?categoria=${c.id}`}>
              <span className="tomo-lomo">
                <span className="tomo-numero">{['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII'][i] || i + 1}</span>
                <span className="tomo-nombre"
                  style={{ '--letras': Math.max(...c.nombre.split(/\s+/).map((p) => p.length)) }}>{c.nombre}</span>
                <span className="tomo-cuenta">{plural(c.monedas, 'moneda', 'monedas')}</span>
              </span>
            </a>
          ))}
        </div>
      </section>

      <section className="cajon-seccion" aria-labelledby="titulo-cajon">
        <h2 id="titulo-cajon" className="estante-titulo">En el mismo mueble</h2>
        <a className="cajon" href="#/biblioteca">
          <span className="cajon-portaetiquetas">
            <span className="cajon-etiqueta">Biblioteca</span>
          </span>
          <span className="cajon-tirador" aria-hidden="true" />
          <span className="cajon-texto">Películas, series, videojuegos y libros</span>
        </a>
      </section>
    </div>
  )
}
