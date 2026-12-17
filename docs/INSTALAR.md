# Instalar PadDesk paso a paso

En 5 minutos tu tablet vieja queda funcionando como panel de tu PC. Necesitas:

- Una PC con **Windows 10/11** o una **Mac** (macOS 12 o más nuevo).
- Una tablet: **iPad con iOS 12 o más nuevo** (iPad Air 1, iPad mini 2 y posteriores) o **Android 7+**.
- Que la PC y la tablet estén en **la misma red Wi‑Fi** (no la de invitados).

---

## 1. En la PC con Windows

1. Descarga **`PadDesk-Setup.exe`** desde la página de descargas (Releases).
2. Ábrelo. Lo más probable es que veas esta pantalla azul:

   > **Windows protegió tu PC** — SmartScreen impidió el inicio de una aplicación desconocida.

   Es normal en programas gratuitos nuevos que aún no tienen firma de pago. Para seguir:
   **toca “Más información” → “Ejecutar de todas formas”.**

3. Sigue el instalador (Siguiente → Siguiente → Instalar). Deja marcada la opción **“Abrir PadDesk al iniciar Windows”** si quieres que esté siempre listo.
4. Al abrirse por primera vez, Windows puede preguntar por el **Firewall**:

   > ¿Permitir que PadDesk se comunique en estas redes?

   Marca **Redes privadas** y toca **Permitir acceso**. (No hace falta marcar “públicas”.)

5. Se abre el **editor** en tu navegador con un asistente: elige idioma, revisa tu **PIN** (ya viene uno seguro de 6 dígitos) y llegarás a un **código QR**.

> ¿Prefieres no usar el instalador? Instala Python 3.10+ (marca *“Add python.exe to PATH”*) y haz doble clic en `PadDesk.bat`.

## 1. En la Mac

1. Descarga **`PadDesk.dmg`**, ábrelo y arrastra **PadDesk** a **Aplicaciones**.
2. Abre PadDesk. Si ves:

   > **“PadDesk” no se puede abrir porque Apple no puede comprobar si contiene software malicioso.**

   toca **Aceptar** y luego:
   - **macOS 15 (Sequoia) o más nuevo:** *Ajustes del Sistema → Privacidad y seguridad*, baja hasta el mensaje sobre PadDesk y toca **“Abrir igualmente”**. Confirma con tu contraseña.
   - **macOS 14 o anterior:** clic derecho sobre PadDesk en Aplicaciones → **Abrir** → **Abrir**.

3. macOS pedirá permisos la primera vez. Concédelos en *Ajustes del Sistema → Privacidad y seguridad*:
   - **Accesibilidad** — para que los botones envíen atajos de teclado.
   - **Automatización** — para Música, Calendario y Recordatorios.
   - **Grabación de pantalla** — solo si usas “ver ventanas” o la pantalla extendida.

4. Se abre el editor con el asistente y el **código QR**.

## 2. En la tablet

1. Abre la **cámara** (iPad) o un lector de QR (Android) y apunta al **QR del editor**. Toca el enlace: se abre el panel ya con tu PIN.
   - ¿No tienes cámara o no funciona? En el navegador de la tablet escribe **`http://paddesk.local:8787`** o la dirección que muestra el editor (por ejemplo `http://192.168.1.20:8787`) y escribe el PIN.
2. **Pantalla completa:**
   - iPad: en Safari toca **Compartir → Añadir a pantalla de inicio**, y abre PadDesk desde ese ícono.
   - Android: en Chrome **⋮ → Agregar a la pantalla principal**.
3. **Que no se apague la pantalla:** iPad → *Ajustes → Pantalla y brillo → Bloqueo automático → Nunca*. Android → *Opciones de desarrollador → Pantalla activa*, o el modo “Mantener encendida” del panel.
4. La primera vez verás un **tutorial de 6 pasos**. Puedes verlo otra vez en **⋯ Más → Ver tutorial**.

## 3. Si algo no funciona

| Lo que pasa | Qué hacer |
|---|---|
| La tablet no abre la página | La PC y la tablet en la misma Wi‑Fi (no la de invitados). En Windows, la red debe ser **Privada** y PadDesk permitido en el Firewall |
| Dice “PIN incorrecto” | Escanea el QR de nuevo desde el editor (Conexión) |
| Dice “Acceso bloqueado por muchos intentos” | Alguien probó PINs incorrectos. En el editor de tu PC: **Conexión → Desbloquear ahora** |
| Los botones no hacen nada en Mac | Falta el permiso de **Accesibilidad** para PadDesk |
| Un emoji se ve como un cuadro en un iPad viejo | Elige otro emoji: el editor te avisa cuáles no se ven en iOS 12 |
| La cámara (presencia) no funciona en el iPad | Necesita la conexión segura (🪄 Inteligente) y abrir el panel en Safari, no desde el ícono de inicio |
| Otra cosa | Editor → **🩺 Diagnóstico** revisa cada función y te dice cómo arreglarla |

## Para quitar PadDesk

- **Windows:** *Configuración → Aplicaciones → PadDesk → Desinstalar*.
- **Mac:** arrastra PadDesk de Aplicaciones a la Papelera.
- Tu configuración queda en la carpeta de PadDesk (`config.json`); bórrala si no la quieres guardar.
