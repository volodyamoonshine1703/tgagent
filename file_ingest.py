from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

from documents import SUPPORTED, extract_text


def save_bytes(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    fd, path = tempfile.mkstemp(prefix="aitunnel-file-", suffix=suffix)
    os.close(fd)
    Path(path).write_bytes(data)
    return path


def document_summary(filename: str, path: str) -> str:
    text = extract_text(path)
    text = text.strip()
    return f"Файл: {filename}\n\n{text[:50000]}"
