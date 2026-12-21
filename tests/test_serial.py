import errno
import threading
import time
import termios

import pytest

from serial import SerialException

from serialterminal.transports import serial as serial_transport
from serialterminal.transports.serial import SerialDeviceIdentity, SerialTransport


class PortInfo:
    def __init__(
        self,
        device,
        *,
        description="n/a",
        hwid="n/a",
        vid=None,
        pid=None,
        serial_number=None,
        location=None,
    ):
        self.device = device
        self.description = description
        self.hwid = hwid
        self.vid = vid
        self.pid = pid
        self.serial_number = serial_number
        self.location = location


class BlockingSerial:
    def __init__(self):
        self.is_open = True
        self.started = threading.Event()
        self.release = threading.Event()
        self.closed = threading.Event()
        self.drained = threading.Event()

    def read(self, size):
        self.started.set()
        assert self.release.wait(timeout=1.0)
        assert not self.closed.is_set()
        return b"ok"[:size]

    def write(self, data):
        self.started.set()
        assert self.release.wait(timeout=1.0)
        assert not self.closed.is_set()
        return len(data)

    @property
    def out_waiting(self):
        assert not self.closed.is_set()
        self.drained.set()
        return 0

    def close(self):
        self.is_open = False
        self.closed.set()


class FullDuplexSerial:
    def __init__(self):
        self.is_open = True
        self.read_started = threading.Event()
        self.release_read = threading.Event()
        self.write_finished = threading.Event()
        self.closed = threading.Event()

    def read(self, size):
        self.read_started.set()
        assert self.release_read.wait(timeout=1.0)
        assert not self.closed.is_set()
        return b"rx"[:size]

    def write(self, data):
        assert not self.closed.is_set()
        self.write_finished.set()
        return len(data)

    @property
    def out_waiting(self):
        assert not self.closed.is_set()
        return 0

    def close(self):
        self.is_open = False
        self.closed.set()


def _install_fake_serial(transport, fake_serial):
    with transport._lock:
        transport._serial = fake_serial


def _disconnect_in_thread(transport):
    done = threading.Event()

    def run():
        transport.disconnect()
        done.set()

    thread = threading.Thread(target=run)
    thread.start()
    return thread, done


def test_serial_discovery_hides_empty_ttys_but_keeps_identified_uart(monkeypatch):
    monkeypatch.setattr(
        serial_transport.list_ports,
        "comports",
        lambda: [
            PortInfo("/dev/ttyS0"),
            PortInfo("/dev/ttyS31"),
            PortInfo(
                "/dev/ttyS5",
                description="16550A UART",
                hwid="PNP0501",
            ),
            PortInfo("/dev/ttyUSB0"),
            PortInfo("/dev/ttyACM0"),
            PortInfo(
                "/dev/cu.usbmodem-test",
                hwid="USB VID:PID=303A:1001",
                vid=0x303A,
                pid=0x1001,
            ),
        ],
    )
    monkeypatch.setattr(serial_transport.glob, "glob", lambda pattern: [])

    found = serial_transport.discover_serial_devices()
    by_path = {device.path: device for device in found}

    assert "/dev/ttyS0" not in by_path
    assert "/dev/ttyS31" not in by_path
    assert "/dev/ttyS5" in by_path
    assert by_path["/dev/ttyS5"].is_usb is False
    assert "/dev/ttyUSB0" in by_path
    assert by_path["/dev/ttyUSB0"].is_usb is True
    assert "/dev/ttyACM0" in by_path
    assert by_path["/dev/ttyACM0"].is_usb is True
    assert "/dev/cu.usbmodem-test" in by_path
    assert by_path["/dev/cu.usbmodem-test"].is_usb is True


