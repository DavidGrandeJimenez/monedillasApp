import { useEffect, useId, useRef, useState } from 'react'
import { urlImagen } from '../api'
import { listaAnios, nombreCeca } from '../datos'

// Una moneda como objeto: la foto, canto de verdad (capas apiladas con estrías) y detrás la foto de la otra
// cara o, si no la hay, un reverso grabado en relieve con el país, los años y el monarca o la ceca. Se gira arrastrando; al pulsar (o con
// Intro) se le da la vuelta; con las flechas se inclina.

const PLATA = [168, 162, 150]

/** Color medio del metal: los píxeles del anillo interior de la foto que no son fondo blanco. */
function medirMetal(img) {
  try {
    const lado = 40
    const lienzo = document.createElement('canvas')
    lienzo.width = lado
    lienzo.height = lado
    const ctx = lienzo.getContext('2d', { willReadFrequently: true })
    ctx.drawImage(img, 0, 0, lado, lado)
    const { data } = ctx.getImageData(0, 0, lado, lado)
    let [r, g, b, n] = [0, 0, 0, 0]
    for (let y = 0; y < lado; y += 1) {
      for (let x = 0; x < lado; x += 1) {
        const d = Math.hypot(x - lado / 2, y - lado / 2) / (lado / 2)
        const i = (y * lado + x) * 4
        const claro = data[i] + data[i + 1] + data[i + 2]
        if (d > 0.2 && d < 0.8 && data[i + 3] > 200 && claro < 690 && claro > 60) {
          r += data[i]
          g += data[i + 1]
          b += data[i + 2]
          n += 1
        }
      }
    }
    return n > 20 ? [r / n, g / n, b / n].map(Math.round) : PLATA
  } catch {
    return PLATA
  }
}

const mezclar = (c, destino, t) => c.map((v, i) => Math.round(v + (destino[i] - v) * t))
const rgb = (c) => `rgb(${c.join(' ')})`

function rangoAnios(unidades) {
  const anios = unidades.map((u) => u.anio).filter(Boolean).sort((a, b) => a - b)
  if (!anios.length) return '¿?'
  if (anios.length > 2) return `${anios[0]}–${anios.at(-1)}`
  return anios.join(' · ')
}

function Reverso({ moneda, metal }) {
  const id = useId().replace(/:/g, '')
  const u = moneda.unidades
  const monarca = [...new Set(u.map((x) => x.monarca).filter(Boolean))].join(' / ')
  const ceca = [...new Set(u.map((x) => nombreCeca(x.ceca_nombre, x.ceca)).filter(Boolean))].join(' / ')
  const abajo = monarca || ceca || moneda.categoria.nombre
  const claro = rgb(mezclar(metal, [255, 250, 235], 0.45))
  const medio = rgb(metal)
  const oscuro = rgb(mezclar(metal, [20, 14, 8], 0.55))
  return (
    <svg viewBox="0 0 200 200" className="reverso-svg" aria-hidden="true">
      <defs>
        <radialGradient id={`brillo-${id}`} cx="38%" cy="32%" r="75%">
          <stop offset="0" stopColor={claro} />
          <stop offset="0.6" stopColor={medio} />
          <stop offset="1" stopColor={oscuro} />
        </radialGradient>
        <filter id={`relieve-${id}`} x="-10%" y="-10%" width="120%" height="120%">
          <feDropShadow dx="-0.7" dy="-0.7" stdDeviation="0.2" floodColor="#fffdf4" floodOpacity="0.75" />
          <feDropShadow dx="0.8" dy="0.9" stdDeviation="0.3" floodColor="#140c05" floodOpacity="0.55" />
        </filter>
        <path id={`arriba-${id}`} d="M 26 100 A 74 74 0 0 1 174 100" />
        <path id={`abajo-${id}`} d="M 20 100 A 80 80 0 0 0 180 100" />
      </defs>
      <circle cx="100" cy="100" r="99" fill={`url(#brillo-${id})`} />
      <g filter={`url(#relieve-${id})`} fill={rgb(mezclar(metal, [40, 28, 16], 0.35))}>
        <circle cx="100" cy="100" r="93" fill="none" stroke={oscuro} strokeWidth="1.4" strokeDasharray="1.2 2.6" />
        <circle cx="100" cy="100" r="64" fill="none" stroke={oscuro} strokeWidth="0.8" />
        <text className="reverso-leyenda">
          <textPath href={`#arriba-${id}`} startOffset="50%" textAnchor="middle">{moneda.pais.nombre}</textPath>
        </text>
        <text className="reverso-leyenda reverso-leyenda-abajo">
          <textPath href={`#abajo-${id}`} startOffset="50%" textAnchor="middle">{abajo}</textPath>
        </text>
        <text x="100" y="108" textAnchor="middle" className="reverso-anio">{rangoAnios(u)}</text>
        <text x="100" y="132" textAnchor="middle" className="reverso-fig">Fig. {moneda.id}</text>
        <path d="M 72 82 L 128 82" stroke={oscuro} strokeWidth="0.6" />
      </g>
    </svg>
  )
}

