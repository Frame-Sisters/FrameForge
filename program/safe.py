"""Writes a file so that a crash or a power cut leaves either the old one or the new one, never half of it."""
import os
import threading
import time


def write(path, text):
    temporary = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")  # one for every writer
    try:
        with open(temporary, "w", encoding="utf-8") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        for attempt in range(50):
            try:
                os.replace(temporary, path)
                return
            except PermissionError:  # Windows: another writer is replacing the same file this very moment
                if attempt == 49:
                    raise
                time.sleep(0.02)
    finally:
        temporary.unlink(missing_ok=True)
