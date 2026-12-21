"""Shared navigation for individual 3D exercises. Workers never touch Tk."""

import queue
import threading
import time
import tkinter as tk

from .dashboard import (
    BG,
    CYAN,
    DIM,
    GOLD,
    LINE,
    PANEL,
    SIDE,
    SOFT,
    TEXT,
    button,
    label,
    panel,
)
from .examples3d import GUIDES, exercise
from .scene3d import Scene


def calculate(key, results):
    try:
        caption, names, values, cols = exercise(key)
        if not names or len(names) != len(values):
            raise ValueError("No matching labels and values")
        results.put((key, (caption, names, values, cols)))
    except Exception as exc:
        results.put((key, exc))


class Lab:
    def __init__(self, parent, app):
        self.app = app
        self.key = None
        self.opened = False
        self.auto = False
        self.timer = None
        self.results = queue.Queue()
        self.running = set()
        self.poll_id = None
        bar = tk.Frame(parent, bg=SIDE)
        bar.pack(fill="x")
        self.back = button(bar, "Workbench", self.close)
        self.back.pack(side="left", padx=(17, 2), pady=5)
        self.guide = button(bar, "3D Guide   F1", self.show)
        self.guide.pack(side="left")
        self.run = button(bar, "▶  Run example", self.play, True)
        self.run.pack(side="right", padx=(8, 17))
        self.touring = False
        self.tour_button = button(bar, "Tour all 17", self.tour)
        self.tour_button.pack(side="left", padx=3)
        self.caption = label(bar, "", 13, DIM)
        self.caption.pack(side="right", padx=6)
        tk.Frame(parent, bg=LINE, height=1).pack(fill="x")
        self.page = page = tk.Frame(parent, bg=BG)
        right = panel(page)
        right.pack(side="right", fill="y", padx=(0, 14), pady=12)
        right.configure(width=318)
        right.pack_propagate(False)
        label(right, "HOW TO USE", 12, CYAN, True, code=True).pack(
            anchor="w", padx=16, pady=(14, 4)
        )
        self.title = label(right, "", 19, TEXT, True, wraplength=283, justify="left")
        self.title.pack(anchor="w", padx=16)
        self.steps = []
        for i in range(3):
            row = tk.Frame(right, bg=PANEL)
            row.pack(fill="x", padx=12, pady=(10, 0))
            num = label(row, f"0{i + 1}", 14, GOLD, True, code=True)
            num.pack(side="left", anchor="n", padx=(4, 9), pady=4)
            copy = label(row, "", 14, TEXT, wraplength=244, justify="left", anchor="w")
            copy.pack(side="left", pady=3)
            self.steps.append((row, num, copy))
        self.done = button(right, "Back to workbench", self.close)
        self.done.pack(side="bottom", padx=14, pady=(6, 14), fill="x")
        self.info = label(right, "", 13, DIM, wraplength=280, justify="left", anchor="w")
        self.info.pack(side="bottom", padx=16, fill="x", pady=4)
        self.values = tk.Listbox(
            right,
            bg=SIDE,
            fg=TEXT,
            font=("Consolas", -13),
            height=1,
            highlightthickness=0,
            bd=0,
            activestyle="none",
            selectbackground=LINE,
            selectforeground=GOLD,
            exportselection=False,
        )
        self.values.pack(fill="both", expand=True, padx=14, pady=12)
        self.values.bind("<<ListboxSelect>>", self.pick_row)
        left = panel(page)
        left.pack(side="left", fill="both", expand=True, padx=14, pady=12)
        self.result = label(left, "", 16, TEXT, True, justify="left")
        self.result.pack(anchor="w", padx=14, pady=10)
        controls = tk.Frame(left, bg=PANEL)
        controls.pack(side="bottom", fill="x", pady=8, padx=8)
        for text, cmd in [
            ("‹", lambda: self.choose(self.scene.selected - 1)),
            ("›", lambda: self.choose(self.scene.selected + 1)),
            ("−", lambda: self.scene.scale_by(1 / 1.1)),
            ("+", lambda: self.scene.scale_by(1.1)),
            ("Reset", lambda: self.scene.reset()),
        ]:
            button(controls, text, cmd).pack(side="left", padx=2)
        self.pause = button(controls, "Play", self.toggle)
        self.pause.pack(side="right", padx=3)
        self.readout = label(left, "", 15, GOLD, True, wraplength=360)
        self.readout.pack(side="bottom", pady=(7, 0))
        self.scene = Scene(left, self.choose)
        self.scene.bind("<ButtonPress-1>", lambda e: self.freeze(), add="+")
        self.scene.pack(fill="both", expand=True)
        left.bind("<Configure>", lambda e: self.result.configure(wraplength=max(150, e.width - 34)))
        app._root.bind("<F1>", lambda e: self.close() if self.opened else self.show())
        app._root.bind("<Escape>", lambda e: self.close() if self.opened else None, add="+")

    def pick_row(self, event):
        selection = self.values.curselection()
        if selection:
            self.choose(selection[0])

    def tour(self):
        if self.touring:
            self.cancel_tour()
            self.auto = False
            self.freeze()
            return
        self.visit("overview")

    def visit(self, key):
        self.app.select_view(key)
        self.show(True)
        self.touring = True
        self.tour_button.configure(text="Stop tour", fg=GOLD)

    def cancel_tour(self):
        self.touring = False
        self.tour_button.configure(text="Tour all 17", fg=TEXT)

    def select(self, key):
        self.close()
        self.key = key
        self.caption.configure(text=GUIDES[key][0])

    def close(self):
        self.stop()
        self.cancel_tour()
        self.opened = False
        self.page.place_forget()
        self.back.configure(bg=LINE, fg=CYAN)
        self.guide.configure(bg=SOFT, fg=TEXT)
        if self.key and self.key == "overview":
            self.app.overview.orbit.focus_set()

    def play(self):
        self.show(True)

    def show(self, auto=False):
        self.stop()
        self.cancel_tour()
        self.opened = True
        self.auto = auto
        atlas = self.app.overview.orbit
        if atlas.playing:
            atlas.toggle()
        self.page.place(in_=self.app._nb, relwidth=1, relheight=1)
        self.page.lift()
        self.back.configure(bg=SOFT, fg=TEXT)
        self.guide.configure(bg=LINE, fg=CYAN)
        title, *instructions = GUIDES[self.key]
        self.title.configure(text=title)
        for (_, _, copy), text in zip(self.steps, instructions, strict=True):
            copy.configure(text=text)
        self.highlight(0)
        self.info.configure(
            text="Drag to rotate. Scroll to zoom. Click a column or use ← / → to read its value."
        )
        self.values.delete(0, "end")
        self.scene.key = self.key
        self.scene.names = []
        self.scene.drag = None
        self.scene.reset()
        self.scene.focus_set()
        message = "Thinning the Jim glyph…" if self.key == "csgi" else "Running local example…"
        self.result.configure(text=message, fg=CYAN)
        self.readout.configure(text="Your workbench stays unchanged.")
        self.pause.configure(state="disabled")
        if self.key not in self.running:
            self.running.add(self.key)
            threading.Thread(target=calculate, args=(self.key, self.results), daemon=True).start()
        if self.poll_id is None:
            self.poll_id = self.page.after(30, self.poll)

    def poll(self):
        self.poll_id = None
        while True:
            try:
                key, data = self.results.get_nowait()
            except queue.Empty:
                break
            self.running.remove(key)
            if not self.opened or key != self.key:
                continue
            if isinstance(data, Exception):
                self.result.configure(text="Example unavailable", fg=GOLD)
                self.readout.configure(text=str(data)[:160])
                self.stop()
                self.cancel_tour()
                continue
            caption, self.scene.names, self.scene.values, self.scene.cols = data
            self.scene.reset()
            self.result.configure(text=caption, fg=TEXT)
            self.pause.configure(state="normal")
            for i, (name, value) in enumerate(
                zip(self.scene.names, self.scene.values, strict=True)
            ):
                self.values.insert("end", f" {i + 1:02}  {value:>8.6g}   {name}")
            self.set_index(0)
            if self.auto:
                self.toggle()
        if self.running:
            self.poll_id = self.page.after(40, self.poll)

    def choose(self, index):
        self.freeze()
        self.set_index(index)

    def set_index(self, index):
        scene = self.scene
        if not scene.names:
            return
        i = index % len(scene.names)
        if (
            scene.selected == i
            and self.values.curselection() == (i,)
            and self.readout.cget("text").startswith(f"{i + 1:02} /")
        ):
            scene.schedule()
            return
        scene.selected = i
        self.values.selection_clear(0, "end")
        self.values.selection_set(i)
        self.values.activate(i)
        self.values.see(i)
        self.readout.configure(
            text=f"{i + 1:02} / {len(scene.names):02}     "
            f"{scene.names[i]}    ·    {scene.values[i]:.6g}"
        )
        scene.schedule()

    def highlight(self, index):
        for i, (row, num, copy) in enumerate(self.steps):
            for widget in (row, num, copy):
                widget.configure(bg=LINE if i == index else PANEL)
            copy.configure(fg=TEXT if i == index else DIM)

    def stop(self):
        if self.timer is not None:
            self.page.after_cancel(self.timer)
            self.timer = None
        self.auto = False
        self.offset = 0
        self.pause.configure(text="Play")

    def freeze(self):
        if self.timer is not None:
            self.offset = time.monotonic() - self.start
            self.page.after_cancel(self.timer)
            self.timer = None
            self.pause.configure(text="Resume")

    def toggle(self):
        if self.timer is not None:
            self.freeze()
        elif self.scene.names:
            self.pause.configure(text="Pause")
            self.start = time.monotonic() - self.offset
            self.initial = self.scene.yaw - self.offset * 6.283185307 / max(
                12, len(self.scene.names) * 0.65
            )
            self.tick()

    def next_frame(self):
        self.timer = self.page.after(75, self.tick)

    def tick(self):
        self.timer = None
        elapsed = time.monotonic() - self.start
        count = len(self.scene.names)
        duration = max(12, count * 0.65)
        progress = min(1.0, elapsed / duration)
        self.highlight(min(2, int(progress * 3)))
        self.scene.yaw = self.initial + progress * 6.283185307
        self.set_index(min(count - 1, int(progress * count)))
        if progress < 1:
            # Schedule from the end of a frame. On slower Tk displays an
            # expensive redraw must not leave the next timer already overdue.
            if self.scene.pending is not None:
                self.scene.after_cancel(self.scene.pending)
                self.scene.paint()
            self.timer = self.page.after_idle(self.next_frame)
        else:
            self.stop()
            self.pause.configure(text="Replay")
            if self.touring:
                keys = list(GUIDES)
                index = keys.index(self.key) + 1
                if index < len(keys):
                    self.visit(keys[index])
                else:
                    self.cancel_tour()
