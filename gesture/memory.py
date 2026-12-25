"""Measure this app's memory use, so it can stop before it affects the Mac."""

import ctypes
import os

_FOOTPRINT = 9  # position of ri_phys_footprint, counting in 8-byte fields

_libproc = ctypes.CDLL("/usr/lib/libproc.dylib")


def memory_mb() -> float:
    """Return the memory use that Activity Monitor shows, in megabytes."""
    usage = (ctypes.c_uint64 * 64)()
    if _libproc.proc_pid_rusage(os.getpid(), 0, ctypes.byref(usage)):
        raise OSError("Could not read memory use.")
    return usage[_FOOTPRINT] / 1_000_000
