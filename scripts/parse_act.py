"""Read the Labour Act PDF text and save one record per section."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
SOURCE = "https://faolex.fao.org/docs/pdf/NEP225978.pdf"

START = re.compile(r"^(\d{1,3})\.\s+([A-Z].*)$")
CHAPTER = re.compile(r"^\s*Chapter-\s*(\d+)\s*$")


def clean(lines):
    # drop page headers, page numbers and extra spaces
    text = " ".join(l.strip() for l in lines if l.strip())
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"(\w)- (\w)", r"\1-\2", text)
    return text.strip(" \\")


def parse(raw):
    sections = []
    chapter, chapter_name, want_name = 0, "", False
    number, lines = 0, []

    def save():
        if number:
            full = clean(lines)
            title, _, body = full.partition(":")
            sections.append({
                "number": number,
                "title": title.strip(),
                "chapter": chapter_of,
                "chapter_name": name_of,
                "text": body.strip(),
            })

    chapter_of, name_of = 0, ""
    for line in raw.replace("\f", "\n").splitlines():
        if "www.lawcommission.gov.np" in line or re.fullmatch(r"\s*\d{1,3}\s*", line):
            continue
        found = CHAPTER.match(line)
        if found:
            save()
            number, lines = 0, []
            chapter, want_name = int(found.group(1)), True
            chapter_name = ""
            continue
        start = START.match(line)
        # numbers must go up one by one, so lists inside a section are not picked up
        last = number or (sections[-1]["number"] if sections else 0)
        if start and int(start.group(1)) == last + 1:
            save()
            number, lines = int(start.group(1)), [start.group(2)]
            chapter_of, name_of, want_name = chapter, chapter_name, False
        elif want_name and line.strip():
            chapter_name = (chapter_name + " " + line.strip()).strip()
        elif number:
            lines.append(line)
    save()
    return sections


def main(pdf):
    raw = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", pdf, "-"],
                         capture_output=True, check=True).stdout.decode("utf-8")
    sections = parse(raw)
    numbers = [s["number"] for s in sections]
    if numbers != list(range(1, 184)):
        sys.exit(f"Expected sections 1-183, got {len(numbers)}")
    out = {"source": SOURCE, "sections": sections}
    (ROOT / "data" / "sections.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("Saved", len(sections), "sections in", len({s['chapter'] for s in sections}), "chapters")


if __name__ == "__main__":
    main(sys.argv[1])