export default function Moneda3D({ moneda, diametro = 320, girar = false }) {
  const [giro, setGiro] = useState({ x: -8, y: 0 })
  const [libre, setLibre] = useState(false) // true mientras se arrastra: sin transición
  const [metal, setMetal] = useState(PLATA)
  const arrastre = useRef(null)
  const grosor = Math.max(6, Math.round(diametro / 22))

  useEffect(() => {
    setGiro({ x: -8, y: 0 })
  }, [moneda.id])

  const alPulsar = (e) => {
    arrastre.current = { x0: e.clientX, y0: e.clientY, giro, movido: false }
    e.currentTarget.setPointerCapture(e.pointerId)
  }
  const alMover = (e) => {
    const a = arrastre.current
    if (!a) return
    const dx = e.clientX - a.x0
    const dy = e.clientY - a.y0
    if (!a.movido && Math.hypot(dx, dy) < 5) return
    a.movido = true
    setLibre(true)
    setGiro({ y: a.giro.y + dx * 0.6, x: Math.max(-40, Math.min(40, a.giro.x - dy * 0.4)) })
  }
  const alSoltar = () => {
    const a = arrastre.current
    arrastre.current = null
    setLibre(false)
    if (!a) return
    if (!a.movido) {
      setGiro((g) => ({ x: -8, y: Math.round(g.y / 180) * 180 + 180 })) // pulsar = dar la vuelta
    } else {
      setGiro((g) => ({ x: -8, y: Math.round(g.y / 180) * 180 })) // se asienta en una cara
    }
  }
  const alTeclear = (e) => {
    const pasos = { ArrowLeft: [0, -20], ArrowRight: [0, 20], ArrowUp: [12, 0], ArrowDown: [-12, 0] }
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      setGiro((g) => ({ x: -8, y: Math.round(g.y / 180) * 180 + 180 }))
    } else if (pasos[e.key]) {
      e.preventDefault()
      const [px, py] = pasos[e.key]
      setGiro((g) => ({ x: Math.max(-40, Math.min(40, g.x + px)), y: g.y + py }))
    }
  }

  const imagen = urlImagen(moneda.imagen)
  const otra = urlImagen(moneda.imagen_otra)
  const capas = Array.from({ length: grosor }, (_, i) => i)
  return (
    <div
      className={`moneda3d${girar ? ' moneda3d-girando' : ''}`}
      style={{ '--d': `${diametro}px`, '--metal': rgb(metal), '--metal-oscuro': rgb(mezclar(metal, [20, 14, 8], 0.5)),
        '--metal-claro': rgb(mezclar(metal, [255, 250, 235], 0.4)), '--brillo': `${50 + Math.sin((giro.y * Math.PI) / 180) * 40}%` }}
    >
      <div
        className="moneda3d-escena"
        role="button"
        tabIndex={0}
        aria-label={`${moneda.titulo}. Pulsa para darle la vuelta; arrastra o usa las flechas para girarla.`}
        onPointerDown={alPulsar}
        onPointerMove={alMover}
        onPointerUp={alSoltar}
        onPointerCancel={alSoltar}
        onKeyDown={alTeclear}
      >
        <div className="moneda3d-giro">
          <div
            className={`moneda3d-cuerpo${libre ? ' moneda3d-libre' : ''}`}
            style={{ transform: `rotateX(${giro.x}deg) rotateY(${giro.y}deg)` }}
          >
            <div className="moneda3d-cara moneda3d-anverso moneda3d-foto" style={{ transform: `translateZ(${grosor / 2}px)` }}>
              {imagen ? (
                <img
                  src={imagen}
                  alt=""
                  draggable="false"
                  crossOrigin="anonymous"
                  onLoad={(e) => setMetal(medirMetal(e.currentTarget))}
                />
              ) : <span className="moneda3d-sinfoto">Sin foto</span>}
            </div>
            {capas.map((i) => (
              <div key={i} className="moneda3d-canto" style={{ transform: `translateZ(${grosor / 2 - i - 0.5}px)` }} />
            ))}
            <div
              className={`moneda3d-cara moneda3d-reverso${otra ? ' moneda3d-foto' : ''}`}
              style={{ transform: `translateZ(${-grosor / 2}px) rotateY(180deg)` }}
            >
              {otra ? <img src={otra} alt="" draggable="false" loading="lazy" /> : <Reverso moneda={moneda} metal={metal} />}
            </div>
          </div>
        </div>
      </div>
      <p className="moneda3d-pista" aria-hidden="true">{listaAnios(moneda.unidades)}</p>
    </div>
  )
}
