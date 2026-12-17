# Remote access with no middleman

Use PadDesk from your phone or tablet when you're away from home: buttons, music, the island and, if you allow
it, trackpad, screen and files. The connection goes **straight from your device to your PC**. There are no
accounts, no third-party servers and no company in between.

> **Before you start:** remote access opens a door from your PC to the internet. PadDesk guards it with several
> layers (see [How it protects you](#how-it-protects-you)). Still, only turn it on if you'll use it, and remove
> devices you no longer use.

## What you need

1. **A public IP.** Most fiber plans have one. Some providers share one IP between many homes (this is called
   **CGNAT**). With CGNAT, direct access can't work. PadDesk tells you when you tap **Ask the router**.
2. **The port forwarded in the router** (8790 by default). PadDesk can ask the router to do it over UPnP. If your
   router doesn't allow that, forward it by hand (see below).
3. **PadDesk's certificate installed on the device**: Smart tab → Secure connection. You do this once, at home.

## Step by step

1. In the editor open **Connection → Remote access (no middleman)**.
2. Tap **Ask the router**.
   - ✅ *Public IP*: PadDesk fills it in as your public address.
   - ⚠️ *CGNAT*: see [Behind CGNAT](#behind-cgnat).
   - ℹ️ *The router didn't answer*: forward the port by hand and type your public IP (it's in the router's settings,
     under "WAN" or "Internet").
3. Turn on **Allow access from outside home** and, if your router allows it, **Open the port in the router
   automatically (UPnP)**.
4. Choose what can be done from outside and for how long. For example, "Turn off after 8 h" for a day trip.
5. **Save.**
6. Tap **Pair a device** and scan the QR with your phone.
   - If you're on your home Wi-Fi and it doesn't open, turn the phone's Wi-Fi off for a moment and use mobile data.
     Many routers don't let you reach your public IP from inside the same home.
7. On the phone, check the code and the name, and tap **Pair**. Then sign in with your PIN.
8. Add the link to the Home Screen.
   - On iPhone and iPad, the Home Screen app keeps its data separate from Safari. If you open it from there and it
     asks you to pair, make a new code and type it inside the app.

## Forwarding the port by hand

In the router's settings, look for **Port forwarding**, **Virtual server** or **NAT**, and add a rule:

| Field | Value |
|---|---|
| Protocol | TCP |
| External port | 8790 (or the one you chose) |
| Internal IP | your PC's IP (shown in the editor, under Connection) |
| Internal port | the same |

It's a good idea to reserve that IP for your PC in the router ("static DHCP" or "IP reservation") so it doesn't
change.

## If your public IP changes

Many providers change your IP now and then. When that happens, tap **Ask the router**, save, and open the link
with the new address. You don't need to pair again if you use the same address. If the address changed, pair
again: it takes ten seconds.

To stop depending on the IP:

- Ask your provider for a **static IP**.
- Or point **your own domain** at your IP and type it as the public address. PadDesk adds the domain to its
  certificate.

## Behind CGNAT

With CGNAT your router has no address of its own on the internet, so nobody can reach it from outside: not
PadDesk and not any other program. You have three options:

1. **Ask your provider for a public IP.** Many give one for free, or for a small fee, if you ask support. This is
   the simplest option.
2. **IPv6.** If your provider gives you IPv6, your PC can be reachable over IPv6 even with CGNAT on IPv4. Allow the
   port in the router's IPv6 firewall; the phone needs IPv6 too (mobile data usually has it). Type your PC's IPv6
   address as the public address.
3. **Your own VPN server (WireGuard)** on a machine of yours with a public IP. WireGuard is free software and
   doesn't depend on any company. This is the most advanced option and this guide doesn't cover it.

## How it protects you

- **Off by default.** It uses its own port, separate from the one at home.
- **HTTPS only (TLS 1.2 or newer)**, with PadDesk's own certificate authority. Nobody on the way can read or
  change what travels.
- **Pairing first.** An unpaired device only sees the pairing screen.
  - The code lasts 10 minutes, works once, and is cancelled after 5 wrong tries.
  - The device gets a random 256-bit key, kept in a cookie the page's scripts can't read (`HttpOnly`, `Secure`,
    `SameSite=Strict`).
  - The PC keeps only a hash of each key, never the key itself.
- **Then the PIN**, with the usual lockout after wrong tries.
- **The editor never answers on this port.** Nobody on the internet can change your settings.
- **Per-feature permissions.** Buttons on; trackpad, screen and files off until you turn them on. Presence
  detection and battery care never work from outside.
- **Addresses that keep trying forged keys or codes are blocked for an hour.**
- **Every new connection shows in the island and in the log.** The editor lists each device, when it was last
  seen and from which IP, and you can remove it with one tap.
- **Optional time limit**, and when you turn access off PadDesk asks the router to close the port.

## Common problems

| What happens | What to do |
|---|---|
| The browser says the connection isn't private | Install PadDesk's certificate on that device (Smart → Secure connection). |
| Nothing loads from outside | Check the port is forwarded and your IP isn't CGNAT. Test on mobile data, not your home Wi-Fi. |
| "Too many tries" | That connection was blocked for an hour after failed attempts. Restarting PadDesk also clears it. |
| It asks me to pair again | You removed the device, cleared the browser's data, or opened the Home Screen app (it keeps its data separate). Make a new code. |
| The screen is slow | Switch the extended screen to "Fluid", or turn off "See the screen" and use buttons only. |
