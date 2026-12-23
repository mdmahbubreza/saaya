# Saaya

Experimental, offline-first personal safety awareness software for a single unrooted Android phone.

Saaya uses a terminal interface in Termux. The initial milestone checks whether the local environment is suitable for future, user-initiated sensor features. It does not scan nearby devices, determine whether someone is following you, or certify safety.

## Quick start (Phase 1)

Install Termux and (optionally) the matching Termux:API add-on from the same supported distribution source. In Termux:

```sh
pkg install python git
# Optional, if the matching Termux:API add-on is installed
pkg install termux-api
```

Clone this private repository using your authorized GitHub credentials or transfer an authorized copy to your phone. Do not enter GitHub credentials into Saaya.

From the repository directory:

```sh
python -m saaya doctor
python -m saaya doctor --json
python -m saaya --help
```

Optional installation (Python 3.10+):

```sh
python -m pip install --no-build-isolation .
saaya doctor
```

The doctor checks command availability, Android API level when accessible, and whether the process appears to be running under Termux. A present command is not proof that an Android permission, usable sensor, or fresh observation is available.

## Development

```sh
python -m unittest discover -s tests -v
```

See [architecture](docs/ARCHITECTURE.md), [roadmap](docs/ROADMAP.md), and [Android test checklist](docs/ANDROID_TEST.md).

## Privacy and safety

No network access, account, root, external sensors, location collection, wireless observation collection or background scanning is required by this milestone. Future work must use bounded, user-initiated operations, communicate limitations and avoid persistent identifiers or identifying individuals. Android's built-in unwanted-tracker protections should remain enabled.

References: [Kismet](https://github.com/kismetwireless/kismet), [Chasing Your Tail NG](https://github.com/ArgeliusLabs/Chasing-Your-Tail-NG), [Termux:API](https://github.com/termux/termux-api). No upstream code is incorporated at this stage.
