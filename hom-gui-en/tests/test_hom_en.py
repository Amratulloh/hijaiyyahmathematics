"""English desktop regressions. Run from a checkout with Tk and Pillow."""

from __future__ import annotations

import importlib
import time
import tkinter as tk
from unittest.mock import patch

import pytest
from hom_en import lisan_en, release_en
from hom_en.app import HOMAppEN
from hom_en.execution import outcome

from hijaiyyah.core.master_table import MASTER_TABLE
from hijaiyyah.lisan.web_api import run_minsky_experiment


def valid():
    return dict(
        ok=True,
        mode="hardware",
        evaluator={"halted": True},
        hvm={"halted": True},
        compilation={"hpg1_raw_ok": True, "hpg1_overlay_ok": True},
        two_way_parity=True,
    )


@pytest.mark.parametrize(
    "diff,want",
    [
        ({}, "PASS"),
        (dict(rtl_requested=True, rtl_available=False), "RTL SKIPPED"),
        (dict(two_way_parity=False), "MISMATCH"),
        (dict(three_way_parity=False), "MISMATCH"),
        (dict(hvm={"halted": False}), "ENGINE ERROR"),
        (dict(compilation={"hpg1_overlay_ok": False, "hpg1_raw_ok": True}), "HPG1 FAILED"),
        (dict(compilation={"hpg1_overlay_ok": True, "hpg1_raw_ok": False}), "HPG1 FAILED"),
        (dict(minsky_meta={"matches_expected": False}), "MISMATCH"),
    ],
)
def test_outcome(diff, want):
    assert outcome({**valid(), **diff}) == want


@pytest.mark.parametrize("x,y", [(0, 28**28), (-1, 0), (3, -2), (20001, 0), ("bad", 2), (0, 1.5)])
def test_minsky_rejects_invalid_input(x, y):
    r = run_minsky_experiment(dict(c0=x, c1=y))
    assert not r["ok"] and r["error"] and "Untuk" not in r["error"]


def test_wrap_and_abstract():
    for mode, result in (("hardware", "0"), ("abstract", "4294967296")):
        r = run_minsky_experiment(dict(mode=mode, c0=1, c1=4294967295))
        assert r["ok"] and r["minsky_meta"]["matches_expected"]
        assert r["minsky_meta"]["expected_prints"] == r["evaluator"]["prints"] == [result]
        assert ("wrap" in r["minsky_meta"]["expected_formula"]) == (mode == "hardware")


def test_minsky_oracle_rejects_wrong_value(monkeypatch):
    api = importlib.import_module("hijaiyyah.lisan.web_api")
    monkeypatch.setattr(
        api, "execute_source", lambda p: dict(ok=True, mode="abstract", evaluator={"prints": ["8"]})
    )
    r = run_minsky_experiment(dict(c0=1, c1=2))
    assert not r["ok"] and not r["minsky_meta"]["matches_expected"]


def test_diagnostics_negative_controls(monkeypatch):
    release = release_en.ReleaseTabEN.__new__(release_en.ReleaseTabEN)
    release._table = MASTER_TABLE
    monkeypatch.setattr(type(MASTER_TABLE), "compute_sha256", lambda *a: "0" * 64)
    monkeypatch.setattr(release_en, "rom_sha256", lambda _: "0" * 64)
    monkeypatch.setattr(release_en, "AUTHOR_NAME", "")
    text = release._collect()
    assert "INCOMPLETE" in text and "FAIL   Dataset" in text and "FAIL   ROM" in text
    assert "FAIL   Author signature (MA-SIG)" in text
    assert "MA-SIG · Ed25519 FAILED" in text
    assert "WARNING" in text and "authentic and intact" not in text


@pytest.fixture(scope="module")
def desktop():
    original = tk.Tk.__init__

    def hide(root, *args, **kwargs):
        original(root, *args, **kwargs)
        root.attributes("-alpha", 0)

    with patch.object(tk.Tk, "__init__", hide):
        try:
            app = HOMAppEN()
        except tk.TclError as exc:
            if "display" in str(exc).lower():
                pytest.skip("Display unavailable")
            raise
    errors = []

    def record(*exc):
        errors.append(exc)

    app._root.report_callback_exception = record
    yield app
    app._root.destroy()
    assert not errors


def wait(root, check, timeout=35):
    deadline = time.monotonic() + timeout
    while not check():
        root.update()
        assert time.monotonic() < deadline
        time.sleep(0.02)


def test_navigation(desktop):
    r = desktop._root
    assert len(desktop._nav_buttons) == len(desktop._nb.tabs()) == 17
    for k, i in desktop._tab_index_by_key.items():
        desktop._nav_buttons[k].invoke()
        r.update_idletasks()
        assert desktop._nb.index("current") == i
    desktop.select_view("overview")
    for w, h in [(960, 650), (1280, 720), (1440, 900)]:
        r.geometry(f"{w}x{h}")
        r.update()
        o = desktop.overview.orbit
        wait(r, lambda o=o: len(o.hits) == 28 and o.layout == (o.winfo_width(), o.winfo_height()))
        assert o.winfo_width() > 400 and o.winfo_height() > 300
    assert len(desktop._lisan_tab._tag_tree.get_children()) == 99


