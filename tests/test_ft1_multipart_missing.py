"""Бинарная досылка FT1 с независимыми частями запроса."""
from collections import Counter
import random

import pytest

from serialterminal.file_transfer import (
    BinarySendReceipt, BinaryUserError, DataMessage, EndMessage, FileTransferManager, MetaMessage, ResumeMessage,
)
from serialterminal.file_transfer import core, recursive
from serialterminal.file_transfer.protocol import (
    FileProtocolError, MissingPartMessage, MissingRange, decode_message, encode_message, split_missing_parts,
)
from test_file_transfer_failure_retention import wait_until
from test_ft1_recursive_missing import Wire


def test_part_codec_preserves_full_range_and_identity():
    ranges = tuple(MissingRange(index * 38_000, index + 1) for index in range(225))
    parts = split_missing_parts(1, 0x1122334455667788, 0x8877665544332211, ranges, 243)
    assert len(parts) > 2
    assert tuple(item for part in parts for item in part.ranges) == ranges
    for index, part in enumerate(parts, 1):
        payload = encode_message(part, 243)
        assert 32 < len(payload) <= 243
        assert decode_message(payload) == part
        assert part.part_number == index
        assert part.part_count == len(parts)
    with pytest.raises(FileProtocolError, match="capacity"):
        split_missing_parts(1, 0, 3, (MissingRange(0xFFFFFFFE, 1),), 34)


@pytest.mark.parametrize("body", [b"\x80\x00\x01", b"\x80\x80\x80\x80\x10\x01", b"\x00\x80", b"\x00\x00"])
def test_part_codec_rejects_bad_varints_and_ranges(body):
    valid = encode_message(MissingPartMessage(1, 0, 3, 1, 1, (MissingRange(0, 1),)), 243)
    with pytest.raises(FileProtocolError):
        decode_message(valid[:-2] + body)


def test_same_end_preserves_assembly_and_only_complete_current_request_reaches_worker(tmp_path):
    wire = Wire()
    wire.peer = Wire()
    manager = FileTransferManager(wire, receive_dir=tmp_path, repair_mode="multipart")
    try:
        record = core._TransferRecord(111, direction="TX", filename="root", event_retention=16)
        record.set_sizes(original_bytes=2270, wire_bytes=2270, chunks_total=10)
        end = EndMessage(111, 10, bytes(32), repair_id=90)
        frame = recursive._Frame(record, last_end=end)
        manager._recursive_frames[111] = frame
        last = MissingPartMessage(111, 90, 91, 2, 2, (MissingRange(5, 1),))
        first = MissingPartMessage(111, 90, 91, 1, 2, (MissingRange(1, 1),))
        for message in (
            last, last,
            MissingPartMessage(111, 89, 92, 1, 1, (MissingRange(0, 1),)),
            MissingPartMessage(111, 90, 92, 1, 6, (MissingRange(0, 1),)),
            MissingPartMessage(111, 90, 91, 1, 3, (MissingRange(1, 1),)),
            MissingPartMessage(111, 90, 91, 2, 2, (MissingRange(7, 1),)),
            MissingPartMessage(111, 90, 91, 1, 2, (MissingRange(4, 1),)),
        ):
            manager.feed_binary(encode_message(message, 243))
            assert not frame.requests
        assert frame.missing_assembly.parts == {2: last.ranges}

        manager._send_message_direct(end, cancel_event=record.cancel_event)
        assert frame.missing_assembly.parts == {2: last.ranges}
        manager.feed_binary(encode_message(first, 243))
        assert len(frame.requests) == 1
        assert frame.requests[0].ranges == first.ranges + last.ranges
        manager.feed_binary(encode_message(first, 243))
        assert len(frame.requests) == 1

        frame.requests.clear()
        manager._send_message_direct(EndMessage(111, 10, bytes(32), repair_id=91), cancel_event=record.cancel_event)
        assert frame.missing_assembly is None
        manager.feed_binary(encode_message(last, 243))
        assert frame.missing_assembly is None and not frame.requests
    finally:
        manager.close()


class _MissingWire(Wire):
    def __init__(self, *, drop_part, failure_code=None, drop_all=False):
        super().__init__()
        self.drop_part = drop_part
        self.failure_code = failure_code
        self.drop_all = drop_all
        self.counts = Counter()
        self.dropped = 0

    def send_binary(self, payload, *, cancel_event=None):
        message = decode_message(payload)
        if isinstance(message, MissingPartMessage):
            self.counts[message.part_number] += 1
            if self.drop_all or (message.part_number == self.drop_part and self.dropped == 0):
                self.dropped += 1
                self.messages.append(message)
                if self.failure_code is not None:
                    raise BinaryUserError(self.failure_code, "injected test failure")
                return BinarySendReceipt(tx_id=len(self.messages))
            result = super().send_binary(payload, cancel_event=cancel_event)
            self.peer.receiver(bytes(payload))  # Дубликат на каждом раунде.
            return result
        return super().send_binary(payload, cancel_event=cancel_event)


