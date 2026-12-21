"""Read-only lab exercises. Each returns a caption, labels, values and a row width."""

import json
from pathlib import Path

from hijaiyyah.core.constants import V18_SLOTS
from hijaiyyah.core.guards import compute_rho, compute_U
from hijaiyyah.core.master_table import MASTER_TABLE

# Each step names a control in the corresponding desktop workbench.
GUIDES = {
    "overview": (
        "Jim in the atlas",
        "Drag the sky to orbit. Use the wheel to zoom.",
        "Select Jim (ج) or use the arrow keys to reach letter 5.",
        "Read Turning, U and Residue. Choose Inspect letter to see all 18 components.",
    ),
    "audit": (
        "Six guards across HM-28",
        "Open G1–G4 & T1–T2 Guards for all 28 letters.",
        "Inspect each guard column. A count below 28 means at least one letter failed.",
        "Use Full System Audit for the other checks. Export Report saves your results.",
    ),
    "letter_explorer": (
        "Inside Jim",
        "Select Jim (ج) in the letter grid.",
        "Compare the bars in Component Distribution with the Properties table.",
        "Select a nearby letter and compare its Turning Decomposition with Jim.",
    ),
    "master_table": (
        "Twenty-eight rows",
        "Select a letter row in the master table.",
        "Read the first vector column after Name. It contains the turning count.",
        "Compare that column down the table. The 3D view uses four rows of seven letters.",
    ),
    "geometry_lab": (
        "Ba and Sin",
        "Choose Ba (ب) as Letter 1 and Sin (س) as Letter 2.",
        "Choose Full Distance Analysis to compute all three metrics.",
        "Compare Euclidean, Manhattan and Hamming. Pick the same letter twice to get zero.",
    ),
    "five_fields": (
        "Energy by letter",
        "Select Jim (ج) and choose Full Analysis.",
        "Find the energy Φ in the Exometric section.",
        "Open Energy Table (28) to compare Jim with the other letters.",
    ),
    "string_integral": (
        "Adding three letters",
        "Enter بسم in String 1 and choose Analyze.",
        "Read the 18 sums in the Cod₁₈ vector.",
        "Enter مسب in String 2 and choose Anagram Check. Reordering preserves the sums.",
    ),
    "theorems": (
        "Five finite checks",
        "Choose Guard Only, then Injectivity.",
        "Run All 13 Tests to see the complete set. This example runs five checks.",
        "Inspect failures. These tests cover the dataset and do not prove a general theorem.",
    ),
    "lisan_ide": (
        "Two-counter addition",
        "Open Minsky in the LISAN IDE. Select the addition preset.",
        "Set the counters to 7 and 5. Run in hardware mode using the local evaluator and HVM.",
        "Compare both printed results with 12. No physical board is used.",
    ),
    "hc_ide": (
        "Hello Hybit",
        "Choose Hello Hybit under Basics. Save your current source before loading another example.",
        "Choose Evaluate to run the HC source for Ba (ب).",
        "Read the full vector in Output Console. The columns show the 18 values printed by HC.",
    ),
    "hisa_machine": (
        "Trace Load Ba",
        "Choose Load Ba in Demos, then Load Program.",
        "Press Step for each instruction and watch the trace and H0 register.",
        "Look for HALT. Reset before repeating. The 3D trace shows cycle numbers.",
    ),
    "bytecode": (
        "Decode 40000001",
        "Open Decode Hex. Enter 40000001 in the 32-bit field.",
        "Read the opcode, destination, source registers and immediate.",
        "Use Build Instruction and Send to Decoder to compare your own encoding.",
    ),
    "hcell_pipeline": (
        "Benchmark container",
        "Select the first .hcell benchmark. Keep checksum tampering off.",
        "Choose Inspect Static to compile and verify without executing.",
        "Compare the program and container sizes. Check the checksum and overlay results.",
    ),
    "csgi": (
        "Skeleton of Jim",
        "Choose Jim (ج) under Glyph and press Process.",
        "Compare Original and Skeleton. The largest body is thinned separately from dots.",
        "Explore the 3D grid. Each cell counts skeleton pixels in a region of the cropped body.",
    ),
    "hisab": (
        "Round trip for Ba",
        "Select Letter mode, choose Ba (ب) and press Encode.",
        "Read the payload bytes, then choose Validate for the same letter.",
        "Run the Round-Trip Test for all letters. This example compares the recovered Ba vector.",
    ),
    "release": (
        "Local reference checks",
        "Choose Run checks in Release & Diagnostics.",
        "Inspect the result of each check. A zero in this example means a failed check.",
        "Use Export report to save the workbench snapshot. This isolated run leaves it unchanged.",
    ),
    "export": (
        "Preview export sizes",
        "Choose Export JSON for structured data or Export CSV for rows.",
        "Choose a destination in the save dialog. Export Manifest saves version and SHA-256.",
        "The demo compares UTF-8 sizes in memory using LF line endings. It saves no files.",
    ),
}


