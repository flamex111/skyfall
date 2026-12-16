"""API keys: environment first, then Windows Credential Manager.

Keys are never written to files or logs by Skyfall.
"""
from __future__ import annotations

import ctypes
import os
import sys


def get_key(name: str | None) -> str | None:
    if not name:
        return None
    if os.environ.get(name):
        return os.environ[name]
    if sys.platform != "win32":
        return None
    try:
        advapi = ctypes.windll.advapi32

        class CREDENTIAL(ctypes.Structure):
            _fields_ = [("Flags", ctypes.c_ulong), ("Type", ctypes.c_ulong),
                        ("TargetName", ctypes.c_wchar_p), ("Comment", ctypes.c_wchar_p),
                        ("LastWritten", ctypes.c_ulonglong),
                        ("CredentialBlobSize", ctypes.c_ulong),
                        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                        ("Persist", ctypes.c_ulong), ("AttributeCount", ctypes.c_ulong),
                        ("Attributes", ctypes.c_void_p), ("TargetAlias", ctypes.c_wchar_p),
                        ("UserName", ctypes.c_wchar_p)]

        ptr = ctypes.POINTER(CREDENTIAL)()
        if advapi.CredReadW(f"Skyfall/{name}", 1, 0, ctypes.byref(ptr)):
            blob = ctypes.string_at(ptr.contents.CredentialBlob,
                                    ptr.contents.CredentialBlobSize)
            advapi.CredFree(ptr)
            return blob.decode("utf-16-le", "ignore") or None
    except Exception:
        pass
    return None


def set_key(name: str, value: str) -> bool:
    if sys.platform != "win32":
        os.environ[name] = value
        return False
    try:
        advapi = ctypes.windll.advapi32
        blob = value.encode("utf-16-le")

        class CREDENTIAL(ctypes.Structure):
            _fields_ = [("Flags", ctypes.c_ulong), ("Type", ctypes.c_ulong),
                        ("TargetName", ctypes.c_wchar_p), ("Comment", ctypes.c_wchar_p),
                        ("LastWritten", ctypes.c_ulonglong),
                        ("CredentialBlobSize", ctypes.c_ulong),
                        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                        ("Persist", ctypes.c_ulong), ("AttributeCount", ctypes.c_ulong),
                        ("Attributes", ctypes.c_void_p), ("TargetAlias", ctypes.c_wchar_p),
                        ("UserName", ctypes.c_wchar_p)]

        buf = ctypes.create_string_buffer(blob, len(blob))
        cred = CREDENTIAL(0, 1, f"Skyfall/{name}", None, 0, len(blob),
                          ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)),
                          2, 0, None, None, "Skyfall")
        return bool(advapi.CredWriteW(ctypes.byref(cred), 0))
    except Exception:
        return False
