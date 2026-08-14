from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover
    PdfReader = None


SUPPORTED = {".pdf", ".docx", ".xlsx", ".pptx", ".txt", ".md", ".csv", ".json"}


def _xml_text(data: bytes) -> str:
    root = ET.fromstring(data)
    out = []
    for elem in root.iter():
        if elem.text and elem.text.strip():
            out.append(elem.text.strip())
    return "\n".join(out)


def extract_office(path: str) -> str:
    suffix = Path(path).suffix.lower()
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if suffix == ".docx":
            return _xml_text(z.read("word/document.xml"))
        if suffix == ".pptx":
            chunks = []
            for name in sorted(n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml")):
                chunks.append(_xml_text(z.read(name)))
            return "\n\n".join(chunks)
        if suffix == ".xlsx":
            shared = []
            if "xl/sharedStrings.xml" in names:
                root = ET.fromstring(z.read("xl/sharedStrings.xml"))
                for si in root:
                    shared.append("".join(t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t"))
            rows = []
            for name in sorted(n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n)):
                root = ET.fromstring(z.read(name))
                for row in root.iter():
                    if not row.tag.endswith("}row") and not row.tag == "row":
                        continue
                    vals = []
                    for cell in row:
                        if not (cell.tag.endswith("}c") or cell.tag == "c"):
                            continue
                        value = next((x.text for x in cell if x.tag.endswith("}v") or x.tag == "v"), "")
                        typ = cell.attrib.get("t")
                        if typ == "s" and value.isdigit() and int(value) < len(shared):
                            value = shared[int(value)]
                        vals.append(value)
                    if vals:
                        rows.append("\t".join(vals))
            return "\n".join(rows)
    raise ValueError(f"Unsupported office file: {suffix}")


def extract_text(path: str) -> str:
    suffix = Path(path).suffix.lower()
    if suffix in {".txt", ".md", ".csv", ".json"}:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    if suffix == ".pdf":
        if PdfReader is None:
            raise RuntimeError("pypdf не установлен")
        reader = PdfReader(path)
        return "\n\n".join((page.extract_text() or "") for page in reader.pages)
    if suffix in {".docx", ".xlsx", ".pptx"}:
        return extract_office(path)
    raise ValueError(f"Формат {suffix} не поддерживается")
