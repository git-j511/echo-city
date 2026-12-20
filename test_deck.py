# SPDX-License-Identifier: MIT
"""Check the native presentation package with the Python standard library."""

import io
import json
import posixpath
import tempfile
import unittest
import wave
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from build import ROOT, build, load_story, render

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
EMBED = "{" + NS["r"] + "}embed"


class PresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.source = ROOT / "story.json"
        cls.story = load_story(cls.source)
        cls.output = build(Path(cls.temp.name) / "test.pptx")
        cls.archive = ZipFile(cls.output)
        cls.addClassCleanup(cls.archive.close)

    def xml(self, name):
        return ET.fromstring(self.archive.read(name))

    def test_all_links_resolve_locally(self):
        entries = set(self.archive.namelist())
        self.assertEqual(len(entries), len(self.archive.namelist()))
        self.assertEqual(len(entries), 127)
        for path in entries:
            if path.endswith(".rels"):
                base = posixpath.dirname(posixpath.dirname(path))
                for rel in self.xml(path):
                    self.assertNotEqual(rel.get("TargetMode"), "External")
                    target = posixpath.normpath(posixpath.join(base, rel.get("Target")))
                    self.assertIn(target.lstrip("/"), entries, path)
            self.assertFalse(path.lower().endswith((".bin", ".exe", ".vba")))

    def test_story_and_media(self):
        slides = self.xml("ppt/presentation.xml").findall("p:sldIdLst/p:sldId", NS)
        self.assertEqual(len(slides), 12)
        effects = 0
        for number, scene in enumerate(self.story, 1):
            with self.subTest(page=number):
                page = self.xml(f"ppt/slides/slide{number}.xml")
                rels = self.xml(f"ppt/slides/_rels/slide{number}.xml.rels")
                paths = {
                    rel.get("Id"): posixpath.normpath(
                        posixpath.join("ppt/slides", rel.get("Target"))
                    )
                    for rel in rels
                }
                captions = [node.text for node in page.findall(".//a:t", NS)]
                self.assertCountEqual(captions, list(scene["text"].values()))
                notes = self.xml(f"ppt/notesSlides/notesSlide{number}.xml")
                self.assertIn(
                    scene["note"], [node.text for node in notes.findall(".//a:t", NS)]
                )
                picture = page.find(".//p:pic/p:nvPicPr/p:cNvPr", NS)
                self.assertEqual(picture.get("descr"), scene["alt"])
                image = page.find(".//p:pic/p:blipFill/a:blip", NS)
                filename = "map" if number == 12 else scene["shot"]
                self.assertEqual(
                    self.archive.read(paths[image.get(EMBED)]),
                    (ROOT / "art" / f"{filename}.png").read_bytes(),
                )
                effects += len(page.findall(".//p:cTn[@nodeType='withEffect']", NS))
                transitions = page.findall(".//p:transition", NS)
                self.assertTrue(transitions)
                for transition in transitions:
                    if number < 12:
                        self.assertEqual(
                            int(transition.get("advTm")), round(scene["seconds"] * 1000)
                        )
                        sound = transition.find(".//p:snd", NS)
                        self.assertEqual(sound.get("name"), scene["shot"] + ".wav")
                        self.check_sound(sound, paths)
                    else:
                        self.assertIsNone(transition.get("advTm"))
                        self.assertEqual(transition.get("advClick"), "0")
                if number in (6, 12):
                    buttons = page.findall(".//a:hlinkClick/a:snd", NS)
                    self.assertEqual(
                        [b.get("name") for b in buttons],
                        ["dock.wav", "bridge.wav", "roof.wav"],
                    )
                    for button in buttons:
                        self.check_sound(button, paths)
                if number == 12:
                    actions = [
                        button.get("action")
                        for button in page.findall(".//a:hlinkClick", NS)
                    ]
                    self.assertIn("ppaction://hlinkshowjump?jump=firstslide", actions)
        self.assertEqual(effects, 43)

    def check_sound(self, node, paths):
        data = self.archive.read(paths[node.get(EMBED)])
        self.assertEqual(data, (ROOT / "sounds" / node.get("name")).read_bytes())
        with wave.open(io.BytesIO(data)) as stream:
            self.assertEqual(
                (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()),
                (2, 2, 44100),
            )
            self.assertGreater(stream.getnframes(), 0)

    def test_text_escaping_and_changed_time(self):
        story = load_story(self.source)
        row = story[0]
        row["text"]["Title"] = 'A & B <听见> "江"'
        row["alt"] = 'A & B <图> "河"'
        row["seconds"] = 3.123
        template = (ROOT / "template/ppt/slides/slide1.xml").read_bytes()
        slide = ET.fromstring(render(template, story))
        self.assertEqual(slide.find(".//a:t", NS).text, row["text"]["Title"])
        self.assertEqual(
            slide.find(".//p:pic/p:nvPicPr/p:cNvPr", NS).get("descr"), row["alt"]
        )
        self.assertEqual(slide.find(".//p:transition", NS).get("advTm"), "3123")

    def test_invalid_map_timing(self):
        story = load_story(self.source)
        story[-1]["seconds"] = 5
        invalid = Path(self.temp.name) / "invalid.json"
        invalid.write_text(json.dumps(story), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_story(invalid)


if __name__ == "__main__":
    unittest.main()
