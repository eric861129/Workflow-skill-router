from __future__ import annotations

import os
from pathlib import Path
import stat

from .windows_acl import has_private_dacl, set_private_dacl


class EvidenceProtectionError(RuntimeError):
    """表示本機評測證據無法建立或驗證為私有。"""


class LocalEvidenceProtector:
    """以可驗證的主機權限保護本機 raw evaluation evidence。"""

    def __init__(self, *, platform_name: str | None = None) -> None:
        self._platform_name = platform_name or os.name

    def protect_directory(self, path: Path) -> None:
        if self._is_path_alias(path):
            raise EvidenceProtectionError("evidence_private_directory_symlink")
        if not path.is_dir():
            raise EvidenceProtectionError("evidence_private_directory_missing")
        if self._platform_name == "nt":
            self._apply_windows_acl(path, directory=True)
        else:
            path.chmod(0o700)
        if not self.verify_directory(path):
            raise EvidenceProtectionError("evidence_private_directory_unverified")

    def protect_file(self, path: Path) -> None:
        if self._is_path_alias(path):
            raise EvidenceProtectionError("evidence_private_file_symlink")
        if not path.is_file():
            raise EvidenceProtectionError("evidence_private_file_missing")
        if self._platform_name == "nt":
            self._apply_windows_acl(path, directory=False)
        else:
            path.chmod(0o600)
        if not self.verify_file(path):
            raise EvidenceProtectionError("evidence_private_file_unverified")

    def verify_directory(self, path: Path) -> bool:
        if self._is_path_alias(path) or not path.is_dir():
            return False
        if self._platform_name == "nt":
            return self._verify_windows_acl(path)
        return stat.S_IMODE(path.stat().st_mode) == 0o700

    def verify_file(self, path: Path) -> bool:
        if self._is_path_alias(path) or not path.is_file():
            return False
        if self._platform_name == "nt":
            return self._verify_windows_acl(path)
        return stat.S_IMODE(path.stat().st_mode) == 0o600

    def _is_path_alias(self, path: Path) -> bool:
        if path.is_symlink():
            return True
        is_junction = getattr(path, "is_junction", None)
        return (
            self._platform_name == "nt"
            and callable(is_junction)
            and is_junction()
        )

    @staticmethod
    def _apply_windows_acl(path: Path, *, directory: bool) -> None:
        try:
            set_private_dacl(path, directory=directory)
        except (AttributeError, OSError) as error:
            raise EvidenceProtectionError("windows_acl_apply_failed") from error

    @staticmethod
    def _verify_windows_acl(path: Path) -> bool:
        try:
            return has_private_dacl(path)
        except (AttributeError, OSError):
            return False
