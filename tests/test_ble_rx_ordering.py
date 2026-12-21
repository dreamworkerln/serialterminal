import queue
import threading

from serialterminal.transports.base import ReceivedChunk
from serialterminal.transports.ble_nus import BleNusTransport


def _bare_transport():
    transport = object.__new__(BleNusTransport)
    transport._rx_queue = queue.Queue()
    transport._rx_pending = None
    transport._state_lock = threading.Lock()
    transport._active_generation = 1
    transport.read_timeout = 0.01
    transport._connected = threading.Event()
    transport._connected.set()
    transport._default_stream = "main"
    transport.target_name = "ordering-test"
    return transport


def test_split_tail_stays_before_later_notification():
    transport = _bare_transport()
    transport._queue_notify(1, "primary", bytearray(b"abcdef"))
    transport._queue_notify(1, "secondary", bytearray(b"XYZ"))

    first = transport.read_chunk(4)
    second = transport.read_chunk(4)
    third = transport.read_chunk(4)

    assert (first.stream, first.data) == ("primary", b"abcd")
    assert (second.stream, second.data) == ("primary", b"ef")
    assert (third.stream, third.data) == ("secondary", b"XYZ")


def test_oversized_notification_keeps_order_across_more_than_two_fragments():
    transport = _bare_transport()
    transport._queue_notify(1, "chat", bytearray(b"ABCDEFGHIJ"))
    transport._queue_notify(1, "telemetry", bytearray(b"later"))

    chunks = [transport.read_chunk(3) for _ in range(5)]

    assert [(chunk.stream, chunk.data) for chunk in chunks] == [
        ("chat", b"ABC"),
        ("chat", b"DEF"),
        ("chat", b"GHI"),
        ("chat", b"J"),
        ("telemetry", b"lat"),
    ]
    assert transport.read_chunk(3) == ReceivedChunk("telemetry", b"er")


def test_old_notification_tail_and_backlog_are_discarded_after_reconnect():
    transport = _bare_transport()
    transport._queue_notify(1, "chat", bytearray(b"old-tail"))
    transport._queue_notify(1, "chat", bytearray(b"old-backlog"))
    assert transport.read_chunk(4).data == b"old-"

    # Reconnect keeps the same transport instance.
    transport._active_generation = 2
    transport._queue_notify(1, "chat", bytearray(b"late"))
    transport._queue_notify(2, "chat", bytearray(b"fresh"))

    assert transport.read_chunk().data == b"fresh"
    assert transport.read_chunk().data == b""