def test_serial_discovery_prefers_by_id_and_deduplicates_alias(monkeypatch):
    alias = "/dev/serial/by-id/usb-controller"
    device = "/dev/ttyUSB0"
    monkeypatch.setattr(
        serial_transport.list_ports,
        "comports",
        lambda: [
            PortInfo(
                device,
                description="USB Controller",
                vid=0x1A86,
                pid=0x55D3,
                serial_number="ABC",
            )
        ],
    )

    def fake_glob(pattern):
        if pattern == "/dev/serial/by-id/*":
            return [alias]
        if pattern == "/dev/ttyUSB*":
            return [device]
        return []

    monkeypatch.setattr(serial_transport.glob, "glob", fake_glob)
    monkeypatch.setattr(
        serial_transport.os.path,
        "realpath",
        lambda path: device if path in {alias, device} else path,
    )

    found = serial_transport.discover_serial_devices()

    assert len(found) == 1
    assert found[0].path == alias
    assert found[0].key == f"serial-by-id:{alias}"
    assert found[0].serial_number == "ABC"


def test_sticky_serial_identity_does_not_fall_back(monkeypatch):
    selected = SerialDeviceIdentity(
        key="serial-usb:303a:1001:ABC",
        path="/dev/ttyACM0",
        description="ESP32-S3",
        vid=0x303A,
        pid=0x1001,
        serial_number="ABC",
    )
    other = SerialDeviceIdentity(
        key="serial-usb:303a:1001:XYZ",
        path="/dev/ttyACM1",
        description="ESP32-S3",
        vid=0x303A,
        pid=0x1001,
        serial_number="XYZ",
    )

    transport = SerialTransport(identity=selected)

    monkeypatch.setattr(serial_transport, "discover_serial_devices", lambda: [other])
    assert transport._choose_device() is None

    selected_after_reboot = SerialDeviceIdentity(
        key=selected.key,
        path="/dev/ttyACM7",
        description="ESP32-S3",
        vid=0x303A,
        pid=0x1001,
        serial_number="ABC",
    )
    monkeypatch.setattr(
        serial_transport,
        "discover_serial_devices",
        lambda: [other, selected_after_reboot],
    )
    assert transport._choose_device() == "/dev/ttyACM7"


def test_serial_read_does_not_block_concurrent_write():
    transport = SerialTransport(device="/dev/fake")
    fake = FullDuplexSerial()
    _install_fake_serial(transport, fake)
    result = {}

    reader = threading.Thread(
        target=lambda: result.setdefault("data", transport.read(2))
    )
    reader.start()
    assert fake.read_started.wait(timeout=1.0)

    writer = threading.Thread(target=lambda: transport.write(b"hello"))
    writer.start()

    # TX must finish while RX is still intentionally blocked. The old shared
    # transport mutex failed exactly here and imposed up to the RX timeout on TX.
    assert fake.write_finished.wait(timeout=0.1)
    assert reader.is_alive()

    writer.join(timeout=1.0)
    assert not writer.is_alive()

    fake.release_read.set()
    reader.join(timeout=1.0)
    assert not reader.is_alive()
    assert result["data"] == b"rx"


def test_disconnect_waits_for_active_serial_read():
    transport = SerialTransport(device="/dev/fake")
    fake = BlockingSerial()
    _install_fake_serial(transport, fake)
    result = {}

    reader = threading.Thread(
        target=lambda: result.setdefault("data", transport.read(2))
    )
    reader.start()
    assert fake.started.wait(timeout=1.0)

    disconnector, disconnect_done = _disconnect_in_thread(transport)
    assert not disconnect_done.wait(timeout=0.05)
    assert not fake.closed.is_set()

    fake.release.set()
    reader.join(timeout=1.0)
    disconnector.join(timeout=1.0)

    assert result["data"] == b"ok"
    assert disconnect_done.is_set()
    assert fake.closed.is_set()
    assert not transport.is_connected


def test_disconnect_waits_for_active_serial_write_and_drain():
    transport = SerialTransport(device="/dev/fake")
    fake = BlockingSerial()
    _install_fake_serial(transport, fake)

    writer = threading.Thread(target=lambda: transport.write(b"hello"))
    writer.start()
    assert fake.started.wait(timeout=1.0)

    disconnector, disconnect_done = _disconnect_in_thread(transport)
    assert not disconnect_done.wait(timeout=0.05)
    assert not fake.closed.is_set()

    fake.release.set()
    writer.join(timeout=1.0)
    disconnector.join(timeout=1.0)

    assert fake.drained.is_set()
    assert disconnect_done.is_set()
    assert fake.closed.is_set()
    assert not transport.is_connected



