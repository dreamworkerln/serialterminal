"""Local coordination between an FT1 owner and Chatter's separate BLE OTA CLI."""

import os
from pathlib import Path
import re
import stat
import sys

if sys.platform == "linux":
    import fcntl


class OtaFileCoordinator:
    @classmethod
    def for_peer(cls, peer_key):
        match = re.fullmatch(r"ble-address:((?:[\da-f]{2}:){5}[\da-f]{2})", peer_key, re.I)
        if sys.platform != "linux" or not match:
            return None
        return cls(match[1].lower().replace(":", ""))

    def __init__(self, device):
        self.device = device
        self.transfer = None
        self.owner = None

    def _open(self, kind):
        # Договор с scripts/ota_coordination.py в lora-sack. Файлы живут
        # отдельно от сохранённых FT1 transfer records, блокировки снимает ядро.
        root = Path(f"/tmp/serialterminal-chatter-ota-{os.getuid()}")
        root.mkdir(mode=0o700, exist_ok=True)
        info = root.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError(f"unsafe Chatter OTA coordination directory: {root}")
        return os.fdopen(os.open(root / f"{self.device}.{kind}",
                                os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), "rb+")

    def claim(self, transfer_id):
        with self._open("intent") as intent:
            fcntl.flock(intent, fcntl.LOCK_SH | fcntl.LOCK_NB)
            transfer = self._open("transfer")
            try:
                fcntl.flock(transfer, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BaseException:
                transfer.close()
                raise
            self.transfer = transfer
            self.owner = transfer_id

    def release(self, transfer_id):
        if self.transfer is not None and self.owner == transfer_id:
            self.transfer.close()
            self.transfer = None
            self.owner = None

    def close(self):
        self.release(self.owner)

    def forced(self):
        if self.transfer is None:
            return False
        try:
            with self._open("force") as force:
                fcntl.flock(force, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        except OSError:
            # У OTA при той же ошибке нет разрешения на preemption.
            return False
        return False
