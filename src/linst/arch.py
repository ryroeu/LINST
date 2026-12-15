"""Names in the draft format, independent of where the packer runs."""

FLATPAK = {"arm64": "aarch64", "amd64": "x86_64"}


def normalize(machine: str) -> str:
    for label, alias in FLATPAK.items():
        if machine.lower() in (alias, label):
            return label
    raise ValueError(f"Unsupported machine {machine!r}")


def select(manifest, distro: str, machine: str):
    """Call after verification. An Ubuntu derivative uses the default rule."""
    arch = normalize(machine)
    choices = ("snap", "flatpak") if distro == "ubuntu" else ("flatpak",)
    for backend in choices:
        for item in manifest["payloads"]:
            if (item["arch"], item["backend"]) == (arch, backend):
                return item
    raise ValueError(f"No compatible payload for {distro} on {arch}")
