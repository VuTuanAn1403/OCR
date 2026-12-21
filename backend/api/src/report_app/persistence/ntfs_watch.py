"""Local NTFS only. A read oplock breaks before modification, even with a writer
still open. Name notifications cover replacement, removal and directory membership.
One catalog lock owns the handles from before verification until invalidation.
"""

import ctypes as c
import os
from ctypes import wintypes as w

from ..reconciliation.files import checked_path


class Overlapped(c.Structure):
    _fields_ = [
        ("internal", c.c_size_t),
        ("transferred", c.c_size_t),
        ("offset", c.c_uint64),
        ("event", w.HANDLE),
    ]


kernel = c.WinDLL("kernel32", use_last_error=True)


def api(name, result, *args):
    fn = getattr(kernel, name)
    fn.restype, fn.argtypes = result, args
    return fn


H, D, P, S = w.HANDLE, w.DWORD, w.LPVOID, w.LPCWSTR
open_file = api("CreateFileW", H, S, D, D, P, D, D, H)
event = api("CreateEventW", H, P, w.BOOL, w.BOOL, S)
control = api("DeviceIoControl", w.BOOL, H, D, P, D, P, D, P, P)
cancel = api("CancelIoEx", w.BOOL, H, P)
wait = api("WaitForMultipleObjects", D, D, P, w.BOOL, D)
result = api("GetOverlappedResult", w.BOOL, H, P, P, w.BOOL)
close = api("CloseHandle", w.BOOL, H)
notify = api("FindFirstChangeNotificationW", H, S, w.BOOL, D)
end_notify = api("FindCloseChangeNotification", w.BOOL, H)
drive = api("GetDriveTypeW", w.UINT, S)
volume = api("GetVolumeInformationW", w.BOOL, S, P, D, P, P, P, P, D)
INVALID = H(-1).value
REQUEST_LEVEL_2 = 0x00090004
IO_PENDING = 997
TIMEOUT = 258


class Watch:
    def __init__(self):
        self.files = []
        self.directories = {}
        self.groups = []
        self.active = True

    def directory(self, path):
        if not self.active or path in self.directories:
            return
        fs = c.create_unicode_buffer(32)
        root = path.anchor
        if (
            drive(root) != 3
            or not volume(root, None, 0, None, None, None, fs, len(fs))
            or fs.value != "NTFS"
        ):
            self.close()
            return
        info = path.lstat()
        # File/directory names, attributes and security. Never reset a signal.
        handle = notify(str(path), False, 0x107)
        if handle == INVALID:
            self.close()
            return
        self.directories[path] = (handle, info)

    def protect(self, path):
        if not self.active:
            return
        self.directory(path.parent)
        if not self.active:
            return
        if len(self.files) >= 32768:
            self.close()
            return
        # GENERIC_READ, share read/write/delete, OPEN_EXISTING, OVERLAPPED.
        handle = open_file(str(path), 0x80000000, 7, None, 3, 0x40000000, None)
        if handle == INVALID:
            self.close()
            return
        ov = Overlapped(event=event(None, True, False, None))
        if ov.event:
            if not control(handle, REQUEST_LEVEL_2, None, 0, None, 0, None, c.byref(ov)):
                if c.get_last_error() == IO_PENDING:
                    self.files.append((handle, ov))
                    return
            close(ov.event)
        close(handle)
        self.close()

    def intact(self):
        if not self.active or not self.files:
            return False
        try:
            for path, (_, original) in self.directories.items():
                checked_path(path.parent, path)
                if not original.st_ino or not os.path.samestat(path.lstat(), original):
                    return False
        except (OSError, ValueError):
            return False
        if not self.groups:
            handles = [h for h, _ in self.directories.values()] + [ov.event for _, ov in self.files]
            for start in range(0, len(handles), 64):
                batch = handles[start : start + 64]
                self.groups.append((H * len(batch))(*batch))
        return all(wait(len(batch), batch, False, 0) == TIMEOUT for batch in self.groups)

    def close(self):
        self.active = False
        count = D()
        for handle, ov in self.files:
            # OVERLAPPED storage must outlive cancellation, including across threads.
            cancel(handle, c.byref(ov))
            result(handle, c.byref(ov), c.byref(count), True)
            close(handle)
            close(ov.event)
        for handle, _ in self.directories.values():
            end_notify(handle)
        self.files.clear()
        self.directories.clear()
        self.groups.clear()
