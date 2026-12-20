# SPDX-License-Identifier: MIT
"""Build the editable PowerPoint from the story, native XML and local media."""

import argparse
import hashlib
import json
import math
import re
import tempfile
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT / "template"
MARKER = re.compile(r"\{\{(\d+)\.([a-zA-Z0-9. ]+)\}\}")
SHOTS = (
    "cover",
    "child",
    "ferry",
    "pier",
    "rec",
    "map",
    "bike",
    "rain",
    "night",
    "wakeup",
    "logo",
    "listen",
)


def load_story(path):
    story = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(story, list) or tuple(row["shot"] for row in story) != SHOTS:
        raise ValueError("Expected the 12 scene IDs in the order shown in story.json.")
    for index, row in enumerate(story, start=1):
        seconds = row["seconds"]
        if not isinstance(seconds, (float, int)) or not math.isfinite(seconds):
            raise ValueError(f"Slide {index}: seconds must be a number.")
        if (index < 12 and not 0.001 <= seconds <= 3600) or (
            index == 12 and seconds != 0
        ):
            raise ValueError(
                f"Slide {index}: slides 1–11 need a duration; leave slide 12 at zero."
            )
    return story


def render(data, story):
    # Replace each token once. Keep Office's namespace prefixes and original XML
    # whitespace so that transitions, fallbacks and animation IDs stay intact.
    def value(match):
        index, field = match.groups()
        page = story[int(index) - 1]
        if field == "milliseconds":
            return str(round(1000 * page["seconds"]))
        item = page
        for key in field.split("."):
            item = item[key]
        if not isinstance(item, str) or any(ch in item for ch in "\r\n"):
            raise ValueError(f"Slide {index}: {field} must be one line of text.")
        return escape(item, {'"': "&quot;", "'": "&apos;"})

    result = MARKER.sub(value, data.decode("utf-8")).encode("utf-8")
    ET.fromstring(result)
    return result


def local_file(root, relative):
    resolved = (root / relative).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f"Unexpected path in template: {relative}")
    return resolved


def build(
    output, story_path=ROOT / "story.json", sounds=ROOT / "sounds", art=ROOT / "art"
):
    story = load_story(story_path)
    manifest = json.loads((TEMPLATE / "parts.json").read_text(encoding="utf-8"))
    folders = {"art": art, "sounds": sounds}
    output = output.resolve()
    if output.suffix.lower() != ".pptx":
        raise ValueError("Choose an output name ending in .pptx")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Publish only a complete, readable archive, even if an input file is missing.
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staging = Path(tmp) / output.name
        with ZipFile(staging, "w") as deck:
            for part, timestamp in manifest["parts"]:
                if part.startswith("ppt/media/"):
                    folder, name = manifest["media"][part].split("/", 1)
                    data = local_file(folders[folder], name).read_bytes()
                    if folder == "art" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
                        raise ValueError(f"Expected PNG: {name}")
                    if folder == "sounds" and data[8:12] != b"WAVE":
                        raise ValueError(f"Expected WAV: {name}")
                else:
                    data = render(local_file(TEMPLATE, part).read_bytes(), story)
                info = ZipInfo(part, datetime.fromisoformat(timestamp).timetuple()[:6])
                info.create_system = 0
                deck.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=3)
        with ZipFile(staging) as deck:
            broken = deck.testzip()
            if broken:
                raise ValueError(f"Archive integrity error: {broken}")
        staging.replace(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-o", "--output", type=Path, default=ROOT / "build/echo-city.pptx"
    )
    parser.add_argument("--story", type=Path, default=ROOT / "story.json")
    parser.add_argument("--sounds", type=Path, default=ROOT / "sounds")
    parser.add_argument("--art", type=Path, default=ROOT / "art")
    args = parser.parse_args()
    path = build(args.output, args.story, args.sounds, args.art)
    print(path)
    print("SHA-256", hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
