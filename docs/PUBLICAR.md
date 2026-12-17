# Cómo publicar PadDesk en GitHub (paso a paso)

## 1. Crear el repositorio

1. Entra a <https://github.com/new>.
2. **Repository name:** `PadDesk`. **Description:** *Turn an old tablet into a modern touch panel for your PC*.
3. Elige **Public**. **No** marques "Add a README" ni "Add a license" (ya vienen en la carpeta).
4. Clic en **Create repository**.

## 2. Subir los archivos

Con **GitHub Desktop** (lo más fácil):
1. *File → Add local repository* → elige la carpeta `PadDesk` → acepta crear el repositorio.
2. Escribe un resumen como `PadDesk 3.0.0` → **Commit to main** → **Publish repository**.

Con la terminal:
```bash
cd PadDesk
git init
git add .
git commit -m "PadDesk 3.0.0"
git branch -M main
git remote add origin https://github.com/angonzalesm/PadDesk.git
git push -u origin main
```

> El `.gitignore` ya evita subir tu `config.json` (con tu PIN), el log y el caché de Power BI.

## 3. Publicar la primera versión con el .exe

1. En el repositorio: **Releases → Create a new release**.
2. **Choose a tag:** escribe `v3.0.0` → *Create new tag*.
3. **Publish release.**
4. Ve a la pestaña **Actions**: el flujo *Release* compila `PadDesk.exe` en Windows, lo prueba y lo adjunta a la versión (tarda unos 5 minutos).

## 4. Dejarlo bonito para la comunidad

- **About** (rueda junto a "About" en la portada): agrega temas como `stream-deck`, `tablet`, `ipad`, `dashboard`, `windows`, `power-bi`, `old-devices`, `python`.
- **Settings → General → Features:** activa *Issues* y *Discussions*.
- **Settings → Code security:** activa *Private vulnerability reporting* (lo menciona `SECURITY.md`).
- Sube una imagen para redes en **Settings → Social preview** (puedes usar `docs/panel-dark.png`).

## 5. Dónde compartirlo

- Reddit: r/selfhosted, r/ipad, r/StreamDeckSDK, r/PowerBI (para el widget de Power BI).
- Comunidades de Power BI / Fabric en español y LinkedIn (el widget de Power BI es un buen gancho).
- Un video corto mostrando el iPad viejo encendiendo y controlando Teams y la música suele funcionar muy bien.

## Si vienes de iPadBox

Copia tu `config.json` de iPadBox a la carpeta de PadDesk: se migra solo (agrega los widgets nuevos
y conserva tus botones). La tablet recuerda el PIN que ya tenía; solo vuelve a agregarla a la pantalla de inicio para que el ícono muestre el nombre nuevo.

## Novedades de 3.2 al publicar

1. **Reemplaza `USUARIO` / `USER`** en `README.es.md` y `README.md` por tu usuario de GitHub (enlaces a la demo).
2. **Demo en vivo:** en GitHub ve a *Settings → Pages → Source: GitHub Actions*. Cada push a `main` publica la demo en
   `https://angonzalesm.github.io/PadDesk/` (workflow `pages.yml`). Para verla en tu PC antes: `python tools/build_site.py` y abre `site/index.html`.
3. **Actualizaciones con un clic:** en el editor (*Conexión → Actualizaciones*) escribe `angonzalesm/PadDesk`.
   Crea cada versión con una etiqueta `v3.2.0` y un *Release*: PadDesk lo detecta solo.
4. **Galería de setups:** la plantilla de issue “📸 Mi setup” ya está lista; agrega las fotos aprobadas a `community/showcase/`.
5. Sobre la marca: “Dynamic Island” es de Apple. En la interfaz se llama “isla en vivo” y solo se menciona “al estilo Dynamic Island”.

## 3.4 · Open core (antes del primer push público)

1. Crea **dos repositorios**: `PadDesk` (público) y `PadDesk-Pro` (**privado**). Nunca subas `paddesk_pro/` al público
   (el `.gitignore` ya lo excluye).
2. En PadDesk-Pro: `pip install cryptography` y `python tools/keygen.py --write-core ../PadDesk/paddesk/license.py`.
   Guarda `keys/private_key.pem` en tu gestor de contraseñas: si lo pierdes, no podrás emitir licencias compatibles.
3. Haz commit en el repo público del cambio en `paddesk/license.py` (solo la clave **pública**).
4. Cambia `BUY_URL` en `paddesk/pro.py` por el enlace de tu tienda (Paddle o Gumroad; Lemon Squeezy ya no acepta tiendas nuevas). Guía: PadDesk-Pro/docs/TIENDA.md.
5. Ventas: lee `PadDesk-Pro/README.md` (emitir licencias, armar el zip para compradores).
