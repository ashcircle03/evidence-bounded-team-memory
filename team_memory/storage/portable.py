"""Platform-specific file locking and directory sync.

Linux/macOS behaviour is unchanged (fcntl.flock, directory fsync).
Windows uses an msvcrt byte-range lock and skips directory fsync.
"""
from contextlib import contextmanager
import os
import time

WINDOWS = os.name == "nt"
if WINDOWS:
    import msvcrt
else:
    import fcntl

@contextmanager
def exclusive_lock(stream):
    """Hold an exclusive lock on an open file until the with-block ends."""
    if not WINDOWS:
        fcntl.flock(stream, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)
        return
    stream.seek(0)
    while True:
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            break
        except OSError:
            time.sleep(0.05)
    try:
        yield
    finally:
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def patch_store(store_module):
    """Windows only: give Store.put the same steps with the temp file closed before unlink.

    team_memory/store.py is frozen byte-for-byte (historical manifests hash it), so the
    fix is applied here, from the storage.objects entry point. POSIX keeps the original.
    """
    if not WINDOWS or getattr(store_module.Store.put, "_portable", False):
        return
    import tempfile

    def put(self, kind, obj):
        directory = self.root / kind
        directory.mkdir(parents=True, exist_ok=True)
        key = store_module.digest(obj)
        path = directory / (key + ".json")
        data = store_module.encoded(obj)
        tmp = tempfile.NamedTemporaryFile(dir=directory, delete=False)
        try:
            with tmp:
                tmp.write(data)
                tmp.flush()
                os.fsync(tmp.fileno())
            try:
                os.link(tmp.name, path)
            except FileExistsError:
                if path.read_bytes() != data:
                    raise ValueError(f"changed immutable object: {path}")
        finally:
            os.unlink(tmp.name)
        return key

    put._portable = True
    store_module.Store.put = put


def fsync_file(path):
    """Flush a finished file to disk. Windows refuses fsync on a read-only handle."""
    with open(path, "rb+" if WINDOWS else "rb") as stream:
        os.fsync(stream.fileno())


def sync_dir(path):
    """Persist a directory entry (POSIX). Windows cannot open directories; NTFS journals them."""
    if WINDOWS:
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)