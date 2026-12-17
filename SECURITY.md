# Security · Seguridad

## Model

PadDesk is designed for a **trusted home or office LAN**.

- The tablet authenticates with a **PIN** sent in the `X-PIN` header (or `?k=` for images and live events).
- **Brute-force protection (3.9.1):** wrong PINs are counted for the whole agent inside one lock, so parallel guesses
  don't help. 10 wrong PINs in 10 minutes lock the PIN for 15 minutes; each new lock doubles (max 24 h) until the right
  PIN is used. While locked even the right PIN is refused (HTTP 429); the editor on the PC shows who tried and can unlock.
- **Origin check (3.9.1):** requests carrying a browser `Origin` are only accepted from PadDesk pages on the local network
  (private IPs, `.local`, localhost, Tailscale/ZeroTier ranges). A website on the internet can't talk to the agent, even
  from a browser on your network — and its attempts don't count toward the lock, so it can't lock you out either.
- **PINs:** new installs get a random 6-digit PIN. The editor won't save a PIN shorter than 6 digits or an obvious
  sequence (1234, 123456, 000000, 121212…) and shows a banner until a weak one is changed.
- The tablet can only say *which* button was pressed. **What runs is defined only in `config.json` on the PC.**
- The **editor and every `/api/admin/*` endpoint only accept requests from the PC itself**
  (loopback address, `Host` must be `127.0.0.1`/`localhost`, and non-GET requests need the
  `X-PadDesk-Admin` header so other websites can't forge them).
- Panel endpoints allow CORS only for PadDesk pages on the local network, so one tablet can control several PCs.
- Power BI tokens: Azure CLI keeps its own session; with your own app, the MSAL cache is stored
  next to `config.json` as `pbi_token_cache.json` (protect that folder like any credential file).

## Limitations

- Traffic is **plain HTTP** unless you turn on the secure connection (https, 3.8) in 🪄 Smart. Anyone on the same
  network who can sniff traffic could read the PIN. Don't use PadDesk on public or untrusted networks
  and **never forward port 8787 from your router**. The only port meant to face the internet is the remote-access
  port (below), which has its own protections.
- `cmd` buttons run shell commands exactly as written by the PC owner.

## Remote access without third parties (3.10)

Off by default. When on, a second listener (port 8790 by default, IPv4 + IPv6) serves the panel to devices outside
your network, straight from the PC, with no relay or account. See `docs/REMOTE-ACCESS.md`.

- **HTTPS only**, TLS 1.2+, with the PadDesk certificate authority (the certificate includes your public IP or domain).
- **Device pairing before anything else.** Unpaired clients only get the pairing page and public files (icon, manifest,
  translations, the CA certificate). Pairing uses a one-time code from the editor: 8 characters from a 31-symbol
  alphabet, valid 10 minutes, single use, cancelled after 5 wrong tries. The device receives a 256-bit random key as an
  `HttpOnly; Secure; SameSite=Strict` cookie; `away.json` stores only a SHA-256 hash of each key (max 10 devices).
- **Then the PIN**, with the normal lockout. The Origin check accepts only the remote port's own origin.
- **No editor.** `/editor` and `/api/admin/*` return 404 on this port; the editor stays loopback-only.
- **Per-feature permissions:** buttons on; trackpad/keyboard, screen (extended screen, mirror, send window) and
  files/clipboard off by default. Presence and battery endpoints are always refused remotely.
- **Knocking:** 20 forged keys or bad codes from one address in 10 minutes block it for 1 hour (HTTP 429).
- **Visibility and control:** each new remote session shows in the island and the log; the editor lists devices
  with last-seen time and IP and removes them instantly (open streams stop too). Optional auto-off timer.
- **UPnP** (optional) only talks to a router on the local network (private addresses), never to an internet service,
  and removes the port rule when remote access is turned off or PadDesk quits.
- Slow or silent clients time out after 30 s.

## Siri / Shortcuts links (3.10)

- `POST /api/sc/<link>` presses **one** configured button (the same path as a tablet press); nothing else is reachable
  with a link. `GET` only returns a setup page (the label is HTML-escaped).
- Links are `pd_` + 192 random bits; `shortcuts.json` stores only SHA-256 hashes; the editor shows a link once.
- Requests carrying an `Origin` must pass the normal origin check, so web pages on other sites can't fire them.
- 15 wrong links from one address in 10 minutes block it for 1 hour (on the remote port they also count toward its
  block). On the remote-access port links work only when "Siri and Shortcuts links" is allowed (off by default).

## Reporting a vulnerability

Please open a **private security advisory** on GitHub (Security → Report a vulnerability) instead of a public issue.
Por favor usa un **aviso de seguridad privado** en GitHub en lugar de un issue público.

## Remote control and AI (3.2+)

- **Trackpad / keyboard** and **window mirroring** are off by default. When on, anyone with the PIN on your network can
  move the mouse, type a limited set of keys/text and see the chosen window. Use a 6+ digit PIN on a trusted network.
- The tablet can only send pointer movements, clicks, scroll, four gestures and these keys: enter, backspace, tab, esc,
  arrows, delete, space, home, end. It still can't run commands.
- The AI API key is stored in `config.json` on the computer and is never sent to the tablet.
- One-click updates only download from github.com and check that the archive is PadDesk before installing; a backup of the
  previous version is kept next to `config.json`.
