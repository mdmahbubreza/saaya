<p align="center">
  <img src="assets/saaya.svg" alt="A walker casts a long shadow on a mountain road at dusk" width="100%" />
</p>

<h1 align="center">Saaya</h1>

<p align="center">
  <strong>Private walk check-ins and multi-sensor context in Termux</strong><br/>
  <em>Safar tumhara, saaya tumhara.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Terminal-Termux-172B38?style=flat-square" alt="Terminal · Termux" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-376C85?style=flat-square" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Storage-SQLite-416963?style=flat-square" alt="Storage · SQLite" />
  <img src="https://img.shields.io/badge/Runtime-Offline-956537?style=flat-square" alt="Offline runtime" />
  <img src="https://img.shields.io/badge/CLI-0.12.0-293B49?style=flat-square" alt="CLI 0.12.0" />
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#screens">Terminal screenshots</a> ·
  <a href="#controls">Controls</a> ·
  <a href="#privacy">Privacy</a>
</p>

**Saaya** is a terminal tool for one Android phone. Check in on a walk, mark a concern, and decide whether to keep a local summary. With a compatible Termux:API service, you can also compare recent Wi-Fi results manually or on a timer. No root access or external hardware is required. The terminal-only checks need no Saaya APK; BLE testing optionally uses a separate Android companion.

> *रास्ते चाहे जो भी हों, अपने सफ़र का हिसाब अपने पास रहे।*

**Can Saaya tell if someone is following you?** No. A repeated access point can be a router or a shared hotspot. Ordinary phones may be invisible. Never wait for a result if you feel unsafe. Saaya does not contact anyone.

---

<a id="quick-start"></a>
## 🚀 Clone and run

In Termux, install Git and Python if needed, then run Saaya from the cloned folder.

```sh
pkg install git python
git clone https://github.com/mdmahbubreza/saaya.git
cd saaya
python -m saaya
```

That opens the interactive dashboard directly. No `pip install`, build step or API key is required. On Linux or macOS with Git and Python 3.10+ installed, skip the `pkg` line and use `python3` if needed.

**Try the walk demo first** to see how the terminal handles a repeated signal. The second demo shows a stale report. Both use synthetic data and leave your history untouched.

```sh
python -m saaya walk --demo
python -m saaya dashboard --demo stale
```

To update an existing clone, run these commands inside the repository.

```sh
git pull --ff-only
python -m saaya
```

## ⏱️ Automatic monitoring

From the cloned folder, run the following with a compatible Termux:API service and Wi-Fi permissions.

```sh
python -m saaya walk --auto
```

Press **Y** and Enter to confirm. Saaya checks the Android Wi-Fi cache immediately, then about every two minutes. It stops after ten attempts or 20 minutes, whichever comes first. **Press Enter to stop early.** Review the summary, then choose **S** to save or **Q** to discard. No data is saved automatically.

