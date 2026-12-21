import sys

import pytest

from serialterminal.file_transfer.ota_coordination import OtaFileCoordinator


@pytest.mark.skipif(sys.platform != "linux", reason="BLE OTA coordination uses Linux advisory locks")
def test_ota_waits_for_root_and_force_blocks_new_files(monkeypatch, tmp_path):
    import fcntl

    monkeypatch.setattr(OtaFileCoordinator, "_open",
                        lambda self, kind: (tmp_path / kind).open("ab+"))
    file_owner = OtaFileCoordinator.for_peer("ble-address:44:1B:F6:8D:B7:A9")
    assert file_owner.device == "441bf68db7a9"
    file_owner.claim(123)
    assert not file_owner.forced()
    with (tmp_path / "intent").open("ab+") as intent, (tmp_path / "transfer").open("ab+") as transfer:
        fcntl.flock(intent, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            fcntl.flock(transfer, fcntl.LOCK_EX | fcntl.LOCK_NB)
        second = OtaFileCoordinator(file_owner.device)
        with pytest.raises(BlockingIOError):
            second.claim(124)
        with (tmp_path / "force").open("ab+") as forced:
            fcntl.flock(forced, fcntl.LOCK_EX | fcntl.LOCK_NB)
            assert file_owner.forced()
        file_owner.release(123)
        fcntl.flock(transfer, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert not file_owner.forced()
