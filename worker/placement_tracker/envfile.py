"""Safely set one KEY=value in a .env file without printing or disturbing other lines."""

from __future__ import annotations

import shutil
from pathlib import Path


def set_env_value(path: Path, key: str, value: str, *, template: Path | None = None) -> None:
    if not path.exists():
        if template is not None and template.exists():
            shutil.copyfile(template, path)
        else:
            path.write_text("", encoding="utf-8")

    lines = path.read_text(encoding="utf-8").splitlines()
    new_line = f"{key}={value}"
    for i, line in enumerate(lines):
        if line.strip().startswith(f"{key}="):
            lines[i] = new_line
            break
    else:
        lines.append(new_line)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
