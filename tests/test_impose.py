import tempfile
import unittest
from pathlib import Path

import pymupdf as pdf

from pdf_sheet_composer.impose import (
    GRIDS,
    export,
    geometry,
    grid_options,
    inspect_pdf,
    plan,
    preview,
    sort_key,
)


class ImpositionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Windows TEMP can use an 8.3 alias while inspect_pdf returns the long path.
        self.folder = Path(tmp.name).resolve()

    def make(self, name, n, rotated=False):
        path = self.folder / name
        with pdf.open() as doc:
            for i in range(n):
                p = doc.new_page(width=500, height=750)
                if i != 4:
                    p.insert_text((45, 70), f"Original_{i}", fontsize=22)
                if rotated:
                    p.set_rotation(90 * (i % 4))
            doc.save(path)
        return inspect_pdf(path)

    def test_join(self):
        a, b = self.make("2-中文.pdf", 5), self.make("11-other.pdf", 4)
        self.assertEqual(sorted([b.path, a.path], key=sort_key), [a.path, b.path])
        job = plan([a, b])[0]
        self.assertEqual([len(s) for s in job.sheets], [8, 1])
        self.assertEqual(job.columns, 4)
        self.assertEqual(job.sheets[-1][0].number, 9)
        self.assertEqual(len(plan([a, b], separate=True)), 2)
        restarted = plan([a, b], fresh=True, restart=True)[0]
        self.assertEqual([len(s) for s in restarted.sheets], [5, 4])
        self.assertEqual(restarted.sheets[-1][0].number, 1)
        out = export(job, self.folder)
        content = out.read_bytes()
        self.assertNotEqual(out, export(job, self.folder))
        self.assertEqual(out.read_bytes(), content)
        with pdf.open(out) as doc:
            self.assertEqual(len(doc), 2)
            self.assertEqual(len(doc.get_toc()), 2)
            self.assertIn("Original_3", doc[1].get_text())

    def test_eight_up_file_name_and_creator(self):
        job = plan([self.make("sample.pdf", 2)])[0]
        output = export(job, self.folder)
        self.assertEqual(output.name, "sample_8合1.pdf")
        with pdf.open(output) as doc:
            self.assertEqual(doc.metadata["creator"], "pdf拼接")

    def test_contents_with_shared_sheet(self):
        sources = [self.make("第一讲.pdf", 5), self.make("Lesson 2.pdf", 3)]
        job = plan(sources, n=4, contents=True)[0]
        self.assertTrue(preview(job, 0, 350, 500).startswith(b"P6"))
        with pdf.open(export(job, self.folder)) as doc:
            self.assertEqual(len(doc), 3)
            text = doc[0].get_text()
            for value in ("目录", "第一讲.pdf", "Lesson 2.pdf", "2–3", "1–5", "6–8"):
                self.assertIn(value, text)
            self.assertEqual([link["page"] for link in doc[0].get_links()], [1, 2])
            self.assertEqual([entry[2] for entry in doc.get_toc()], [1, 2, 3])
        separate = plan(sources, separate=True, contents=True, n=4)
        self.assertEqual([j.page_count for j in separate], [3, 2])
        self.assertEqual(plan(sources, n=4)[0].page_count, 2)

    def test_footer_matches_final_pages(self):
        sources = [self.make("one.pdf", 5), self.make("two.pdf", 3)]
        job = plan(sources, n=4, contents=True, footer=True, restart=True)[0]
        with pdf.open(export(job, self.folder)) as doc:
            self.assertEqual([link["page"] for link in doc[0].get_links()], [1, 2])
            for i, page in enumerate(doc):
                self.assertIn(f"{i + 1} / 3", page.get_text().splitlines())
                scale = min(400 / job.width, 500 / job.height)
                pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale))
                self.assertEqual(preview(job, i, 400, 500), pix.tobytes("ppm"))
        for job in plan(sources, n=4, separate=True, footer=True):
            with pdf.open(export(job, self.folder)) as doc:
                self.assertIn(f"1 / {len(doc)}", doc[0].get_text().splitlines())
        with pdf.open(export(plan(sources)[0], self.folder)) as doc:
            self.assertNotIn("1 / 1", doc[0].get_text())

    def test_body_numbering(self):
        sources = [self.make("one.pdf", 5), self.make("two.pdf", 3)]
        job = plan(sources, n=4, contents=True, footer=True, skip_contents=True)[0]
        with pdf.open(export(job, self.folder)) as doc:
            self.assertIn("1–2", doc[0].get_text())
            self.assertNotIn(" / 3", doc[0].get_text())
            self.assertIn("1 / 2", doc[1].get_text())
            self.assertIn("2 / 2", doc[2].get_text())
            self.assertEqual([link["page"] for link in doc[0].get_links()], [1, 2])
            self.assertEqual(doc[1].get_label(), "1")

    def test_cover_links_and_labels(self):
        from pdf_sheet_composer.cover import Cover

        sources = [self.make("one.pdf", 5), self.make("two.pdf", 3)]
        with pdf.open(sources[0].path) as sample:
            image = sample[0].get_pixmap().tobytes("png")
        cover = Cover(text="学习笔记", size=35, bold=True, image=image)
        for skip in (True, False):
            job = plan(sources, n=4, contents=True, footer=True, cover=cover, skip_contents=skip)[0]
            with pdf.open(export(job, self.folder)) as doc:
                self.assertEqual(len(doc), 4)
                self.assertIn("学习笔记", doc[0].get_text())
                self.assertTrue(doc[0].get_images())
                self.assertNotIn("/", doc[0].get_text())
                self.assertIn("1–2" if skip else "2–3", doc[1].get_text())
                self.assertIn("1 / 2" if skip else "2 / 3", doc[2].get_text())
                self.assertEqual([link["page"] for link in doc[1].get_links()], [2, 3])
                self.assertEqual([item[2] for item in doc.get_toc()], [1, 2, 3, 4])
                for i in range(4):
                    self.assertTrue(preview(job, i, 320, 400).startswith(b"P6"))

    def test_output_names(self):
        from pdf_sheet_composer.impose import named_jobs

        sources = [self.make("one.pdf", 1), self.make("two.pdf", 1)]
        jobs = plan(sources)
        custom = named_jobs(jobs, "讲义.pdf")
        self.assertEqual(export(custom[0], self.folder).name, "讲义.pdf")
        self.assertEqual(export(custom[0], self.folder).name, "讲义 (2).pdf")
        parts = named_jobs(plan(sources, separate=True), "复习")
        self.assertEqual([j.name for j in parts], ["复习_01.pdf", "复习_02.pdf"])
        self.assertEqual(named_jobs(jobs, "  "), jobs)
        for invalid in ("../bad", "CON", "a:b", ".pdf", "bad*"):
            with self.assertRaises(ValueError):
                named_jobs(jobs, invalid)

    def test_cover_positions(self):
        from pdf_sheet_composer.cover import Cover

        src = self.make("demo.pdf", 1)
        with pdf.open(src.path) as d:
            image = d[0].get_pixmap().tobytes("png")
        cover = Cover(
            text="Title", image=image, text_pos=(0.3, 0.82), image_pos=(0.7, 0.25), image_scale=0.4
        )
        job = plan([src], cover=cover, direction="竖向")[0]
        with pdf.open(export(job, self.folder)) as d:
            page = d[0]
            for box, x, y in [
                (page.search_for("Title")[0], 0.3, 0.82),
                (pdf.Rect(page.get_image_info()[0]["bbox"]), 0.7, 0.25),
            ]:
                self.assertAlmostEqual((box.x0 + box.x1) / 2 / job.width, x, delta=0.01)
                self.assertAlmostEqual((box.y0 + box.y1) / 2 / job.height, y, delta=0.02)

    def test_contents_pagination(self):
        sources = [self.make("文档" * 20 + str(i) + ".pdf", 1) for i in range(37)]
        job = plan(sources, contents=True, direction="横向", fresh=True, restart=True)[0]
        with pdf.open(export(job, self.folder)) as doc:
            offset = len(doc) - 37
            self.assertGreater(offset, 1)
            links = [link["page"] for i in range(offset) for link in doc[i].get_links()]
            self.assertEqual(links, list(range(offset, len(doc))))
            self.assertEqual(doc.get_toc()[-1][2], len(doc))

    def test_rotated_blank(self):
        a = self.make("rotation.pdf", 8, True)
        job = plan([a], layout="2 列 × 4 行")[0]
        self.assertTrue(preview(job, 0, 400, 600).startswith(b"P6"))
        with pdf.open(export(job, self.folder)) as doc:
            self.assertEqual(doc[0].get_text().count("Original_"), 7)
            self.assertEqual(len(doc), 1)
            self.assertAlmostEqual(doc[0].rect.width * 25.4 / 72, 210, delta=0.01)

    def test_changed_input(self):
        a = self.make("a.pdf", 8)
        a.path.write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            export(plan([a])[0], self.folder)
        self.assertEqual(list(self.folder.iterdir()), [a.path])

    def test_all_presets(self):
        source = self.make("sample.pdf", 17)
        self.assertEqual(list(GRIDS), [2, 3, 4, 6, 8, 9, 12, 16])
        for n in GRIDS:
            with self.subTest(preset=n):
                job = plan([source], n=n)[0]
                self.assertEqual(job.columns * job.rows, n)
                self.assertEqual(len(job.sheets), (17 + n - 1) // n)
                self.assertEqual(len(job.sheets[-1]), (17 - 1) % n + 1)
                if n == 4:
                    self.assertEqual((job.columns, job.rows), (2, 2))
                    self.assertEqual(job.name, "sample_4合1.pdf")
                with pdf.open(export(job, self.folder)) as doc:
                    self.assertEqual(len(doc), len(job.sheets))
                    numbers = []
                    for i, page in enumerate(doc):
                        numbers.extend(
                            int(t) for t in page.get_text().splitlines() if t.isdecimal()
                        )
                        ratio = min(400 / job.width, 500 / job.height)
                        pix = page.get_pixmap(matrix=pdf.Matrix(ratio, ratio))
                        self.assertEqual(pix.tobytes("ppm"), preview(job, i, 400, 500))
                    self.assertEqual(numbers, list(range(1, 18)))

    def test_manual_options(self):
        for n in GRIDS:
            for label, dims in grid_options(n).items():
                for paper in ["A4", "A3", "Letter"]:
                    for direction in ["横向", "竖向"]:
                        w, h, c, r = geometry([], paper, n, label, direction)
                        self.assertEqual((c, r), dims)
                        self.assertEqual(c * r, n)
                        self.assertEqual(w > h, direction == "横向")

    def test_exported_paper_in_mm(self):
        src = self.make("measure.pdf", 2)
        for paper, short, long in [("A4", 210, 297), ("A3", 297, 420), ("Letter", 215.9, 279.4)]:
            for n in GRIDS:
                for direction in ["自动", "竖向", "横向"]:
                    with self.subTest(paper=paper, n=n, direction=direction):
                        job = plan([src], paper, n=n, direction=direction)[0]
                        with pdf.open(export(job, self.folder)) as out:
                            page = out[0]
                            for rect in (page.mediabox, page.cropbox, page.rect):
                                w, h = rect.width * 25.4 / 72, rect.height * 25.4 / 72
                                self.assertAlmostEqual(min(w, h), short, delta=0.01)
                                self.assertAlmostEqual(max(w, h), long, delta=0.01)
                                if direction != "自动":
                                    self.assertEqual(w > h, direction == "横向")

    def test_six_wide_slides_keep_portrait_a4_and_fit_inside_sheet(self):
        path = self.folder / "slides.pdf"
        with pdf.open() as source:
            for i in range(6):
                slide = source.new_page(width=1280, height=720)
                slide.insert_text((25, 70), f"Slide {i + 1}", fontsize=36)
            source.save(path)
        src = inspect_pdf(path)
        for layout in ("自动", "2 列 × 3 行"):
            job = plan([src], n=6, layout=layout)[0]
            self.assertEqual((job.columns, job.rows), (2, 3))
            with pdf.open(export(job, self.folder)) as out:
                self.assertEqual(len(out), 1)
                sheet = out[0]
                self.assertAlmostEqual(sheet.rect.width * 25.4 / 72, 210, delta=0.01)
                self.assertAlmostEqual(sheet.rect.height * 25.4 / 72, 297, delta=0.01)
                boxes = [
                    pdf.Rect(o[3]) * sheet.transformation_matrix
                    for o in sheet.get_xobjects()
                    if o[2] == 0
                ]
                self.assertEqual(len(boxes), 6)
                for i, box in enumerate(boxes):
                    self.assertTrue(sheet.rect.contains(box))
                    self.assertAlmostEqual(box.width / box.height, 16 / 9, places=3)
                    self.assertEqual(int(box.x0 / (sheet.rect.width / 2)), i % 2)
                    self.assertEqual(int(box.y0 / (sheet.rect.height / 3)), i // 2)
        landscape = plan([src], n=6, direction="横向")[0]
        self.assertGreater(landscape.width, landscape.height)

    def test_four_up_batch(self):
        a, b = self.make("one.pdf", 5), self.make("two.pdf", 3)
        job = plan([a, b], n=4)[0]
        self.assertEqual([len(s) for s in job.sheets], [4, 4])
        self.assertEqual(job.sheets[1][1].number, 6)
        job = plan([a, b], n=4, fresh=True, restart=True)[0]
        self.assertEqual([len(s) for s in job.sheets], [4, 1, 3])
        self.assertEqual(job.sheets[2][0].number, 1)
        jobs = plan([a, b], n=4, separate=True, direction="横向")
        self.assertEqual([len(j.sheets) for j in jobs], [2, 1])
        self.assertTrue(all(j.width > j.height for j in jobs))


if __name__ == "__main__":
    unittest.main()
