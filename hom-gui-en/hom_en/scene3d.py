"""Interactive perspective plot for the measured outputs of a lab exercise."""

import math
import tkinter as tk

from PIL import ImageTk

from hijaiyyah.core.master_table import MASTER_TABLE

from .dashboard import font
from .orbit import CYAN, GOLD, NIGHT, background

ALPHABET = tuple(entry.char for entry in MASTER_TABLE.all_entries())

# Numbers, register indices and byte offsets are not alphabet indices.
# Only the two per-letter charts attach a glyph to every measurement.
PER_LETTER = {"master_table", "five_fields"}
SOURCES = {
    "overview": "ج",
    "letter_explorer": "ج",
    "csgi": "ج",
    "geometry_lab": "بس",
    "string_integral": "بسم",
    "hcell_pipeline": "بسم",
    "hc_ide": "ب",
    "hisa_machine": "ب",
    "hisab": "ب",
    "bytecode": "ا",
}


class Scene(tk.Canvas):
    def __init__(self, parent, choose):
        super().__init__(
            parent, width=20, height=20, bd=0, bg=NIGHT, highlightthickness=0, takefocus=True
        )
        self.choose = choose
        self.names = []
        self.key = None
        self.photo = None
        self.pending = None
        self.drag = None
        self.selected = 0
        self.reset()
        self.bind("<Configure>", self.schedule)
        self.bind("<Map>", self.schedule)
        self.bind("<ButtonPress-1>", self.press)
        self.bind("<B1-Motion>", self.motion)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<MouseWheel>", lambda e: self.scale_by(1.1 if e.delta > 0 else 1 / 1.1))
        self.bind("<Button-4>", lambda e: self.scale_by(1.1))
        self.bind("<Button-5>", lambda e: self.scale_by(1 / 1.1))
        for key, delta in [("Left", -1), ("Right", 1)]:
            self.bind(f"<{key}>", lambda e, d=delta: self.choose(self.selected + d))
        self.bind("<Home>", lambda e: self.reset())

    def press(self, event):
        self.focus_set()
        self.drag = event.x, event.y, self.yaw, self.pitch

    def motion(self, event):
        if self.drag:
            x, y, a, b = self.drag
            self.yaw = a + (event.x - x) * 0.009
            self.pitch = max(0.16, min(1.45, b + (event.y - y) * 0.008))
            self.schedule()

    def release(self, event):
        if self.drag and abs(event.x - self.drag[0]) + abs(event.y - self.drag[1]) < 5:
            for item in reversed(
                self.find_overlapping(event.x - 2, event.y - 2, event.x + 2, event.y + 2)
            ):
                tags = self.gettags(item)
                if tags and tags[0].startswith("bar"):
                    self.choose(int(tags[0][3:]))
                    break
        self.drag = None

    def reset(self):
        self.pitch = 0.79 if len(self.names) > 6 else 0.54
        self.yaw = 0.42
        if self.key in PER_LETTER:
            self.pitch = 1.11
            self.yaw = 0.18
        self.zoom = 1.0
        self.schedule()

    def scale_by(self, factor):
        self.zoom = max(0.6, min(1.8, self.zoom * factor))
        self.schedule()

    def schedule(self, event=None):
        if self.pending is None and self.winfo_ismapped():
            self.pending = self.after(16, self.paint)

    def glyph(self, x, y, char, size, tag, active):
        # An upright face on the rotating chart, with depth towards the camera axis.
        depth = max(2, round(size * 0.105))
        dx = math.cos(self.yaw) * 0.8
        colors = ("#7a390b", "#cc7418", "#ffdf87") if active else ("#08486a", "#2186ad", "#dbfbff")
        for layer in range(depth, -1, -1):
            ink = colors[0] if layer > 1 else colors[2 - layer]
            self.create_text(
                x - layer * dx,
                y + layer,
                text=char,
                fill=ink,
                font=("Arial", -size, "bold"),
                tags=(tag, "glyph"),
            )

    def paint(self):
        self.pending = None
        if not self.winfo_ismapped():
            return
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if min(w, h) < 20 or not self.names:
            return
        if self.photo is None or (self.photo.width(), self.photo.height()) != (w, h):
            self.photo = ImageTk.PhotoImage(background(w, h, min(w, h) * 0.40), master=self)
        self.create_image(w / 2, h / 2, image=self.photo)
        per_letter = self.key in PER_LETTER
        heading = "" if per_letter else SOURCES.get(self.key, "".join(ALPHABET))
        band = 0 if per_letter else min(83, int(h * 0.21))
        nx = self.cols
        nz = math.ceil(len(self.names) / nx)
        height = max(1.55, nx * 0.37)
        if per_letter:
            height = 1.20
        size = math.hypot(nx, nz)
        peak = max(max(self.values), 1)
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        u, v = math.cos(self.pitch), math.sin(self.pitch)

        # Camera looks down at the center of the volume. Fit its projected corners.
        def project(x, y, z):
            d = x * s + z * c
            y -= height * 0.48
            k = 1 / (1 - (d * u + y * v) / (size * 3.4))
            return (x * c - z * s) * k, (d * v - y * u) * k

        corners = [
            project(x, y, z)
            for x in (-nx / 2, nx / 2)
            for y in (0, height)
            for z in (-nz / 2, nz / 2)
        ]
        xs, ys = zip(*corners, strict=True)
        scale = (
            min((w - 60) / (max(xs) - min(xs)), (h - 70 - band) / (max(ys) - min(ys))) * self.zoom
        )
        cx = w / 2 - (max(xs) + min(xs)) * scale / 2
        cy = (h + band) / 2 - (max(ys) + min(ys)) * scale / 2

        def point(x, y, z):
            a, b = project(x, y, z)
            return cx + a * scale, cy + b * scale

        def square(x, y, z, r):
            return [point(x + i * r, y, z + j * r) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

        deck = [
            point(x, 0, z)
            for x, z in ((-nx / 2, -nz / 2), (nx / 2, -nz / 2), (nx / 2, nz / 2), (-nx / 2, nz / 2))
        ]
        lower = [(x, y + 6) for x, y in deck]
        self.create_polygon(lower, fill="#0a1a31", outline="#16749a", width=2)
        self.create_polygon(deck, fill="#0a2137", outline="#4dadcf", width=2)
        for i in range(1, nx):
            self.create_line(
                *point(i - nx / 2, 0, -nz / 2), *point(i - nx / 2, 0, nz / 2), fill="#24506c"
            )
        for i in range(1, nz):
            self.create_line(
                *point(-nx / 2, 0, i - nz / 2), *point(nx / 2, 0, i - nz / 2), fill="#24506c"
            )
        bars = []
        for i, value in enumerate(self.values):
            x, z = i % nx - (nx - 1) / 2, i // nx - (nz - 1) / 2
            bars.append((x * s + z * c, i, x, z, height * value / peak))
        anchors = []
        for _, i, x, z, y in sorted(bars):
            tag = f"bar{i}"
            active = i == self.selected
            edge = GOLD if active else CYAN
            foot = square(x, 0, z, 0.35)
            cap = square(x, y, z, 0.35)
            # Only camera-facing vertical facets are visible.
            for j, light in enumerate((-c, s, c, -s)):
                if light <= 0 or not y:
                    continue
                b = (j + 1) % 4
                shade = ("#8f451a", "#c17826") if active else ("#0c4466", "#087e99")
                self.create_polygon(
                    foot[j], foot[b], cap[b], cap[j], fill=shade[j % 2], outline=edge, tags=tag
                )
                for k in range(1, 5):
                    left, right = foot[j], foot[b]
                    a, t = cap[j], cap[b]
                    self.create_line(
                        *(
                            p + (q - p) * k / 5
                            for p, q in zip((*left, *right), (*a, *t), strict=True)
                        ),
                        fill="#e6a243" if active else "#269eb0",
                        tags=tag,
                    )
            self.create_polygon(
                cap,
                fill=("#67401e" if active else "#0c3454")
                if per_letter
                else (edge if y or active else "#15374d"),
                outline="#fff1c8" if active else "#98faff",
                width=2 if active else 1,
                tags=tag,
            )
            px, py = point(x, y, z)
            if per_letter:
                # Put the letter above the value on its cap. Render all letters
                # after the solids so that a taller column cannot hide a letter.
                anchors.append((i, px, py))
                continue
            if scale > 37 or active:
                self.create_text(
                    px,
                    py,
                    text=f"{self.values[i]:.3g}",
                    font=font(max(10, min(15, int(scale * 0.22))), True),
                    fill="#061327" if y or active else CYAN,
                    tags=tag,
                )
            if nz == 1 and len(self.names[i]) < 13 and abs(c) * scale > 88 and c > 0.5:
                self.create_text(
                    *point(x, 0, 0.67),
                    text=self.names[i],
                    fill=edge,
                    font=font(12, True),
                    anchor="n",
                    tags=tag,
                )
        if anchors:
            size = max(15, min(43, int(scale * 0.43)))
            used = []
            for i, x, y in sorted(anchors, key=lambda a: -a[2]):
                ty = y - size * 0.42
                for _ in range(12):
                    if all(abs(x - a) > size or abs(ty - b) > size * 1.44 for a, b in used):
                        break
                    ty -= size * 0.35
                used.append((x, ty))
                tag = f"bar{i}"
                active = i == self.selected
                if y - ty > size:
                    self.create_line(
                        x, y, x, ty + size * 0.4, fill=GOLD if active else "#689fc2", tags=tag
                    )
                if scale >= 49:
                    self.create_text(
                        x,
                        ty + size * 0.78,
                        text=f"{self.values[i]:.3g}",
                        font=font(max(10, min(15, int(scale * 0.16))), True),
                        fill=GOLD if active else CYAN,
                        tags=tag,
                    )
                self.glyph(x, ty, ALPHABET[i], size, tag, active)
        elif heading:
            # Show the actual input letters for a vector or program. For
            # aggregate checks show the whole alphabet as a reference.
            group = len(heading)
            rows = 2 if group > 14 and w < 690 else 1
            across = math.ceil(group / rows)
            spacing = min(band * 1.1, (w - 28) / across)
            fs = max(15, min(int(band * 0.83 / rows), int(spacing * 1.02), 58))
            for j, char in enumerate(heading):
                x = w / 2 + ((across - 1) / 2 - j % across) * spacing
                y = (j // across + 0.5) * band / rows + 4
                self.glyph(x, y, char, fs, "source", group <= 3)
        self.create_text(
            14,
            band + 10,
            text=f"3D   /   {len(self.names):02} VALUES",
            font=("Consolas", -12),
            fill=CYAN,
            anchor="nw",
        )