Keep the Termux session active. The live display shows an attempt progress bar, accepted sample messages and a countdown until the next planned read. The bar measures attempts, not coverage or safety. The countdown refreshes about every five seconds in a compatible interactive terminal. Saaya displays repeat notices in the terminal. It does not start a background service, verify movement or guarantee screen-off coverage. See [setup and timer behavior](docs/WALK.md#automatic-monitoring).

## Multi-sensor context

Press **M** in the dashboard or walk menu to run an explicit context check,
or use these commands:

```sh
python -m saaya sensors --demo
python -m saaya sensors --yes
python -m saaya sensors --yes --only gps motion
python -m saaya sensors --yes --only cellular --json
```

With Termux:API and appropriate permissions, Saaya can review fresh Wi-Fi
cache counts, coarse own-device GPS displacement, a short linear acceleration
sample, and cellular registration/technology counts. The optional BLE path
uses the existing [Android companion](android/README.md) to export a 10-second
aggregate advertisement count:

```sh
python -m saaya sensors --yes --ble-report ~/storage/downloads/saaya-feasibility.json
```

The terminal distinguishes current checks (possibly cached), partial data,
unverified BLE imports and unavailable sources. Only own-device movement
cues are combined; radio counts remain separate and no safety score is produced.
The context check saves nothing and does not run in the existing Wi-Fi
timer. See the [sensor setup and limitations](docs/SENSORS.md).

## 🚶 Start a walk

Run `python -m saaya walk` or press **W** on the dashboard. Only use the menu when stopped somewhere safe.

| Walk key | What happens |
|---|---|
| **C** / **!** | Check in or mark a concern. Both work with plain Termux. |
| **T** | Read how to find Android's unknown tracker alerts. |
| **W** / **A** | Check the Wi-Fi cache once or start a timed run. |
| **R** | Review your counts. |
| **M** | Run a separate, unsaved sensor context check. |
| **S** / **Q** | Confirm a local save or discard the walk. |

**Optional Wi-Fi mode** requires `termux-wifi-scaninfo`, a compatible Termux:API service and Android permissions. Run `python -m saaya doctor --check-wifi --yes` for one test read. This processes addresses temporarily in memory. Plain Termux users can skip it.

Three accepted samples within 20 minutes can produce a **REVIEW** notice if a Wi-Fi access point appears in all three. Samples need fresh results, at least 90 seconds between reads and enough change in the surrounding networks. These thresholds are experimental. See [setup, limitations and phone checks](docs/WALK.md).

<p align="center">
  <a href="assets/terminal-walk.svg"><img src="assets/terminal-walk.svg" alt="Synthetic three-sample walk with an amber repeat review notice" width="540" /></a>
</p>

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

<p align="center">
  <a href="assets/terminal-auto.svg"><img src="assets/terminal-auto.svg" alt="Automatic monitoring with one attempted read, one accepted sample and a live two-minute countdown" width="540" /></a>
</p>

These SVG previews were rendered from actual CLI output captured in a host terminal with sample data. The automatic monitoring preview uses a simulated Wi-Fi helper, not live Android sensor results. Select an image for a larger view.

### Terminal appearance

The dashboard uses cyan headings and keyboard shortcuts, green for successful technical operations, amber for review notices or limited data, and red for unavailable features or errors. Colour never indicates whether you are safe. Menus adapt to narrow screens without installing a UI library.

For plain text and no in-place countdown, put `--plain` before the command. Redirected output automatically uses plain text, and the `NO_COLOR` environment variable is respected.

```sh
python -m saaya --plain dashboard
python -m saaya --plain walk --auto
NO_COLOR=1 python -m saaya
```

The same checks, warnings and stop controls are available in plain mode.

<a id="controls"></a>
## ⌨️ Dashboard controls

Press **Enter** after each selection. Try **S → J → F → E → Q**.

| Key | Action |
|---|---|
| **W** / **T** | Start a separate walk or view Android tracker help. |
| **M** | Run a foreground sensor context check. |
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
    W[Manual check-ins and optional timed Wi-Fi checks] --> M[In-memory review]
    M -->|Save counts on request| C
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

Sessions stay in `~/.local/share/saaya/sessions.sqlite3` by default, or under `XDG_DATA_HOME` when set. Use private storage. SQLite data is not separately encrypted. A walk uses a fresh random key to compare access points in memory. Only counts and session bookkeeping are saved on confirmation. Saaya does not write routes, network names, device addresses, comparison keys or personal identities to the database.

You can remove a session with **D**. To remove all sessions closed at least 30 days ago, run `python -m saaya session purge-expired --yes`. Exports are independent files and remain until you delete them.

## 🧰 Development

| Component | Location |
|---|---|
| Terminal style and responsive controls | [saaya/terminal.py](saaya/terminal.py) |
| Terminal commands and dashboard | [saaya/cli.py](saaya/cli.py) · [saaya/dashboard.py](saaya/dashboard.py) |
| Multi-sensor context | [saaya/sensors.py](saaya/sensors.py) · [Sensor guide](docs/SENSORS.md) |
| Walk and optional cache reader | [saaya/walk.py](saaya/walk.py) · [saaya/wifi.py](saaya/wifi.py) |
| Validation and summaries | [saaya/feasibility.py](saaya/feasibility.py) · [saaya/analysis.py](saaya/analysis.py) |
| Storage, journeys and exports | [saaya/sessions.py](saaya/sessions.py) · [saaya/journey.py](saaya/journey.py) · [saaya/export.py](saaya/export.py) |
| Tests and optional packaging | [tests](tests/) · [Terminal guide](docs/TERMINAL.md) |

```sh
python -m unittest discover -s tests -q
```

**Validation** covers host tests and synthetic helper responses. Physical Termux trials and real-world accuracy measurements are pending.

See the [dashboard guide](docs/DASHBOARD.md), [session design](docs/SESSIONS.md), [journey and exports guide](docs/JOURNEY.md), [architecture](docs/ARCHITECTURE.md) and [roadmap](docs/ROADMAP.md).

Earlier research drew inspiration from [Kismet](https://github.com/kismetwireless/kismet) and [Chasing Your Tail NG](https://github.com/ArgeliusLabs/Chasing-Your-Tail-NG). Neither is a dependency.

---

<p align="center">
  <strong>Saaya · साया</strong><br/>
  <em>Safar tumhara, saaya tumhara.</em>
</p>
