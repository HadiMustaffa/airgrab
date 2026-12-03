# AirGrab — grab a photo in the air, drop it on the laptop

A Huawei-harmonyOS-style party trick, built for a Pixel 6 Pro + a Windows laptop.
No app install on the phone. Hand tracking runs in the browser (MediaPipe HandLandmarker).

**Live, no install, no server:** <https://hadimustaffa.github.io/airgrab/>
Open it on the laptop, scan the QR with the phone, grab and drop. That build talks over
WebRTC (public PeerJS broker) because GitHub Pages cannot run `server.py`.

**Local, offline:** run `start.cmd` and use the LAN relay instead. Same UI, no internet,
lower latency.

| | hosted (Pages) | local (`server.py`) |
|---|---|---|
| transport | WebRTC via `0.peerjs.com` | HTTPS relay on the LAN |
| needs the laptop server | no | yes |
| works off your Wi-Fi | usually, via STUN hole-punch (see below) | no |
| certificate warning | none (real https) | Advanced → Proceed |
| firewall rule needed | no | yes |

### Cross-network reality check

Hosted mode is **STUN-only**. PeerJS's bundled TURN servers
(`eu-0.turn.peerjs.com`, `us-0.turn.peerjs.com`) no longer resolve in DNS at all, and the
commonly used free `openrelay.metered.ca` resolves to `192.0.2.1` (a documentation blackhole).
Verified: a relay-only ICE gather produces zero candidates, while `host` + `srflx` gather fine.

Practical effect: phone on mobile data + laptop on normal home Wi-Fi usually connects, because
one side is directly reachable. Two symmetric/CGNAT sides (office, hotel, some carriers) will
fail with no relay fallback. If the connection sits at "MENCARI LAPTOP" for more than ~15 s,
that is what happened.

Options if that bites: add a real TURN (Cloudflare Calls, 1 TB/month free, needs an account), or
skip WebRTC entirely and expose the local relay through a tunnel
(`cloudflared tunnel --url http://localhost:8080`) so both devices meet on a public https URL.

```
phone:  pick a photo -> PINCH it in the air -> walk hand toward the laptop
laptop: its own webcam sees your palm -> photo lands where your hand is, with confetti + thud
```

---

## Once, before the first run

1. **Firewall** — right-click `allow-firewall.cmd` → *Run as administrator*.
   Without this Windows silently blocks your phone from reaching the PC.
2. Both devices on the **same Wi-Fi** (this PC: `192.168.68.2`).

## Internet mode (phone on any network)

```
start-tunnel.cmd
```

Starts the relay on this laptop and publishes it with a Cloudflare quick tunnel, then opens the
public URL. The page prints a QR for the public address, so the phone can be on mobile data, a
guest network, anywhere. No same-Wi-Fi, no port forwarding, no NAT, and a real certificate so the
phone shows no warning. The URL is random per run, and the tunnel dies when the window closes.

Everything else is identical to local mode: your own relay carries the photos, nothing is stored
on a third-party service.

## Every time

```
start.cmd
```

It prints the URLs, opens the laptop page in your browser, and keeps running.
Ctrl+C in that window to stop.

- **Laptop page**: `https://localhost:8443/l` → click **Allow** on the camera prompt.
  On an empty desk it shows a QR code for the phone.
- **Phone**: scan the QR (or type `https://192.168.68.2:8443/p`).
  Chrome will warn about the self-signed certificate: **Advanced → Proceed**.
  Then **Allow** camera and microphone-free video.

## On stage

1. Phone: **PILIH GAMBAR** → pick up to **5** photos at once (adding more appends until the cap).
   They show as a fanned stack; one gesture sends the whole handful.
2. Hold your **thumb and index finger together** in front of the front camera, over
   the photo. A ring + progress arc appears — it lifts.
3. Carry your hand toward the laptop — the photo follows your hand on the phone screen.
4. **Open your palm** at the laptop camera. Ring pulses, photo drops where your palm is,
   confetti + thud. The phone confirms **SAMPAI ✓**.

### Batches

Up to 5 photos per throw. `MAX_PICK = 5` on the phone, the relay caps at the same number, and the
laptop drops the whole batch at the palm point with 110 ms between cards before the grid re-flows.
Batches over 2 photos are downscaled to a 1200 px long edge at q0.82 (single photos stay 1400/0.86)
so five images still cross a mobile connection quickly. The throw waits for the upload to finish
before sending the release, otherwise the release could overtake the images on the relay.

### Saving them

- **Click any card** on the laptop, hover shows a save arrow, and Chrome/Edge opens a real
  "save as" dialog so you pick the folder and filename per photo.
- **SIMPAN SEMUA** asks for one folder and writes every photo on the desk into it.
- Names are `airgrab-NN-YYYYMMDD-HHMMSS.jpg` (NN = order of arrival).
- The bytes written are exactly the JPEG that arrived, not a re-encode.
- Browsers without the File System Access API (Safari, Firefox) fall back to a normal download
  into the Downloads folder, one file per click; the folder picker is Chrome/Edge only.

### Cameras are optional

**The phone's release is the trigger.** The photo always lands by itself; you never have to show
your hand to the laptop camera to receive it.

| situation | where it lands |
|---|---|
| hand showing an open palm | at that palm, immediately (this is the "catch it here" flourish) |
| no hand, camera on | centre-screen 700 ms after the release, giving a palm a moment to arrive |
| camera off / denied / none | centre-screen 250 ms after the release |

