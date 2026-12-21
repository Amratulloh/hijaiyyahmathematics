"""Perspective renderer for the 28 alphabet entries. No network or GPU required."""

from __future__ import annotations

import math
import random
import time
import tkinter as tk
from functools import lru_cache
from math import cos, pi, sin, tau

from PIL import Image, ImageDraw, ImageTk

NIGHT = "#070e1b"
CYAN = "#63e6ee"
GOLD = "#ffd083"


def background(w, h, radius):
    """Render the static instrument dial once per layout change."""
    rng = random.Random(28)
    base = Image.new("RGB", (w, h), NIGHT)
    x, y = w // 2, h // 2
    s = int(radius * 3.4)
    glow = Image.radial_gradient("L").point(lambda v: int(255 * (1 - v / 255) ** 2)).resize((s, s))
    base.paste("#135076", (x - s // 2, y - s // 2, x - s // 2 + s, y - s // 2 + s), glow)
    ink = ImageDraw.Draw(base, "RGBA")
    for i in range(x % 36, w, 36):
        for j in range(y % 36, h, 36):
            ink.point((i, j), fill=(118, 174, 212, 78))
    for _ in range(w * h // 950):
        i, j = rng.randrange(w), rng.randrange(h)
        ink.point((i, j), fill=(161, 215, 255, rng.randint(50, 210)))
    for _ in range(18):
        i, j = rng.randrange(w), rng.randrange(h)
        ink.line((i - 2, j, i + 2, j), (129, 194, 238, 80))
        ink.line((i, j - 2, i, j + 2), (129, 194, 238, 100))
    for ratio in (0.37, 0.63, 0.96, 1.15, 1.19):
        r = radius * ratio
        ink.ellipse((x - r, y - r, x + r, y + r), outline=(62, 149, 195, 48))
    for i in range(180):
        a = i * tau / 180
        length = 9 if i % 15 == 0 else (5 if not i % 5 else 2)
        r = radius * 1.15
        ink.line(
            (x + r * cos(a), y + r * sin(a), x + (r + length) * cos(a), y + (r + length) * sin(a)),
            (116, 210, 247, 140 if length > 5 else 61),
        )
    for i in range(8):
        r = radius * 1.19
        ink.arc(
            (x - r, y - r, x + r, y + r), i * 45 + 1, i * 45 + 9, fill=(79, 192, 225, 86), width=2
        )
    for i in (-1, 1):
        for j in (-1, 1):
            a = x + (x - 16) * i
            b = y + (y - 15) * j
            ink.line((a - i * 11, b, a, b, a, b - j * 11), (88, 161, 197, 140))
    return base


@lru_cache(maxsize=80)
def jewel(radius, style):
    """A depth-scaled sphere with a rim, specular light and soft halo."""
    k = 3
    r = radius * k
    size = r * 4
    hot = style == "gold"
    light = (255, 190, 76) if hot else (54, 215, 255)
    im = Image.new("RGBA", (size, size))
    d = ImageDraw.Draw(im)

    def disk(z, fill, outline=None, stroke=1):
        d.ellipse((2 * r - z, 2 * r - z, 2 * r + z - 1, 2 * r + z - 1), fill, outline, stroke)

    for i in range(2 * r, r, -k):
        disk(i, (*light, int((2 - i / r) ** 3 * (135 if hot else 48))))
    disk(r, (6, 18, 33, 255), (*light, 255 if style != "far" else 135), k)
    tone = (139, 79, 14) if hot else ((17, 78, 108) if style != "far" else (17, 48, 75))
    for j in range(r - k, 0, -1):
        v = 1 - (j / r) ** 2
        color = tuple(int(v * b + (1 - v) * c) for b, c in zip((7, 17, 30), tone, strict=True))
        disk(j, (*color, 255))
    d.arc((r + k, r + k, 3 * r - k, 3 * r - k), 203, 291, fill=(255, 253, 230, 210), width=k)
    return im.resize((radius * 4, radius * 4), Image.Resampling.LANCZOS)


class Orbit(tk.Canvas):
    """Three inclined orbital planes. Depth ordering also determines picking."""

    def __init__(self, parent, entries, choose):
        super().__init__(
            parent, bg=NIGHT, bd=0, highlightthickness=0, width=100, height=100, takefocus=True
        )
        self.entries = entries
        self.choose = choose
        self.active = 4
        self.hover = None
        self.sprites = {}
        self.dial = None
        self.layout = None
        self.timer = None
        self.last = time.monotonic()
        self.playing = False
        self.drag = None
        self.hits = []
        self.on_play = lambda: None
        self.bind("<Configure>", self.invalidate)
        self.bind("<Map>", self.invalidate)
        self.bind("<Unmap>", self.stop)
        self.bind("<Destroy>", self.stop)
        self.bind("<ButtonPress-1>", self.press)
        self.bind("<B1-Motion>", self.motion)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Motion>", self.point)
        self.bind("<Leave>", self.leave)
        self.bind("<MouseWheel>", lambda e: self.scale_by(1.1 if e.delta > 0 else 1 / 1.1))
        self.bind("<Button-4>", lambda e: self.scale_by(1.1))
        self.bind("<Button-5>", lambda e: self.scale_by(1 / 1.1))
        self.bind("<Left>", lambda e: choose((self.active - 1) % 28))
        self.bind("<Right>", lambda e: choose((self.active + 1) % 28))
        self.bind("<space>", lambda e: self.toggle())
        self.reset()

    def reset(self):
        self.yaw = 0.04
        self.pitch = 0.12
        self.zoom = 1.0
        self.phase = 0.0
        if self.playing:
            self.toggle()
        self.invalidate()

    def toggle(self):
        self.playing = not self.playing
        self.last = time.monotonic()
        self.on_play()
        self.invalidate()

    def stop(self, event=None):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None

    def invalidate(self, event=None):
        if self.timer is None and self.winfo_ismapped():
            self.timer = self.after(12, self.paint)

    def scale_by(self, factor):
        self.zoom = max(0.65, min(1.65, self.zoom * factor))
        self.invalidate()
        return "break"

    def press(self, e):
        self.focus_set()
        self.drag = (e.x, e.y, self.yaw, self.pitch, self.hit(e))
        self.configure(cursor="fleur")

    def motion(self, e):
        if not self.drag:
            return
        x, y, yaw, pitch, _ = self.drag
        self.yaw = yaw + (e.x - x) * 0.008
        self.pitch = pitch + (e.y - y) * 0.007
        self.hover = None
        self.invalidate()

    def release(self, e):
        if self.drag is not None:
            x, y, _, _, idx = self.drag
            self.drag = None
            if abs(e.x - x) + abs(e.y - y) < 6 and idx is not None:
                self.choose(idx)
        self.point(e)

    def hit(self, e):
        for x, y, r, i in reversed(self.hits):
            if (x - e.x) ** 2 + (y - e.y) ** 2 <= (r + 4) ** 2:
                return i
        return None

    def point(self, e):
        h = self.hit(e)
        if self.hover != h:
            self.hover = h
            self.invalidate()
        self.configure(cursor="hand2" if h is not None else "crosshair")

    def leave(self, e):
        self.hover = None
        self.invalidate()

    def project(self, x, y, z):
        """Rotate in world space, then apply a pinhole camera."""
        a, b = self.yaw, self.pitch
        x, z = x * cos(a) + z * sin(a), z * cos(a) - x * sin(a)
        y, z = y * cos(b) - z * sin(b), z * cos(b) + y * sin(b)
        f = 4.5 / (4.5 - z)
        return self.cx + self.scale * x * f, self.cy + self.scale * y * f, z

    def orbital(self, angle, r, tilt, roll):
        x = r * cos(angle)
        y = r * sin(angle) * cos(tilt)
        return self.project(
            x * cos(roll) - y * sin(roll), x * sin(roll) + y * cos(roll), r * sin(angle) * sin(tilt)
        )

    def arc3(self, points, near, far, width=1):
        # Batch each continuous front/back section into one canvas path.
        last = None
        path = []
        for x, y, z in points:
            col = near if z >= 0 else far
            if last and col != last:
                self.create_line(*path, x, y, fill=last, width=width, tags="world")
                path = []
            path.extend((x, y))
            last = col
        if len(path) >= 4:
            self.create_line(*path, fill=last, width=width, tags="world")

    def core(self):
        x, y = self.cx, self.cy
        r = self.scale * 0.265
        self.create_oval(
            x - r, y - r, x + r, y + r, fill="#0b2740", outline="#30617a", tags="world"
        )
        for j in range(12):
            a = j * pi / 12 + self.phase
            self.arc3(
                [
                    self.project(0.265 * sin(t) * cos(a), 0.265 * cos(t), 0.265 * sin(t) * sin(a))
                    for t in (i * tau / 60 for i in range(61))
                ],
                "#185174",
                "#133a58",
            )
        for j in range(-4, 5):
            lat = j * pi / 10
            self.arc3(
                [
                    self.project(
                        0.265 * cos(lat) * cos(t), 0.265 * sin(lat), 0.265 * cos(lat) * sin(t)
                    )
                    for t in (i * tau / 60 for i in range(61))
                ],
                "#216186",
                "#163854",
            )
        for j in (0, 120, 240):
            rr = r + 6
            self.create_arc(
                x - rr,
                y - rr,
                x + rr,
                y + rr,
                start=j + math.degrees(self.phase),
                extent=72,
                width=2,
                outline="#64d6eb",
                style="arc",
                tags="world",
            )
        self.create_text(
            x,
            y - r * 0.10,
            text=self.entries[self.active].char,
            fill=GOLD,
            font=("Arial", -max(24, int(r * 1.16)), "bold"),
            tags="world",
        )

    def paint(self):
        self.timer = None
        if not self.winfo_ismapped():
            return
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20 or h < 20:
            return
        self.cx, self.cy = w / 2, h / 2
        radius = min(w * 0.40, h * 0.413)
        self.scale = radius * self.zoom
        if (w, h) != self.layout:
            self.layout = (w, h)
            self.delete("sky")
            self.dial = ImageTk.PhotoImage(background(w, h, radius), master=self)
            self.create_image(0, 0, image=self.dial, anchor="nw", tags="sky")
        now = time.monotonic()
        if self.playing and self.drag is None and self.hover is None:
            self.phase += min(0.12, now - self.last) * 0.16
        self.last = now
        self.delete("world")
        nodes = []
        for start, count, r, t, b, origin in [
            (0, 6, 0.495, 0.36, -0.52, 0.10),
            (6, 9, 0.766, -0.45, 0.68, 0.055),
            (15, 13, 1.047, 0.38, -0.34, 0.065),
        ]:
            for offset in (0, 0.019):
                self.arc3(
                    [self.orbital(i * tau / 140, r + offset, t, b) for i in range(141)],
                    "#367ba2" if not offset else "#193c57",
                    "#204464" if not offset else "#142e49",
                )
            for i in range(count):
                angle = origin + i * tau / count + self.phase * (1 if start != 6 else -0.78)
                x, y, z = self.orbital(angle, r, t, b)
                nodes.append((z, x, y, start + i))
                dotx, doty, _ = self.orbital(angle + 0.16, r, t, b)
                self.create_oval(
                    dotx - 1.5,
                    doty - 1.5,
                    dotx + 1.5,
                    doty + 1.5,
                    fill="#82e6ff",
                    outline="",
                    tags="world",
                )
        for i, (_, x, y, j) in enumerate(nodes):
            _, px, py, _ = nodes[(i + 7) % 28]
            self.create_line(x, y, px, py, fill="#183c54", tags="world")
            if j == self.active:
                self.create_line(x, y, self.cx, self.cy, fill="#e19a50", dash=(4, 4), tags="world")
        self.core()
        self.hits = []
        for z, x, y, j in sorted(nodes):
            hot = j == self.active or j == self.hover
            size = round(
                max(13, min(28, radius * 0.078))
                * (1 + 0.36 * z)
                * (1.16 if hot else 1)
                * self.zoom**0.4
            )
            size = max(11, size)
            style = "gold" if hot else "far" if z < -0.12 else "near"
            key = (size, style)
            if key not in self.sprites:
                self.sprites[key] = ImageTk.PhotoImage(jewel(*key), master=self)
            self.create_image(x, y, image=self.sprites[key], tags="world")
            self.create_text(
                x,
                y - 1,
                text=self.entries[j].char,
                font=("Arial", -round(size * 1.18), "bold"),
                fill=GOLD if hot else "#effcff" if z > -0.12 else "#a9cfe3",
                tags="world",
            )
            self.hits.append((x, y, size, j))
        if self.hover is not None:
            entry = self.entries[self.hover]
            self.create_text(
                28,
                h - 25,
                anchor="sw",
                text=f"{entry.index:02}  /  {entry.name}",
                fill=GOLD,
                font=("Consolas", -14),
                tags="world",
            )
        if self.playing:
            self.timer = self.after(52, self.paint)