class TimeoutBufferedSerial:
    def __init__(self, timeout=0.20):
        self.is_open = True
        self.timeout = timeout
        self._condition = threading.Condition()
        self._buffer = bytearray()
        self.read_sizes = []
        self.closed = threading.Event()
        self.cancelled = False

    @property
    def in_waiting(self):
        with self._condition:
            return len(self._buffer)

    def feed(self, data):
        with self._condition:
            self._buffer.extend(data)
            self._condition.notify_all()

    def read(self, size):
        self.read_sizes.append(size)
        deadline = time.monotonic() + self.timeout
        with self._condition:
            while not self._buffer and not self.cancelled:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return b""
                self._condition.wait(timeout=remaining)
            if self.cancelled:
                self.cancelled = False
                return b""

            # Имитация pyserial read(N): после первого байта ждёт заполнения N
            # либо timeout. Именно это делало read(512) 200-ms batcher'ом.
            while len(self._buffer) < size:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self._condition.wait(timeout=remaining)

            count = min(size, len(self._buffer))
            result = bytes(self._buffer[:count])
            del self._buffer[:count]
            return result

    def cancel_read(self):
        with self._condition:
            self.cancelled = True
            self._condition.notify_all()

    def close(self):
        self.is_open = False
        self.closed.set()


def test_serial_short_burst_returns_without_waiting_for_large_read_timeout():
    transport = SerialTransport(device="/dev/fake")
    fake = TimeoutBufferedSerial(timeout=0.20)
    _install_fake_serial(transport, fake)
    result = {}
    finished = threading.Event()

    def read_once():
        result["data"] = transport.read(512)
        finished.set()

    reader = threading.Thread(target=read_once)
    reader.start()

    # Idle RX remains blocked rather than polling.
    time.sleep(0.03)
    assert not finished.is_set()

    started = time.monotonic()
    fake.feed(b"OK\n")
    assert finished.wait(timeout=0.10)
    elapsed = time.monotonic() - started

    reader.join(timeout=1.0)
    assert result["data"] == b"OK\n"
    assert elapsed < 0.10
    assert fake.read_sizes[0] == 1
    assert 512 not in fake.read_sizes


def test_serial_low_latency_read_drains_immediately_available_bytes():
    transport = SerialTransport(device="/dev/fake")
    fake = TimeoutBufferedSerial(timeout=0.20)
    fake.feed(b"abcdef")
    _install_fake_serial(transport, fake)

    assert transport.read(4) == b"abcd"
    assert fake.read_sizes == [4]
    assert fake.in_waiting == 2


def test_serial_idle_low_latency_read_is_cancelled_by_disconnect():
    transport = SerialTransport(device="/dev/fake")
    fake = TimeoutBufferedSerial(timeout=1.0)
    _install_fake_serial(transport, fake)
    result = {}

    reader = threading.Thread(
        target=lambda: result.setdefault("data", transport.read(512))
    )
    reader.start()
    time.sleep(0.03)
    assert reader.is_alive()

    disconnector, disconnect_done = _disconnect_in_thread(transport)
    assert disconnect_done.wait(timeout=0.20)
    reader.join(timeout=1.0)
    disconnector.join(timeout=1.0)

    assert result["data"] == b""
    assert fake.closed.is_set()
    assert not transport.is_connected


class FakeConnectSerial:
    def __init__(self, *, open_error=None):
        self.is_open = False
        self.open_error = open_error
        self.exclusive = None
        self.dtr = None
        self.rts = None
        self.closed = False

    def open(self):
        if self.open_error is not None:
            raise self.open_error
        assert self.exclusive is True
        self.is_open = True

    def close(self):
        self.is_open = False
        self.closed = True


def test_serial_connect_requests_exclusive_posix_ownership(monkeypatch):
    fake = FakeConnectSerial()
    transport = SerialTransport(device="/dev/fake")
    monkeypatch.setattr(transport, "_choose_device", lambda: "/dev/fake")
    monkeypatch.setattr(transport, "_disable_hupcl", lambda _ser: None)
    monkeypatch.setattr(serial_transport.serial, "Serial", lambda: fake)

    assert transport.connect() is True
    assert fake.exclusive is True
    assert transport.connect_error is None

    transport.disconnect()
    assert fake.closed is True


