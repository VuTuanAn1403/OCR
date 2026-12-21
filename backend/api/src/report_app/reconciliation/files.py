"""Offline input checks. Never discover data through Settings or environment variables."""

import json
import re
import stat
from pathlib import Path

from ..core import BASE


def _check_node(path: Path):
    info = path.lstat()
    if (
        stat.S_ISLNK(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError("LINK")
    if not stat.S_ISDIR(info.st_mode) and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
        raise ValueError("SPECIAL_FILE")
    return info


def offline_root(path: Path) -> Path:
    root = path.absolute()
    if ".." in root.parts or root.is_relative_to(BASE / "data"):
        raise ValueError("UNSAFE_ROOT")
    _check_node(root)
    root = root.resolve(strict=True)
    if not root.is_dir() or root.is_relative_to(BASE / "data"):
        raise ValueError("UNSAFE_ROOT")
    return root


def checked_path(root: Path, path: Path) -> Path:
    parts = path.relative_to(root).parts
    if ".." in parts:
        raise ValueError("PATH")
    node = root
    for name in parts:
        node = node / name
        _check_node(node)
    return node


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("DUPLICATE_KEY")
    return result


def _invalid_number(_):
    raise ValueError("NON_FINITE")


def parse_json(data):
    return json.loads(data, object_pairs_hook=_unique, parse_constant=_invalid_number)


def read_json(path: Path):
    return parse_json(path.read_text(encoding="utf-8-sig"))


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def publication_names(folder):
    """A killed atomic writer can leave an unrenamed scratch file. It is never a publication."""
    return {
        path.name
        for path in folder.iterdir()
        if not (re.fullmatch(r"\.[a-f0-9]{32}\.tmp", path.name) and checked_path(folder, path).is_file())
    }
