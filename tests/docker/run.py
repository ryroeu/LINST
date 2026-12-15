"""Run one snapshot of LINST's Python tests across Docker Desktop's arm64 images."""

import argparse
import hashlib
import io
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "dist/docker"
DOCKER = ["docker", "--context", "desktop-linux"]
BASES = {"debian": "13-slim", "fedora": "45", "ubuntu": "26.10"}
# Only the container executes the test code. No host paths or sockets are mounted.
BOOT = """
import io, os, sys, zipfile
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as archive:
    archive.extractall('/tmp')
os.execv(sys.executable, [sys.executable, 'tests/docker/check.py', *sys.argv[1:]])
"""


def snapshot():
    """Use stable ZIP timestamps so unchanged content never triggers a run."""
    files = [HERE / "check.py"]
    for folder in (ROOT / "src", ROOT / "tests/unit"):
        files.extend(sorted(folder.rglob("*.py")))
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        for path in files:
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
                raise ValueError(f"Unexpected source path {path}")
            archive.writestr(
                ZipInfo(path.relative_to(ROOT).as_posix()), path.read_bytes()
            )
    return stream.getvalue()


def run_one(distro, data, image, recipe):
    tag = BASES[distro]
    with (OUT / f"{distro}.log").open("wb") as log:

        def docker(args, payload):
            return subprocess.run(
                DOCKER + args,
                check=False,
                input=payload,
                stdout=log,
                stderr=subprocess.STDOUT,
            ).returncode

        if recipe is not None:
            build = [
                "build",
                "--load",
                "--platform=linux/arm64",
                "--build-arg",
                f"BASE=docker.io/library/{distro}:{tag}",
                "-t",
                image,
                "-",
            ]
            if docker(build, recipe):
                return "BUILD FAILED"
        run = [
            "run",
            "--rm",
            "-i",
            "--pull=never",
            "--platform=linux/arm64",
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--tmpfs=/tmp:rw,nosuid,nodev,mode=1777",
            image,
            "python3",
            "-c",
            BOOT,
            distro,
            tag.removesuffix("-slim"),
        ]
        return "FAILED" if docker(run, data) else "PASS"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Repeat when Python inputs or Dockerfile change",
    )
    args = parser.parse_args()
    subprocess.run(DOCKER + ["info", "--format", "{{.ServerVersion}}"], check=True)
    OUT.mkdir(parents=True, exist_ok=True)
    previous_recipe = None
    ready = set()
    previous = None
    while True:
        try:
            recipe = (HERE / "Dockerfile").read_bytes()
            data = snapshot()
        except FileNotFoundError:
            if not args.watch:
                raise
            # Editors may briefly remove files during a save.
            time.sleep(2)
            continue
        if recipe != previous_recipe:
            ready.clear()
        if data != previous or recipe != previous_recipe:
            digest = hashlib.sha256(data).hexdigest()[:12]
            recipe_id = hashlib.sha256(recipe).hexdigest()[:12]
            stamp = datetime.now(UTC).isoformat(timespec="seconds")
            header = (
                f"LINST Linux arm64 {stamp} source {digest} Dockerfile {recipe_id}\n"
            )
            summary = OUT / "summary.txt"
            summary.write_text(header + "RUNNING\n")
            print(header.strip(), flush=True)
            with ThreadPoolExecutor(max_workers=3) as pool:
                tasks = {
                    name: pool.submit(
                        run_one,
                        name,
                        data,
                        f"linst-test-{name}:{tag}",
                        None if name in ready else recipe,
                    )
                    for name, tag in BASES.items()
                }
                results = {name: task.result() for name, task in tasks.items()}
            for name, result in results.items():
                if result == "PASS":
                    ready.add(name)
                else:
                    ready.discard(name)
            lines = "".join(
                f"{name} {BASES[name]}  {s}\n" for name, s in results.items()
            )
            summary.write_text(header + lines)
            print(lines + f"Logs in {OUT}", flush=True)
            if not args.watch:
                return int(len(ready) != len(BASES))
            previous = data
            previous_recipe = recipe
            print(
                "Watching Python sources, tests and Dockerfile. Press Ctrl+C to stop.",
                flush=True,
            )
        time.sleep(2)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"LINST Docker runner stopped. {error}")
