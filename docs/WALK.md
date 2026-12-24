# Foreground walks in Termux

Start with `python -m saaya walk` in a terminal, or select **W** on the dashboard. You can also use `python -m saaya walk --demo` to run three synthetic stops without Android access or saved data.

**Saaya cannot determine whether someone is following you.** If you feel unsafe, move to a safe public place and contact someone you trust or local emergency services. Do not wait for more samples. Saaya sends no messages and does not call anyone.

## Plain Termux

Use the menu only while stopped somewhere safe. Choose a letter and press Enter.

| Key | Effect |
|---|---|
| C | Record one manual check-in. |
| ! | Mark a concern, counted as one manual check-in, and show immediate guidance. |
| T | Show instructions for Android's built-in unknown tracker alerts. |
| A | Offer a timed run of up to ten cache reads. |
| W | Ask before reading the Android Wi-Fi cache once. This is optional. |
| R | Review this walk's counts. |
| S | Review and confirm saving a new closed session. |
| Q | Discard this unsaved walk. At the walk menu, Ctrl+C or EOF also exit without saving. |

The dashboard selects a saved walk automatically. Use **J** to add travel details or **E** to export a summary. From the command line use `python -m saaya history`, followed by `python -m saaya report SESSION_ID`. Starting a walk leaves other sessions alone.

Only **W** and **A** need a Wi-Fi helper. A concern is your own observation. Saaya never converts check-ins into a risk score. It does not install a background service, count missed check-ins, send alerts to contacts or monitor your route.

## Optional Wi-Fi cache comparison

