"""Exclusive ownership of a local store, independent of SQLite transactions."""

import os
from collections import Counter
from contextlib import ExitStack, contextmanager
from threading import Condition, Lock, get_ident
from weakref import WeakSet

from ..reconciliation.files import checked_path
from .publication import Conflict

# A fork inherits the same open file descriptions. Drop the child's references
# without LOCK_UN so that it neither releases nor prolongs the parent's lease.
_handles = WeakSet()
_guard = Lock()


def _after_fork():
    try:
        for handle in list(_handles):
            handle.close()
        _handles.clear()
    finally:
        _guard.release()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(
        before=_guard.acquire, after_in_parent=_guard.release, after_in_child=_after_fork
    )


def _acquire(stack, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(path):
        checked_path(path.parent, path)
    # Never truncate or unlink a lock file. Its existence conveys no ownership.
    handle = stack.enter_context(path.open("a+b", buffering=0))
    _handles.add(handle)
    stack.callback(_handles.discard, handle)
    if os.name == "nt":
        import msvcrt

        # A fixed offset beyond EOF keeps ordinary reads of the empty file clear
        # of the mandatory Windows lock. Seeking alone does not extend the file.
        handle.seek(1 << 30)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        stack.callback(msvcrt.locking, handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


class StoreOwner:
    """Acquire both locks before opening SQLite. Close after all writers stop."""

    def __init__(self, settings):
        self._pid = os.getpid()
        self._settings = settings
        self._condition = Condition()
        self._active = Counter()
        self._closing = False
        try:
            self._data = settings.data.resolve()
            self._db = settings.db.resolve()
            with _guard, ExitStack() as stack:
                _acquire(stack, self._data / ".dti-owner.lock")
                _acquire(stack, self._db.with_name(self._db.name + ".owner.lock"))
                # Hard-linked aliases could otherwise use distinct sidecar locks.
                if os.path.lexists(self._db):
                    checked_path(self._db.parent, self._db)
                self._locks = stack.pop_all()
        except (OSError, ValueError) as exc:
            raise Conflict("Kho dữ liệu đang được sử dụng hoặc không thể khóa để ghi") from exc

    def require(self, settings=None):
        s = self._settings if settings is None else settings
        if self._pid != os.getpid() or self._closing:
            raise Conflict("Không còn quyền ghi kho dữ liệu")
        if s.data != self._data or s.db != self._db:
            raise Conflict("Đường dẫn kho dữ liệu đã thay đổi")

    @contextmanager
    def transaction(self, settings=None):
        """Pin ownership through commit or rollback without serializing queries."""
        self.require(settings)  # Never enter an inherited condition after fork.
        thread = get_ident()
        with self._condition:
            self.require(settings)
            self._active[thread] += 1
        try:
            yield
        finally:
            if self._pid == os.getpid():
                with self._condition:
                    self._active[thread] -= 1
                    if not self._active[thread]:
                        del self._active[thread]
                    if self._closing and not self._active:
                        self._release()

    def _release(self):
        try:
            with _guard:
                self._locks.close()
        finally:
            self._settings = None
            self._condition.notify_all()

    def close(self):
        if self._pid != os.getpid():
            return
        with self._condition:
            self._closing = True
            if not self._active:
                self._release()
            elif get_ident() not in self._active:
                # Closing from inside a transaction defers release to its exit.
                self._condition.wait_for(lambda: not self._active)