@pytest.mark.parametrize(("holes", "drop_part", "failure_code"), [
    ((3,), None, None),
    ((3,), 1, None),
    ((3,), 1, "local_controller_reset"),
    (tuple(range(1, 450, 2)), 2, None),
    (tuple(range(1, 450, 2)), 2, "machine_link_failed"),
])
def test_multipart_transfer_replays_only_one_repair(tmp_path, holes, drop_part, failure_code):
    chunk_count = 800 if len(holes) > 1 else 12
    source = tmp_path / "payload.bin"
    content = random.Random(420).randbytes(227 * chunk_count)
    source.write_bytes(content)
    left = Wire(holes=holes)
    right = _MissingWire(drop_part=drop_part, failure_code=failure_code)
    left.peer, right.peer = right, left
    tx = FileTransferManager(left, receive_dir=tmp_path / "tx", repair_mode="multipart", control_replay_interval_s=.3)
    rx = FileTransferManager(right, receive_dir=tmp_path / "rx", repair_mode="multipart",
                             control_replay_interval_s=.3, local_recovery_retry_s=.005)
    try:
        started = tx.start_send(source)
        transfer_id = int(started["transfer_id"], 16)
        assert wait_until(lambda: tx._records[transfer_id].state in {"completed", "failed"})
        assert tx._records[transfer_id].state == "completed", tx.display_snapshot()
        assert (tmp_path / "rx" / source.name).read_bytes() == content
        parts = [item for item in right.messages if isinstance(item, MissingPartMessage)]
        assert len({(item.request_id, item.previous_repair_id) for item in parts}) == 1
        assert parts[0].part_count == (3 if len(holes) > 1 else 1)
        if drop_part is not None:
            assert right.dropped == 1
            assert right.counts[drop_part] == 2
        ends = [item for item in left.messages if isinstance(item, EndMessage)]
        replayed_end = drop_part is not None and failure_code != "local_controller_reset"
        assert sum(item.repair_id == 0 for item in ends) == 1 + replayed_end
        assert [item.repair_id for item in ends if item.repair_id] == [parts[0].request_id]
        counts = Counter(item.chunk_index for item in left.messages if isinstance(item, DataMessage))
        assert counts == Counter({index: 1 + (index in holes) for index in range(chunk_count)})
        assert not any(isinstance(item, MetaMessage) for item in right.messages)
    finally:
        tx.close()
        rx.close()


def test_multipart_replay_limit_and_durable_root_restart(tmp_path):
    source = tmp_path / "payload.bin"
    content = random.Random(420).randbytes(227 * 20)
    source.write_bytes(content)
    left = Wire(holes=(3, 10))
    right = _MissingWire(drop_part=None, drop_all=True)
    left.peer, right.peer = right, left
    settings = dict(repair_mode="multipart", control_replay_interval_s=.1,
                    max_control_replays=2, peer_key="multipart-test-peer")
    tx = FileTransferManager(left, receive_dir=tmp_path / "tx", **settings)
    rx = FileTransferManager(right, receive_dir=tmp_path / "rx", **settings)
    try:
        transfer_id = int(tx.start_send(source)["transfer_id"], 16)
        assert wait_until(lambda: tx._records[transfer_id].state == "failed")
        assert tx._records[transfer_id].failure["code"] == "remote_result_timeout"
        parts = [item for item in right.messages if isinstance(item, MissingPartMessage)]
        assert len(parts) == 3 and parts == [parts[0]] * 3
        assert rx._resume_store.incoming_part(transfer_id).is_file()
        assert not (tmp_path / "rx" / source.name).exists()
    finally:
        tx.close()
        rx.close()

    left, right = Wire(holes=(10,)), _MissingWire(drop_part=None)
    left.peer, right.peer = right, left
    tx = FileTransferManager(left, receive_dir=tmp_path / "tx", **settings)
    rx = FileTransferManager(right, receive_dir=tmp_path / "rx", **settings)
    try:
        resumed = tx.start_send(source)
        assert resumed["resumed"] and int(resumed["transfer_id"], 16) == transfer_id
        assert wait_until(lambda: tx._records[transfer_id].state == "completed")
        assert (tmp_path / "rx" / source.name).read_bytes() == content
        assert any(isinstance(item, ResumeMessage) and item.next_chunk == 3 for item in right.messages)
        assert any(isinstance(item, MissingPartMessage) and item.ranges == (MissingRange(10, 1),)
                   for item in right.messages)
    finally:
        tx.close()
        rx.close()
