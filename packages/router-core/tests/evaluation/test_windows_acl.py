from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from workflow_skill_router.evaluation import local_evidence, windows_acl
from workflow_skill_router.evaluation.local_evidence import EvidenceProtectionError, LocalEvidenceProtector


class WindowsAclTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows DACL contract")
    def test_protection_starts_no_program(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            restricted = Path(directory) / "restricted"
            restricted.mkdir()
            protector = LocalEvidenceProtector()
            with patch("subprocess.Popen", side_effect=AssertionError("started a program")):
                protector.protect_directory(restricted)
                self.assertTrue(protector.verify_directory(restricted))

    @unittest.skipUnless(os.name == "nt", "Windows DACL contract")
    def test_new_content_inherits_and_other_access_is_rejected(self) -> None:
        icacls = str(Path(os.environ["SystemRoot"]) / "System32" / "icacls.exe")
        with tempfile.TemporaryDirectory() as directory:
            restricted = Path(directory) / "restricted"
            restricted.mkdir()
            protector = LocalEvidenceProtector()
            protector.protect_directory(restricted)
            child = restricted / "child.json"
            child.write_text("{}", encoding="utf-8")
            user = windows_acl.current_user_sid()
            _, rules = windows_acl.read_dacl(child)
            self.assertEqual({user, windows_acl.SYSTEM_SID}, {rule.sid for rule in rules})
            # 只靠繼承取得的權限不算已保護，必須明確設定。
            self.assertFalse(protector.verify_file(child))

            subprocess.run([icacls, str(restricted), "/grant", "*S-1-1-0:R"], check=True, capture_output=True)
            self.assertFalse(protector.verify_directory(restricted))
            protector.protect_directory(restricted)
            self.assertTrue(protector.verify_directory(restricted))

    def test_only_the_exact_private_rules_are_accepted(self) -> None:
        user, system, full = "S-1-5-21-1", windows_acl.SYSTEM_SID, windows_acl.FULL_CONTROL
        rule = windows_acl.AccessRule
        good = (rule(user, 0, 3, full), rule(system, 0, 3, full))
        cases = {
            "private": (True, good, True),
            "inherits from parent": (False, good, False),
            "no dacl": (True, None, False),
            "no rules": (True, (), False),
            "system missing": (True, good[:1], False),
            "user missing": (True, good[1:], False),
            "other identity": (True, (*good, rule("S-1-1-0", 0, 0, 0x120089)), False),
            "inherited rule": (True, (good[0], rule(system, 0, windows_acl.INHERITED_ACE, full)), False),
            "partial rights": (True, (good[0], rule(system, 0, 0, 0x120089)), False),
            "deny rule": (True, (*good, rule("", 1, 0, full)), False),
        }
        for name, (protected, rules, expected) in cases.items():
            with self.subTest(name), patch.object(windows_acl, "read_dacl", return_value=(protected, rules)), patch.object(
                windows_acl, "current_user_sid", return_value=user
            ):
                self.assertIs(expected, LocalEvidenceProtector._verify_windows_acl(Path("evidence")))

    def test_windows_api_errors_fail_closed(self) -> None:
        with patch.object(local_evidence, "set_private_dacl", side_effect=PermissionError(5, "refused")):
            with self.assertRaisesRegex(EvidenceProtectionError, "windows_acl_apply_failed"):
                LocalEvidenceProtector._apply_windows_acl(Path("evidence"), directory=True)
        with patch.object(local_evidence, "has_private_dacl", side_effect=PermissionError(5, "refused")):
            self.assertFalse(LocalEvidenceProtector._verify_windows_acl(Path("evidence")))


if __name__ == "__main__":
    unittest.main()
