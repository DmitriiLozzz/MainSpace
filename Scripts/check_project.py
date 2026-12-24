#!/usr/bin/env python3
"""Static checks for the Unreal project that need no engine install."""
import json
import re
import sys
from pathlib import Path

INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]+["<]([^">]+)[">]', re.M)
REFLECTED = re.compile(r"^[ \t]*(?:UCLASS|USTRUCT|UENUM|UINTERFACE)[ \t]*\(", re.M)
RAW_PROPERTY = re.compile(
    r"^[ \t]*UPROPERTY[ \t]*\(.*\)\s*(?:class[ \t]+)?([AU][A-Z]\w*)[ \t]*\*[ \t]*\w+[ \t]*(?:=[^;]*)?;", re.M)


def strip_comments(text):
    """Blank out comments, keeping strings and line numbers."""
    pattern = r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/'
    return re.sub(pattern, lambda m: m[0] if m[0][0] == '"' else "\n" * m[0].count("\n"), text, flags=re.S)


def check(root):
    errors = []

    for project in root.glob("*.uproject"):
        try:
            data = json.loads(project.read_text(encoding="utf-8-sig"))
        except ValueError as error:
            errors.append(f"{project.name}: invalid JSON: {error}")
            continue
        for module in data.get("Modules", []):
            name = module["Name"]
            if not (root / "Source" / name / f"{name}.Build.cs").is_file():
                errors.append(f"{project.name}: module {name} has no Source/{name}/{name}.Build.cs")

    for header in sorted((root / "Source").rglob("*.h")):
        where = header.relative_to(root).as_posix()
        text = strip_comments(header.read_text(encoding="utf-8-sig", errors="replace"))
        if "#pragma once" not in text:
            errors.append(f"{where}: missing #pragma once")

        includes = INCLUDE.findall(text)
        generated = f"{header.stem}.generated.h"
        if REFLECTED.search(text) and generated not in includes:
            errors.append(f'{where}: reflected type needs #include "{generated}"')
        if generated in includes and includes[-1] != generated:
            errors.append(f"{where}: {generated} must be the last include")

        for match in RAW_PROPERTY.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            errors.append(f"{where}:{line}: use TObjectPtr<{match[1]}> instead of a raw pointer in UPROPERTY")
    return errors


if __name__ == "__main__":
    found = check(Path(__file__).resolve().parent.parent)
    print("\n".join(found) if found else "Project check passed")
    sys.exit(bool(found))