For the standard Termux setup this requires the compatible [Termux:API add-on](https://github.com/termux/termux-api) signed for your Termux distribution, plus the terminal client. If you want to use only Termux without another add-on, skip this section. Saaya needs no custom APK.

```sh
pkg install termux-api
python -m saaya doctor
python -m saaya doctor --check-wifi --yes
```

The first diagnostic checks commands and environment markers. The second asks the helper for one cache read. It briefly processes Wi-Fi addresses in memory and prints no addresses. Add `--json` for structured output. An exit status of 0 means one usable sample. Status 1 means unavailable or sparse data. Status 2 indicates invalid command arguments. A readiness check never becomes a saved stop.

If the read fails, check the matching add-on and client, Wi-Fi and Android location settings, and the permissions you choose to grant to Termux:API. A successful command can still return an empty or stale cache. Saaya does not change permissions or force a scan. If the feature is unavailable you can continue manual check-ins.

## Automatic monitoring

Use `python -m saaya walk --auto` or press **A** in an existing walk. Confirm with **Y** and Enter. The approval applies to one timed run. Declining returns to the walk menu without accessing the cache. An interactive terminal is required. There is no unattended start option.

- Saaya reads the cache once immediately and waits two minutes after each read before trying again. It stops at ten attempts, a 20-minute deadline for starting reads, or the walk limit. It never forces a fresh scan. A skipped sample still uses one attempt.
- The progress bar counts attempts, including skipped reads. The live countdown is an approximate time until the next scheduled check, refreshed about every five seconds. It is not a coverage or safety score. Use `python -m saaya --plain walk --auto` to keep ordinary text updates instead.
- Press **Enter** to stop. If a helper is active it can take up to its 10-second timeout to return. During the timed loop **Ctrl+C** also stops the timer. You can then use the walk menu. **S** saves after confirmation. **Q** discards the unsaved walk. Terminating the process loses unsaved counts.
- Leave Termux active. The loop only runs inside that terminal process. Switching apps or locking the screen may delay or suspend it. Saaya cannot determine whether the Android display is visible. It stops if a check is over 30 seconds late instead of replaying missed checks. It does not restart automatically.
- Missing helpers, helper errors or unusable permissions stop the timer. Empty or stale caches may improve, so Saaya tries again at the next scheduled time. Watch for the accepted sample count. Zero accepted samples means no usable coverage.
- Manual and automatic readings within the same walk share a comparison window. Restarting the timer asks again and retains the existing walk. For an independent comparison, end the walk and start another.
- A **REVIEW** notice appears only in the terminal. Timed samples do not establish that you moved. Even stationary phones can see changing Wi-Fi results. No Android notification, message or call is sent by this mode.

### Interpreting a walk

For manual sampling at an ordinary stop, choose **W** and confirm. Repeat only when already stopped somewhere else during the same walk. Do not make a detour to test a result. No location data is needed or used to verify movement.

- The helper provides the most recent Android scan cache. Saaya accepts entries at most 60 seconds old using Android's boot-relative timestamp. It rejects future timestamps, invalid or placeholder addresses and duplicates. Unsupported clocks produce an unavailable result.
- Each sample needs at least three distinct usable access points. Two accepted reads must be at least 90 seconds apart. For each of the previous two eligible samples, the number of shared entries divided by the number in their union must be at most one third. This filters similar caches but cannot prove a change of place.
- With three accepted samples within 20 minutes, Saaya checks for an exact access-point address present in all three. **REVIEW** indicates at least one such repeat. Windows can overlap. Two matching windows could involve different signals.
- The result is experimental. A stationary router, a bus hotspot or your own equipment can repeat. Ordinary phones may not advertise a Wi-Fi access point. Changing addresses, weak reception, sparse coverage and OS restrictions can hide repeats. No match cannot rule out a risk. The thresholds are engineering choices without measured detection accuracy.

### Separate Android tracker protection

For supported Bluetooth trackers, search Android Settings for **Unknown tracker alerts**. Review any existing notification, or use **Scan now** for a manual check. A manual result may be a nearby misplaced item. Saaya does not access Android notifications or perform this scan. See [Android's unknown tracker guide](https://support.google.com/android/answer/13658562).

## Data lifetime

The optional helper can return network names and addresses. Saaya reads its output through a bounded pipe, discards unused fields and replaces addresses with keyed values for the current walk. A new random key is used for each walk. No linking across walks or address rotation is attempted. The last three accepted sets stay in process memory. Old entries are dropped during comparisons. Ending a walk drops these references. Python cannot promise immediate memory erasure. The helper and Android manage their own data independently.

Saaya accepts up to 50 manual check-ins and accepted Wi-Fi samples combined. It checks a two-hour limit when recording an entry. When the timer ends, the walk stays open for review. Use **Q** or save before leaving. Until saved, a terminated process loses the walk.

A confirmed save writes only five counters and normal session bookkeeping. Creation and closure timestamps both describe when you saved. Optional travel details are separate. Exports include the counters and their limitations. The original report analysis section covers imported files only. Walk counters are separate from imported snapshot counts. Session deletion and expiry remove the associated counters. Exported files remain independent.

## Verification on a phone

1. Try the demo with Wi-Fi off. Expect a clearly marked synthetic repeat. No session is created.
2. Start a walk, press **C**, **!**, **R** and **Q**. Expect two check-ins with one concern and no saved record.
3. Start another walk and save a single check-in. Reopen it, export JSON, and confirm your chosen file contains only summary information. Delete the sample record and export separately.
4. If using the optional helper, run the readiness check. Test an unavailable or empty cache and confirm no stop is added. During normal travel only, check naturally separated stops if convenient. Record whether readings were usable. A successful demo is not handset validation.
5. For a timer check, choose **A** and decline. Confirm no helper ran. Try again, confirm and press Enter after the first read. Verify the timer stops and you can review or discard the walk.

[Android Wi-Fi scan behavior](https://developer.android.com/develop/connectivity/wifi/wifi-scan) · [ScanResult timestamp](https://developer.android.com/reference/android/net/wifi/ScanResult#timestamp) · [Termux Wi-Fi helper](https://github.com/termux/termux-api/blob/master/app/src/main/java/com/termux/api/apis/WifiAPI.java)

## Optional sensor context (M)

Press **M** for an explicit, unsaved [multi-sensor context check](SENSORS.md). It is separate from the timed Wi-Fi loop and does not add a Wi-Fi repeat sample or change the saved five-counter walk summary.
