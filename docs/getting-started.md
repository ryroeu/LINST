---
title: Getting Started
---

# Start developing and testing LINST in VMware Fusion

**First session** · Verify the three desktops, save a clean snapshot of each and record what happens when you double-click an unfamiliar `.linst` file. Stop there if you only have time for setup. You will have a repeatable starting point and the first comparison for the white paper.

LINST is at **M0** in the [development plan](development-plan.md). The repository includes desktop experiments and a [SQLite registry prototype](registry.md) with isolated tests. The installer, packer and watcher come later.

[First session](#first-session) · [Prepare the guests](#prepare-the-guests) · [Choose two apps](#choose-two-apps) · [Docker Desktop](#run-linux-tests-on-the-mac) · [Start development](#start-development) · [Desktop tests](#desktop-tests) · [Flatpak](#flatpak-on-debian) · [Snap](#snap-on-ubuntu) · [Finish M0](#finish-m0)

## First session

### 1. Check the desktop inside each VM

Start with **Fedora** to catch an edition mismatch early. Then check Debian and Ubuntu. Boot from the installed disk, sign in as a regular user and open Terminal **inside the graphical session**. Use Bash for the Linux commands. Run each block in order and investigate unexpected errors before continuing.

| Fusion VM | Target guest | Active desktop | File manager to test | Backend |
| --- | --- | --- | --- | --- |
| Fedora KDE | Fedora 45 KDE Plasma Desktop | KDE Plasma | Dolphin | Flatpak |
| Debian Cinnamon | Debian 13 | Cinnamon | Nemo | Flatpak with first-run setup |
| Ubuntu GNOME | Ubuntu 26.10 | GNOME | Files (Nautilus) | Snap with Store assertion |

```bash
date -Is
grep -E '^(PRETTY_NAME|ID|VERSION_ID|VARIANT_ID)=' /etc/os-release
uname -m
uname -r
printf 'Desktop=%s  Session=%s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE"
python3 --version
df -h "$HOME"
for tool in nemo dolphin nautilus flatpak; do
    if command -v "$tool" >/dev/null; then "$tool" --version; fi
done
if command -v snap >/dev/null; then snap version; fi
```

Look for `aarch64` on all three. Debian and Ubuntu should also report `arm64` from `dpkg --print-architecture`. Desktop names can include prefixes such as `X-Cinnamon` or `ubuntu:GNOME`. Record Wayland or X11 as observed. Open the file manager and check its **About** dialog. An installed file manager alone tells you little about the active session.

**Fedora check.** A VM named “Fedora KDE” can still be running Workstation with GNOME. If you see GNOME, sign out, select your account, choose **Plasma** from the session selector if offered, and sign in again. Check `plasmashell --version` and `dolphin --version`.

If Plasma is missing, save the original state in step 2 before changing anything. You can continue on Debian and Ubuntu while resolving this.

- **Use the existing VM for exploratory tests.** Run `dnf environment list --available`. If the KDE Plasma environment ID is `kde-desktop-environment`, review the proposed packages with `sudo dnf install @kde-desktop-environment` and proceed only if the transaction looks right. Sign out and choose Plasma. Record the guest as Workstation with Plasma added.
- **Match the planned stock comparison.** Keep Workstation intact and use the [Fedora KDE Plasma Desktop](https://fedoraproject.org/kde/download/) **45 aarch64** image in a separate VM. Verify the edition, release and architecture before downloading.

### 2. Save the original state

1. On the Mac, note the Fusion version and the installer ISO filename used for each guest. If uncertain, record “unknown”. A configured virtual DVD can differ from the image used to install the system.
2. Shut down the guest. In Fusion, select the VM and open **Virtual Machine → Snapshots**. Use **Take Snapshot** and name it `00-stock`. Keep any existing snapshot until you know what it contains. If you have already customized the guest, label the snapshot `00-as-found` and record those changes.
3. Boot again. Use the guest's own home directory for all tests. Keep Mac shared folders out of the launcher, Trash and purge tests. A Fusion restore can discard guest changes and cannot undo changes to shared host files.

**Preserve Debian's first run.** Record whether `flatpak` exists. If present, run `flatpak remotes --show-details` and record the scopes. Keep a baseline without Flatpak or Flathub for the M2 setup test. If either is already present, preserve that VM and use a separate clean installation for the missing condition. Leave the existing packages alone.

### 3. Record the first double-click

On each guest, create the same harmless binary sample in a new folder. It only tests the extension. The real file header and container are still undecided.

```bash
probe=$(mktemp -d "$HOME/linst-stock.XXXXXX")
printf '\000LINST extension probe\000' > "$probe/example-app.linst"
printf 'Open this folder in the file manager: %s\n' "$probe"
sha256sum "$probe/example-app.linst"
if command -v xdg-mime >/dev/null; then
    xdg-mime query filetype "$probe/example-app.linst"
fi
```

Double-click in the listed file manager. Record the icon, reported type, app chooser, error or app that opened. Cancel any chooser without saving a default. A chooser is a valid observation. Repeat on the stock snapshot with the real M1 example **before** registering LINST. Keep those two observations separate.

### 4. Save results outside the VM

On the **Mac**, create `docs/test-results/` in the LINST checkout. Use one file per guest, named `debian.md`, `fedora.md` and `ubuntu.md`. Copy this template into each. Add a row per run and keep older observations.

```markdown
# Guest test results

- Image, Fusion version, snapshot and date
- OS, kernel, architecture, desktop, session and file manager versions
- Python, GTK, Flatpak or snapd versions and existing remotes

| Date | Snapshot | Commit or sample SHA-256 | Test | Expected | Observed | Status |
| --- | --- | --- | --- | --- | --- | --- |
| | | | Stock double-click | Record default behavior | | Not run |

## Evidence

Include commands, exact errors, before/after identifiers and follow-up checks.
```

Use **Observed** for baseline behavior. For checks with a defined outcome, use **Pass**, **Partial**, **Fail**, **Not run** or **N/A**. Explain missing evidence. Before restoring a snapshot, copy results and any needed artifacts to the Mac and verify they open. Keep raw logs and large binaries outside Git. Review screenshots and paths for personal details before publishing anything under `docs/`.

**First checkpoint** · You should now have three identified sessions, three recovery points and three file-opening observations, or a specific mismatch to resolve. Develop on Debian first once the environments are ready.

## Prepare the guests

Restore the appropriate baseline for each guest. Use its normal software updater, reboot if needed, then install the test dependencies. On Debian, if your user lacks `sudo`, use the configured administrator account for package installation. Return to the regular desktop user for all tests.

**Debian and Ubuntu**

```bash
sudo apt update
sudo apt install git python3 python3-gi gir1.2-gtk-4.0 python3-cryptography \
    shared-mime-info desktop-file-utils xdg-utils libnotify-bin pkexec
```

**Fedora**

```bash
sudo dnf install git python3 python3-gobject gtk4 python3-cryptography \
    shared-mime-info desktop-file-utils xdg-utils libnotify polkit flatpak
```

**All three** · Use the distribution's system Python. Leave its packages under the control of APT or DNF.

```bash
/usr/bin/python3 - <<'PY'
import sys, gi, cryptography, sqlite3
print('SQLite', sqlite3.sqlite_version)
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gio, Gdk
Gtk.init()
print("Python", sys.version.split()[0], "GTK", Gtk.get_major_version(),
      Gtk.get_minor_version(), "PyGObject", gi.__version__, "cryptography", cryptography.__version__)
assert Gdk.Display.get_default() is not None, "Run this inside the guest desktop"
PY
command -v pkexec
systemctl --user is-active default.target
notify-send 'LINST test' 'Desktop notifications are working'
```

Look for GTK 4, an active user session and a visible notification. If the notification is absent, check notification history and Do Not Disturb. If a command is missing, resolve that dependency before its test. On Ubuntu, verify `snap version` shows a working snapd and `snap list` succeeds.

Clone once in each guest. If you already have the checkout, use that directory instead.

```bash
git clone https://github.com/ryroeu/LINST.git "$HOME/LINST"
cd "$HOME/LINST"
git status --short --branch
git rev-parse HEAD
```

Record the updated package versions. Use `dpkg-query -W` on Debian/Ubuntu or `rpm -q` on Fedora followed by the package names above. Shut down and take **`10-ready`** on each VM. At this point Debian should still have its original backend state. Start each independent experiment from this snapshot. Export evidence before every restore.

## Choose two apps

Check these candidates **before writing LINST code**. Availability changes. Use the same two apps across both backends and nominate one for the main demo.

| Candidate | Flathub ID | Snap name |
| --- | --- | --- |
| VLC | `org.videolan.VLC` | `vlc` |
| GIMP | `org.gimp.GIMP` | `gimp` |
| Inkscape | `org.inkscape.Inkscape` | `inkscape` |

**Ubuntu first** · The [Ubuntu baseline](test-results/ubuntu.md) already includes a system-wide Flathub remote and snapd. Use both to check all three candidates before downloading any packages. Run this in the Ubuntu terminal. It writes the results to a new text file in your home folder.

```bash
report=$(mktemp "$HOME/linst-candidates-XXXXXX.txt")
{
    date -Is
    uname -m
    snap version
    for id in org.videolan.VLC org.gimp.GIMP org.inkscape.Inkscape; do
        printf '\nFlathub — %s\n' "$id"
        flatpak remote-info --system flathub "app/$id/aarch64/stable"
    done
    for name in vlc gimp inkscape; do
        printf '\nSnap Store — %s\n' "$name"
        snap info "$name"
    done
} 2>&1 | tee "$report"
printf '\nReport saved to %s\n' "$report"
```

Look for the exact `aarch64/stable` ref and commit on Flathub and a published `latest/stable` revision for the same app on the arm64 guest. Keep any error messages. A network failure leaves availability unresolved. Confirm the snap architecture and assertion below before selecting the two apps. Save the report outside the VM before restoring a snapshot.

**Ubuntu** · The [first Store checks](test-results/ubuntu.md) identified GIMP and Inkscape. Allow about 487 MB for both snap files at the reported revisions. Check `command -v unsquashfs` first. If missing, install the inspection tool with `sudo apt install squashfs-tools` in this test session. The block below downloads both snaps and their assertions without installing the apps or importing assertions.

```bash
(
    set -e
    work=$(mktemp -d "$HOME/linst-snaps-XXXXXX")
    cd "$work"
    echo "Report: $work/report.txt"
    for app in gimp inkscape; do
        echo "=== $app ==="
        snap download "$app" --channel=latest/stable --basename="$app" || continue
        if [ ! -s "$app.snap" ] || [ ! -s "$app.assert" ]; then
            echo "Missing or empty file"
            continue
        fi
        sha256sum "$app.snap" "$app.assert"
        grep -E '^(snap-id|snap-revision|snap-size):' "$app.assert" || true
        unsquashfs -cat "$app.snap" meta/snap.yaml | grep -E '^(name:|version:|base:|architectures:| *- (arm64|amd64|all)$)' || true
    done 2>&1 | tee report.txt
)
```

Review `report.txt` for a nonempty pair per app, arm64 compatibility, Store ID and revision. If a revision changed, recheck the stable listing. If the architecture is unclear, inspect the full `meta/snap.yaml` before selecting the app. Reading assertion fields does not authenticate the snap. The [Snap experiment](#snap-on-ubuntu) tests backend verification. Save the report and both file pairs outside the VM before restoring, so the exact revisions remain available for later update tests.

## Run Linux tests on the Mac

For everyday development, start Docker Desktop and run the [test runner](../tests/docker/run.py) from the repository root in Mac Terminal with Python 3.13 or later. The VMs can stay off.

```bash
python3 -I tests/docker/run.py --watch
```

The first run builds three Linux arm64 images in parallel using the local `desktop-linux` Docker context. The [Dockerfile](../tests/docker/Dockerfile) installs packages from each distribution. The build needs internet access and may take a few minutes.

| Base image | Local test image |
| --- | --- |
| `debian:13-slim` | `linst-test-debian:13-slim` |
| `fedora:45` | `linst-test-fedora:45` |
| `ubuntu:26.10` | `linst-test-ubuntu:26.10` |

Leave the terminal open while editing. The runner sends the same snapshot of Python files from `src/`, `tests/unit/` and [check.py](../tests/docker/check.py) to each container. Every two seconds between runs it checks for changed content. A Dockerfile edit triggers a rebuild of all three test images. Stop the watcher before switching to an untrusted branch. Press **Control+C** to stop watching, or omit `--watch` for one run with a nonzero exit status if any target fails. Restart the runner after changing `run.py` itself.

Read `dist/docker/summary.txt` for the latest UTC start time, source fingerprint and results. Look in `dist/docker/debian.log`, `fedora.log` and `ubuntu.log` for build output, version details and individual test failures. The next run replaces those files. If Docker cannot connect, check that Docker Desktop is running and that `docker --context desktop-linux info` succeeds in Mac Terminal.

The test containers run as an unprivileged user with networking disabled, a read-only root filesystem and temporary storage under `/tmp`. The runner mounts no host directories or sockets. Docker removes the containers after exit and keeps the images for reuse. The test image dependencies stay separate from the LINST package.

**Coverage.** Each container checks the distribution and CPU, runs the shared Python suite and exercises GTK 4 prompts on a private Xvfb display. The Linux tests use GIO events, MIME databases, local D-Bus processes, the Flatpak CLI and libflatpak. They generate a signed Field Notes package, verify it without its extension and install and remove an inert app in a temporary user account. Another branch checks shared data retention. The test platform is built separately and never bundled. See the [run log](test-results/docker.md).

**Optional Dolphin checks.** In [the Dockerfile](../tests/docker/Dockerfile), temporarily change `ARG DOLPHIN_TRIAL=0` to `1` for the F2 and repaint test or `2` for the experimental content-based icon check. The watcher will rebuild. Wait for the final summary before changing code. Save the relevant observations, then set the argument back to `0` for routine tests. Fedora installs extra packages only in the optional mode. The F2 probe uses a temporary private X server, Openbox and synthetic keyboard and pointer input. Its inert handler only records file paths. Never point it at a personal desktop.

**VM checks.** Keep Fusion for Wayland and Cinnamon behavior, real icons, double-clicking a downloaded package, notification and login behavior, graphical authorization, Snap, remote dependencies and launch of an actual app. The isolated desktop checks cannot establish that the same behavior occurs under the user's session services or preferences.

## Check content-based icons in Fedora

This test follows the [Dolphin X11 trials](test-results/docker.md#registry-backed-dolphin-repeat). It uses disposable files, a private D-Bus session, a temporary SQLite database and temporary MIME, application and icon directories. It never calls a package manager. The ordinary guest desktop supplies the Wayland display. The interactive v2 lab uses a transient systemd user service so its helpers stop before the temporary home is removed.

1. From the repository root on the Mac, run `python3 -I tests/vm/build-content-check.py`. Copy only `dist/check-content.pyz` to the Fedora guest’s Downloads folder. Compare `sha256sum ~/Downloads/check-content.pyz` with the hash printed by the builder.
2. In a regular terminal in Fedora Plasma, confirm `echo "$XDG_SESSION_TYPE"` reports `wayland`. Keep the archive and reports on the guest until the check finishes. Use Bash to preserve the test exit status.

```bash
report=$(mktemp "$HOME/linst-content-XXXXXX.txt")
echo "$report"
(set -o pipefail
 python3 -I ~/Downloads/check-content.pyz 2>"$report.stderr" | tee "$report")
echo "Trial exit=$?"
```

3. In the new Dolphin window, check for a blue Circle, orange Diamond and green Control. Report the actual appearance at the terminal prompt.
4. Select Circle and press F2. Type `Orbit` over the selection and press Enter once. Cancel unexpected warnings. Leave the folder open, without reloading. Report the resulting icon, filename and any warning.
5. Follow the prompts to double-click Orbit and Diamond once each. The temporary handler only records the path. KDE may open Welcome Center. Click inside Konsole and check the prompt before pressing Enter. Leave Control unopened. An extra activation anywhere in the sequence fails the test.

Keep the report, its `.stderr` file and screenshots before and after the rename. Look for the v2 PASS line including temporary directory cleanup and `Trial exit=0`. See the [Fedora results](test-results/fedora.md#m0-content-icons-in-dolphin). A successful dispatch check does not score the colors. `--self-test` uses GIO and a scripted rename instead of the interactive check. Neither mode requires `sudo` or `chmod`.

## Start development

**Mac** · Work from the repository root. Start a branch once the two candidates are confirmed. Keep the tests compatible with Python 3.13 on Debian.

```bash
git status --short --branch
git switch -c m0/test-harness
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Use an isolated virtual environment for host tests. The Linux tests use distribution packages in Docker. The [host workflow](../.github/workflows/tests.yml) includes unit tests, lint, formatting and verification that the exported draft schema and MIME XML agree with source.

```bash
python -m pytest -q tests/unit
python -m ruff check src tests/unit tests/docker scripts
python -m ruff format --check src tests/unit tests/docker scripts
PYTHONPATH=src python scripts/export-spec.py --check
git status --short
```

The host suite uses synthetic inputs. The container runs exercise the native tools in freshly created directories. Review any local changes before sharing a revision with the VMs.

**Each guest** · After restoring `10-ready`, fetch the published branch and check out the same commit. Paste the Mac commit at the prompt. Stop if the checkout is dirty, Git reports an error or the printed hash differs.

```bash
cd "$HOME/LINST"
git status --short
git fetch origin m0/test-harness
read -r -p 'Full commit from the Mac: ' revision
git switch --detach "$revision"
git rev-parse HEAD
```

This is the repeatable loop for future changes. Edit and run unit tests on the Mac, make the commit available, restore the guest, select the commit, run one experiment and save the result. A guest cannot fetch uncommitted Mac changes.

## Check the SQLite registry

Run this check on all three VMs as a regular user. It uses Python 3.13 or later with `sqlite3` and SQLite 3.37 or later. Each test uses a new temporary directory and synthetic Circle and Diamond records. It leaves the user’s LINST registry, installed apps and desktop settings alone.

From a checkout, run the tests directly or build the single-file guest check on the Mac.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests/unit
python3 tests/vm/build-registry-check.py
```

Copy `dist/check-registry.pyz` to the guest home folder. It contains the same Python source and tests, with no bundled SQLite library. Run it in the guest terminal.

```bash
/usr/bin/python3 "$HOME/check-registry.pyz"
```

Save the reported OS, Python and SQLite versions and the final result. Expect `OK`. The interrupted rename test deliberately stops a child process after a committed rename, then reopens the database to check for pending work. A pass covers the [storage layer](registry.md). Keep the live Dolphin icon and backend tests separate.

## Desktop tests

Run these on **all three desktops** from `10-ready`. Use a disposable user profile, or restore the snapshot after saving results. The following probes use a temporary file type and a folder as a visible launch target.

### Compare two launcher formats

Start with Debian Cinnamon. Copy `tests/vm/check-launchers.sh` into the guest and run it from its directory as the desktop user.

```bash
bash check-launchers.sh
```

The script registers a user-only test type and handler, creates a fresh `~/linst-launch.*` directory and opens its **Launchers** folder. The registration remains until the snapshot is restored. The report should show `application/x-linst-probe` and `linst-probe.desktop`. If registration fails, save the report before retrying.

Take a screenshot before clicking. Both files request a calculator icon. First double-click `Probe.desktop` (it may display as **Desktop Probe**), then `Probe.linstprobe`. If **Opened** appears, go back between tests. Cancel any trust or application chooser prompt without setting a default. Type the icon and outcome for each file into the terminal. Save `launcher-report.txt` and the screenshot. The helper records invocation separately from the visible result.

Repeat on Fedora KDE and Ubuntu GNOME. The shared type icon tests one generic icon. Compare two distinct app icons before deciding whether per-app icons work.

### Repeat the first click in Ubuntu Files

The [first Ubuntu trial](test-results/ubuntu.md) opened the custom launcher in an editor. The later success followed a manual GIO launch. For this repeat, give Files 30 seconds to pick up the registration before the first double-click. This interval is a test condition and does not establish a required delay.

1. Save current work and reports outside the guest or take a separate snapshot of the current Ubuntu VM. Restore Ubuntu alone to `10-ready`.
2. Copy the updated [check-launchers.sh](../tests/vm/check-launchers.sh) into the guest home folder and run `bash "$HOME/check-launchers.sh" --timed`. Check for the heading `LINST M0 timed first click v1`. If asked to open **Desktop Probe**, stop and check the script version and command.
3. When **Launchers** appears, note the initial icon on `Probe.linstprobe`. Press Enter in the terminal to start the 30-second countdown. Watch for any icon change. Leave **Desktop Probe** unopened and avoid reloading the folder or running `gio open`.
4. At **NOW**, double-click `Probe.linstprobe` once. Cancel any chooser. After the result appears or ten seconds pass, answer the two terminal questions about the icon and what opened. Save the printed report or `launcher-report.txt` before further testing. The script timestamps the cue to click. The helper logs its own launch if invoked.

### Watch the Ubuntu icon before the first click

The [timed Ubuntu retry](test-results/ubuntu.md) succeeded about 7 minutes 48 seconds after verification. The first attempt had already opened the editor. This follow-up tests whether the calculator icon can appear before anyone opens the file. Eight minutes is an observation limit chosen for this experiment.

1. Save the previous report and `launches.txt` outside the guest, along with any other work to keep. Restore only Ubuntu to `10-ready` so the earlier registration is absent.
2. Copy the updated [check-launchers.sh](../tests/vm/check-launchers.sh) to the guest home folder. Run `bash "$HOME/check-launchers.sh" --watch-icon`. The timer starts automatically.
3. Keep the **Launchers** folder and terminal visible. Leave both files unopened. Avoid refreshing, navigating away or running `gio open`. Press Enter in the terminal as soon as the calculator appears on `Probe.linstprobe`, including if it appears immediately. Otherwise wait for the eight-minute cutoff. The report timestamps the keypress, so note any delay in noticing the icon.
4. When **NOW** appears, double-click `Probe.linstprobe` once, even if the icon is still generic. Cancel any chooser. After the result appears or ten seconds pass, answer the two questions and save the printed report.

### Re-enter Launchers before the first click

In the [eight-minute trial](test-results/ubuntu.md), the calculator appeared after both a failed click and a trip to the parent folder. This short follow-up checks whether the icon and handler can work without a prior failed click.

1. Save any work to keep outside the guest. Restore Ubuntu alone to `10-ready`. Copy the same [check-launchers.sh](../tests/vm/check-launchers.sh) to the guest home folder and run `bash "$HOME/check-launchers.sh" --timed`.
2. Before pressing Enter, note the icon for `Probe.linstprobe`. In the same Files tab, go up to the parent `linst-launch.*` folder, immediately reopen **Launchers** and note the icon again. Leave both files unopened. Avoid refreshing or running `gio open`.
3. Press Enter in the terminal to begin the 30-second countdown. At **NOW**, double-click `Probe.linstprobe` once. Cancel any chooser. After the result appears or ten seconds pass, record the icons on initial entry, on return and at **NOW** in the first answer. Record what opened in the second answer. Save the report.

In the [Ubuntu trial](test-results/ubuntu.md), the calculator appeared on return and the first double-click opened **Opened**. The helper logged one `mime` entry. The earlier failed click was unnecessary.

### Register the type before creating the launcher

The [registration order](project-brief.md#decisions) applies to every supported desktop. Both registration-first trials update the MIME and desktop databases and set the default handler before creating `Probe.linstprobe`. The v2 trial adds six seconds between setting the handler and creating the file. To reproduce the original no-delay control, use `--register-first-v1` on a separate clean run. The delay is an experiment for newly registered types.

1. Start with Ubuntu. Test Debian and Fedora separately when ready. Save any reports and other work to keep outside the guest. Restore only the VM under test to `10-ready` and copy the updated [check-launchers.sh](../tests/vm/check-launchers.sh) into the guest home folder.
2. Run `bash "$HOME/check-launchers.sh" --register-first`. Check for `LINST M0 register first v2` and the six-second wait before file creation. Record the initial icon for `Probe.linstprobe` and press Enter in the terminal as soon as the folder appears.
3. Keep the original folder view open. Avoid navigation, refreshes and direct GIO launches. At **NOW**, double-click `Probe.linstprobe` once. Cancel any chooser. After the result appears or ten seconds pass, answer the terminal questions and save the report. Record any icon change and check for both the **Opened** folder and a `mime` entry.

The v2 comparison passed once on each desktop. All three trials included a countdown after the folder appeared. These results establish first-click activation under the test conditions. They do not establish that every desktop needs a delay.

| Desktop | Initial icon | First double-click | Helper log |
| --- | --- | --- | --- |
| [Ubuntu GNOME](test-results/ubuntu.md) | Calculator | **Opened** | One `mime` entry |
| [Debian Cinnamon](test-results/debian.md) | Calculator | **Opened** | One `mime` entry |
| [Fedora KDE](test-results/fedora.md) | Calculator | **Opened** | One `mime` entry |

### Test the first click without a countdown

Use Ubuntu first. This trial retains the six-second wait before file creation and removes the countdown after the folder opens. It checks what happens when someone opens a newly visible launcher immediately.

1. Preserve reports and other work outside the guest. Restore Ubuntu to `10-ready` and copy the updated [check-launchers.sh](../tests/vm/check-launchers.sh) to the guest home folder.
2. Run `bash "$HOME/check-launchers.sh" --immediate`. As soon as **Launchers** appears, double-click `Probe.linstprobe` once, whatever its icon. Skip **Desktop Probe**. Do not refresh, change folders or wait for a cue.
3. Cancel any chooser. After the result appears or ten seconds pass, report the initial icon and what opened. Save the printed report. The folder-open request and helper timestamps include time spent displaying the folder and reacting to it. They cannot measure click-to-launch latency.

The [Ubuntu immediate-click trial](test-results/ubuntu.md) passed. The calculator appeared on first display and the first double-click opened **Opened**. Keep the six-second delay as a tested condition for a newly registered type. These trials did not test a file that was already visible during registration or an app using a previously registered type.

### Reload the original Ubuntu folder

If the timed or register-first trial opens the editor, close the document without saving. Keep the same **Launchers** tab open. Check the icon again before reloading. If it has already changed, skip the reload and record the change. Otherwise, press **Ctrl+R** once in Files and record the icon after the reload. Double-click `Probe.linstprobe` once and record what opens. Avoid running `gio open` or changing the default handler during this comparison.

Check `launches.txt` in the folder containing `launcher-report.txt` for a new `mime` entry. The original report only covers the first click. If the editor opens again, continue with the checks below.

### Check a launcher that opened in an editor

If Files opens `Probe.linstprobe` in an editor, close the editor without saving. Keep Files running and the two probes in place. Before changing an association or moving a file to Trash, enter the **Lab** path from the report when prompted.

```bash
read -r -p 'Lab path: ' lab
probe="$lab/Probe.linstprobe"
xdg-mime query filetype "$probe"
xdg-mime query default application/x-linst-probe
gio info -a standard::content-type,standard::fast-content-type,standard::icon "$probe"
gio mime application/x-linst-probe
```

Save the output alongside the launcher report. Compare both content types with `application/x-linst-probe` and the default application with `linst-probe.desktop`. These queries run in fresh processes. Even if they agree, keep the observed double-click result as a separate finding.

If the type and handler match, keep Files open. From the same terminal, ask GIO to open the existing test file once.

```bash
date -u
gio open "$probe"
```

Once a window appears or about ten seconds have elapsed, check the last helper entry.

```bash
tail -n 1 "${lab%/}/../launches.txt"
```

Record any errors, including a missing log, and which window appeared. A new `mime` entry confirms that the helper received the expected file. It writes that entry before asking the desktop to open **Opened**, so verify the folder separately.

If GIO reached the helper, note the timestamp and return to the original **Launchers** tab. Before reloading the folder or restarting Files, double-click `Probe.linstprobe` once more. Repeat the log check and record the icon and visible result. A later `mime` entry distinguishes this click from the terminal launch.

### Match a file to its Trash entry

Keep the guest in the same state after the launcher comparison. Leave **Desktop Probe** in place. Save `tests/vm/check-trash.sh` in the guest home directory. Use the **Lab** path from that guest's `launcher-report.txt` at the prompt.

```bash
read -r -p 'Lab path: ' lab
bash "$HOME/check-trash.sh" "$lab"
```

1. When the script displays **1/2**, move only `Probe.linstprobe` to the Trash in the file manager. Cancel any permanent deletion prompt. Return to the terminal and press Enter after the move.
2. The script checks the original path and the `old` marker. If both match, it creates a second `Probe.linstprobe` at that same path with the `current` marker.
3. At **2/2**, move the new file to the Trash and press Enter. Save the printed `trash-*.txt` report. Leave both entries in the Trash for review. If the check stops, keep the report and the current VM state.

The [Trash specification](https://specifications.freedesktop.org/trash/latest/) links each trashed file to a corresponding `.trashinfo` file. The probe checks the home Trash for two distinct file and metadata pairs with the same decoded original path. Only the current ID and matching original path can support a pending removal. A missing file alone never establishes consent.

**If the Trash was emptied between tests**, keep the original reports. Version 3 can recreate the disposable probe in the same Lab folder and repeat the two moves. It checks the original launcher report and stops if either probe path is occupied or matching Trash records remain. It does not recover deleted data. Use the new report to identify the current item for restoration.

```bash
read -r -p 'Lab path: ' lab
bash "$HOME/check-trash.sh" "$lab" rebuild
```

### Restore and rename the current launcher

Use version 2 or later of `check-trash.sh` in the same VM state. Run this before restoring either item. Use the same Lab path as above.

```bash
read -r -p 'Lab path: ' lab
bash "$HOME/check-trash.sh" "$lab" restore
```

1. In the file manager, restore only the entry identified by the script as `current`. If both display the original filename, compare the deletion times with the report. For the v3 test files, **Properties** can also distinguish the 19-byte current copy from the 15-byte old copy. Stop if the entries are indistinguishable or a replacement prompt appears.
2. Press Enter in the terminal. The script checks the marker at the original path and verifies that the old pair remains in the Trash.
3. Only at **2/2**, rename the restored file in **Launchers** to `Renamed.linstprobe`. Keep the extension once. Press Enter again and save the printed `restore-*.txt` report.

The restore check observes changes made in the file manager and writes a report. It never restores, moves or deletes a launcher. The actual watcher and its cancellation behavior are tested later.

### Compare per-file icons

Keep the probe registration from the launcher test. Save `tests/vm/check-icons.sh` in the guest home directory and run it as the same desktop user.

```bash
bash "$HOME/check-icons.sh"
```

In the new **Icons** folder, take a screenshot without opening the files. Save it with the printed `icon-report.txt`. If the icons change while you watch, capture both states and note the delay.

If either shape is missing, go up one level and reopen the same **Icons** folder once. Record any change separately. Rerunning the script creates a different folder.

| Sample | Expected appearance |
| --- | --- |
| `Control.linstprobe` | Default calculator icon for the registered type |
| `Circle.linstprobe` | Blue circle |
| `Diamond.linstprobe` | Orange diamond |

These samples share the same type and contents. The script requests per-file icons through `metadata::custom-icon` on two samples. Compare the rendered icons with the recorded metadata on each desktop. A successful write alone cannot establish what the file manager displays. The samples live in a new `~/linst-icons.*` folder outside the original launcher test and have no launch targets.

### Compare desktop links in Dolphin

On Fedora KDE, save `tests/vm/check-dolphin-links.sh` in the guest home directory. Keep the existing probes in place.

```bash
bash "$HOME/check-dolphin-links.sh"
```

The script creates a fresh `~/linst-links.*` folder. Each [desktop entry](https://specifications.freedesktop.org/desktop-entry/latest/recognized-keys.html) uses `Type=Link`, an explicit `Icon` and a URL pointing to a separate empty local folder. The files have no `Exec` key or execute permission. The script leaves MIME associations unchanged.

1. Capture the **Links** folder before clicking. Compare Circle, Control and Diamond with the previous test. Save `link-report.txt` if validation fails.
2. Double-click **Circle** once. Record whether **Opened-Circle** opens directly. If a chooser or trust prompt appears, capture it and cancel. Leave permissions unchanged.
3. If Circle opens directly, return to **Links** and verify that **Diamond** opens **Opened-Diamond**. Keep the icon and opening results separate. Opening a local folder does not establish that a real application can launch from a link.

### Launch an editor through a Dolphin link

On the same Fedora VM, save `tests/vm/check-dolphin-app.sh` in the guest home directory. Use the regular desktop account. This test registers a new user-only `.linstm0editor` type and handler until snapshot rollback. It leaves the earlier probe and existing default applications alone. The handler checks one fixed local path and marker before opening a prepared document in KWrite or Kate.

```bash
bash "$HOME/check-dolphin-app.sh"
```

1. In the new **Links** folder, double-click **Editor.desktop** once. If prompted, capture the prompt and cancel. Leave permissions and associations unchanged.
2. Look for **LINST-result.txt** with the matching test folder in its contents. An editor showing the link or the marker itself is a different result.
3. Capture the window. After the result appears or ten seconds pass, press Enter in the terminal. Save `editor-report.txt`. If Dolphin offers **Open as File**, leave it untouched until the report is complete. Clicking it would be a separate test that could add a handler entry to the log. If setup stops early, keep the terminal message.

If Dolphin offered **Open as File**, click it once after saving the first report. Cancel any app chooser without changing defaults. Capture the result, then check `launches.txt` in the **Lab** directory from the report. Keep any missing-file message. The completed `editor-report.txt` only covers the initial attempt.

For a direct comparison, close the test document without saving and note the last log timestamp. In the **Lab** directory, double-click `target.linstm0editor` itself once. Record the visible result and check `launches.txt` for a new timestamp. Cancel any chooser without selecting an application.

The handler records receipt of the target before starting the editor. Verify both the log entry and the displayed document. This tests a local application on Fedora. Flatpak and Snap launch paths require their own checks.

### Compare icons by file type in Dolphin

The [Fedora editor test](test-results/fedora.md) reached KWrite directly when the tester opened the data file itself. This experiment keeps that launch path and assigns two different file types to one handler. The extra suffixes are test fixtures. The installer extension remains `.linst`.

Save `tests/vm/check-dolphin-types.sh` in the same Fedora guest. Run once as the desktop user. The script adds two test types, two SVG icons and one handler in the user's data directory. It refreshes the relevant caches and leaves existing defaults alone. These additions remain until snapshot rollback.

```bash
bash "$HOME/check-dolphin-types.sh"
```

1. Capture the **Shapes** folder before clicking. Save `shape-report.txt` alongside the screenshot. Compare the displayed icons with the detected types and icon names. If setup stops, save the terminal message.
2. Double-click `Circle.blue.linstprobe` once. Look for a blue circle and **Circle-result.txt** in KWrite. Cancel any chooser and keep defaults unchanged.
3. If the first file opens directly, close the test document without saving. Double-click `Diamond.orange.linstprobe` once. Look for an orange diamond and **Diamond-result.txt**. Check `shape-launches.txt` in the parent of **Shapes** for separate entries.

Record rendering and activation separately. Both files use the same editor. This test checks whether the shared handler can distinguish the two probes.

**Rename check.** After both launches, right-click `Circle.blue.linstprobe` in **Shapes** and choose **Rename**. Note which text Dolphin selects. Type `Orbit` over the selection without adjusting it. If Dolphin asks to change an extension or replace a file, capture the prompt and cancel. Otherwise record the resulting filename and icon. Leave Diamond unchanged for comparison. Do not launch the renamed sample. The v1 handler checks the two original filenames explicitly, so this step tests only how Dolphin handles the suffix and icon.

If the resulting name is `Orbit.blue.linstprobe`, open a terminal in **Shapes** and inspect the file without invoking the handler.

```bash
cat ./Orbit.blue.linstprobe
gio info -a standard::content-type,standard::icon ./Orbit.blue.linstprobe
```

Compare the marker with `install-id=Circle` and the type with `application/x-linst-m0-shapes-blue`. A successful read verifies the stored marker and type detection. Testing activation after a rename requires a handler that can recognize the original installation under its new filename.

### Open the renamed Fedora probe

Save `tests/vm/check-dolphin-rename.sh` in the guest home directory. Keep Orbit and Diamond in **Shapes**. Close the earlier KWrite test documents. At the prompt enter the full parent directory containing `shape-report.txt`.

```bash
read -r -p 'Shapes test directory: ' lab
bash "$HOME/check-dolphin-rename.sh" "$lab"
```

The script checks the v1 helper's digest, registration and both probes. It backs up the disposable lab's `open-shape.py` and temporarily replaces it with a handler that checks the marker, suffix and file identity recorded at the start of this step. It leaves MIME registrations alone. This experiment starts after the rename and does not test watcher or registry updates.

1. Wait for **READY**. If setup stops, keep the terminal message and leave both files alone.
2. Double-click `Orbit.blue.linstprobe` once. Expect **Circle-result.txt** in KWrite with the matching test folder. Capture and cancel any chooser.
3. After the result appears or ten seconds pass, press Enter in the waiting terminal. Verify that the script reports restoration of the original handler. Save the terminal output and the editor screenshot. If restoration fails, keep the lab and its backup intact.

**Second run with identity recorded before renaming.** Close the test document. Run the same command again with Orbit still in place. At **READY**, leave the terminal waiting. For this run, rename `Orbit.blue.linstprobe` back to `Circle.blue.linstprobe` in Dolphin before double-clicking. Stop if asked to replace a file. Double-click the renamed Circle once, then press Enter in the terminal after the result appears or ten seconds pass. Check for a fresh entry mapping `Circle.blue.linstprobe` to `Circle-result.txt`, the matching document and confirmation that v1 was restored. This returns the sample to the filename accepted by v1.

### Measure launcher registration cost

The [launcher proposal](launcher-architecture.md) keeps one handler and considers one additional MIME type per app on Dolphin. Use the existing Fedora KDE guest. No snapshot rollback or previous probe registration is needed.

Save [check-launcher-types.sh](../tests/vm/check-launcher-types.sh) in the guest home folder and run as the regular user.

```bash
bash "$HOME/check-launcher-types.sh"
```

The probe builds synthetic MIME and desktop databases under a temporary home. It leaves one report in your normal home folder and makes no live desktop registrations. It compares 0, 1, 10, 50 and 100 additional types, then removes one and finally all app-specific types. A shared type and an independent control must remain intact. Share the complete output, including any warnings.

Compare first rebuild times, medians of three further rebuilds, file counts and logical bytes. Each sample app uses a tiny SVG. These measurements cover the two database tools and test files only. A passing result still requires a separate live Dolphin check for cache updates, icon persistence and launch behavior after cleanup.

The [Fedora measurement](test-results/fedora.md) passed both cleanup checks. At 100 app types the median repeat rebuild took 4.3 ms. Continue with the live comparison.

### Check live Dolphin cleanup

Use a regular terminal in the Fedora KDE guest. Keep a recovery snapshot available. If v1 reported successful final cleanup, you can rerun directly. Save the latest [check-dolphin-cleanup.sh](../tests/vm/check-dolphin-cleanup.sh) in the guest home folder, replacing any earlier copy.

```bash
bash "$HOME/check-dolphin-cleanup.sh"
```

Look for `LINST M0 live Dolphin cleanup v2`. This script temporarily adds two randomly named file types, two SVG icons and one shared handler to the user's data directory. It rebuilds the MIME, application and KDE caches. It leaves existing default choices alone. The handler accepts only the two test files and opens their fixed target folders. Use only the newly opened **Launchers** window. Cancel any chooser without saving a default.

1. Look for a blue **Circle** and an orange **Diamond**. Note how the extra filename suffix looks. Double-click Circle once, return to **Launchers**, then double-click Diamond once. Describe both icons and both results together in one terminal response. Expect **Opened-Circle** and **Opened-Diamond**. If the script reports a missing launch, follow its prompt.
2. Return to **Launchers**. At step 2 press Enter in the terminal to remove only Circle’s registration and icon. Both sample files stay visible. Wait for step 3.
3. Without refreshing or navigating away, note both icons. Double-click **Diamond only** once. Report both icons and what opened. Expect **Opened-Diamond** again.

Type `stop` at a prompt to end early. The script attempts cleanup on exit and leaves a **cleanup-report.txt** file and samples in a new `~/linst-live-*` directory. Save the report before any rollback. If cleanup fails or the VM stops abruptly, preserve your work and use the pre-test snapshot for recovery. The test checks two folder targets. App uninstallation, crash recovery and persistence after login remain separate cases.

After successful final cleanup, return to **Launchers** in the same test directory and note both icons. Use [View → Reload (F5)](https://docs.kde.org/stable_kf6/en/dolphin/dolphin/command-reference.html) once in Dolphin and record any changes. Leave both files unopened. To compare the folder with GIO, open a terminal in **Launchers** and run the following command.

```bash
gio info -a standard::content-type,standard::icon Circle.*.linstapp Diamond.*.linstapp
```

Both temporary registrations are gone at this stage. Compare the two samples with the [Fedora results](test-results/fedora.md). A lingering icon alone cannot establish whether a handler is still registered.

### Test interrupted launcher cleanup

Save [check-launcher-retry.sh](../tests/vm/check-launcher-retry.sh) in the Fedora guest home folder. Run it as your regular user.

```bash
bash "$HOME/check-launcher-retry.sh"
```

The script uses a new temporary home and data directory for each case. It stops its own worker after replacing the MIME definition, between the two database rebuilds, and after deleting Circle’s icon. Let it finish without intervention. Each case checks the partial state on disk, then processes the same pending request twice in fresh workers. Both attempts must remove Circle’s app-specific mappings and icon while preserving the shared type, Diamond’s mappings and icon, and an unrelated handler.

Share the terminal output or the report file identified at startup. The expected last result is `PASS: All three isolated retry cases passed. Temporary trees removed.` This test covers the probe’s retry logic with the guest’s database tools. Live Dolphin caches, the LINST registry and recovery after a power loss need separate tests.

### Test recovery in Dolphin

The [isolated Fedora run](test-results/fedora.md) passed all three cases. For the live check, use the regular Fedora KDE session with a recovery snapshot available. Replace the previous script in the guest home folder with the latest [check-dolphin-cleanup.sh](../tests/vm/check-dolphin-cleanup.sh).

```bash
bash "$HOME/check-dolphin-cleanup.sh" --retry
```

Check for `LINST M0 live Dolphin retry v1`. If the older cleanup heading appears, type `stop` at the first prompt and check the script version. The probe temporarily registers two random test types, their icons and one handler in the user’s desktop session. It rebuilds the MIME, application and KDE caches.

1. In the new **Launchers** window, open Circle and Diamond once each. Describe both icons and both target folders in one response.
2. Return to **Launchers** and press Enter at step 2. Wait for step 3. The script stops only its own worker after rebuilding the MIME database. Exit 73 is intentional. The supervisor checks for a stale Circle handler in the application cache, retries cleanup and repeats it. Leave the terminal and Dolphin open throughout.
3. Without refreshing, note both icons. Open **Diamond only** once and describe the icons and the folder that opened. Expect **Opened-Diamond** and a fresh helper record. Cancel any chooser.

Share the new `cleanup-report.txt` even if the script stops early. Check for successful final cleanup. The probe tests the two folders with a running supervisor. A whole-session crash, a shared fallback type and real app removal are outside this run.

The [Fedora live retry](test-results/fedora.md) passed. The interrupted application cache still listed Circle after its filename pattern was gone. Retry and repeat cleared that association while Diamond remained usable. Use the cache checks and the fresh launch record to evaluate recovery. Dolphin continued to display Circle’s old icon during this run.

### Test exact launcher filenames in Dolphin

The [attribute trial](test-results/fedora.md#m0-extended-attributes-in-dolphin) left all three files with a generic icon. To try plain filenames with app-specific rules, download the latest [check-dolphin-cleanup.sh](../tests/vm/check-dolphin-cleanup.sh) into the Fedora KDE guest home folder. Use a disposable guest with a recovery snapshot available. Run as the regular user.

```bash
bash "$HOME/check-dolphin-cleanup.sh" --literal
```

Look for `LINST M0 Dolphin exact filenames v2`. The [first run](test-results/fedora.md#m0-exact-filenames-in-dolphin) confirmed the target but showed a stale icon. Version 2 temporarily registers two exact names and a shared `*.linstapp` rule for the user. These rules apply across folders while active. Use only the new **Launchers** folder. If the script reports an existing rule, leave it alone and share the message.

1. Look without opening any file. Enter **Y** only if Circle is a blue circle, Diamond an orange diamond and Control a green square. Otherwise describe what you see.
2. Rename **Circle.linstapp** to **Orbit.linstapp** in Dolphin. Keep the extension once. Remain in the folder and press Enter in the terminal. The script verifies the original file and marker, updates the exact filename rule and rebuilds the caches.
3. Before refreshing, enter **B** for a blue Orbit circle, **G** for a green square or describe another icon. If prompted, use **View → Reload (F5)** once and report again. Go to the parent folder and return only if the script asks. The temporary rules remain active throughout.
4. When prompted, open **Orbit** once. Report what opened. Expect **Opened-Circle**. Cancel any chooser.

Type `stop` to end early. The script attempts to remove its temporary registrations and icons on exit. Share `filename-report.txt` from the new `~/linst-live-*` folder. Assess the visible icons separately from the launch records. All three MIME types share a handler, so correct launches alone cannot establish that the exact names selected distinct icons.

### Test a KDE file-change notification

In [the v2 trial](test-results/fedora.md#m0-exact-filenames-in-dolphin), reloading Dolphin restored Orbit’s blue icon. Use the latest [check-dolphin-cleanup.sh](../tests/vm/check-dolphin-cleanup.sh) in the Fedora KDE guest to test a targeted notification instead. Use your regular account and keep a recovery snapshot available. The same temporary exact names and shared `*.linstapp` rule apply across the user session until cleanup.

```bash
bash "$HOME/check-dolphin-cleanup.sh" --notify
```

Look for `LINST M0 Dolphin rename notification v1`. Leave the new **Launchers** view open. Do not refresh it or navigate away during the icon checks.

1. Enter **Y** if Circle is blue, Diamond orange and Control green. Otherwise describe the initial icons.
2. Rename **Circle.linstapp** to **Orbit.linstapp** with a single extension, then press Enter in the terminal.
3. After the updated registration and a three-second wait, report Orbit’s icon. Use **B** for the blue circle or **G** for the green square. If Orbit is already blue, the script skips the notification. Otherwise it sends one session-bus signal naming only Orbit, waits three seconds and asks again. The script checks the marker, file identity and modification time.
4. Only when prompted, double-click Orbit once. Wait without retrying and describe what opened. Cancel any chooser. Share the new `filename-report.txt` even if Orbit stayed green. Type `stop` at any prompt to end early.

The test uses [gdbus emit](https://manpages.debian.org/trixie/libglib2.0-bin/gdbus.1.en.html) with the [KIO FilesChanged signal](https://sources.debian.org/src/kio/5.78.0-5/src/core/org.kde.KDirNotify.xml) and [object path used by KIO](https://sources.debian.org/src/kio/5.78.0-5/src/core/kdirnotify.cpp). These references document the older KIO interface. A successful send alone cannot establish that this Fedora session handled the signal or repainted Orbit. A positive result needs a repeat with a matching wait and no signal to check for delayed updates.

### Test an Orbit timestamp change

The [first timestamp trial](test-results/fedora.md#m0-dolphin-rename-timestamp) used `--touch` with a three-second wait. Repeat with the latest [check-dolphin-cleanup.sh](../tests/vm/check-dolphin-cleanup.sh) on Fedora KDE to see whether waiting 30 seconds alone restores the blue circle. Keep a recovery snapshot available. Use a regular terminal in the guest.

```bash
bash "$HOME/check-dolphin-cleanup.sh" --touch-long
```

Check the first line of the new report for **LINST M0 Dolphin rename timestamp v2 (30-second wait)**. Use the report path printed by the current run.

The probe temporarily registers two names, the shared `*.linstapp` fallback, icons and a handler in the user session. Keep the new **Launchers** view open without reloading or navigating away.

1. Report the initial icons and rename **Circle.linstapp** to **Orbit.linstapp** when prompted.
2. Enter **G** for a green square, **B** for a blue circle or describe another icon at each prompt. The probe waits three seconds after rebuilding the rules. If Orbit is still wrong, the script times a further 30 seconds without changing the file. Wait for the next prompt before answering. If Orbit is blue at either check, the probe skips the timestamp change.
3. Otherwise the script updates the modification time of the original test file using its open file descriptor. It waits three seconds and asks again. It checks the marker, file identity and link count. It sends no explicit KDE notification.
4. Only at step 4, double-click Orbit once. Report what opened and share the new `filename-report.txt`. The script attempts cleanup on exit and leaves the sample files and report in the test directory.

If the icon turns blue during the wait, a delayed refresh can explain the change. If it stays green until the timestamp update again, test the effect on date sorting and watcher events before adopting this approach. Limit the experiment to the generated launcher.

### Compare authorization prompts

From a normal desktop terminal, run each block separately. Test cancellation on both paths before testing approval so a cached approval is less likely to affect the cancellation checks. Both probes only ask for the effective user ID.

**Desktop terminal.** Click **Cancel** without entering a password. Record whether a dialog appeared and copy the output. The [pkexec manual](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html) lists 126 for a dismissed authentication dialog and 127 for other authorization failures or errors.

```bash
pkexec --disable-internal-agent /usr/bin/id -u
printf 'Desktop exit=%s\n' "$?"
```

**If the ID check succeeds without a prompt**, record that outcome separately. Before logging out or repeating the test, run these read-only checks in the same terminal without `sudo`.

```bash
printf 'Terminal UID=%s\n' "$(/usr/bin/id -u)"
type -a pkexec
pkcheck --list-temp
printf 'Temporary authorization query exit=%s\n' "$?"
```

The terminal UID identifies the account running the check now. If it is 0, repeat the trial from a regular user's desktop terminal. The [pkcheck manual](https://polkit.pages.freedesktop.org/polkit/pkcheck.1.html) describes how to list temporary authorizations for the current session. A later listing alone cannot establish why an earlier request succeeded. Record empty output or errors too.

For a nonzero terminal UID, compare the executable paths and inspect the registered default action in the same session. Record whether the original command or its wrapper ran under `sudo`.

```bash
readlink -f /usr/bin/pkexec /bin/pkexec
pkaction --action-id org.freedesktop.policykit.exec --verbose
```

The [action details](https://polkit.pages.freedesktop.org/polkit/pkaction.1.html) show the registered defaults. A program-specific action or local rule can change the authorization decision. Keep the prompt-free result separate from the cancellation and approval trials.

If the cause remains unclear, paste the following block directly into the same terminal. This repeat records the calling UID alongside the result and bypasses any shell script used for the first run. Cancel any authentication prompt without entering a password.

```bash
printf 'Caller UID=%s\n' "$(/usr/bin/id -u)"
/usr/bin/pkexec --disable-internal-agent /usr/bin/id -u
printf 'Desktop exit=%s\n' "$?"
```

Record whether a dialog appeared. If the command again returns UID 0 without a prompt, preserve both results for comparison before testing a fresh login.

**User service.** Run this block separately. If a password dialog appears, click **Cancel** without entering a password. Record whether a dialog appeared, the action taken and the complete terminal output, including any service startup error. The [Fedora desktop trial](test-results/fedora.md) showed a prompt and returned 127, so the exit code alone cannot tell us whether the dialog appeared.

```bash
systemd-run --user --wait --collect --pipe pkexec --disable-internal-agent /usr/bin/id -u
printf 'Service exit=%s\n' "$?"
```

Repeat each block with approval for the ID check. A successful privileged call prints `0`. Record the prompt, cancellation, failure, timeout or cached authorization separately. Use a fresh login if authorization is cached. The service call is a diagnostic only. For the M0 prototype, have the user service save a pending request, send a notification, and let the foreground UI request authorization after explicit confirmation. Test dismissal, reopening, cancellation and retry using the harmless ID check. A dismissed notification must leave the request pending.

#### Authorization results · 13–14 December 2026

The table gives exit codes for the twelve trials. All six approval trials printed effective UID `0`. None of the cancellation trials printed a privileged UID.

| VM | Desktop cancel | Service cancel | Desktop approve | Service approve |
| --- | ---: | ---: | ---: | ---: |
| [Debian Cinnamon](test-results/debian.md) | 126 | 126 | 0 | 0 |
| [Fedora KDE](test-results/fedora.md) | 127 | 127 | 0 | 0 |
| [Ubuntu GNOME](test-results/ubuntu.md) | 126 | 126 | 0 | 0 |

Fedora displayed a dialog in both cancellation trials despite returning 127. LINST should stop when authorization fails and avoid diagnosing a missing dialog from the exit code alone.

In two additional user service cancellation tests, Debian and Ubuntu each displayed a graphical password prompt and returned 126. All three desktops have now shown a graphical prompt from a transient user service in a logged-in session. The retests establish what appeared during cancellation only. An earlier Debian desktop run succeeded without a prompt for an unknown reason. These additional runs are outside the twelve trials above.

## Flatpak on Debian

**Question** · Can an app installed from a local bundle receive a signed update from Flathub? Use two independent runs. Keep Debian's first-run baseline intact.

**Check the history on Fedora.** The [Fedora baseline](test-results/fedora.md) already has a system-wide Flathub remote. Use it to look up GIMP builds. The command only reads repository metadata.

```bash
app=org.gimp.GIMP
ref="app/$app/aarch64/stable"
flatpak remote-info --system --log flathub "$ref" > "$HOME/gimp-flatpak-history.txt" 2>&1
```

**Build on Fedora.** The [selected GIMP build](test-results/fedora.md) is the parent of the stable commit in the December 13 report. The repository script `tests/vm/build-gimp-bundle.sh` targets that exact build. Copy the script to the Fedora user's home folder if the guest checkout predates it. Install the OSTree command if needed, then run the script as your regular user.

```bash
command -v ostree || sudo dnf install ostree
bash "$HOME/build-gimp-bundle.sh"
```

Use the script whose report starts with `LINST M0 GIMP bundle v2`. The [first attempt](test-results/fedora.md) received HTTP 403 during a direct OSTree pull. Version 2 creates a new `~/linst-gimp-*` directory for the report and a private [Flatpak user installation](https://docs.flatpak.org/en/latest/flatpak-command-reference.html). It stages the current app there, then requests the earlier commit with `flatpak update --commit` and `--no-deploy`. Neither step downloads shared runtimes or launches GIMP.

The script checks the earlier commit against the Flathub keyring and copies it into a local export repository. The [runtime repository option](https://manpages.debian.org/trixie/flatpak/flatpak-build-bundle.1.en.html) points Flatpak to Flathub for missing runtimes on Debian. LINST leaves those dependencies out of the installer.

Save `report.txt`, `probe.flatpak` and `SHA256SUMS` outside the VM before restoring. If the build fails, save the report and investigate before continuing. Keep the older build closed throughout this test.

**Install on Debian.** Start from `10-ready`. Copy the Fedora v2 files `probe.flatpak` and `SHA256SUMS` through the Mac into a fresh guest directory. Place `tests/vm/install-gimp-bundle.sh` alongside them. Open Terminal there and run the following as your regular user.

```bash
bash ./install-gimp-bundle.sh
```

Use version 2 of the install script and run it directly in a terminal. The [first run](test-results/debian.md) showed why the install prompt needs a terminal. The script logs the checks separately. Review the proposed user remote (`https://dl.flathub.org/repo/`), runtime and GIMP transaction. Accept the expected prompts to continue. Record any unexpected prompt before cancelling.

The script checks the exact December 13 Fedora artifact against its [recorded checksum](test-results/fedora.md). For a different build, verify the new report and update the expected checksum and commit before using the script. It checks both installation scopes for GIMP, then asks Flatpak to install the bundle per user. Save the `debian-install-*.txt` report. Stop unless the installed commit matches the selected parent and the app's user origin offers the same distinct stable target as system Flathub.

**Update on Debian.** Keep the same VM state and GIMP closed. Place `tests/vm/update-gimp-bundle.sh` beside the installation report. Run these commands from that directory in a terminal.

```bash
command -v ostree || sudo apt install ostree
bash ./update-gimp-bundle.sh
```

Review the proposed GIMP update and note any runtime or remote prompts. The script checks the [recorded origin](test-results/debian.md) and compares its live target with system Flathub before requesting a per-user update for the exact GIMP ref. If GIMP is already current, it inspects the installed commit without requesting another update.

Save `debian-update-*.txt` alongside the installation report. Check that the commit changed from the selected parent to the expected target, that the Flathub origin stayed the same and that OSTree reported a good signature for the updated commit. Compare the signing and primary key IDs with the [Fedora report](test-results/fedora.md). Investigate differences before marking the test complete. Keep the bundle's own signature status separate. Do not disable verification. See [Flatpak bundle options](https://docs.flatpak.org/en/latest/flatpak-command-reference.html) and [OSTree pulls](https://manpages.debian.org/trixie/ostree/ostree-pull.1.en.html).

**Clean repeat on Debian.** The [first successful update](test-results/debian.md) followed an interrupted install that left a user remote. Before restoring, save the reports, `probe.flatpak`, `SHA256SUMS`, both Debian scripts and any other work you need outside the guest. Restore Debian to `10-ready`. Reuse the same Fedora artifact and run the install and update steps above in order. Keep the two new reports together.

For comparison, the first report should start with no user remotes or runtimes before installation. The system Flathub remote is expected. If the starting state differs, record it and check which snapshot was restored. Leave the existing remotes intact.

## Snap on Ubuntu

**Question** · Does a locally installed, Store-asserted snap refresh automatically?

**Prepare the files before restoring.** The [Ubuntu listing](test-results/ubuntu.md) showed GIMP revision 553 on `preview/stable`. Run the following in the directory containing `tests/vm/check-gimp-snap.sh` as the regular user.

```bash
command -v unsquashfs || sudo apt install squashfs-tools
bash ./check-gimp-snap.sh
```

Keep `ubuntu-snap-check.txt`, `probe.snap` and `probe.assert` together in the new `~/linst-gimp-snap-*` directory. The script checks metadata only. Review the report and save the files outside the VM before restoring. The two tracks differ, so use the actual tracking channel after installation to assess update availability. Never treat a manual track switch as an automatic refresh.

**Alternative if the candidate is unavailable.** Obtain an earlier **arm64** revision from a previous recorded download or release history. Revision numbers can skip and vary by architecture. If none is available, retain the current pair and wait for a newer stable release.

```bash
name=gimp
snap info "$name"
read -r -p 'Known earlier arm64 revision: ' rev
work=$(mktemp -d "$HOME/linst-refresh.XXXXXX")
cd "$work"
snap download "$name" --revision="$rev" --basename=probe
sha256sum probe.snap probe.assert
```

**Install on Ubuntu.** Save the candidate directory and any work you need outside the guest before restoring Ubuntu to `10-ready`. Copy the [revision 553 pair](test-results/ubuntu.md) and `tests/vm/install-gimp-snap.sh` into one fresh directory on the guest. Keep the VM online. Open a terminal there as the regular user.

```bash
bash ./install-gimp-snap.sh
```

Use **installation v2**. Invoking the script with `bash` only requires read access to the script. If v1 stopped with [the recorded access denial](test-results/ubuntu.md), replace the script in the same folder and run the command above without restoring again.

The script checks both hashes and stops if GIMP is present. It tries `snap ack ./probe.assert` and then `snap install ./probe.snap` as the regular user. Note which step prompts for graphical authorization. An explicit access denial can prompt for a single retry of that step with `sudo`. Stop on assertion or identity errors. The script is specific to the recorded files. Review any alternative pair separately before adapting the test.

If the script confirms revision 553 and the Store ID, take the **`20-asserted`** snapshot immediately. Keep GIMP closed and save `ubuntu-snap-install-*.txt` outside the VM. Review the tracking channel, available revisions and next scheduled refresh. If a check fails, keep the report and inspect the state before retrying. Set `name=gimp` in each terminal for the trials below.

**Observe the automatic check.** Run `tests/vm/observe-gimp-snap.sh` as the regular user. The example below captured the [13 December Ubuntu trial](test-results/ubuntu.md) six minutes after the revised scheduled time and two minutes after the refresh. Leave the guest awake and online, GIMP closed and the terminal open. For a later trial, adjust the UTC time or omit the argument to collect immediately.

```bash
bash ./observe-gimp-snap.sh '2026-12-13 14:00 UTC'
```

Save `ubuntu-snap-refresh-*.txt` outside the VM before restoring. The script records the schedule and change history before querying pending updates with `snap refresh --list`. It never requests an installation or changes the channel. If the last check still predates installation or a matching change is running, repeat without the time argument after the next check completes.

**Compare manual requests.** Preserve any work you need outside the guest. For each comparison, restore Ubuntu to `20-asserted`, copy `tests/vm/refresh-gimp-snap.sh` into the guest and open a terminal there. Run only the matching command below. The script checks the Store ID, active revision 553 and original tracking display before requesting a refresh for GIMP alone. Save the generated report outside the VM before another restore. If an automatic refresh intervenes, record that race and keep the result separate.

| Trial | Action | Evidence |
| --- | --- | --- |
| Automatic | Leave the VM running online with the app closed through an actual refresh check. | Compare `snap refresh --time`, `snap changes`, `snap tasks CHANGE_ID`, `snap list "$name"` and `snap info "$name"`. Match the automatic change to this app. |
| Manual | Run `bash refresh-gimp-snap.sh manual` for `sudo snap refresh gimp`. | Save `ubuntu-snap-manual-*.txt`. Check the command status, revision and tasks. |
| Amend | Restore again and run `bash refresh-gimp-snap.sh amend` for `sudo snap refresh --amend gimp`. | Save `ubuntu-snap-amend-*.txt`. Record any refusal and compare Store ID, tracking and revision. |

Replace `CHANGE_ID` with the number from `snap changes`. Only the first trial can establish automatic refresh. An unchanged revision without a completed check and an available update is inconclusive. See Canonical's [assertions](https://snapcraft.io/docs/explanation/security/assertions/), [revisions](https://snapcraft.io/docs/explanation/how-snaps-work/revisions/) and [refresh guidance](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

## Finish M0

Review the [M0 checklist](development-plan.md#milestones) and record decisions in the [project brief](project-brief.md). Keep a failed experiment visible. Document the cause, any fallback tested and what remains unresolved.

- [ ] Three clean baselines, exact environments, stock double-click results and two verified test apps.
- [ ] Repository structure, passing unit tests, Ruff and a successful GitHub Actions run on the tested commit.
- [x] Compare launcher formats and verify same-path Trash matching, restoration and renaming in [Nemo](test-results/debian.md), [Dolphin](test-results/fedora.md) and [Files](test-results/ubuntu.md).
- [x] Test GIO per-file icons on all three desktops. Nemo and GNOME Files rendered both custom icons. Dolphin showed three calculators.
- [x] [Test a Dolphin alternative](test-results/fedora.md). Distinct file types displayed their own icons and opened KWrite through one handler.
- [x] Verify that Dolphin's default rename preserves the compound suffix and displayed icon.
- [x] Check activation of the renamed Fedora probe with a temporary handler. Orbit opened the Circle document.
- [x] Test a rename after recording file identity. The Fedora handler accepted the renamed file and opened the expected document.
- [x] [Compare authorization results](#authorization-results--1314-december-2026) and verify that a transient user service can trigger a graphical password prompt on all three desktops.
- [x] [Compare waiting with folder re-entry on Ubuntu](test-results/ubuntu.md). Re-entry before the first click succeeded. Waiting eight minutes in the same folder view failed.
- [x] [Test registration before launcher creation on Ubuntu](test-results/ubuntu.md). The first double-click still opened the editor.
- [x] [Check the initial icon and first click on Ubuntu with a six-second wait before file creation](test-results/ubuntu.md). Both passed in one v2 trial.
- [x] [Repeat v2 on Debian](test-results/debian.md). The initial icon and first double-click both passed.
- [x] [Repeat v2 on Fedora](test-results/fedora.md). The initial icon and first double-click both passed. The `qtpaths` warning recurred.
- [x] [Check immediate activation separately on Ubuntu](test-results/ubuntu.md). The first double-click worked without a countdown, reload or folder navigation.
- [ ] Verify the watcher confirmation flow on all three desktops.
- [x] [Signed Flatpak update evidence](test-results/debian.md) with the app origin and signing key.
- [x] [Clean Debian install and signed update repeat](test-results/debian.md).
- [x] [Automatic Snap refresh](test-results/ubuntu.md) from the Store-asserted local installation.
- [x] [Manual Snap refresh](test-results/ubuntu.md) from revision 553 to 564.
- [x] [Amend comparison](test-results/ubuntu.md) and backend-managed update behavior.
- [ ] Record the launcher design after comparing the three desktops.

Once M0 passes, **M1** defines the format, schema, MIME rule and trust model. Build one real example, repeat the stock comparison and then try the registered handler with and without the extension. Run the [M1 removal checks](development-plan.md#milestones) in disposable guests before tagging v0.

Keep the ownership rule in every later test. Only a confirmed LINST deletion or `linst-unmanage` ends ownership. Unmanaging preserves the app, data and snapshots. A confirmed purge must preserve shared Flatpak data still in use, unrelated Snap backups and user documents. A mismatch or interrupted cleanup keeps its record for review or retry.

**M2–M4** · Build the Debian installer first, then the launcher and watcher. Finally use the same signed file, verified by SHA-256, on Debian, Fedora and Ubuntu. Record each result in the [desktop checklist](development-plan.md#testing-plan). Those observations become the evidence for the M5 white paper.