def test_serial_connect_reports_exclusive_port_busy(monkeypatch):
    error = SerialException(
        errno.EAGAIN,
        "Could not exclusively lock port /dev/fake: "
        "Resource temporarily unavailable",
    )
    fake = FakeConnectSerial(open_error=error)
    transport = SerialTransport(device="/dev/fake")
    monkeypatch.setattr(transport, "_choose_device", lambda: "/dev/fake")
    monkeypatch.setattr(transport, "_disable_hupcl", lambda _ser: None)
    monkeypatch.setattr(serial_transport.serial, "Serial", lambda: fake)

    assert transport.connect() is False
    assert transport.connect_error == "serial device busy: /dev/fake"


class WriteOutcomeSerial:
    is_open = True

    def __init__(self, result, *, write_error=None, drain_error=None):
        self.result = result
        self.write_error = write_error
        self.drain_error = drain_error
        self.drain_checks = 0

    def write(self, data):
        if self.write_error is not None:
            raise self.write_error
        return self.result

    @property
    def out_waiting(self):
        self.drain_checks += 1
        if self.drain_error is not None:
            raise self.drain_error
        return 0


@pytest.mark.parametrize("result", [1, 3, None, True, False])
def test_serial_short_or_invalid_write_is_unknown(result):
    from serialterminal.transports.base import TransportWriteOutcomeUnknown
    transport = SerialTransport(device="/dev/fake")
    backend = WriteOutcomeSerial(result)
    _install_fake_serial(transport, backend)
    with pytest.raises(TransportWriteOutcomeUnknown):
        transport.write(b"ab")
    assert backend.drain_checks == 0
    assert transport._active_writes == 0


@pytest.mark.parametrize("error", [OSError("write"), termios.error(5, "write"), RuntimeError("backend")])
def test_serial_backend_write_exception_is_unknown(error):
    from serialterminal.transports.base import TransportWriteOutcomeUnknown
    transport = SerialTransport(device="/dev/fake")
    backend = WriteOutcomeSerial(2, write_error=error)
    _install_fake_serial(transport, backend)
    with pytest.raises(TransportWriteOutcomeUnknown):
        transport.write(b"ab")
    assert transport._active_writes == 0


def test_serial_drain_error_after_complete_write_is_unknown():
    from serialterminal.transports.base import TransportWriteOutcomeUnknown
    transport = SerialTransport(device="/dev/fake")
    backend = WriteOutcomeSerial(2, drain_error=termios.error(5, "flush"))
    _install_fake_serial(transport, backend)
    with pytest.raises(TransportWriteOutcomeUnknown):
        transport.write(b"ab")
    assert backend.drain_checks == 1


def test_serial_zero_write_is_definitely_not_written():
    from serialterminal.transports.base import TransportError, TransportWriteOutcomeUnknown
    transport = SerialTransport(device="/dev/fake")
    backend = WriteOutcomeSerial(0)
    _install_fake_serial(transport, backend)
    with pytest.raises(TransportError) as caught:
        transport.write(b"ab")
    assert not isinstance(caught.value, TransportWriteOutcomeUnknown)
    assert backend.drain_checks == 0



def test_serial_pending_output_is_interrupted_by_disconnect():
    from serialterminal.transports.base import TransportWriteOutcomeUnknown

    class PendingOutput(WriteOutcomeSerial):
        started = threading.Event()
        closed = threading.Event()

        @property
        def out_waiting(self):
            self.started.set()
            return 2

        def close(self):
            self.closed.set()

    transport = SerialTransport(device="/dev/fake")
    backend = PendingOutput(2)
    _install_fake_serial(transport, backend)
    outcomes = []

    def write():
        try:
            transport.write(b"ab")
        except TransportWriteOutcomeUnknown as exc:
            outcomes.append(str(exc))

    writer = threading.Thread(target=write)
    writer.start()
    assert backend.started.wait(1.0)
    transport.disconnect()
    writer.join(1.0)

    assert outcomes == ["serial closed with pending output"]
    assert backend.closed.is_set()
