# Publicar Monedillas en la Raspberry Pi y Cloudflare Pages

Igual que meine-finanzen, pero **sin Cloudflare Access**: la enciclopedia la puede leer cualquiera y para cambiar
algo hace falta la contraseña. La API de la Pi se publica con Tailscale Funnel en el **puerto 10000** (el 443 y el
8443 ya los usan mein-planning y meine-finanzen; Funnel solo admite esos tres).

```
Navegador ──► monedillas.pages.dev            (Cloudflare Pages: la web)
                │
                └─ /api/...  la función de Pages añade la API_KEY y reenvía la sesión (si has entrado)
                                   │
                                   ▼
               https://raspberry.tailXXXX.ts.net:10000   (Tailscale Funnel, HTTPS)
                                   │
                                   ▼
               Raspberry Pi 127.0.0.1:8002   API: exige la API_KEY; para escribir, además, la sesión
                                             que se obtiene con la contraseña. La clave de Numista vive aquí.
```

---

## 0. Qué vas a apuntar por el camino

| Valor | De dónde sale | Dónde va |
|---|---|---|
| `API_KEY` | La generas tú (paso 2) | `.env` de la Pi **y** secreto de Pages |
| `ADMIN_PASSWORD_HASH`, `TOKEN_SECRET` | `venv/bin/python -m api.acceso` (paso 2) | `.env` de la Pi |
| `NUMISTA_API_KEY` | Tu cuenta de la API de Numista | `.env` de la Pi (solo ahí) |
| `API_ORIGIN` | `https://raspberry.tailXXXX.ts.net:10000` (paso 6) | Variable de Pages |
| `DOMINIO_WEB` | `monedillas.pages.dev` (la que te dé Pages, paso 7) | Variable de Pages |

---

## 1. Instalar en la Pi

```bash
cd ~/projects
git clone git@github.com:DavidGrandeJimenez/monedillasApp.git monedillas
cd monedillas
python3 -m venv venv
venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
chmod 600 .env

```

