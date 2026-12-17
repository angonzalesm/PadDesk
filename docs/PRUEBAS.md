# Lista de pruebas en tu equipo real (≈15 minutos)

Hazla una vez antes de publicar. Necesitas: tu PC con Windows (o Mac), el iPad y la misma Wi‑Fi.
Marca cada punto; si algo falla, mira **Editor → 🩺 Diagnóstico** (te dice qué falta y cómo arreglarlo) y anota el mensaje.

## 0. Arranque (2 min)
- [ ] Abre `PadDesk.bat` (o el instalador). Aparece el ícono junto al reloj y se abre el **asistente de inicio**.
- [ ] El asistente: idioma → PIN nuevo → qué quieres → QR. Al terminar dice “Todo guardado”.
- [ ] **Diagnóstico**: anota cuántos ✅ / ⚠️ / ❌ salen.

## 1. Conexión (2 min)
- [ ] El iPad abre el panel escaneando el **QR**.
- [ ] En el iPad abre también `http://paddesk.local:8787` (Bonjour). ¿Carga?
- [ ] *Compartir → Añadir a pantalla de inicio*. Ábrelo desde el ícono: se ve a **pantalla completa**.
- [ ] Toca una vez: aparece ☀︎ junto al nombre. Deja el iPad 5 min sin tocar: **no se apaga**.

## 2. Día a día (3 min)
- [ ] Centro de control: **Micrófono** (silencia de verdad en Windows), **Sonido**, **No molestar** (¿desaparecen los avisos de Windows?), **Parlantes → audífonos** (cambia la salida).
- [ ] Sliders de **volumen** y **brillo** (brillo solo en laptop o monitor DDC/CI).
- [ ] Abre Teams en la PC: el panel **salta solo** a la página Teams.
- [ ] Botones de Teams con Teams al frente: cámara, mano, compartir.

## 3. Isla en vivo y En el aire (3 min)
- [ ] Pon música en Spotify: la isla muestra la carátula y las ondas.
- [ ] Entra a una llamada de prueba en Teams (*Reunirse ahora*): en ≤3 s la tablet muestra **En el aire** con el tiempo.
- [ ] Toca **Silenciar micrófono** en el letrero: Teams queda silenciado. Sal de la llamada: el letrero se quita solo.
- [ ] Ten una reunión en Outlook en los próximos 10 min: la isla avisa con **Unirse**.

## 4. IA y voz (2 min)
- [ ] *Automatizar → IA*: pega tu clave → **Probar conexión** = “Conectado ✓”.
- [ ] Copia un párrafo en la PC → isla → ✨ **Resumir** → aparece el resultado → **Pegar en la PC**.
- [ ] Isla → escribe o dicta con el micrófono del teclado: “silencia el micrófono y ve a la página audio”.

## 5. Extras (3 min)
- [ ] *Conexión → Control remoto*: activa trackpad y ver ventanas. En el iPad: 🖱️ mueve el mouse, toque = clic, 2 dedos = desplazar.
- [ ] 📺 Ver ventana: elige Excel; se actualiza (≈3 fps).
- [ ] *Automatizar → Notificaciones*: actívalas y mándate un mensaje de Teams: aparece en la isla.
- [ ] Widget **Tiempo de uso**: tras 10 min muestra tus apps.
- [ ] Perfil **Letrero de puerta** (Conexión → Tablets y perfiles; en el iPad toca el nombre de la PC → Puerta).
- [ ] Perfil **Reloj de mesa** con alarma en 2 min: suena (sube el volumen del iPad).
- [ ] Apaga PadDesk en la PC: a los ~25 s el iPad pasa solo al reloj de mesa.

## Qué enviarme si algo falla
1. Captura de **Diagnóstico**.
2. El archivo `PadDesk.log` (junto a `PadDesk.bat`) o la ventana de `debug.bat`.
3. Qué hiciste y qué esperabas.
