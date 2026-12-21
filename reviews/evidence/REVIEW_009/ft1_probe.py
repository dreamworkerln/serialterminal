from collections import Counter
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import time
from test_file_transfer_core import _LossyPairBinaryTransport, _wait_until
from serialterminal.file_transfer import BinarySendReceipt, DataMessage, EndMessage, FileTransferManager, MetaMessage, ResultMessage, ResumeMessage, decode_message
from serialterminal.file_transfer.protocol import FileProtocolError, MissingMessage, MissingRange, encode_missing

class Link(_LossyPairBinaryTransport):
    payload_capacity = 243

    def send_binary(self, data, *, cancel_event=None):
        msg = decode_message(data)
        if isinstance(msg, DataMessage):
            time.sleep(0.001)
        if isinstance(msg, MetaMessage) and msg.depth == 1 and getattr(self, "drop_list_meta", False):
            self.drop_list_meta = False
            self.sent.append(bytes(data))
            return BinarySendReceipt(tx_id=len(self.sent))
        if isinstance(msg, DataMessage) and msg.transfer_id == 0x1234 and getattr(self, "corrupt", False) and msg.chunk_index == 1:
            self.corrupt = False
            data = data[:-1] + bytes([data[-1] ^ 1])
        return super().send_binary(data, cancel_event=cancel_event)

def run(label, missing, *, root_chunks=112, child_drop=None, drop_meta=False, corrupt=False):
    with TemporaryDirectory(prefix="st-ft1-review-") as folder:
        root = Path(folder)
        left = Link({("data", index):1 for index in missing})
        right = Link({("data", child_drop):1} if child_drop is not None else {})
        right.drop_list_meta = drop_meta
        left.corrupt = corrupt
        left.peer, right.peer = right, left
        tx = FileTransferManager(left, receive_dir=root/"left", id_factory=lambda: 0x1234, result_timeout_s=1.0)
        rx = FileTransferManager(right, receive_dir=root/"right", id_factory=lambda: 0x5678, result_timeout_s=1.0)
        source = root/"sample.bin"
        content = random.Random(57404).randbytes(227 * root_chunks)
        source.write_bytes(content)
        try:
            t0 = time.monotonic()
            tx.start_send(source)
            tx_record = _wait_until(lambda: (result if (result:=tx.display_snapshot()) and result["state"] in {"completed","failed"} else None), timeout=12)
            rx_record = rx.display_snapshot()
            frames = [(decode_message(raw), len(raw)) for raw in left.sent + right.sent]
            children = {}
            for msg, size in frames:
                if isinstance(msg, MetaMessage) and msg.depth:
                    children[msg.transfer_id] = {"depth":msg.depth, "list_bytes":msg.original_size, "wire_bytes":msg.wire_size}
            for child, entry in children.items():
                frames_for_child = [(m,n) for m,n in frames if m.transfer_id==child]
                entry["messages"] = dict(Counter(type(m).__name__ for m,n in frames_for_child))
                entry["ft1_bytes"] = sum(n for m,n in frames_for_child)
            assert tx_record is not None
            success = tx_record["state"] == "completed"
            if success:
                assert Path(rx_record["final_path"]).read_bytes() == content
            if corrupt:
                assert not success and not children
            else:
                assert success and children
            print(json.dumps({"case":label,"state":tx_record["state"],"failure":tx_record.get("failure"),
                "seconds":round(time.monotonic()-t0,3),"children":list(children.values()),
                "root_end_count":sum(isinstance(m,EndMessage) and m.transfer_id==0x1234 for m,n in frames)}))
        finally:
            tx.close()
            rx.close()

for count in (1,28,29):
    try:
        msg = MissingMessage(0x1234, tuple(MissingRange(i*3,1) for i in range(count)))
        print(json.dumps({"compact_ranges":count,"bytes":len(encode_missing(msg,243))}))
    except FileProtocolError as exc:
        print(json.dumps({"compact_ranges":count,"error":str(exc)}))
run("one", [3])
run("one_range_29", list(range(3,32)))
run("28_ranges", list(range(0,84,3)))
run("29_ranges", list(range(0,87,3)))
run("80_ranges", sorted(random.Random(28).sample(range(0,320,2),80)), root_chunks=320)
run("lost_child_data", sorted(random.Random(28).sample(range(0,840,2),240)), root_chunks=840, child_drop=0)
run("lost_child_meta", [3], drop_meta=True)
run("same_length_corruption", [], corrupt=True)
