import { useMemo, useState } from 'react'
import { useApp } from '../api'
import { monarcaDe, nombreCeca, normalizar, romano, siglo } from '../datos'
import { Barras, Columnas } from '../components/Graficas'
import Lamina from '../components/Lamina'

// Las cuentas salen de la colección ya cargada, para poder contar ejemplares o monedas al momento.

function contar(monedas, clave, medida) {
  const cuentas = new Map()
  for (const m of monedas) {
    const vistos = new Set()
    for (const u of m.unidades) {
      const k = clave(m, u)
      if (k == null) continue
      if (medida === 'monedas' && vistos.has(k)) continue
      vistos.add(k)
      cuentas.set(k, (cuentas.get(k) || 0) + 1)
    }
  }
  return cuentas
}

const ranking = (cuentas, nombre = (k) => k, enlace = () => undefined) =>
  [...cuentas].map(([clave, valor]) => ({ clave, valor, nombre: nombre(clave), enlace: enlace(clave) }))
    .sort((a, b) => b.valor - a.valor || normalizar(String(a.nombre)).localeCompare(normalizar(String(b.nombre))))

export default function Estadisticas() {
  const { monedas, catalogos } = useApp()
  const [medida, setMedida] = useState('ejemplares')
  const etiqueta = medida === 'ejemplares' ? 'Ejemplares' : 'Monedas'

  const datos = useMemo(() => {
    const paisId = Object.fromEntries(catalogos.paises.map((p) => [p.nombre, p.id]))
    const catId = Object.fromEntries(catalogos.categorias.map((c) => [c.nombre, c.id]))
    const q = encodeURIComponent
    const letraCeca = Object.fromEntries(catalogos.cecas.map((c) => [c.nombre, c.letra]))
    const decadas = contar(monedas, (_, u) => (u.anio ? Math.floor(u.anio / 10) * 10 : null), medida)
    const [d0, d1] = [Math.min(...decadas.keys()), Math.max(...decadas.keys())]
    const filasDecadas = []
    for (let d = d0; d <= d1; d += 10) {
      filasDecadas.push({ clave: d, nombre: String(d), valor: decadas.get(d) || 0,
        enlace: `#/coleccion?desde=${d}&hasta=${d + 9}&orden=anio&vista=laminas` })
    }
    const siglos = contar(monedas, (_, u) => siglo(u.anio), medida)
    return {
      continentes: ranking(contar(monedas, (m) => m.pais.continente, medida), undefined,
        (k) => `#/coleccion?continente=${q(k)}`),
      siglos: [...siglos].sort((a, b) => a[0] - b[0]).map(([s, valor]) => ({
        clave: s, valor, nombre: `Siglo ${romano(s)}`, enlace: `#/coleccion?siglo=${s}&orden=anio&vista=laminas` })),
      decadas: filasDecadas,
      paises: ranking(contar(monedas, (m) => m.pais.nombre, medida), undefined, (k) => `#/coleccion?pais=${paisId[k]}`),
      categorias: ranking(contar(monedas, (m) => m.categoria.nombre, medida), undefined,
        (k) => `#/coleccion?categoria=${catId[k]}`),
      monarcas: ranking(contar(monedas, (m, u) => (u.monarca ? monarcaDe(u, m) : null), medida), undefined,
        (k) => `#/coleccion?monarca=${q(k)}&orden=anio&vista=laminas`),
      cecas: ranking(contar(monedas, (_, u) => u.ceca_nombre, medida), (k) => nombreCeca(k, letraCeca[k]),
        (k) => `#/coleccion?ceca=${q(k)}&orden=anio&vista=laminas`),
    }
  }, [monedas, catalogos, medida])

  const ejemplares = monedas.reduce((n, m) => n + m.unidades.length, 0)
  const conAnio = monedas.filter((m) => m.anio_min)
  const antigua = conAnio.reduce((a, m) => (m.anio_min < a.anio_min ? m : a), conAnio[0])
  const reciente = conAnio.reduce((a, m) => (m.anio_max > a.anio_max ? m : a), conAnio[0])
  const varias = monedas.filter((m) => m.unidades.length > 1).length
  const cifras = [
    [monedas.length, 'monedas distintas'],
    [ejemplares, 'ejemplares en total'],
    [new Set(monedas.map((m) => m.pais.id)).size, 'países'],
    [datos.continentes.length, 'continentes'],
  ]

  return (
    <div className="pagina pagina-apendice">
      <header className="cabecera-pagina">
        <p className="titulillo">Estadísticas</p>
        <h1 className="cabeza">Apéndice estadístico</h1>
      </header>

      <section className="cifras" aria-label="Cifras de la colección">
        {cifras.map(([n, texto]) => (
          <p key={texto} className="cifra"><span className="cifra-num">{n.toLocaleString('es-ES')}</span> {texto}</p>
        ))}
      </section>
      <p className="apendice-prosa">
        De ellas, {varias.toLocaleString('es-ES')} se repiten con ejemplares de años distintos. La más antigua es
        de {antigua?.anio_min} y la más reciente de {reciente?.anio_max}.
      </p>
      <div className="extremos">
        {antigua && <Lamina moneda={antigua} conPais />}
        {reciente && <Lamina moneda={reciente} conPais />}
      </div>

      <div className="selector apendice-medida" role="group" aria-label="Qué se cuenta">
        {[['ejemplares', 'Contar ejemplares'], ['monedas', 'Contar monedas distintas']].map(([v, t]) => (
          <button key={v} type="button" aria-pressed={medida === v} onClick={() => setMedida(v)}>{t}</button>
        ))}
      </div>

      <div className="graficas">
        <Barras titulo={`${etiqueta} por continente`} filas={datos.continentes} medida={etiqueta} />
        <Barras titulo={`${etiqueta} por siglo`} filas={datos.siglos} medida={etiqueta} />
        <Columnas titulo={`${etiqueta} por década`} filas={datos.decadas} medida={etiqueta} />
        <Barras titulo={`${etiqueta} por país`} filas={datos.paises} medida={etiqueta} limite={15} />
        <Barras titulo={`${etiqueta} por categoría`} filas={datos.categorias} medida={etiqueta} />
        <Barras titulo={`${etiqueta} por monarca`} filas={datos.monarcas} medida={etiqueta} limite={12} enTabla />
        <Barras titulo={`${etiqueta} por ceca`} filas={datos.cecas} medida={etiqueta} />
      </div>
    </div>
  )
}