## 2. Rellenar el `.env`

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"   # esta es tu API_KEY
venv/bin/python -m api.acceso                                   # pide la contraseña de edición dos veces
nano .env
```

- `API_KEY=` la primera línea que has generado.
- `ADMIN_PASSWORD_HASH=` y `TOKEN_SECRET=`: copia las dos líneas que imprime `api.acceso` tal cual.
- `NUMISTA_API_KEY=` tu clave de Numista.
- Opcional: `BOT_TOKEN` y `ADMIN_CHAT_ID` (los mismos que en el `.env` de meine-finanzen) para que te avise por
  Telegram si la API se cae o si una actualización falla; y `BACKUP_DIR` si quieres las copias en otro disco.

La contraseña no se guarda en ningún sitio, solo su huella: si la olvidas, vuelve a ejecutar `api.acceso` y cambia
las dos líneas.

## 3. Subir la colección desde el PC (una vez)

La colección ya está importada en el PC (`data/monedas.db` y `data/imagenes`, unos 90 MB). En el PC, en Git Bash:

```bash
cd ~/monedillas
deploy/subir_datos.sh daviduser@raspberry      # o daviduser@<ip-de-la-pi>
```

Hace una copia coherente de la base (aunque la API del PC esté en marcha) y sube la base y las fotos. Si en la Pi
ya hay una base, no la pisa (para no perder lo que hayas cambiado allí) salvo que añadas `--forzar`.

A partir de aquí **la colección buena es la de la Pi**: las altas y cambios se hacen en la web.

## 4. Servicios, copia diaria y actualización automática

```bash
sudo cp deploy/*.service deploy/*.timer /etc/systemd/system/
sudo install -m 440 deploy/sudoers-actualizar /etc/sudoers.d/monedillas-actualizar && sudo visudo -c
sudo systemctl daemon-reload
sudo systemctl enable --now monedillas-api monedillas-backup.timer monedillas-actualizar.timer
curl http://127.0.0.1:8002/api/salud          # {"ok":true}
deploy/backup.sh                               # prueba la copia a mano
```

- **Copias:** cada día a las 4:30, en `~/backups/monedillas` salvo que pongas `BACKUP_DIR` (mejor un USB o una
  carpeta que se sincronice fuera de la Pi). La base, una por día durante 30 días; las fotos, en una carpeta espejo
  a la que solo se añaden las nuevas.
- **Actualización automática:** cada 5 minutos mira si hay commits nuevos en GitHub; si los hay, los instala,
  reinicia la API y comprueba que responde. Si algo falla vuelve a la versión anterior y te avisa por Telegram.
  Necesita que la Pi pueda hacer `git fetch` sin contraseña (la misma clave SSH que usa meine-finanzen).

## 5. Comprobar la clave de Numista

```bash
venv/bin/python -m monedas.numista 1923 "5 pesetas 1957"
```

Gasta dos consultas de la cuota. Debe enseñar la ficha de la moneda 1923 de Numista (título, emisor, años y las URL
de las fotos de las dos caras), el primer resultado de la búsqueda y terminar con **«Todo en orden.»**

Si dice *«Campos vacíos: …»*, Numista nombra esos campos de otra forma: pásame la salida y lo ajusto. Si dice que no
acepta la clave, revisa `NUMISTA_API_KEY` en el `.env` y `sudo systemctl restart monedillas-api`.

## 6. Publicar la API con Tailscale Funnel (puerto 10000)

```bash
sudo tailscale funnel --bg --https=10000 8002
tailscale funnel status
```

Debe salir algo así, junto a lo de mein-planning (443) y meine-finanzen (8443):

```
https://raspberry.tail1234.ts.net:10000 (Funnel on)
|-- / proxy http://127.0.0.1:8002
```

Tu `API_ORIGIN` es `https://raspberry.tail1234.ts.net:10000`, sin barra final. Comprueba desde los datos del móvil
(fuera de tu red):

```bash
curl https://raspberry.tail1234.ts.net:10000/api/salud      # {"ok":true}
curl https://raspberry.tail1234.ts.net:10000/api/monedas    # 401: bien, sin la clave no se ve nada
```

## 7. Crear el proyecto de Pages

1. **Workers & Pages → Create → Pages → Connect to Git** → repositorio **monedillasApp**.
2. Configuración:
   - Project name: `monedillas`
   - Production branch: `main`
   - Framework preset: **None**
   - Build command: `npm run build`
   - Build output directory: `dist`
   - **Root directory (advanced)**: `web`
3. Variables para **Production**:

   | Nombre | Tipo | Valor |
   |---|---|---|
   | `API_ORIGIN` | Text | `https://raspberry.tail1234.ts.net:10000` |
   | `DOMINIO_WEB` | Text | `monedillas.pages.dev` |
   | `API_KEY` | **Secret** | la del paso 2 |

4. **Save and Deploy**.

Si el nombre `monedillas` ya está cogido, Pages te dará otro (`monedillas-xyz.pages.dev`): pon ese en
`DOMINIO_WEB` y vuelve a desplegar (**Deployments → ⋯ → Retry deployment**).

**Comprobación:** abre `https://monedillas.pages.dev` en incógnito: debe verse la portada con la moneda girando.
Pulsa **Entrar** en el lomo, escribe la contraseña del paso 2 y ve a **Añadir**: pega un enlace de Numista y debe
rellenarse el título y la descripción. Las fotos se suben a mano (Numista no deja descargarlas desde la Pi).

## 8. Instalar en el móvil

Abre la web en Chrome → **⋮ → Instalar aplicación** (en iPhone, Safari → Compartir → **Añadir a pantalla de
inicio**). Sin conexión se puede seguir hojeando lo que ya hayas visto.

---

## Cambiar la API_KEY (si crees que se ha filtrado)

1. En la Pi: genera otra, cámbiala en el `.env` y `sudo systemctl restart monedillas-api`.
2. En Pages: **Settings → Variables and Secrets** → edita `API_KEY` → **Retry deployment**.

Entre los dos pasos la web dirá "Clave de API incorrecta": dura lo que tardes en hacer el segundo.

## Si algo falla

| Mensaje en la web | Causa probable |
|---|---|
| "La Raspberry Pi no responde" | Pi apagada, `monedillas-api` parada (`systemctl status monedillas-api`) o Funnel del 10000 desactivado (`tailscale funnel status`). |
| "Clave de API incorrecta" | `API_KEY` distinta en Pages y en el `.env`, o no reiniciaste la API. |
| "Falta configuración en el .env…" | Falta `API_KEY`, `ADMIN_PASSWORD_HASH` o `TOKEN_SECRET` en la Pi. |
| "Contraseña incorrecta" / "Demasiados intentos" | Tras 5 fallos seguidos hay que esperar 15 minutos. |
| Al buscar en Numista: "Falta NUMISTA_API_KEY…" o "no acepta la clave" | Revisa `NUMISTA_API_KEY` y reinicia la API (paso 5). |
| "Faltan variables en Cloudflare Pages…" | Falta `API_ORIGIN`, `DOMINIO_WEB` o `API_KEY` en Pages, o no has vuelto a desplegar tras añadirlas. |
| "Abre la web desde su dirección principal" | Estás en una vista previa (`<algo>.monedillas.pages.dev`) o `DOMINIO_WEB` no coincide. |

Logs: `journalctl -u monedillas-api -n 100` · actualizaciones: `journalctl -u monedillas-actualizar -n 50`.
