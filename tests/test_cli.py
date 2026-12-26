import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

TOOL = Path(__file__).resolve().parents[1] / "usdz_udim_delivery_check.py"
MANIFEST = {"textures": [
    {"pattern": "maps/color.<UDIM>.png", "tiles": [1001, 1101]},
    {"pattern": "maps/normal.<UDIM>.png", "tiles": [1001]},
]}
BASE = [
    ("maps/color.1001.png", b"placeholder"),
    ("maps/color.1101.png", b"placeholder"),
    ("maps/normal.1001.png", b"placeholder"),
]


class CliTest(unittest.TestCase):
    def invoke(self, entries=BASE, manifest=MANIFEST, archive=True):
        with tempfile.TemporaryDirectory() as folder:
            package, recipe = Path(folder)/"scene.usdz", Path(folder)/"allow.json"
            recipe.write_text(json.dumps(manifest) if not isinstance(manifest, str)
                              else manifest, encoding="utf-8")
            if archive:
                with warnings.catch_warnings(), zipfile.ZipFile(package, "w") as z:
                    warnings.simplefilter("ignore", UserWarning)
                    z.writestr("scene.usda", "#usda 1.0\n")
                    for name, data in entries:
                        z.writestr(name, data)
            else:
                package.write_bytes(b"not a zip")
            return subprocess.run([sys.executable, str(TOOL), str(package), str(recipe)],
                                  capture_output=True, text=True, check=False)

    def issue(self, entries, reason, path="maps/color.1101.png"):
        p = self.invoke(entries)
        self.assertEqual(p.returncode, 1, p.stderr)
        result = json.loads(p.stdout)
        self.assertEqual(result["present"], 2)
        self.assertEqual([(v["reason"], v["path"]) for v in result["issues"]], [(reason, path)])
        return result

    def test_pass_with_unrelated_files(self):
        p = self.invoke(BASE + [("maps/effects.1001.png", b"extra")])
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout), {"expected": 3, "present": 3, "issues": []})

    def test_missing_1101(self):
        self.issue([BASE[0], BASE[2]], "missing")

    def test_same_basename_wrong_directory(self):
        self.issue([BASE[0], ("old/color.1101.png", b"x"), BASE[2]], "missing")

    def test_different_channel_does_not_pass(self):
        self.issue([BASE[0], ("maps/normal.1101.png", b"x"), BASE[2]], "missing")

    def test_case_diagnostic(self):
        r = self.issue([BASE[0], ("Maps/color.1101.png", b"x"), BASE[2]], "case_mismatch")
        self.assertEqual(r["issues"][0]["alternatives"], ["Maps/color.1101.png"])

    def test_duplicate_member(self):
        self.issue(BASE + [BASE[1]], "duplicate")

    def test_empty_member(self):
        self.issue([BASE[0], ("maps/color.1101.png", b""), BASE[2]], "empty")

    def test_directory_is_not_file(self):
        self.issue([BASE[0], ("maps/color.1101.png/", b""), BASE[2]], "not_file")

    def test_invalid_patterns(self):
        for pattern in ("../maps/color.<UDIM>.png", "/maps/x.<UDIM>.png",
                        "maps/<UDIM>/color.png", "maps/x.1101.png"):
            with self.subTest(pattern=pattern):
                p = self.invoke(manifest={"textures": [{"pattern": pattern, "tiles": [1001]}]})
                self.assertEqual(p.returncode, 2)
                self.assertIn("invalid input", p.stderr)

    def test_invalid_tile_metadata(self):
        for tiles in ([1000], ["1001"], [True], [], [1001, 1001]):
            with self.subTest(tiles=tiles):
                value = {"textures": [{"pattern": "maps/color.<UDIM>.png", "tiles": tiles}]}
                self.assertEqual(self.invoke(manifest=value).returncode, 2)

    def test_duplicate_manifest_key(self):
        self.assertEqual(self.invoke(manifest='{"textures":[],"textures":[]}').returncode, 2)

    def test_broken_zip(self):
        self.assertEqual(self.invoke(archive=False).returncode, 2)


if __name__ == "__main__":
    unittest.main()
