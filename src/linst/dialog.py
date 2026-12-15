"""Small GTK 4 prompts. Closing a window never implies consent."""

from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk, Pango


def label(text, style=None):
    item = Gtk.Label(label=text, xalign=0, wrap=True, max_width_chars=48)
    item.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if style:
        item.add_css_class(style)
    return item


class Prompt:
    def __init__(
        self,
        title,
        heading,
        detail,
        fields,
        footnote,
        action=None,
        *,
        icon=None,
        destructive=False,
    ):
        if not Gdk.Display.get_default():
            raise RuntimeError("GTK requires an active graphical session")
        self.answer = None
        self.loop = GLib.MainLoop()
        self.window = Gtk.Window(title=title)
        self.window.set_default_size(500, 485)
        self.window.connect("close-request", self.close_requested)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_child(box)
        outer.append(scroll)
        for side in ("top", "bottom", "start", "end"):
            getattr(outer, "set_margin_" + side)(24)
        self.window.set_child(outer)
        top = Gtk.Box(spacing=16)
        if icon:
            image = Gtk.Image.new_from_paintable(
                Gdk.Texture.new_from_filename(str(icon))
            )
            image.set_pixel_size(64)
            top.append(image)
        titles = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER
        )
        titles.append(label(heading, "title-2"))
        titles.append(label(detail, "dim-label"))
        top.append(titles)
        box.append(top)
        box.append(Gtk.Separator())
        grid = Gtk.Grid(column_spacing=16, row_spacing=10)
        self.values = {}
        for index, (key, value) in enumerate(fields):
            grid.attach(label(key, "dim-label"), 0, index, 1, 1)
            item = label(value)
            item.set_max_width_chars(32)
            item.set_selectable(True)
            grid.attach(item, 1, index, 1, 1)
            self.values[key] = item
        box.append(grid)
        box.append(label(footnote))
        buttons = Gtk.Box(spacing=10, halign=Gtk.Align.END)
        self.cancel = Gtk.Button(label="Cancel" if action else "Close")
        self.cancel.connect("clicked", lambda *_: self.finish(False))
        buttons.append(self.cancel)
        self.accept = None
        if action:
            self.accept = Gtk.Button(label=action)
            self.accept.add_css_class(
                "destructive-action" if destructive else "suggested-action"
            )
            self.accept.connect("clicked", lambda *_: self.finish(True))
            buttons.append(self.accept)
        outer.append(buttons)
        self.window.set_default_widget(self.cancel)

    def close_requested(self, *_):
        self.finish(None)
        return True

    def finish(self, value):
        self.answer = value
        self.loop.quit()

    def run(self):
        self.window.present()
        self.cancel.grab_focus()
        try:
            self.loop.run()
        finally:
            self.window.destroy()
        return self.answer


def installation(manifest, item, root: Path, *, preview=False):
    from .signing import LABEL

    snap = item["backend"] == "snap"
    scope = "Snap · all accounts" if snap else "Flatpak · this user"
    return Prompt(
        "LINST package preview" if preview else "Install application",
        manifest["name"],
        "Version " + manifest["version"],
        [
            ("Application ID", manifest["id"]),
            ("Publisher claim", manifest["publisher"]),
            ("Signed by", LABEL),
            ("Backend", scope),
            ("Target", item["name"] if snap else item["ref"]),
            ("Architecture", item["arch"]),
            ("Backend signature", "Unchecked"),
        ],
        (
            "Preview only. No app will be installed."
            if preview
            else "Test build. Flatpak may download dependencies. Desktop setup will remain pending."
        ),
        None if preview or snap else "Install",
        icon=root / manifest["icon"],
    )


def removal(shown):
    record = shown.record
    fields = [
        ("Backend", record.backend),
        ("Scope", "All accounts" if shown.all_accounts else "This user"),
        ("App data", "Delete" if shown.delete_data else "Keep shared data"),
    ]
    if shown.evidence.snapshot_ids:
        fields.append(
            ("Snapshot sets", ", ".join(map(str, shown.evidence.snapshot_ids)))
        )
    return Prompt(
        "Confirm removal",
        record.display_name,
        record.target,
        fields,
        shown.summary(),
        "Remove",
        destructive=True,
    )
