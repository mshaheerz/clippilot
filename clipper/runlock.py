"""One run at a time: data/run.lock holds the PID of the run that owns it.

A lock whose process is gone (crash, PC turned off) or that is older than MAX_AGE is stale
and is taken over. Standard library only, so the control panel can use it too."""
import json
import os
import sys
import time
from pathlib import Path

LOCK = Path(__file__).resolve().parent.parent / "data" / "run.lock"
MAX_AGE = 6 * 3600  # the scheduled task is stopped after 3 hours anyway


def pid_alive(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
            return bool(ok) and code.value == 259  # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def holder(path=LOCK):
    """Info of the live run holding the lock, or None (no lock, or a stale one)."""
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if time.time() - info.get("t", 0) > MAX_AGE or not pid_alive(info.get("pid")):
        return None
    return info


def acquire(path=LOCK, what="run"):
    """Take the lock. Returns None on success, else the info of the run that holds it."""
    path.parent.mkdir(exist_ok=True)
    data = json.dumps({"pid": os.getpid(), "t": time.time(), "what": what,
                       "started": time.strftime("%Y-%m-%d %H:%M:%S")})
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            h = holder(path)
            if h:
                return h
            try:  # stale: the process that wrote it is gone
                path.unlink()
            except OSError:
                pass
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        return None
    return holder(path) or {"pid": "?", "started": "?"}


def release(path=LOCK):
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
        if info.get("pid") == os.getpid():
            path.unlink()
    except (OSError, ValueError):
        pass
