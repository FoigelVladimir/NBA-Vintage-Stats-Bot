"""Request Ctrl+C only when the Windows console contains exactly the named bot chain.

Never signals an unrelated shell/project. Reports unsupported/no-console instead.
Process identity must be independently checked immediately before calling this helper.
"""
import argparse
import ctypes
import json
import os
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--allowed-pid", type=int, action="append", required=True)
    args = parser.parse_args()
    if sys.platform != "win32":
        raise RuntimeError("Windows helper only")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.FreeConsole()
    if not kernel.AttachConsole(args.pid):
        print(json.dumps({"requested":False,"reason":"no_attachable_console","error":ctypes.get_last_error()}))
        return
    kernel.SetConsoleCtrlHandler(None, True)  # The helper must survive its own request.
    try:
        process_ids = (ctypes.c_ulong * 128)()
        count = kernel.GetConsoleProcessList(process_ids, len(process_ids))
        if count == 0 or count > len(process_ids):
            raise RuntimeError("console process inventory unavailable")
        observed = set(process_ids[:count])
        allowed = set(args.allowed_pid) | {os.getpid()}
        if not observed <= allowed:
            print(json.dumps({"requested":False,"reason":"console_shared","process_ids":sorted(observed)}))
            return
        requested = bool(kernel.GenerateConsoleCtrlEvent(0, 0))
        print(json.dumps({"requested":requested,"process_ids":sorted(observed),"method":"CTRL_C_EVENT"}))
    finally:
        kernel.FreeConsole()


if __name__ == "__main__":
    main()
