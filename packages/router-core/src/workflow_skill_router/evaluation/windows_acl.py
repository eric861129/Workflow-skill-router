"""直接呼叫 Windows API 設定與讀取檔案權限，不啟動任何外部程式。"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple


SYSTEM_SID = "S-1-5-18"
FULL_CONTROL = 0x1F01FF
ACCESS_ALLOWED = 0x00
INHERITED_ACE = 0x10

_SE_FILE_OBJECT = 1
_DACL_INFORMATION = 0x00000004
_PROTECTED_DACL_INFORMATION = 0x80000000
_SE_DACL_PROTECTED = 0x1000
_SDDL_REVISION = 1
_TOKEN_QUERY = 0x0008
_TOKEN_USER = 1
_ACL_SIZE_INFORMATION = 2


class AccessRule(NamedTuple):
    """一條存取規則；非允許類型的規則不解析對象。"""

    sid: str
    ace_type: int
    flags: int
    mask: int


class _AclSize(ctypes.Structure):
    _fields_ = (
        ("count", wintypes.DWORD),
        ("bytes_used", wintypes.DWORD),
        ("bytes_free", wintypes.DWORD),
    )


class _Ace(ctypes.Structure):
    _fields_ = (
        ("type", ctypes.c_ubyte),
        ("flags", ctypes.c_ubyte),
        ("size", wintypes.WORD),
        ("mask", wintypes.DWORD),
        ("sid_start", wintypes.DWORD),
    )


@lru_cache(maxsize=1)
def _api() -> tuple[ctypes.CDLL, ctypes.CDLL]:
    """載入系統函式並宣告型別，避免 64 位元指標被截斷。"""

    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    pointer, pointer_out = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
    dword_out = ctypes.POINTER(wintypes.DWORD)
    signatures = (
        (kernel.GetCurrentProcess, wintypes.HANDLE, ()),
        (kernel.CloseHandle, wintypes.BOOL, (wintypes.HANDLE,)),
        (kernel.LocalFree, pointer, (pointer,)),
        (advapi.OpenProcessToken, wintypes.BOOL, (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))),
        (advapi.GetTokenInformation, wintypes.BOOL, (wintypes.HANDLE, ctypes.c_int, pointer, wintypes.DWORD, dword_out)),
        (advapi.ConvertSidToStringSidW, wintypes.BOOL, (pointer, pointer_out)),
        (
            advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW,
            wintypes.BOOL,
            (wintypes.LPCWSTR, wintypes.DWORD, pointer_out, dword_out),
        ),
        (
            advapi.GetSecurityDescriptorDacl,
            wintypes.BOOL,
            (pointer, ctypes.POINTER(wintypes.BOOL), pointer_out, ctypes.POINTER(wintypes.BOOL)),
        ),
        (advapi.GetSecurityDescriptorControl, wintypes.BOOL, (pointer, ctypes.POINTER(wintypes.WORD), dword_out)),
        (
            advapi.SetNamedSecurityInfoW,
            wintypes.DWORD,
            (wintypes.LPWSTR, ctypes.c_int, wintypes.DWORD, pointer, pointer, pointer, pointer),
        ),
        (
            advapi.GetNamedSecurityInfoW,
            wintypes.DWORD,
            (wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, pointer_out, pointer_out, pointer_out, pointer_out, pointer_out),
        ),
        (advapi.GetAclInformation, wintypes.BOOL, (pointer, pointer, wintypes.DWORD, ctypes.c_int)),
        (advapi.GetAce, wintypes.BOOL, (pointer, wintypes.DWORD, pointer_out)),
    )
    for function, result, arguments in signatures:
        function.restype = result
        function.argtypes = arguments
    return advapi, kernel


def _check(succeeded: int) -> None:
    if not succeeded:
        raise ctypes.WinError(ctypes.get_last_error())


def _check_status(status: int) -> None:
    if status != 0:
        raise ctypes.WinError(status)


def _sid_text(sid: ctypes.c_void_p | int) -> str:
    advapi, kernel = _api()
    text = ctypes.c_void_p()
    _check(advapi.ConvertSidToStringSidW(sid, ctypes.byref(text)))
    try:
        return ctypes.wstring_at(text.value)
    finally:
        kernel.LocalFree(text)


def current_user_sid() -> str:
    """回傳目前行程使用者的 SID。"""

    advapi, kernel = _api()
    token = wintypes.HANDLE()
    _check(advapi.OpenProcessToken(kernel.GetCurrentProcess(), _TOKEN_QUERY, ctypes.byref(token)))
    try:
        size = wintypes.DWORD()
        advapi.GetTokenInformation(token, _TOKEN_USER, None, 0, ctypes.byref(size))
        buffer = ctypes.create_string_buffer(size.value)
        _check(advapi.GetTokenInformation(token, _TOKEN_USER, buffer, size, ctypes.byref(size)))
        # TOKEN_USER 的第一個欄位就是指向 SID 的指標。
        return _sid_text(ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p)).contents)
    finally:
        kernel.CloseHandle(token)


def set_private_dacl(path: Path, *, directory: bool) -> None:
    """只允許目前使用者與 SYSTEM 完全控制，並停止繼承上層權限。"""

    advapi, kernel = _api()
    inherit = "OICI" if directory else ""
    rules = "".join(f"(A;{inherit};FA;;;{sid})" for sid in dict.fromkeys((current_user_sid(), SYSTEM_SID)))
    descriptor = ctypes.c_void_p()
    _check(advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        f"D:P{rules}", _SDDL_REVISION, ctypes.byref(descriptor), None,
    ))
    try:
        present, defaulted, dacl = wintypes.BOOL(), wintypes.BOOL(), ctypes.c_void_p()
        _check(advapi.GetSecurityDescriptorDacl(
            descriptor, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaulted),
        ))
        # 空的 DACL 指標代表任何人都能存取，絕不可寫入。
        if not present.value or not dacl.value:
            raise OSError("private_dacl_missing")
        _check_status(advapi.SetNamedSecurityInfoW(
            str(path), _SE_FILE_OBJECT, _DACL_INFORMATION | _PROTECTED_DACL_INFORMATION,
            None, None, dacl, None,
        ))
    finally:
        kernel.LocalFree(descriptor)


def read_dacl(path: Path) -> tuple[bool, tuple[AccessRule, ...] | None]:
    """回傳是否停止繼承，以及所有存取規則；沒有 DACL 時規則為 None。"""

    advapi, kernel = _api()
    dacl, descriptor = ctypes.c_void_p(), ctypes.c_void_p()
    _check_status(advapi.GetNamedSecurityInfoW(
        str(path), _SE_FILE_OBJECT, _DACL_INFORMATION,
        None, None, ctypes.byref(dacl), None, ctypes.byref(descriptor),
    ))
    try:
        control, revision = wintypes.WORD(), wintypes.DWORD()
        _check(advapi.GetSecurityDescriptorControl(descriptor, ctypes.byref(control), ctypes.byref(revision)))
        protected = bool(control.value & _SE_DACL_PROTECTED)
        if not dacl.value:
            return protected, None
        size = _AclSize()
        _check(advapi.GetAclInformation(dacl, ctypes.byref(size), ctypes.sizeof(size), _ACL_SIZE_INFORMATION))
        rules = []
        for index in range(size.count):
            pointer = ctypes.c_void_p()
            _check(advapi.GetAce(dacl, index, ctypes.byref(pointer)))
            ace = _Ace.from_address(pointer.value)
            sid = _sid_text(pointer.value + _Ace.sid_start.offset) if ace.type == ACCESS_ALLOWED else ""
            rules.append(AccessRule(sid, ace.type, ace.flags, ace.mask))
        return protected, tuple(rules)
    finally:
        kernel.LocalFree(descriptor)


def has_private_dacl(path: Path) -> bool:
    """確認只有目前使用者與 SYSTEM 具完全控制，且沒有任何繼承、拒絕或其他規則。"""

    protected, rules = read_dacl(path)
    if not protected or not rules:
        return False
    return {rule.sid for rule in rules} == {current_user_sid(), SYSTEM_SID} and all(
        rule.ace_type == ACCESS_ALLOWED
        and not rule.flags & INHERITED_ACE
        and rule.mask & FULL_CONTROL == FULL_CONTROL
        for rule in rules
    )
