# PadDesk en iPhone · PadDesk on iPhone

*English below.*

## Español

PadDesk se adapta solo cuando lo abres en un iPhone o en cualquier celular:

- **En vertical:** los widgets se muestran a lo ancho, en una lista que se desplaza, como los del iPhone. Los
  botones quedan abajo en 4 columnas; si hay muchos, se desplazan dentro de la barra.
- **En horizontal:** los widgets pasan como un carrusel y los botones quedan en una fila.
- **La isla se ubica debajo de la Dynamic Island del iPhone.** Todo respeta la muesca y la barra de inicio.
- **No mantiene la pantalla encendida.** En un celular eso gastaría batería y cortaría tu música; en la tablet
  sigue igual.

### Abrirlo

- **En casa:** escanea con la cámara del iPhone el QR del editor (Conexión), igual que con la tablet.
- **Fuera de casa:** activa el acceso remoto y empareja el iPhone. Guía: [ACCESO-REMOTO.md](ACCESO-REMOTO.md).
- **Como app:** en Safari toca **Compartir → Añadir a pantalla de inicio**. Se abre a pantalla completa y con
  ícono propio. PadDesk te lo sugiere una vez.

### Siri, botón de Acción y Toque posterior

Cada botón de PadDesk puede tener un **enlace secreto** que la app **Atajos** del iPhone puede pulsar. Así
funcionan "Oye Siri, silencia mi micrófono", el botón de Acción (iPhone 15 Pro y posteriores), Toque posterior,
el Centro de control y las automatizaciones (por ejemplo, al llegar a la oficina o al conectar el cargador).

1. En el editor: **Conexión → Siri, botón de Acción y Atajos**. Elige el botón y toca **Crear enlace**.
2. Escanea el QR con la cámara del iPhone. Se abre una página con el enlace, un botón para copiarlo y los pasos.
3. En **Atajos**: **+** → **Añadir acción** → **Obtener contenido de URL**. Pega el enlace y cambia **Método** a
   **POST**.
4. Ponle nombre. Ese nombre es lo que le dirás a Siri.
5. Opcional: **Ajustes → Botón de Acción → Atajo**, o **Ajustes → Accesibilidad → Tocar → Toque posterior**.

**Seguridad:**

- Cada enlace **solo pulsa su botón**: no puede ejecutar nada más, ver la pantalla ni cambiar la configuración.
- Es un secreto aleatorio y la PC guarda solo su huella. Por eso el enlace se muestra una sola vez.
- Solo actúa con POST. Abrirlo en el navegador solo muestra cómo configurarlo.
- Las direcciones que prueban enlaces falsos quedan bloqueadas una hora.
- Puedes quitarlo cuando quieras desde el editor.
- **Fuera de casa** solo funciona si activas **Enlaces de Siri y Atajos** en el acceso remoto.
- Trátalo como una llave: no lo publiques.

Si mueves el botón a otra posición o página, el enlace lo sigue buscándolo por su nombre. Si cambias el nombre
del botón o lo borras, crea un enlace nuevo.

También sirve en Android (app **HTTP Shortcuts**), en un Stream Deck o en cualquier programa que pueda hacer un
POST a una dirección.

## English

PadDesk adapts by itself when you open it on an iPhone or any phone:

- **Portrait:** widgets are full width, in a list that scrolls, like iPhone widgets. Buttons sit at the bottom in 4
  columns; if there are many, they scroll inside the dock.
- **Landscape:** widgets become a swipeable row and buttons sit in one row.
- **The island sits below the iPhone's Dynamic Island.** Everything respects the notch and the home indicator.
- **It doesn't keep the screen on.** On a phone that would drain the battery and stop your music; on the tablet
  nothing changes.

### Opening it

- **At home:** scan the editor's QR (Connection) with the iPhone camera, like with the tablet.
- **Away from home:** turn on remote access and pair the iPhone. Guide: [REMOTE-ACCESS.md](REMOTE-ACCESS.md).
- **As an app:** in Safari tap **Share → Add to Home Screen**. It opens full screen with its own icon. PadDesk
  suggests this once.

### Siri, Action button and Back Tap

Every PadDesk button can have a **secret link** that the iPhone's **Shortcuts** app can press. That's how "Hey
Siri, mute my mic", the Action button (iPhone 15 Pro and later), Back Tap, Control Center and automations work
(for example when you arrive at the office or plug in the charger).

1. In the editor: **Connection → Siri, Action button and Shortcuts**. Pick the button and tap **Make link**.
2. Scan the QR with the iPhone camera. A page opens with the link, a copy button and the steps.
3. In **Shortcuts**: **+** → **Add Action** → **Get Contents of URL**. Paste the link and set **Method** to **POST**.
4. Name it. That name is what you'll say to Siri.
5. Optional: **Settings → Action Button → Shortcut**, or **Settings → Accessibility → Touch → Back Tap**.

**Safety:**

- Each link **only presses its own button**: it can't run anything else, see the screen or change settings.
- It's a random secret and the PC keeps only its hash. That's why the link is shown once.
- It only acts on POST. Opening it in a browser just shows how to set it up.
- Addresses that try fake links are blocked for an hour.
- You can remove it anytime in the editor.
- **From outside home** it only works if you turn on **Siri and Shortcuts links** in remote access.
- Treat it like a key: don't publish it.

If you move the button to another position or page, the link follows it by its name. If you rename or delete the
button, make a new link.

It also works on Android (the **HTTP Shortcuts** app), a Stream Deck, or anything that can POST to an address.
