"""Local process birth identity; a recycled PID cannot certify an old heartbeat."""

import os
import sys
from pathlib import Path


def process_identity(pid: int) -> str | None:
    if type(pid) is not int or pid <= 0:
        return None
    try:
        if sys.platform == "linux":
            fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            if fields[0] in ("Z", "X"):
                return None
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            return f"linux:{boot}:{pid}:{fields[19]}"
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            api = ctypes.WinDLL("kernel32", use_last_error=True)
            api.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            api.OpenProcess.restype = wintypes.HANDLE
            api.GetProcessTimes.argtypes = [wintypes.HANDLE] + [
                ctypes.POINTER(wintypes.FILETIME)
            ] * 4
            api.CloseHandle.argtypes = [wintypes.HANDLE]
            handle = api.OpenProcess(0x1000, False, pid)
            if not handle:
                return None
            try:
                created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
                if not api.GetProcessTimes(
                    handle, *(ctypes.byref(t) for t in (created, exited, kernel, user))
                ):
                    return None
                if exited.dwLowDateTime or exited.dwHighDateTime:
                    return None
                return f"windows:{pid}:{created.dwHighDateTime}:{created.dwLowDateTime}"
            finally:
                api.CloseHandle(handle)
    except (OSError, ValueError, IndexError):
        return None
    return None
