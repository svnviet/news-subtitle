"""Liveness data for /health -- OBS probes it (see .claude/skills/obs-integration/recipes.md): 2xx plus
`{"status": "ok", "system": {...}}`. This service has no critical dependency to check (no database; the
Whisper model loads lazily on the first transcription), so it is "ok" whenever the process answers."""
import ctypes
import os
import shutil
import sys
from pathlib import Path


def _windows_memory_percent():
    class MemoryStatus(ctypes.Structure):
        _fields_ = [
            ('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
            ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
            ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
            ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
            ('ullAvailExtendedVirtual', ctypes.c_ulonglong),
        ]

    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(MemoryStatus)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return float(status.dwMemoryLoad)


def system_stats(path='.'):
    """Best-effort cpu/memory/disk percentages from the stdlib; keys that cannot be measured are omitted
    (memory matters most here: the Whisper model is the heavy part)."""
    stats = {}
    try:
        total, used, _ = shutil.disk_usage(Path(path).resolve())
        stats['disk_percent'] = round(used / total * 100, 1)
    except OSError:
        pass
    try:
        load1 = os.getloadavg()[0]
        stats['cpu_percent'] = round(min(load1 / (os.cpu_count() or 1) * 100, 100.0), 1)
    except (AttributeError, OSError):
        pass
    if sys.platform == 'win32':
        try:
            memory = _windows_memory_percent()
        except (AttributeError, OSError):
            memory = None
        if memory is not None:
            stats['memory_percent'] = memory
    else:
        meminfo = Path('/proc/meminfo')
        if meminfo.exists():
            try:
                kb = {k: int(v.split()[0]) for k, v in (line.split(':', 1) for line in meminfo.read_text().splitlines())}
                stats['memory_percent'] = round((1 - kb['MemAvailable'] / kb['MemTotal']) * 100, 1)
            except (KeyError, ValueError):
                pass
    return stats
