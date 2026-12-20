import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from clocking_verify.verifier import (
    SUPPORTS, CONTRADICTS, INCONCLUSIVE, NOT_RUN,
    overall_status, safe_extract, strip_lean_comments_and_strings,
)


class VerifierUnitTests(unittest.TestCase):
    def test_comment_and_string_masking(self):
        source = '''/-- sorry sorryAx -/\ntheorem ok : True := by trivial -- admit sorryAx\n#eval "sorry sorryAx"\naxiom L_EXT : Prop\n'''
        cleaned = strip_lean_comments_and_strings(source)
        self.assertNotIn("sorry", cleaned)
        self.assertNotIn("sorryAx", cleaned)
        self.assertNotIn("admit", cleaned)
        self.assertIn("axiom L_EXT", cleaned)

    def test_nested_comment_masking(self):
        cleaned = strip_lean_comments_and_strings("/- outer /- sorry -/ still sorry -/ theorem x : True := by trivial")
        self.assertNotIn("sorry", cleaned)
        self.assertIn("theorem x", cleaned)

    def test_overall_priorities(self):
        def check(status, required=True):
            return {"status": status, "required": required}
        self.assertEqual(overall_status([check(SUPPORTS)]), SUPPORTS)
        self.assertEqual(overall_status([check(SUPPORTS), check(NOT_RUN)]), NOT_RUN)
        self.assertEqual(overall_status([check(NOT_RUN), check(INCONCLUSIVE)]), INCONCLUSIVE)
        self.assertEqual(overall_status([check(INCONCLUSIVE), check(CONTRADICTS)]), CONTRADICTS)
        self.assertEqual(overall_status([check(SUPPORTS), check(NOT_RUN, False)]), SUPPORTS)

    def test_zip_traversal_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "bad.zip"
            with ZipFile(archive, "w") as zf:
                zf.writestr("../escape", "no")
            with self.assertRaises(ValueError):
                safe_extract(archive, root / "out")
            self.assertFalse((root / "escape").exists())

    def test_zip_symlink_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "bad.zip"
            with ZipFile(archive, "w") as zf:
                info = __import__("zipfile").ZipInfo("link")
                info.create_system = 3
                info.external_attr = (0o120777 << 16)
                zf.writestr(info, "target")
            with self.assertRaises(ValueError):
                safe_extract(archive, root / "out")
    def test_zip_duplicate_paths_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "bad.zip"
            with ZipFile(archive, "w") as zf:
                zf.writestr("same.txt", "one")
                zf.writestr("same.txt", "two")
            with self.assertRaises(ValueError):
                safe_extract(archive, root / "out")


if __name__ == "__main__":
    unittest.main()
