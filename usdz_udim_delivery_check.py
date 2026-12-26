"""Compare approved UDIM inventory against the files inside a USDZ package."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from stat import S_IFMT, S_IFREG
import sys
import zipfile

TOKEN = "<UDIM>"


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError(f"duplicate manifest key: {k!r}")
        result[k] = v
    return result


def expected_members(data):
    if not isinstance(data, dict) or set(data) != {"textures"}:
        raise ValueError("manifest must be an object with only a textures array")
    groups = data["textures"]
    if not isinstance(groups, list) or not groups:
        raise ValueError("textures must be a nonempty array")
    expected = set()
    for group in groups:
        if not isinstance(group, dict) or set(group) != {"pattern", "tiles"}:
            raise ValueError("each texture needs exactly pattern and tiles")
        pattern, tiles = group["pattern"], group["tiles"]
        if not isinstance(pattern, str):
            raise ValueError("pattern must be text")
        chunks = pattern.split("/")
        if (pattern.count(TOKEN) != 1 or TOKEN not in chunks[-1]
                or any(x in ("", ".", "..") for x in chunks)
                or any(c in pattern for c in ("\\", ":", "\x00"))
                or any(ord(c) < 32 or ord(c) == 127 for c in pattern)
                or any(c in pattern.replace(TOKEN, "") for c in "<>")):
            raise ValueError(f"invalid package-relative pattern: {pattern!r}")
        if not isinstance(tiles, list) or not tiles:
            raise ValueError("tiles must be a nonempty array")
        for tile in tiles:
            if type(tile) is not int or not 1001 <= tile <= 9999:
                raise ValueError(f"invalid UDIM tile: {tile!r}")
            member = pattern.replace(TOKEN, str(tile))
            if member in expected:
                raise ValueError(f"duplicate expected member: {member!r}")
            expected.add(member)
    return sorted(expected)


def inspect(package, expected):
    with zipfile.ZipFile(package) as z:
        exact, by_case = defaultdict(list), defaultdict(list)
        for info in z.infolist():
            # Include non-files in the exact map so a same-name directory
            # or link cannot pass merely by looking like the requested path.
            name = info.filename.rstrip("/") if info.is_dir() else info.filename
            exact[name].append(info)
            by_case[name.casefold()].append(name)
        issues = []
        for name in expected:
            entries = exact.get(name, [])
            if not entries:
                matches = sorted(set(by_case.get(name.casefold(), [])))
                failure = {"path": name, "reason": "case_mismatch" if matches else "missing"}
                if matches:
                    failure["alternatives"] = matches
                issues.append(failure)
                continue
            if len(entries) != 1:
                reason = "duplicate"
            else:
                info = entries[0]
                kind = S_IFMT(info.external_attr >> 16) if info.create_system == 3 else 0
                if info.is_dir() or kind not in (0, S_IFREG):
                    reason = "not_file"
                elif info.file_size == 0:
                    reason = "empty"
                else:
                    continue
            issues.append({"path": name, "reason": reason})
        return {"expected": len(expected), "present": len(expected) - len(issues), "issues": issues}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.package.suffix.lower() != ".usdz":
            raise ValueError("package must have a .usdz extension")
        manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"),
                              object_pairs_hook=unique_object)
        result = inspect(args.package, expected_members(manifest))
    except (OSError, ValueError, RecursionError, zipfile.BadZipFile) as exc:
        print(f"invalid input: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 1 if result["issues"] else 0


if __name__ == "__main__":
    sys.exit(main())
