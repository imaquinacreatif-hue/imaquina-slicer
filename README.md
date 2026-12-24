**English** · [Español](README.es.md) · [Français](README.fr.md)

# <img src="assets/alebrije-logo.png" alt="Alebrije" height="46" align="top" /> Alebrije Slicer

**The all-in-one slicer for the Snapmaker U1 — from the downloaded file to the monitored print, without ever leaving the program.**

![version](https://img.shields.io/badge/version-1.0-2da44e) ![Windows](https://img.shields.io/badge/Windows-0969da) ![Snapmaker U1](https://img.shields.io/badge/Snapmaker%20U1-8250df) ![AGPL-3.0](https://img.shields.io/badge/AGPL--3.0-57606a)

<p align="center">
  <img src="assets/00-intro.gif" alt="Alebrije Slicer" width="820" />
</p>

Alebrije Slicer brings the entire multicolor 3D-printing workflow into a single application —import, convert, color, tune, slice, send and monitor— so you never have to jump between programs, browser tabs or the machine's own screen. Seven advantages sum it up:

### Contents

1. [One program, any model — automatic profile conversion](#p1)
2. [Up to three models at once — one slicer, three beds](#p2)
3. [Clear color management — your real colors, or automatic matching](#p3)
4. [Machine settings, inside the same program](#p4)
5. [Cameras and G-code modules — see and understand the print as it happens](#p5)
6. [AI monitoring](#p6)
7. [Spools, inventory and costs in real time](#p7)
- [System requirements](#requisitos)

---

<a id="p1"></a>

## 1. One program, any model — automatic profile conversion

Module: ![Module: Slicer](https://img.shields.io/badge/Module-Slicer-11182a?style=flat-square)

Download whatever model you like, from wherever you like —a model repository, a marketplace, or a file someone sent you— and open it directly. Alebrije Slicer recognizes the format (STL, 3MF, OBJ, even projects that already come painted) and **builds the right Snapmaker U1 profile on its own**: nozzles, bed, speeds and temperatures ready from the first second.

No more conversion bridges, no profiles to import by hand, no second program just to “translate” the file. Where other workflows force you to chain tools together and guess which setting matches your machine, here you **just open it and go**: the model lands on the bed with the official profile already applied.

<p align="center">
  <img src="assets/01-importar.gif" alt="From the MakerWorld-downloaded model to slicing, without leaving the program — real process, sped up." width="820" />
  <br /><sub><em>From the MakerWorld-downloaded model to slicing, without leaving the program — real process, sped up.</em></sub>
</p>

---

<a id="p2"></a>

## 2. Up to three models at once — one slicer, three beds

Module: ![Module: Slicer](https://img.shields.io/badge/Module-Slicer-11182a?style=flat-square)

Work on **up to three different models at the same time**, each on its own bed, with independent positions, copies, colors and slicing. And each model can hold **several modeling plates** —in the example, a rocket split across six plates (hull, engines, fins, supports…)— organized without losing sight of the whole.

While one bed is printing, Alebrije Slicer **protects your work**: it won't let you accidentally send another plate's print to that same machine while it's busy. But you *can* open and review the **already-sliced** model on the other beds to know in advance **how much filament it will use and how long it will take**, and leave it ready to send the moment the printer is free.

You switch between beds with a click and never lose one bed's work by touching another — the difference between a tidy desk with three projects open and having to close one to start another.

> Note: these “beds” aren't the trays of a single file, but three complete workspaces living in the same slicer.

<p align="center">
  <img src="assets/02-camas.gif" alt="Switching between beds with the models already sliced — real process, sped up." width="820" />
  <br /><sub><em>Switching between beds with the models already sliced — real process, sped up.</em></sub>
</p>

<p align="center">
  <img src="assets/02-placas-camas.png" alt="Beds bar: Bed 1 (Jaguar) printing + Bed 2 (Starship, 6 plates) — 2 of 3 in use." width="820" />
  <br /><sub><em>Beds bar: Bed 1 (Jaguar) printing + Bed 2 (Starship, 6 plates) — 2 of 3 in use.</em></sub>
</p>

<p align="center">
  <img src="assets/02-tres-camas.png" alt="Each printer supports up to 3 beds; here loading a model into the second." width="820" />
  <br /><sub><em>Each printer supports up to 3 beds; here loading a model into the second.</em></sub>
</p>

---

<a id="p3"></a>

## 3. Clear color management — your real colors, or automatic matching

Module: ![Module: Slicer](https://img.shields.io/badge/Module-Slicer-11182a?style=flat-square)

The colors you see on screen are the real colors loaded in your printer. Alebrije Slicer **reads the palette loaded in each slot** and lets you assign every zone of the model to the color you actually have mounted —or let the program do the **automatic match to the closest color** among the ones registered.

Every part and every painted zone is identified separately: you select a zone, it highlights, and you send it to whichever slot you want (T1, T2, T3…). If the model already came painted, Alebrije keeps those source zones and only asks you to decide which real material they go to. Where other solutions make you match colors blind and cross your fingers that they line up with the spool, here **what you design is exactly what comes off the machine**.

**Color mixes:** need a color you don't have on a spool? Alebrije Slicer builds a **mix** from two or more real filaments —say “60% T1 + 40% T2”— that the printer alternates layer by layer, and offers it as **one more color** you can assign to any part —or any painted zone— of the model. It slices with the real Snapmaker Orca engine, and the **Results** tab tells you up front **how many toolhead changes** the print will make, so you know what it entails.

<p align="center">
  <img src="assets/03-colores.gif" alt="Color management in action — painting by zones and assigning slots, with the slicing sped up (real process)." width="820" />
  <br /><sub><em>Color management in action — painting by zones and assigning slots, with the slicing sped up (real process).</em></sub>
</p>

<p align="center">
  <img src="assets/03b-mezclas.gif" alt="Color mixes: a new color made from several real filaments, applied to the part — sliced with the Snapmaker Orca engine." width="820" />
  <br /><sub><em>Color mixes: a new color made from several real filaments, applied to the part — sliced with the Snapmaker Orca engine.</em></sub>
</p>

<p align="center">
  <img src="assets/03-colores-pantalla.png" alt="The model's color screen: paint by areas, change color per slot, or use the closest colors." width="820" />
  <br /><sub><em>The model's color screen: paint by areas, change color per slot, or use the closest colors.</em></sub>
</p>

<p align="center">
  <img src="assets/03-colores-asignacion.png" alt="Each of the model's source colors is assigned to a real printer slot, zone by zone." width="820" />
  <br /><sub><em>Each of the model's source colors is assigned to a real printer slot, zone by zone.</em></sub>
</p>

---

<a id="p4"></a>

## 4. Machine settings, inside the same program

Module: ![Module: Printers](https://img.shields.io/badge/Module-Printers-11182a?style=flat-square)

Nozzle and bed temperatures, fan speeds, print pace… everything is adjusted **from Alebrije Slicer's Printers module**. No need to open Fluidd in a browser or fiddle with the printer's screen: you tap the target value, edit it, and the machine obeys, with the real figures in view (actual / target and the heating status by color).

That way you fine-tune on the fly whatever the material or the part calls for —bump a fan up, bring a temperature down— without leaving the program where you slice and monitor. It's having the printer's control panel built in, instead of scattered across three different interfaces.

<p align="center">
  <img src="assets/04-ajustes-vivo.png" alt="Printers module: edit temperatures (actual/target) and each fan's speed live." width="820" />
  <br /><sub><em>Printers module: edit temperatures (actual/target) and each fan's speed live.</em></sub>
</p>

<p align="center">
  <img src="assets/04-ajustes-perfil.png" alt="And to make it permanent, the print profile settings are saved from the slicer itself." width="820" />
  <br /><sub><em>And to make it permanent, the print profile settings are saved from the slicer itself.</em></sub>
</p>

---

<a id="p5"></a>

## 5. Cameras and G-code modules — see and understand the print as it happens

Module: ![Module: Cameras](https://img.shields.io/badge/Module-Cameras-11182a?style=flat-square) ![Module: G-code](https://img.shields.io/badge/Module-G--code-11182a?style=flat-square)

**Cameras module:** the live view of what's happening on the bed, with recording and timelapse, so you see the real print without getting up, alongside the stats and temperatures of the running job.

**G-code module:** a simulation of the toolpath that runs **in step with the printer**, layer by layer (for example “layer 82/245”), with the real G-code colors, the current temperature of each toolhead and the progress reported by the machine. That way you compare what it *should* be doing with what the camera shows it *is* doing.

Together they give you something usually split between the machine's screen and a separate app: **seeing and understanding the print from the same place where you prepared it**.

<p align="center">
  <img src="assets/05-gcode.png" alt="G-code module: the simulation advances in step with the printer, layer 82/245, with real per-toolhead temperatures." width="820" />
  <br /><sub><em>G-code module: the simulation advances in step with the printer, layer 82/245, with real per-toolhead temperatures.</em></sub>
</p>

<p align="center">
  <img src="assets/05-camara.png" alt="Live camera of the running job, with times, speed, slot and estimated consumption." width="820" />
  <br /><sub><em>Live camera of the running job, with times, speed, slot and estimated consumption.</em></sub>
</p>

---

<a id="p6"></a>

## 6. AI monitoring

Module: ![Module: Cameras](https://img.shields.io/badge/Module-Cameras-11182a?style=flat-square)

> ⚠️ **In development** — we can't yet promise or guarantee it works 100%.

Alebrije Slicer includes an **AI monitoring** system that watches the camera during the print to catch failures —spaghetti, bed detachment, jams— and warn you before a failed print wastes hours of work and material.

During setup, the assistant guides you through calibrating the camera (framing the bed, reference points) so the AI has a solid base to watch from. It's a layer of peace of mind built for long, unattended prints. We're still refining its accuracy; that's why we present it as an evolving feature and not a closed promise.

<p align="center">
  <img src="assets/06-ia.png" alt="AI monitoring setup during printer onboarding." width="820" />
  <br /><sub><em>AI monitoring setup during printer onboarding.</em></sub>
</p>

<p align="center">
  <img src="assets/06-calibracion.png" alt="Real camera calibration to give the AI a solid reference of the bed." width="820" />
  <br /><sub><em>Real camera calibration to give the AI a solid reference of the bed.</em></sub>
</p>

---

<a id="p7"></a>

## 7. Spools, inventory and costs in real time

Module: ![Module: Spools](https://img.shields.io/badge/Module-Spools-11182a?style=flat-square) ![Module: Costs](https://img.shields.io/badge/Module-Costs-11182a?style=flat-square)

Alebrije Slicer keeps track of **how much filament you have left on each spool**, where it's mounted and what it's been used on: remaining weight, percentage, inventory value and price per spool. No more guessing whether you'll make it to the end of the part.

And while you print, the **Costs module calculates in real time** what that job has spent so far —filament, wear, electricity, maintenance— and what the machine has spent this month. You know the real cost of each piece, not a back-of-the-napkin estimate.

> 🔔 Coming soon: a **notifications** module to alert you to low spools, finished prints and monitoring alerts.

Few tools in the field cross slicing with inventory and accounting; here the *business* of printing —what you have, what you spend, what it costs— lives in the same program as the print.

<p align="center">
  <img src="assets/07-bobinas.png" alt="Spools module: filament left per slot, weight, percentage and inventory value." width="820" />
  <br /><sub><em>Spools module: filament left per slot, weight, percentage and inventory value.</em></sub>
</p>

<p align="center">
  <img src="assets/07-costos.png" alt="Costs module: live spend of the running print and of the month." width="820" />
  <br /><sub><em>Costs module: live spend of the running print and of the month.</em></sub>
</p>

---

<a id="requisitos"></a>

## 💻 System requirements

| | Minimum | Recommended |
|---|---|---|
| **OS** | Windows 10 (64-bit) | Windows 11 (64-bit) |
| **Processor** | 2-core x64 | 4-core x64 or better (slices faster) |
| **Memory (RAM)** | 4 GB | 8 GB or more |
| **Graphics** | OpenGL 3.3 capable (3D view) | Dedicated GPU |
| **Disk space** | ~2 GB free | — |
| **Download** | ~0.95 GB installer (all-in-one, offline) | — |
| **Connection** | Local network (Wi-Fi or Ethernet) for the Snapmaker U1 | — |

### 📦 What it installs on your PC

The installer is **all-in-one and works offline** — you don't need to download anything else. So you know exactly what it sets up on your machine:

**Only if your PC doesn't already have them** (Windows system components):
- **Microsoft Edge WebView2 Runtime** — the engine that renders the interface.
- **.NET Framework 4.8**
- **Visual C++ Redistributable (x64)**

**Always, but isolated for Alebrije Slicer** (without touching your other programs or versions):
- **Python 3.13**, in the app's own folder (it does not change the Windows PATH or any other Python you may have).
- The **libraries** it uses for monitoring (computer vision and video).
- The **slicing engine** (Snapmaker Orca) and the **AI monitoring model**.

> ℹ️ If your PC is installing **.NET** for the first time, Windows may ask you to restart. Run the installer again afterwards and it will continue.

### ▶️ First launch — "Windows protected your PC"

The first time you run the installer, Windows may show a blue **"Windows protected your PC"** screen. This is normal: it appears because the installer isn't code-signed yet, **not because it's unsafe**. To continue:

1. Click **More info**.
2. Click **Run anyway**.
3. Accept the **User Account Control (UAC)** prompt and the installation continues.

<p align="center">
  <img src="assets/smartscreen.png" alt="Getting past the Windows SmartScreen warning: click More info, then Run anyway, then accept UAC." width="820" />
</p>

> You only see this on the first launch. If your antivirus also flags an unknown publisher, allow Alebrije Slicer the same way.

## Credits & acknowledgements

Alebrije Slicer builds on and interoperates with great open-source work:

- **[Snapmaker Orca](https://github.com/Snapmaker/OrcaSlicer)** / **[OrcaSlicer](https://github.com/SoftFever/OrcaSlicer)** — the slicing engine (AGPL-3.0).
- **[Klipper](https://github.com/Klipper3d/klipper)** and **[Moonraker](https://github.com/Arksine/moonraker)** — printer firmware and API used for live monitoring.
- **[mUlt1ACE+](https://github.com/decay71/multiACE)** by **decay71** — Alebrije Slicer's extended multi-material feature generates **G-code compatible** with mUlt1ACE+ (which you install separately on the printer). Alebrije Slicer does **not** bundle or redistribute its code or firmware. Thanks to decay71 for their work in the Snapmaker U1 ecosystem.

Trademarks and brand names (Snapmaker, Flashforge, Creality, MultiACE+, Panda Breath, and others) belong to their respective owners. Alebrije Slicer is not affiliated with or endorsed by them. See [`NOTICE.md`](NOTICE.md) and [`LICENSE`](LICENSE).

---

<p align="center"><sub>Alebrije Slicer · Snapmaker U1 · Windows · AGPL-3.0</sub></p>
