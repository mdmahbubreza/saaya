<p align="center">
  <img src="assets/saaya.svg" alt="A walker casts a long shadow on a mountain road at dusk" width="100%" />
</p>

<h1 align="center">Saaya</h1>

<p align="center">
  <strong>Private journey logs and report review in your terminal</strong><br/>
  <em>Safar tumhara, saaya tumhara.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Terminal-Termux-172B38?style=flat-square" alt="Terminal · Termux" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-376C85?style=flat-square" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Storage-SQLite-416963?style=flat-square" alt="Storage · SQLite" />
  <img src="https://img.shields.io/badge/Runtime-Offline-956537?style=flat-square" alt="Offline runtime" />
  <img src="https://img.shields.io/badge/CLI-0.8.0-293B49?style=flat-square" alt="CLI 0.8.0" />
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#screens">Terminal screenshots</a> ·
  <a href="#controls">Controls</a> ·
  <a href="#privacy">Privacy</a>
</p>

**Saaya** lets you record a journey on your phone, review saved Wi-Fi and Bluetooth Low Energy (BLE) summaries, and export a private report. It runs in Termux with Python’s standard library. You can use the entire journey workflow without a sensor report, a separate Saaya APK, root access or external hardware.

> *रास्ते चाहे जो भी हों, अपने सफ़र का हिसाब अपने पास रहे।*

**Can Saaya tell if someone is following you?** No. This version has no live scanner. A saved count cannot identify a person, establish that the same device appeared twice, or tell you whether you are safe.

---

<a id="quick-start"></a>
## 🚀 Clone and run

In Termux, install Git and Python if needed. Use a GitHub account with access to this private repository.

```sh
pkg install git python
git clone https://github.com/mdmahbubreza/saaya.git
cd saaya
python -m saaya
```

That opens the interactive dashboard directly. No `pip install`, build step or API key is required. On Linux or macOS with Git and Python 3.10+ installed, skip the `pkg` line and use `python3` if needed.

**Try the demo first** to see a sample report without creating a session, accessing sensors or saving data.

```sh
python -m saaya dashboard --demo stale
```

To update an existing clone, run these commands inside the repository.

```sh
git pull --ff-only
python -m saaya
```

<a id="screens"></a>
## 🖥️ Inside the terminal

<table>
  <tr>
    <th width="50%">Journey dashboard</th>
    <th width="50%">Data quality review</th>
  </tr>
  <tr>
    <td valign="top"><a href="assets/terminal-journey.svg"><img src="assets/terminal-journey.svg" width="100%" alt="Saaya dashboard showing a closed 20-minute walk of 1,200 metres and the keyboard menu" /></a></td>
    <td valign="top"><a href="assets/terminal-report.svg"><img src="assets/terminal-report.svg" width="100%" alt="Saaya stale demo showing two completed Wi-Fi tests with zero fresh results and a data quality warning" /></a></td>
  </tr>
  <tr>
    <td valign="top">A sample walk saved entirely from the keyboard. No sensor report was imported.</td>
    <td valign="top">The demo shows why a completed test can still contain old results. Neither snapshot has a Wi-Fi result from the last 60 seconds.</td>
  </tr>
</table>

These SVG captures show the running CLI in a host terminal emulator using sample data. Select either image for a larger view.

<a id="controls"></a>
## ⌨️ Your first journey

Press **Enter** after each selection. Try **S → J → F → E → Q**.

| Key | Action |
|---|---|
| **S** | Start a session and select it. |
| **J** | Choose a travel mode. Enter estimated minutes and metres or leave either blank. Confirm with **Y**. |
| **F** | Finish the session. You can still edit journey details later. |
| **E** | Export a new file such as `~/walk.json` or `~/walk.csv`. Existing files are protected. |
| **Q** | Quit. Open sessions remain open. |
| **O** / **R** | Open a saved session by number or refresh the display. |
| **I** | Import a saved aggregate JSON report into an open session. |
| **D** | Delete the selected session after typing `DELETE`. |
| **N** | Request an optional local review reminder if Termux:API is available. |

## ✨ What Saaya can review

- **Your journey** includes a travel mode, estimated time and distance. You supply these details yourself.
- **Saved reports** show cached and fresh Wi-Fi access-point counts and BLE advertisement event counts. One device can produce many events.
- **Data quality** flags empty caches, stale results, incomplete tests and identical consecutive imports. Missing observations stay separate from zero counts.
- **History and exports** let you reopen earlier sessions and create JSON or CSV summaries. The dashboard omits session IDs and management timestamps from exports.

## ⚙️ How it works

```mermaid
flowchart LR
    A[Journey entered in Termux] --> C[(Local SQLite)]
    B[Optional saved report] --> V[Validate fields and counts]
    V --> C
    C --> D[Terminal dashboard]
    D --> E[Optional JSON or CSV export]
    F[Synthetic demo] --> G[In-memory preview]
```

### Useful commands

Run these from the cloned directory. Replace `SESSION_ID` with an ID from `history`. The last two commands require an existing aggregate report.

```sh
python -m saaya --help
python -m saaya doctor
python -m saaya dashboard --once
python -m saaya history
python -m saaya report SESSION_ID
python -m saaya feasibility trial.json
python -m saaya field-test trial-*.json
```

Missing optional helpers in `doctor` do not block the dashboard. The optional GPS quality check and Android notification helper require Termux:API. Neither runs automatically.

<a id="privacy"></a>
## 🔐 Privacy and storage

Sessions stay in `~/.local/share/saaya/sessions.sqlite3` by default, or under `XDG_DATA_HOME` when set. Use private storage. SQLite data is not separately encrypted. Saaya does not store routes, device addresses, phone numbers or owner identities.

You can remove a session with **D**. To remove all sessions closed at least 30 days ago, run `python -m saaya session purge-expired --yes`. Exports are independent files and remain until you delete them.

## 🧰 Development

| Component | Location |
|---|---|
| Terminal commands and dashboard | [saaya/cli.py](saaya/cli.py) · [saaya/dashboard.py](saaya/dashboard.py) |
| Validation and summaries | [saaya/feasibility.py](saaya/feasibility.py) · [saaya/analysis.py](saaya/analysis.py) |
| Storage, journeys and exports | [saaya/sessions.py](saaya/sessions.py) · [saaya/journey.py](saaya/journey.py) · [saaya/export.py](saaya/export.py) |
| Tests and optional packaging | [tests](tests/) · [Terminal guide](docs/TERMINAL.md) |

```sh
python -m unittest discover -s tests -q
```

See the [dashboard guide](docs/DASHBOARD.md), [session design](docs/SESSIONS.md), [journey and exports guide](docs/JOURNEY.md), [architecture](docs/ARCHITECTURE.md) and [roadmap](docs/ROADMAP.md).

Earlier research drew inspiration from [Kismet](https://github.com/kismetwireless/kismet) and [Chasing Your Tail NG](https://github.com/ArgeliusLabs/Chasing-Your-Tail-NG). Neither is a dependency.

---

<p align="center">
  <strong>Saaya · साया</strong><br/>
  <em>Safar tumhara, saaya tumhara.</em>
</p>
