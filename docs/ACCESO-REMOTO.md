# Acceso remoto sin intermediarios

Usa PadDesk desde tu celular o tablet cuando estás fuera de casa: botones, música, la isla y, si lo permites,
trackpad, pantalla y archivos. La conexión va **directo de tu dispositivo a tu PC**. No hay cuentas, servidores
de terceros ni empresas en el medio.

> **Antes de empezar:** el acceso remoto abre una puerta de tu PC a internet. PadDesk la protege con varias capas
> (ver [Cómo te protege](#cómo-te-protege)). Aun así, actívalo solo si lo vas a usar, y quita los dispositivos que
> ya no uses.

## Qué necesitas

1. **Una IP pública.** La mayoría de los planes de fibra la tienen. Algunos proveedores comparten una sola IP
   entre muchos hogares (se llama **CGNAT**). Con CGNAT el acceso directo no puede funcionar. PadDesk te avisa
   cuando tocas **Preguntar al router**.
2. **El puerto abierto en el router** (por defecto el 8790). PadDesk puede pedírselo al router con UPnP. Si tu
   router no lo permite, ábrelo a mano (ver más abajo).
3. **El certificado de PadDesk instalado en el dispositivo**: pestaña Inteligente → Conexión segura. Se hace una
   sola vez, estando en casa.

## Paso a paso

1. En el editor abre **Conexión → Acceso remoto (sin intermediarios)**.
2. Toca **Preguntar al router**.
   - ✅ *IP pública*: PadDesk la escribe como tu dirección pública.
   - ⚠️ *CGNAT*: mira [Si estás detrás de CGNAT](#si-estás-detrás-de-cgnat).
   - ℹ️ *El router no respondió*: abre el puerto a mano y escribe tu IP pública (aparece en la configuración del
     router, en "WAN" o "Internet").
3. Activa **Permitir acceso desde fuera de casa** y, si tu router lo permite, **Abrir el puerto en el router
   automáticamente (UPnP)**.
4. Elige qué se puede hacer desde fuera y por cuánto tiempo. Por ejemplo, "Apagar después de 8 h" para un día
   de viaje.
5. **Guarda.**
6. Toca **Emparejar un dispositivo** y escanea el QR con el celular.
   - Si estás en el Wi-Fi de tu casa y no abre, apaga el Wi-Fi del celular un momento y usa datos. Muchos
     routers no permiten entrar a la IP pública desde dentro de la misma casa.
7. En el celular, revisa el código y el nombre, y toca **Emparejar**. Después entras con tu PIN.
8. Guarda el enlace en la pantalla de inicio.
   - En iPhone y iPad, la app de la pantalla de inicio guarda sus datos aparte de Safari. Si la abres desde ahí y
     te pide emparejar, genera otro código y escríbelo dentro de la app.

## Abrir el puerto a mano

En la configuración del router, busca **Reenvío de puertos**, **Port forwarding**, **Servidor virtual** o
**NAT**, y crea una regla:

| Campo | Valor |
|---|---|
| Protocolo | TCP |
| Puerto externo | 8790 (o el que elegiste) |
| IP interna | la IP de tu PC (aparece en el editor, en Conexión) |
| Puerto interno | el mismo |

Conviene reservar esa IP para tu PC en el router ("DHCP estático" o "reserva de IP"), así no cambia.

## Si tu IP pública cambia

Muchos proveedores cambian la IP de vez en cuando. Cuando pase, toca **Preguntar al router**, guarda y vuelve a
abrir el enlace con la dirección nueva. No hace falta volver a emparejar si usas la misma dirección. Si la
dirección cambió, empareja otra vez: es un código de 10 segundos.

Para no depender de la IP:

- Pide a tu proveedor una **IP fija**.
- O usa un **dominio propio** apuntando a tu IP y escríbelo como dirección pública. PadDesk incluye el dominio en
  su certificado.

## Si estás detrás de CGNAT

Con CGNAT tu router no tiene una dirección propia en internet, así que nadie puede llegar a él desde fuera, ni
PadDesk ni ningún otro programa. Tienes tres opciones:

1. **Pedir una IP pública a tu proveedor.** Muchos la dan gratis o por un pago pequeño si se la pides por soporte.
   Es la opción más simple.
2. **IPv6.** Si tu proveedor te da IPv6, tu PC puede ser alcanzable por IPv6 aunque tengas CGNAT en IPv4. Hay que
   permitir el puerto en el firewall IPv6 del router, y el celular también necesita IPv6 (los datos móviles
   suelen tenerlo). Escribe la dirección IPv6 de tu PC como dirección pública.
3. **Tu propio servidor VPN (WireGuard)** en un equipo tuyo con IP pública. WireGuard es software libre y no
   depende de ninguna empresa. Es lo más avanzado: no lo cubre esta guía.

## Cómo te protege

- **Apagado de fábrica.** Usa su propio puerto, separado del de tu casa.
- **Solo HTTPS (TLS 1.2 o superior)**, con la autoridad de certificados propia de PadDesk. Nadie en el camino puede
  leer ni cambiar lo que viaja.
- **Emparejamiento primero.** Un dispositivo sin emparejar solo ve la pantalla de emparejamiento.
  - El código vale 10 minutos, sirve una sola vez y se anula tras 5 intentos fallidos.
  - El dispositivo recibe una llave aleatoria de 256 bits, guardada en una cookie que las páginas no pueden leer
    (`HttpOnly`, `Secure`, `SameSite=Strict`).
  - La PC solo guarda un resumen (hash) de cada llave, nunca la llave.
- **Y además el PIN**, con el mismo bloqueo por intentos de siempre.
- **El editor nunca responde por este puerto.** Desde internet nadie puede cambiar tu configuración.
- **Permisos por función.** Botones activados; trackpad, pantalla y archivos apagados hasta que los actives. La
  detección de presencia y el cuidado de batería nunca funcionan desde fuera.
- **Las direcciones que insisten con llaves o códigos falsos quedan bloqueadas una hora.**
- **Cada conexión nueva aparece en la isla y en el registro.** En el editor ves cada dispositivo, cuándo se
  conectó por última vez y desde qué IP, y puedes quitarlo en un toque.
- **Límite de tiempo opcional**, y al apagar el acceso PadDesk le pide al router que cierre el puerto.

## Problemas frecuentes

| Qué pasa | Qué hacer |
|---|---|
| El navegador dice que la conexión no es privada | Instala el certificado de PadDesk en ese dispositivo (Inteligente → Conexión segura). |
| No carga nada desde fuera | Revisa que el puerto esté abierto en el router y que tu IP no sea CGNAT. Prueba con datos móviles, no con el Wi-Fi de casa. |
| "Demasiados intentos" | Esa conexión quedó bloqueada una hora por intentos fallidos. Reiniciar PadDesk también lo desbloquea. |
| Me pide emparejar otra vez | Quitaste el dispositivo, borraste los datos del navegador o abriste la app de la pantalla de inicio (guarda sus datos aparte). Genera un código nuevo. |
| Va lento al ver la pantalla | Cambia la pantalla extendida a "Fluida" o desactiva "Ver la pantalla" y usa solo botones. |