def exercise(key):
    table = MASTER_TABLE
    letters = list(table.all_entries())
    jim, ba, sin = (table.get_by_char(c) for c in "جبس")
    names = [e.name for e in letters]
    slots = list(V18_SLOTS)
    if key == "overview":
        v = jim.vector
        return (
            "Jim   /   Turning = U + residue",
            ["Turning", "U", "Residue"],
            [v[0], compute_U(v), compute_rho(v)],
            3,
        )
    if key == "audit":
        from hijaiyyah.gui.tabs.audit import evaluate_letter_guards

        rows = [evaluate_letter_guards(e.vector) for e in letters]
        labels = ["G1", "G2", "G3", "G4", "T1", "T2"]
        return (
            "Letters passing each guard   /   28 tested",
            labels,
            [sum(r[k] for r in rows) for k in labels],
            3,
        )
    if key == "letter_explorer":
        return "Jim   /   18 components", slots, list(jim.vector), 6
    if key == "master_table":
        return "Turning count by letter", names, [e.vector[0] for e in letters], 7
    if key == "geometry_lab":
        from hijaiyyah.algebra import intrametric as geo

        return (
            "Ba to Sin   /   three distances",
            ["Euclidean", "Manhattan", "Hamming"],
            [geo.euclidean(ba, sin), geo.manhattan(ba, sin), geo.hamming(ba, sin)],
            3,
        )
    if key == "five_fields":
        from hijaiyyah.gui.tabs.five_fields import exo

        return "Exomatrix energy   /   Φ", names, [exo.phi(exo.build(e)) for e in letters], 7
    if key == "string_integral":
        from hijaiyyah.gui.tabs.string_integral import integ

        v = integ.string_integral("بسم")["cod18"]
        return "Ba + Sin + Mim   /   component sums", slots, list(v), 6
    if key == "theorems":
        from hijaiyyah.gui.tabs import theorems as th

        checks = [
            th._test_guard,
            th._test_injectivity,
            th._test_turning,
            th._test_integral_add,
            th._test_pythagorean,
        ]
        return (
            "Dataset checks   /   1 pass, 0 fail",
            ["Guards", "Injectivity", "Turning", "Additivity", "Pythagorean"],
            [int(f()[0]) for f in checks],
            5,
        )
    if key == "lisan_ide":
        from hijaiyyah.lisan.web_api import run_minsky_experiment

        from .execution import outcome

        r = run_minsky_experiment(dict(preset="add", mode="hardware", c0=7, c1=5, with_rtl=False))
        if outcome(r) != "PASS":
            raise ValueError(r.get("error") or outcome(r))
        return (
            "7 + 5   /   local parity",
            ["Counter 0", "Counter 1", "Evaluator", "HVM"],
            [7, 5, int(r["evaluator"]["prints"][0]), int(r["hvm"]["prints"][0])],
            4,
        )
    if key == "hc_ide":
        from hijaiyyah.gui.tabs.ide import EXAMPLES, HCEvaluator, Lexer, Parser

        program = next(
            group["Hello Hybit"] for group in EXAMPLES.values() if "Hello Hybit" in group
        )
        outputs = []
        HCEvaluator(print_func=lambda *args: outputs.append(args)).evaluate(
            Parser(Lexer(program).tokenize()).parse()
        )
        vector = outputs[-1][-1]
        if isinstance(vector, str):
            vector = json.loads(vector[vector.index("[") :])
        return "HC   /   Ba vector from Hello Hybit", slots, list(vector), 6
    if key == "hisa_machine":
        from hijaiyyah.gui.tabs.hisa_machine import DEMO_PROGRAMS, HISAMachine, assemble

        machine = HISAMachine(table)
        words = assemble(DEMO_PROGRAMS["Load Ba"])
        machine.load_program(words)
        trace = [machine.step() for _ in words]
        return (
            "Load Ba   /   cycle number",
            [e.description for e in trace],
            [e.cycle for e in trace],
            len(trace),
        )
    if key == "bytecode":
        from hijaiyyah.hisa.opcodes import InstructionWord

        iw = InstructionWord(0x40000001)
        return (
            iw.disassemble(),
            ["Opcode", "DST", "SRC1", "SRC2", "IMM"],
            [iw.opcode, iw.dst, iw.src1, iw.src2, iw.imm],
            5,
        )
    if key == "hcell_pipeline":
        from hijaiyyah.gui.tabs.hcell_pipeline import HCELL_EXAMPLES, inspect_hcell_pipeline

        report = inspect_hcell_pipeline(next(iter(HCELL_EXAMPLES.values())))
        if not report.ok or not report.hpg1.checksum_valid or not report.overlay_4b_ok:
            raise ValueError(report.error_message or "Container verification failed")
        pkg = report.hpg1
        return (
            "Verified HPG1   /   words",
            ["Program", "Overhead", "Container"],
            [
                pkg.program_words,
                len(pkg.container_words) - pkg.program_words,
                len(pkg.container_words),
            ],
            3,
        )
    if key == "csgi":
        import numpy as np
        from PIL import Image
        from scipy import ndimage

        from hijaiyyah.skeleton.skeletonizer import zhang_suen_thinness

        path = (
            Path(__file__).resolve().parents[2] / "data" / "kfgqpc" / "glyphs" / f"{jim.index}.png"
        )
        with Image.open(path) as image:
            components, count = ndimage.label(np.array(image.convert("L")) < 128)
        if not count:
            raise ValueError("No glyph body")
        body = components == (np.bincount(components.ravel())[1:].argmax() + 1)
        box = ndimage.find_objects(body.astype(int))[0]
        skeleton = zhang_suen_thinness(body.astype(np.uint8))[box]
        tiles = [
            tile for row in np.array_split(skeleton, 6) for tile in np.array_split(row, 6, axis=1)
        ]
        return (
            "Jim   /   skeleton pixels per tile",
            [f"Row {i // 6 + 1} · Col {i % 6 + 1}" for i in range(36)],
            [int(t.sum()) for t in tiles],
            6,
        )
    if key == "hisab":
        from hijaiyyah.gui.tabs.hisab import deserialize_letter_payload, serialize_letter

        frame = serialize_letter(ba.vector)
        if tuple(deserialize_letter_payload(frame.payload)) != tuple(ba.vector):
            raise ValueError("HISAB round trip mismatch")
        return (
            "Ba   /   recovered payload matches",
            [f"Byte {i}" for i in range(len(frame.payload))],
            list(frame.payload),
            6,
        )
    if key == "release":
        from .release_en import ReleaseTabEN

        collector = ReleaseTabEN.__new__(ReleaseTabEN)
        collector._table = table
        report = collector._collect()
        lines = [s for s in report.splitlines() if s.startswith(("PASS   ", "FAIL   "))]
        return (
            collector._summary + "   /   1 pass, 0 fail",
            [s[7:] for s in lines],
            [int(s.startswith("PASS")) for s in lines],
            4,
        )
    if key == "export":
        from hijaiyyah.gui.theme import APP_VERSION

        manifest = json.dumps({"sha256": table.compute_sha256(), "version": APP_VERSION}, indent=2)
        return (
            "In-memory UTF-8 bytes",
            ["JSON", "CSV", "Manifest"],
            [len(s.encode()) for s in (table.to_json(), table.to_csv(), manifest)],
            3,
        )
    raise KeyError(key)