If a grab is armed but the release never arrives (phone closed, tab killed), it is dropped at
centre after 15 s instead of hanging forever.

The laptop camera is only for targeting and for the open-palm catch. With it off you still get the
full transfer, just without the "catch it here" bit, and the page says so in its hint.

The phone does not strictly need a camera either: tap the photo to grab and tap again to throw.
Auto-release on "hand left the frame" is disabled when there is no camera, otherwise it would fire
the throw 0.8 s after a tap-grab.

### Release paths (all three work)

| what you do | result |
|---|---|
| open palm at the **laptop** camera | drops at your palm — the magic one |
| open palm at the **phone** camera | sends; laptop drops it where its own palm is, else centre |
| just pull your hand **out of frame** on the phone | sends after 0.8 s (walking it over) |
| no palm seen at all | lands centre-screen by itself, 700 ms after the release |

## Why pinch, not a fist

Huawei's version is a fist. This one is a pinch, deliberately: the public MediaPipe
hand model gave **0 detections** on three separate clenched-fist photos, and **4/4
fingers open** on open-palm photos. A closed hand gives the landmarker nothing to lock
onto, so a fist would fail on camera where Huawei uses custom silicon. Pinch keeps the
hand open → reliably tracked.

## How it works

- **Hand tracking**: MediaPipe Tasks Vision `HandLandmarker` (float16, GPU delegate),
  21 landmarks at ~30 fps, wasm + model served locally (no CDN, works offline).
- **Grab test**: thumb-tip↔index-tip distance / palm width < 0.42 (measured: open palms
  gave 0.93–1.39, a pinch gives ~0.2).
- **Transport**: nothing fancy — the phone POSTs the photo (downscaled JPEG, inlined)
  to `server.py`; the laptop polls `/api/pending` every 130 ms. The hand only carries a
  token, the bytes travel over Wi-Fi. Python stdlib only, zero pip installs.
- **Position mapping**: front-camera pixels → screen via mirrored cover-fit maths, so
  the photo sits under your hand where you see it.

## Files

| file | what |
|---|---|
| `server.py` | HTTPS relay + static server (8443, plain-HTTP redirect on 8080) |
| `docs/index.html` | both pages in one file, `/p` = phone, `/l` = laptop |
| `docs/potong.html` | **POTONG** — the air-slicing game, single page, no server |
| `docs/vendor/` | MediaPipe wasm + hand_landmarker.task + qrcode.min.js (~20 MB) |
| `cert.pem` / `key.pem` | self-signed cert with SAN for the LAN IP |
| `allow-firewall.cmd` | one-time firewall rules (run as admin) |
| `start.cmd` | normal launcher |

## POTONG — the air-slicing game

Same hand tracker, new toy: fruit is thrown up from the bottom, you slice it in the air with your
index fingertip. Three lives, bombs from the 6th cut, combos for multi-fruit swipes.

`https://hadimustaffa.github.io/airgrab/potong.html` (or `https://localhost:8443/potong.html`).
Single file, laptop webcam only — no phone, no server, no build step.

- **Slice**: the blade is landmark **8** (index tip) mapped through the same mirrored cover-fit as
  the photo handoff, and it only cuts while the tip is moving faster than ~470 px/s (scaled by the
  canvas), so a hand waving hello slices nothing. Collision is point-to-**segment**, not
  point-to-circle, so a fast pass cannot tunnel through a fruit between two 30 fps frames.
- **Speed**: ~30 detections/s for the blade, 60 fps for physics and paint. The trail is the last
  200 ms of samples, drawn tapered, and it is dropped 240 ms after the last sample.
- **Bombs**: instant game over, 550 ms of flash + shake first so it reads as your fault.
- **Fallback**: press and drag with the mouse (or a finger on a touchscreen) cuts exactly the same
  way at a lower speed gate — the game is playable with the camera denied or the room dark.
- **Debug**: `?diag=1` overlays fps / detect fps / found% / blade speed; `?nocam=1` skips the camera.
  Console: `__potong.state()`, `spawn(x, y, isBomb)`, `swipe([[x,y],...])`, `hold(true)` to freeze
  physics for a deterministic hit, `dropAll()`, `clear()`, `reset()`.

## Troubleshooting

- **Phone loads nothing** → firewall rule not applied, or phone on a different network
  (mobile data / guest Wi-Fi). Check `https://192.168.68.2:8443/p` loads at all.
- **"Your connection is not private"** → expected: self-signed cert. Advanced → Proceed.
- **Camera blocked** → the page must be HTTPS. Do not open the phone page over `http://`.
- **No hand detected** → hand too far / too dark. 30–60 cm from the front camera works best.
- **Port already in use** → another AirGrab is running; the server now refuses to start twice.
- **PC IP changed** (DHCP) → new IP means a new cert SAN warning and a new QR; regenerate:
  `openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 825 -subj "/CN=airgrab" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1,IP:<new-ip>`"

## Test hooks (no camera needed)

`?nocam=1` runs without a camera. In the console:

```js
__airgrab.state()                 // {mode, camOK, modelReady, phone, laptop, desk}
__airgrab.setPhoto(dataURL)       // phone: load a photo
__airgrab.grab(); __airgrab.throwIt()
__airgrab.palm(x, y)              // laptop: simulate a palm catch
__airgrab.readPhoto(url)          // run the classifier on any still image
```
