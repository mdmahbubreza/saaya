# Saaya 0.11.0 terminal guide

Run `python -m saaya` from the checkout with Python 3.10 or newer. An interactive terminal opens the menu. Redirected input or output shows help when no arguments are supplied. Use `python -m saaya dashboard --once` for scripts.

## Terminal appearance

Compatible interactive terminals use ANSI colours and display a live countdown during timed Wi-Fi checks. Menus adapt to the terminal width. Green denotes successful technical operations only; amber denotes review or data limitations, and red denotes unavailable capabilities or errors. All important states are also labelled in text.

Run `python -m saaya --plain` or set `NO_COLOR=1` to disable colours and in-place countdown updates. Place `--plain` before the subcommand, for example `python -m saaya --plain doctor`. Non-interactive output is automatically plain. JSON output remains machine-readable.

## Optional standalone command

From the repository run `python -m saaya install`. This packages the Python code locally without downloading dependencies. It creates `$PREFIX/bin/saaya` under the standard Termux prefix, or `~/.local/bin/saaya` elsewhere. Follow any PATH guidance printed by the installer. Run `saaya` from any directory.

After a Git update, repeat `python -m saaya install` from the checkout to refresh the installed copy. A managed command can be upgraded in place. An existing unrelated executable, a symlink or an earlier pip entry point is left alone. You can always run directly from the checkout.

To remove the managed command, use `saaya uninstall --yes`. This keeps the checkout, sessions and exports. A command installed by another tool must be managed separately.

## Portable build

```sh
python scripts/build-terminal.py
python dist/saaya-0.11.0.pyz --version
python dist/saaya-0.11.0.pyz dashboard --demo mixed
```

The build writes a Python zip archive with a fixed list of runtime sources and prints its SHA-256 checksum. It refuses to overwrite an existing build. Supply a fresh output path if needed. The archive runs with Python 3.10+ and can also install itself with `python dist/saaya-0.11.0.pyz install`. No private data, Kotlin files, screenshots or development tests are bundled.

## Verification

Run `python -m unittest discover -s tests -q` for the standard library tests. To also verify the optional Python wheel, use `sh scripts/check-install.sh` on a development machine with pip, venv, setuptools and wheel available.

For a Termux smoke test, run the README clone commands, select **S**, **J**, choose a mode and confirm. Finish with **F**, export a new file using **E**, and quit with **Q**. Run `python -m saaya history` and check the closed session. Reopen the menu with **O** after starting the CLI again. Delete the sample session and its export separately if desired.

The host tests simulate a Termux prefix and verify the installed executable. They do not verify physical handset behavior. Android app development and APK builds are outside the terminal release.
