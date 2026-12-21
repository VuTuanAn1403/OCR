"""Validate blind-package contents on reissue and offline backup."""

import zipfile
import zlib


def _check_page(stream):
    """Check PNG structure and chunk CRCs without decoding or extracting images."""
    if stream.read(8) != b"\x89PNG\r\n\x1a\n":
        raise ValueError("BLIND_PACKAGE")
    header = False
    pixels = False
    while True:
        prefix = stream.read(8)
        if len(prefix) != 8:
            raise ValueError("BLIND_PACKAGE")
        size = int.from_bytes(prefix[:4], "big")
        kind = prefix[4:]
        if not header:
            if kind != b"IHDR" or size != 13:
                raise ValueError("BLIND_PACKAGE")
            header = True
        elif kind == b"IHDR":
            raise ValueError("BLIND_PACKAGE")
        if kind == b"IDAT" and size:
            pixels = True
        crc = zlib.crc32(kind)
        remaining = size
        while remaining:
            chunk = stream.read(min(remaining, 65536))
            if not chunk:
                raise ValueError("BLIND_PACKAGE")
            crc = zlib.crc32(chunk, crc)
            remaining -= len(chunk)
        if stream.read(4) != crc.to_bytes(4, "big"):
            raise ValueError("BLIND_PACKAGE")
        if kind == b"IEND":
            if not pixels or size or stream.read(1):
                raise ValueError("BLIND_PACKAGE")
            return


def check_package(path, html, pages):
    """Bind a ZIP to its assigned rater, PDF, rubric and source text."""
    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if type(pages) is not int or pages < 1 or len(members) != pages + 1:
                raise ValueError("BLIND_PACKAGE")
            expected = {"index.html"} | {f"pages/{page}.png" for page in range(1, pages + 1)}
            if {entry.orig_filename for entry in members} != expected:
                raise ValueError("BLIND_PACKAGE")
            for entry in members:
                with archive.open(entry) as stream:
                    if entry.filename == "index.html":
                        if entry.file_size != len(html) or stream.read(len(html) + 1) != html:
                            raise ValueError("BLIND_PACKAGE")
                    else:
                        _check_page(stream)
    except (zipfile.BadZipFile, RuntimeError, OSError, EOFError, zlib.error) as exc:
        raise ValueError("BLIND_PACKAGE") from exc
