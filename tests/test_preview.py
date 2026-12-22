"""Exercise the real Tk preview using generated pages only."""

import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk

import pymupdf as pdf

from pdf_sheet_composer.gui import Window


class PreviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "wide.pdf"
        with pdf.open() as doc:
            doc.new_page(width=640, height=360).insert_text((40, 70), "Slide")
            doc.save(path)
        root = tk.Tk()
        self.addCleanup(root.destroy)
        self.ui = Window(root)
        self.ui.add([path])
        root.update()

    def test_footer_toggle_independent_of_contents(self):
        ui = self.ui
        self.assertFalse(ui.jobs[0].footer)
        ui.mode.set("每份单独导出")
        ui.refresh()
        toggle = next(c for c in ui.checks if "底部页码" in c["text"])
        toggle.invoke()
        self.assertTrue(ui.jobs[0].footer)
        self.assertFalse(ui.jobs[0].contents)

    def test_window_title(self):
        self.assertTrue(self.ui.root.title().startswith("pdf拼接"))

    def test_cover_drag_snap_and_reset(self):
        from pdf_sheet_composer.cover import Cover
        from pdf_sheet_composer.cover_editor import CoverEditor

        ui = self.ui
        editor = CoverEditor(ui, Cover(text="Title"), 595, 842)
        self.addCleanup(editor.destroy)
        ui.root.update()
        if editor.timer:
            editor.after_cancel(editor.timer)
        editor.render()
        canvas = editor.canvas
        x, y = canvas.winfo_width() // 2, canvas.winfo_height() // 2
        canvas.event_generate("<ButtonPress-1>", x=x, y=y)
        canvas.event_generate("<B1-Motion>", x=x + 2, y=y - 60)
        canvas.event_generate("<ButtonRelease-1>")
        cx, cy = editor.positions["text"]
        self.assertAlmostEqual(cx, 0.5)
        self.assertLess(cy, 0.45)
        editor.center(1)
        self.assertAlmostEqual(editor.positions["text"][1], 0.5)
        editor.reset_positions()
        self.assertIsNone(editor.positions["text"])

    def test_output_name_survives_layout_change(self):
        ui = self.ui
        ui.output_name.set("复习资料")
        ui.presets[4].invoke()
        self.assertEqual(ui.output_name.get(), "复习资料")

    def test_toggle_contents_and_jump(self):
        ui = self.ui
        toggle = next(c for c in ui.checks if "生成目录" in c["text"])
        self.assertEqual(len(ui.sheets), 1)
        toggle.invoke()
        self.assertEqual(len(ui.sheets), 2)
        ui.jump(None)
        self.assertEqual(ui.index, 1)
        ui.mode.set("每份单独导出")
        ui.refresh()
        toggle.invoke()
        self.assertEqual(len(ui.sheets), 1)

    def show(self, n, paper):
        ui = self.ui
        ui.paper.set(paper)
        ui.presets[n].invoke()
        ui.refresh()
        ui.root.update_idletasks()
        ui.root.after_cancel(ui.timer)
        ui.render()
        return ui.image.width(), ui.image.height()

    def test_actual_dimensions_displayed_after_layout_switch(self):
        self.show(8, "A4")
        self.assertIn("210 × 297", self.ui.format["text"])
        self.show(6, "A4")
        self.assertIn("210 × 297", self.ui.format["text"])
        self.show(4, "A4")
        self.assertIn("297 × 210", self.ui.format["text"])
        self.ui.direction.set("竖向")
        self.show(4, "A3")
        self.assertIn("297 × 420", self.ui.format["text"])
        self.show(6, "Letter")
        self.assertIn("215.9 × 279.4", self.ui.format["text"])

    def test_dropdown_values_visible_with_and_without_focus(self):
        ui = self.ui
        style = ttk.Style(ui.root)
        for cb, choice in zip(ui.combos, ("每份单独导出", "4 列 × 2 行", "横向", "A3")):
            with self.subTest(choice=choice):
                cb.tk.call("ttk::combobox::SelectEntry", str(cb), list(cb["values"]).index(choice))
                ui.root.update()
                self.assertEqual(cb.get(), choice)
                name = cb["style"] or cb.winfo_class()
                for focus in ("focus", "!focus"):
                    cb.state([focus])
                    ui.root.update_idletasks()
                    for fg, bg in (
                        ("foreground", "fieldbackground"),
                        ("selectforeground", "selectbackground"),
                    ):
                        ink = cb.winfo_rgb(style.lookup(name, fg, cb.state()))
                        paper = cb.winfo_rgb(style.lookup(name, bg, cb.state()))
                        self.assertNotEqual(ink, paper, f"{choice} invisible ({focus}, {fg})")

    def test_same_scale_compares_sheets_across_orientations_and_sizes(self):
        switches = [b for b in self.ui.controls if b["text"] == "统一比例"]
        self.assertTrue(switches, "No fixed-scale preview control")
        switches[0].invoke()
        w8, h8 = self.show(8, "A4")
        w4, h4 = self.show(4, "A4")
        self.assertAlmostEqual(w8, h4, delta=1)
        self.assertAlmostEqual(h8, w4, delta=1)
        w3, h3 = self.show(4, "A3")
        self.assertAlmostEqual(w3 / w4, 420 / 297, delta=0.012)
        self.assertAlmostEqual(h3 / h4, 297 / 210, delta=0.012)
        self.assertLessEqual(w3, self.ui.canvas.winfo_width())


if __name__ == "__main__":
    unittest.main()