def test_header(desktop):
    title = desktop.lab_title
    assert title.cget("text") == "Hijaiyyah Mathematical Computing Laboratory"
    desktop.select_view("release")
    for width in (900, 1024, 1280, 1440):
        desktop._root.geometry(f"{width}x720")
        desktop._root.update()
        assert abs(2 * title.winfo_x() + title.winfo_width() - title.master.winfo_width()) <= 2
        assert title.winfo_width() == title.winfo_reqwidth()
        for widget in title.master.pack_slaves():
            if widget != title and widget.winfo_y() < title.winfo_y() + title.winfo_height():
                assert (
                    widget.winfo_x() + widget.winfo_width() <= title.winfo_x()
                    or widget.winfo_x() >= title.winfo_x() + title.winfo_width()
                )


def test_orbit(desktop):
    desktop.select_view("overview")
    o = desktop.overview.orbit
    wait(desktop._root, lambda: len(o.hits) == 28)
    x, y, _, idx = o.hits[-1]
    for event in ("<ButtonPress-1>", "<ButtonRelease-1>"):
        o.event_generate(event, x=int(x), y=int(y))
    assert desktop.overview.index == idx
    old = o.yaw
    o.event_generate("<ButtonPress-1>", x=80, y=90)
    o.event_generate("<B1-Motion>", x=140, y=94)
    o.event_generate("<ButtonRelease-1>", x=140, y=94)
    assert old != o.yaw
    o.scale_by(1.1)
    assert o.zoom > 1
    o.reset()
    assert o.zoom == 1
    o.toggle()
    wait(desktop._root, lambda: o.phase > 0)
    o.toggle()
    desktop.overview.inspect_letter()
    assert desktop.explorer._selected == o.entries[idx]


def assert_identity(text):
    for item in (
        "Author & Designer",
        "Maulana Amratulloh",
        "Hijaiyyah Mathematical Computing Laboratory (HMCL)",
        "Amratulloh International Academy Foundation",
        "Proprietary Software License",
        "PATENT_RELEASE.md",
        "Not specified in the declaration",
    ):
        assert item in text


def test_local_baseline():
    release = release_en.ReleaseTabEN.__new__(release_en.ReleaseTabEN)
    release._table = MASTER_TABLE
    snapshot = release._collect()
    assert "CHECKS PASSED (16/16)" in snapshot, snapshot
    assert_identity(snapshot)
    assert "MA-SIG · Ed25519 VERIFIED" in snapshot
    assert "Author signature verified via RFC 8032 Ed25519" in snapshot


def test_diagnostic_export(desktop, monkeypatch, tmp_path):
    release = desktop._release_tab
    path = tmp_path / "report.txt"
    monkeypatch.setattr(release_en.filedialog, "asksaveasfilename", lambda **kw: str(path))
    release._export_certificate()
    assert "NOT CHECKED" in path.read_text("utf8")
    assert_identity(path.read_text("utf8"))
    monkeypatch.setattr(release, "_verify_hcpu_print32", lambda: (False, "control failure"))
    release._verify_release()
    snap = release._report()
    assert_identity(snap)
    for show in (release._show_certificate, release._show_manifest, release._show_citation):
        show()
        assert_identity(release._text.get("1.0", "end-1c"))
    release._show_architecture()
    release._export_certificate()
    assert path.read_text("utf8").strip() == snap.strip()
    assert "INCOMPLETE" in snap and "control failure" in snap and "SILICON-SEALED" not in snap


def test_roundtrip(desktop, monkeypatch, tmp_path):
    tab = desktop._lisan_tab
    f = tmp_path / "test.hij"
    data = "\nابت\n\n".encode()
    f.write_bytes(data)
    for ask in ("askopenfilename", "asksaveasfilename"):
        monkeypatch.setattr(lisan_en.filedialog, ask, lambda **kw: str(f))
    tab._open_file()
    tab._save_file()
    assert f.read_bytes() == data
    tab._clear_editor()
    assert "EMPTY" in tab._purity_lbl.cget("text")


def test_exception_recovery(desktop, monkeypatch):
    tab = desktop._lisan_tab
    desktop.select_view("lisan_ide")

    def boom(*args):
        raise RuntimeError("controlled exception")

    for fn in ("run_minsky_experiment", "execute_source"):
        monkeypatch.setattr(lisan_en, fn, boom)
    for launch in (
        lambda: tab._run_minsky(preset="add"),
        lambda: tab._run_program(mode="abstract", with_rtl=False),
    ):
        launch()
        assert tab._busy and str(tab._btn_run["state"]) == "disabled"
        wait(desktop._root, lambda: not tab._busy)
        assert str(tab._btn_run["state"]) == "normal"
        assert "ERROR" in tab._status_lbl.cget("text")


