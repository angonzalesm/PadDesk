# Install PadDesk step by step

Five minutes from download to a working panel. You need a **Windows 10/11 PC** or a **Mac** (macOS 12+), a tablet
(**iPad on iOS 12+** — iPad Air 1, iPad mini 2 and later — or **Android 7+**) and both on **the same Wi‑Fi** (not a guest network).

## 1. On Windows

1. Download **`PadDesk-Setup.exe`** from Releases and open it.
2. You'll probably see **“Windows protected your PC”** (SmartScreen). That's normal for new free apps without a paid
   signature: click **More info → Run anyway**.
3. Follow the installer. Keep **“Open PadDesk when Windows starts”** checked if you want it always ready.
4. If the **Firewall** asks, tick **Private networks** and click **Allow access**.
5. The editor opens with a setup assistant: language, your **PIN** (a secure 6-digit one is already made) and a **QR code**.

No installer? Install Python 3.10+ (tick *“Add python.exe to PATH”*) and double-click `PadDesk.bat`.

## 1. On a Mac

1. Download **`PadDesk.dmg`** and drag **PadDesk** to **Applications**.
2. If macOS says it **can't check PadDesk for malicious software**, click **OK**, then:
   - **macOS 15 (Sequoia) or later:** *System Settings → Privacy & Security*, scroll to the PadDesk message, click **Open Anyway**.
   - **macOS 14 or earlier:** right-click PadDesk in Applications → **Open** → **Open**.
3. Grant **Accessibility** (shortcuts), **Automation** (Music, Calendar, Reminders) and, only if you use window viewing or
   the extended screen, **Screen Recording** in *System Settings → Privacy & Security*.

## 2. On the tablet

1. Scan the editor's **QR code** with the camera and tap the link — the panel opens with your PIN.
   No camera? Open **`http://paddesk.local:8787`** or the address the editor shows, and type the PIN.
2. **Full screen:** iPad → Safari **Share → Add to Home Screen**; Android → Chrome **⋮ → Add to Home screen**.
3. **Keep the screen on:** iPad → *Settings → Display & Brightness → Auto-Lock → Never*.
4. A **6-step tour** shows up the first time; see it again from **⋯ More → Show tour**.

## 3. If something doesn't work

| What happens | What to do |
|---|---|
| The tablet can't open the page | Same Wi‑Fi (not guest). On Windows the network must be **Private** and PadDesk allowed in the Firewall |
| “Wrong PIN” | Scan the QR again from the editor (Connection) |
| “Access locked after too many wrong PINs” | Someone tried wrong PINs. In the editor on your PC: **Connection → Unlock now** |
| Buttons do nothing on a Mac | PadDesk is missing the **Accessibility** permission |
| An emoji shows as a box on an old iPad | Pick another one: the editor warns about emoji iOS 12 can't draw |
| Presence (camera) doesn't work on the iPad | Needs the secure connection (🪄 Smart) and the panel open in Safari, not from the home-screen icon |
| Anything else | Editor → **🩺 Diagnostics** checks each feature and tells you how to fix it |
