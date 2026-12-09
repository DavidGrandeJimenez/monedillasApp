import { useState } from 'react'
import { api, useApp } from '../api'
import { ir } from '../App'

/** Con «biblioteca», los textos y la vuelta son los de la Biblioteca: la sesión es la misma para las dos. */
export default function Entrar({ biblioteca = false }) {
  const { conSesion, entrar, salir, avisar } = useApp()
  const [contrasena, setContrasena] = useState('')
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)

  if (conSesion) {
    return (
      <section className="pagina pagina-estrecha">
        <h1 className="cabeza">Sesión abierta</h1>
        <p>Puedes añadir, editar y borrar {biblioteca ? 'fichas de la Biblioteca y monedas' : 'monedas y fichas de la Biblioteca'} desde este navegador durante 30 días.</p>
        <p className="acciones">
          {biblioteca
            ? <a className="boton" href="#/biblioteca/anadir">Añadir una ficha</a>
            : <a className="boton" href="#/anadir">Añadir una moneda</a>}
          <button type="button" className="enlace-boton" onClick={() => { salir(); avisar('Sesión cerrada') }}>Cerrar la sesión</button>
        </p>
      </section>
    )
  }

  const enviar = async (e) => {
    e.preventDefault()
    setOcupado(true)
    setError('')
    try {
      const { token } = await api('/sesion', { method: 'POST', body: { contrasena } })
      entrar(token)
      avisar('Sesión abierta')
      ir(biblioteca ? '/biblioteca/anadir' : '/anadir')
    } catch (err) {
      setError(err.message)
    } finally {
      setOcupado(false)
    }
  }

  return (
    <section className="pagina pagina-estrecha">
      <h1 className="cabeza">Entrar</h1>
      <p>
        {biblioteca ? 'La Biblioteca' : 'La enciclopedia'} la puede leer cualquiera. Para añadir, editar o borrar{' '}
        {biblioteca ? 'fichas' : 'monedas'} hace falta la contraseña.
      </p>
      <form onSubmit={enviar} className="formulario-entrar">
        <label className="campo">
          <span className="campo-etiqueta">Contraseña</span>
          <input type="password" autoComplete="current-password" value={contrasena}
            onChange={(e) => setContrasena(e.target.value)} required autoFocus />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="submit" className="boton" disabled={ocupado || !contrasena}>{ocupado ? 'Comprobando…' : 'Entrar'}</button>
      </form>
    </section>
  )
}