def test_interactive_examples(desktop):
    from hom_en.examples3d import GUIDES

    lab = desktop.lab
    root = desktop._root
    assert set(GUIDES) == set(desktop._nav_buttons)
    source = desktop._lisan_tab._get_source()
    snapshot = desktop._release_tab._snapshot
    expected = {
        "overview": [3, 0, 3],
        "audit": [28] * 6,
        "lisan_ide": [7, 5, 12, 12],
        "hisa_machine": [1, 2, 3, 4, 5],
        "hc_ide": list(MASTER_TABLE.get_by_char("ب").vector),
        "release": [1] * 16,
    }
    root.geometry("1024x680")
    lab.tour_button.invoke()
    for key in GUIDES:
        assert lab.key == key, (lab.key, key, lab.result.cget("text"), lab.readout.cget("text"))
        wait(root, lambda: not lab.running, timeout=120)
        assert lab.scene.names, (key, lab.readout.cget("text"))
        assert lab.timer and lab.values.size() == len(lab.scene.names)
        if key in expected:
            assert lab.scene.values == expected[key]
        lab.pause.invoke()
        assert lab.timer is None
        lab.choose(-1)
        wait(root, lambda: lab.scene.pending is None)
        assert lab.scene.find_withtag("bar0")
        glyphs = lab.scene.find_withtag("glyph")
        assert glyphs
        if key in ("master_table", "five_fields"):
            entries = list(MASTER_TABLE.all_entries())
            assert len(entries) == 28
            for i, e in enumerate(entries):
                labels = set(glyphs).intersection(lab.scene.find_withtag(f"bar{i}"))
                assert labels and all(lab.scene.itemcget(t, "text") == e.char for t in labels)
            face = max(set(glyphs).intersection(lab.scene.find_withtag("bar4")))
            x, y = lab.scene.coords(face)
            for event in ("<ButtonPress-1>", "<ButtonRelease-1>"):
                lab.scene.event_generate(event, x=int(x), y=int(y))
            assert lab.scene.selected == 4
            lab.choose(-1)
        assert lab.scene.selected == lab.values.size() - 1
        lab.pause.invoke()
        assert lab.timer
        # Advance one frame synchronously so a slow display cannot skip a module
        # while Tk drains the event queue. The separate timer test runs unpatched.
        lab.page.after_cancel(lab.timer)
        lab.start -= 60
        lab.tick()
    wait(root, lambda: not lab.touring)
    lab.back.invoke()
    assert lab.timer is None and not lab.opened
    assert desktop._lisan_tab._get_source() == source
    assert desktop._release_tab._snapshot is snapshot


def test_automatic_tour(desktop):
    lab = desktop.lab
    lab.run.invoke()
    wait(desktop._root, lambda: lab.timer is not None)
    lab.tour_button.invoke()
    wait(desktop._root, lambda: lab.timer is not None)
    assert lab.touring and lab.key == "overview"
    lab.start -= 25
    wait(desktop._root, lambda: lab.key == "audit" and lab.timer is not None)
    lab.tour_button.invoke()
    assert not lab.touring and not lab.timer
    desktop.select_view("overview")
    assert not lab.opened


def test_assembly_demos():
    from hijaiyyah.gui.tabs.hisa_machine import DEMO_PROGRAMS, HISAMachine, assemble

    for name, src in DEMO_PROGRAMS.items():
        m = HISAMachine(MASTER_TABLE)
        code = assemble(src)
        m.load_program(code)
        trace = [m.step() for _ in code]
        assert m.dump_state()["halted"] and m.dump_state()["exit_code"] == 0
        if name == "All 28 Guard Check":
            assert sum("PASS" in e.description for e in trace) == 28


def test_compiler_panel(desktop):
    from hom_en.refinement import DEMO

    desktop.select_view("lisan_ide")
    tab = desktop._lisan_tab
    before = tab._get_source()
    tab._equivalence.invoke()
    panel = tab._proof_panel
    panel.win.attributes("-alpha", 0)
    try:
        panel.demo()
        wait(desktop._root, lambda: not panel.busy)
        assert "TRANSLATION CHECK PASSED" in panel.status.cget("text")
        assert "[0, 4294967294]" in panel.text.get("1.0", "end")
        assert before == tab._get_source()
        tab._set_source(DEMO)
        panel.editor()
        wait(desktop._root, lambda: not panel.busy)
        assert "TRANSLATION CHECK PASSED" in panel.status.cget("text")
        tab._set_source("ابت")
        panel.editor()
        wait(desktop._root, lambda: not panel.busy)
        assert "OUTSIDE SCOPE" in panel.status.cget("text")
    finally:
        tab._set_source(before)
        panel.win.destroy()
