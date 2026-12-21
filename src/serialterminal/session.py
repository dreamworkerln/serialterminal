from __future__ import annotations

import codecs
import json
from collections import deque
from dataclasses import dataclass, field
import queue
import threading
import time
from typing import Any, Callable, Iterable

from .settings import DEFAULTS
from .timing import TimingSink
from .transports.base import (
    ReceivedChunk,
    Transport,
    TransportError,
    TransportWriteOutcomeUnknown,
)


ConnectPreamble = Callable[[Transport], bytes | None]
EventNotifier = Callable[[], None]
LineNotifier = Callable[["SessionLine"], None]


def encode_line(line: str, line_ending: str = "\n") -> bytes:
    return (line + line_ending).encode("utf-8")


class SessionClosedError(RuntimeError):
    """Raised when new work is submitted to a stopped managed session."""


class SessionTxFenceTimeout(RuntimeError):
    """Raised when accepted TX cannot reach a terminal transport outcome in time."""


class SessionTxOutcomeUnknown(RuntimeError):
    """Raised when pre-fence TX may already have produced an ambiguous side effect."""

    def __init__(self, tx_id: int):
        super().__init__(f"tx outcome is unknown for pre-sweep tx_id={tx_id}")
        self.tx_id = tx_id


class SessionCursorExpired(RuntimeError):
    """Raised when an event cursor points before the retained event window."""

    def __init__(self, requested_seq: int, oldest_seq: int):
        super().__init__(
            f"event cursor {requested_seq} expired; oldest available seq is {oldest_seq}"
        )
        self.requested_seq = requested_seq
        self.oldest_seq = oldest_seq


@dataclass(frozen=True)
class SessionEvent:
    seq: int
    kind: str
    timestamp: float
    state: str | None = None
    stream: str | None = None
    data: bytes | None = None
    text: str | None = None
    tx_id: int | None = None
    tx_state: str | None = None
    error: str | None = None
    device_key: str | None = None
    description: str | None = None


@dataclass(frozen=True)
class SessionLine:
    stream: str
    seq_first: int
    seq_last: int
    text: str
    timestamp: float


@dataclass
class _LineState:
    parts: list[str] = field(default_factory=list)
    seq_first: int | None = None
    seq_last: int | None = None


class _QueuedLine(str):
    """Queue item that preserves string compatibility for existing callers/tests."""

    def __new__(
        cls,
        text: str,
        *,
        tx_id: int,
        data: bytes,
    ) -> _QueuedLine:
        value = str.__new__(cls, text)
        value.tx_id = tx_id
        value.data = data
        return value


class _QueuedBytes(bytes):
    def __new__(cls, data: bytes, *, tx_id: int) -> _QueuedBytes:
        value = bytes.__new__(cls, data)
        value.tx_id = tx_id
        value.data = bytes(data)
        return value


QueuedTx = _QueuedLine | _QueuedBytes


class ManagedSession:
    """Headless reconnecting session shared by human and machine frontends."""

    _LINE_BOUNDARY_STATES = frozenset(
        {"reconnecting", "connected", "disconnected", "closed"}
    )

    def __init__(
        self,
        transport: Transport,
        *,
        line_ending: str = "\n",
        reconnect_delay: float = DEFAULTS.session.reconnect_delay,
        connect_preamble: ConnectPreamble | None = None,
        event_limit: int = 4096,
        event_notifier: EventNotifier | None = None,
        line_notifier: LineNotifier | None = None,
        timing_sink: TimingSink | None = None,
    ):
        if event_limit <= 0:
            raise ValueError("event_limit must be positive")

        self.transport = transport
        self._timing_sink = timing_sink
        transport.set_timing_sink(timing_sink)
        self.line_ending = line_ending
        self.reconnect_delay = reconnect_delay
        self.connect_preamble = connect_preamble
        self.event_notifier = event_notifier
        self.line_notifier = line_notifier

        self.stop_event = threading.Event()
        self.connected_event = threading.Event()
        self.connection_paused = threading.Event()
        self.transport_lock = threading.Lock()
        self._connection_lock = threading.Lock()
        self.outgoing: queue.Queue[QueuedTx] = queue.Queue()

        self._event_limit = event_limit
        self._events: deque[SessionEvent] = deque(maxlen=event_limit)
        self._lines: deque[SessionLine] = deque()
        self._line_states: dict[str, _LineState] = {}
        self._event_condition = threading.Condition()
        self._next_event_seq = 1
        self._next_tx_id = 1
        self._tx_condition = threading.Condition()
        self._pending_tx_ids: set[int] = set()
        self._writing_tx_ids: set[int] = set()
        self._tx_items: dict[int, QueuedTx] = {}
        self._last_unknown_tx_id: int | None = None
        self._tx_outcomes: dict[int, str] = {}
        self._tx_outcome_order: deque[int] = deque()
        self._connection_generation = 0
        self._last_connect_error: str | None = None
        self._event_decode_lock = threading.Lock()
        self._event_decoders: dict[str, codecs.IncrementalDecoder] = {}

        self._thread_lock = threading.Lock()
        self._rx_thread: threading.Thread | None = None
        self._tx_thread: threading.Thread | None = None

    def _current_transport(self) -> Transport:
        with self.transport_lock:
            return self.transport

    def _record_timing(self, event: str, **fields: Any) -> None:
        sink = self._timing_sink
        if sink is None:
            return
        try:
            sink(event, **fields)
        except Exception:
            # Timing-инструментация не должна менять корректность session path.
            pass

    def _next_tx(self) -> int:
        with self._tx_condition:
            if self.stop_event.is_set():
                raise SessionClosedError("managed session is stopped")
            tx_id = self._next_tx_id
            self._next_tx_id += 1
            self._pending_tx_ids.add(tx_id)
            return tx_id

    def capture_tx_fence(self) -> int:
        """Return the last TX accepted before a caller-established ownership boundary."""
        with self._tx_condition:
            return self._next_tx_id - 1

    def _settle_tx(self, tx_id: int, state: str) -> bool:
        with self._tx_condition:
            if tx_id not in self._pending_tx_ids:
                return False
            self._pending_tx_ids.remove(tx_id)
            self._writing_tx_ids.discard(tx_id)
            self._tx_items.pop(tx_id, None)
            if tx_id not in self._tx_outcomes:
                self._tx_outcome_order.append(tx_id)
            self._tx_outcomes[tx_id] = state
            while len(self._tx_outcome_order) > self._event_limit:
                expired = self._tx_outcome_order.popleft()
                self._tx_outcomes.pop(expired, None)
            if state == "unknown":
                self._last_unknown_tx_id = tx_id
            self._tx_condition.notify_all()
            return True

    def cancel_tx(self, tx_id: int) -> bool:
        """Cancel one accepted TX only while no backend write is in flight."""
        with self._tx_condition:
            if tx_id in self._writing_tx_ids or tx_id not in self._pending_tx_ids:
                return False
            item = self._tx_items[tx_id]
            self._settle_tx(tx_id, "cancelled")
            self._record_event(
                "tx", _notify=False, tx_id=tx_id, tx_state="cancelled", data=item.data
            )
        self._notify_event_notifier()
        return True

    def wait_tx_drain(self, tx_ids: Iterable[int], timeout: float) -> dict[int, str]:
        """Wait for the caller's own TX outcomes without fencing unrelated work."""
        if timeout < 0:
            raise ValueError("timeout must be non-negative")
        deadline = time.monotonic() + timeout
        result = {}
        for tx_id in dict.fromkeys(tx_ids):
            state = self.wait_tx_outcome(tx_id, max(0.0, deadline - time.monotonic()))
            if state is None:
                raise SessionTxFenceTimeout(f"owned TX drain timed out at tx_id={tx_id}")
            result[tx_id] = state
        return result

    def _abort_pending_tx(self) -> None:
        settled = []
        with self._tx_condition:
            for tx_id, item in list(self._tx_items.items()):
                # Остановка worker не отменяет уже начатый backend side effect.
                state = "unknown" if tx_id in self._writing_tx_ids else "cancelled"
                if self._settle_tx(tx_id, state):
                    settled.append((tx_id, item, state))
        for tx_id, item, state in settled:
            self._record_event("tx", tx_id=tx_id, tx_state=state, data=item.data)
        while True:
            try:
                self.outgoing.get_nowait()
            except queue.Empty:
                break
            self.outgoing.task_done()

    def _run_worker(self, target: Callable[[], None], worker: str) -> None:
        try:
            target()
            if not self.stop_event.is_set():
                raise RuntimeError(f"{worker} worker exited unexpectedly")
        except Exception as exc:
            from .application_log import report_exception
            report_exception(exc, f"session worker:{worker}")
            self._record_event("error", state="worker-failed", error=f"{worker}: {exc}")
            self.stop_event.set()
            self.connected_event.clear()
            self._abort_pending_tx()

    def wait_tx_outcome(self, tx_id: int, timeout: float) -> str | None:
        """Wait for one accepted TX to reach written/unknown transport outcome."""
        if isinstance(tx_id, bool) or not isinstance(tx_id, int) or tx_id <= 0:
            raise ValueError("tx_id must be a positive integer")
        if timeout < 0:
            raise ValueError("timeout must be non-negative")
        deadline = time.monotonic() + timeout
        with self._tx_condition:
            if tx_id >= self._next_tx_id:
                raise ValueError(f"unknown tx_id: {tx_id}")
            while tx_id in self._pending_tx_ids:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                self._tx_condition.wait(timeout=remaining)
            return self._tx_outcomes.get(tx_id, "expired")

    def wait_tx_fence(self, fence_tx_id: int, timeout: float) -> None:
        """Wait until every accepted TX through fence_tx_id has a known terminal outcome."""
        if fence_tx_id < 0:
            raise ValueError("fence_tx_id must be non-negative")
        if timeout < 0:
            raise ValueError("timeout must be non-negative")
        deadline = time.monotonic() + timeout
        with self._tx_condition:
            while any(tx_id <= fence_tx_id for tx_id in self._pending_tx_ids):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise SessionTxFenceTimeout(
                        f"pre-sweep TX fence timed out at tx_id={fence_tx_id}"
                    )
                self._tx_condition.wait(timeout=remaining)
            if (
                self._last_unknown_tx_id is not None
                and self._last_unknown_tx_id <= fence_tx_id
            ):
                raise SessionTxOutcomeUnknown(self._last_unknown_tx_id)

    def _validate_cursor_locked(self, after_seq: int) -> None:
        if after_seq < 0:
            raise ValueError("after_seq must be non-negative")
        if self._events:
            oldest_seq = self._events[0].seq
            if after_seq < oldest_seq - 1:
                raise SessionCursorExpired(after_seq, oldest_seq)

    def _prune_lines_locked(self) -> None:
        if not self._events:
            return
        oldest_seq = self._events[0].seq
        while self._lines and self._lines[0].seq_last < oldest_seq:
            self._lines.popleft()

    def _reset_line_states_locked(self) -> None:
        # Незавершённый текст остаётся доступен в raw SessionEvent records, но его
        # нельзя склеивать через границу lifecycle нового transport connection.
        self._line_states.clear()

    def _assemble_rx_lines_locked(self, event: SessionEvent) -> list[SessionLine]:
        stream = event.stream
        text = event.text
        if stream is None or text is None:
            return []

        state = self._line_states.setdefault(stream, _LineState())
        # Даже если incremental decoder пока не выдал символ (например, первая
        # половина UTF-8 code point), raw RX event уже относится к будущей строке.
        if event.data is not None and state.seq_first is None:
            state.seq_first = event.seq
            state.seq_last = event.seq

        completed: list[SessionLine] = []
        for character in text:
            if state.seq_first is None:
                state.seq_first = event.seq
            state.seq_last = event.seq

            if character != "\n":
                state.parts.append(character)
                continue

            line_text = "".join(state.parts)
            if line_text.endswith("\r"):
                line_text = line_text[:-1]
            line = SessionLine(
                stream=stream,
                seq_first=state.seq_first,
                seq_last=event.seq,
                text=line_text,
                timestamp=event.timestamp,
            )
            self._lines.append(line)
            completed.append(line)
            state.parts.clear()
            state.seq_first = None
            state.seq_last = None

        if state.seq_first is not None and event.data is not None:
            state.seq_last = event.seq
        return completed

    def _record_event(self, kind: str, *, _notify: bool = True, **fields) -> SessionEvent:
        completed_lines: list[SessionLine] = []
        with self._event_condition:
            if (
                kind == "state"
                and fields.get("state") in self._LINE_BOUNDARY_STATES
            ):
                self._reset_line_states_locked()
                self._connection_generation += 1

            event = SessionEvent(
                seq=self._next_event_seq,
                kind=kind,
                timestamp=time.time(),
                **fields,
            )
            self._next_event_seq += 1
            self._events.append(event)
            if kind == "rx":
                # Logical line фиксируется под тем же lock до внешнего wakeup, поэтому
                # observe не увидит terminating raw event без уже готовой line.
                completed_lines = self._assemble_rx_lines_locked(event)
            self._prune_lines_locked()
            self._event_condition.notify_all()

        timing_fields: dict[str, Any] = {"session_event_seq": event.seq}
        for name in ("state", "stream", "tx_id", "tx_state", "error", "device_key"):
            value = getattr(event, name)
            if value is not None:
                timing_fields[name] = value
        if event.data is not None:
            timing_fields["bytes"] = len(event.data)
        self._record_timing(f"session_{kind}", **timing_fields)

        line_notifier = self.line_notifier
        if _notify and line_notifier is not None:
            for line in completed_lines:
                try:
                    line_notifier(line)
                except Exception as exc:
                    self._record_event(
                        "error", _notify=False, state="notifier-failed", error=str(exc)
                    )

        if _notify:
            # Внешний wakeup вызывается только после освобождения session condition:
            # manager-level observer может держать свой condition и читать event ring
            # без обратного порядка блокировок и без второго буфера событий.
            self._notify_event_notifier()
        return event

    def _notify_event_notifier(self) -> None:
        notifier = self.event_notifier
        if notifier is not None:
            try:
                notifier()
            except Exception as exc:
                self._record_event(
                    "error", _notify=False, state="notifier-failed", error=str(exc)
                )

    def _decode_event_text(self, stream: str, data: bytes) -> str:
        if not data:
            return ""
        with self._event_decode_lock:
            decoder = self._event_decoders.get(stream)
            if decoder is None:
                decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
                self._event_decoders[stream] = decoder
            return decoder.decode(data, final=False)

    def _reset_event_decoders(self) -> None:
        with self._event_decode_lock:
            self._event_decoders.clear()

    def latest_event_seq(self) -> int:
        with self._event_condition:
            return self._next_event_seq - 1

    def connection_generation(self) -> int:
        """Return a generation changed by transport lifecycle boundaries."""
        with self._event_condition:
            return self._connection_generation

    def events_after(
        self,
        after_seq: int = 0,
        *,
        timeout: float = 0.0,
        streams: Iterable[str] | None = None,
        kinds: Iterable[str] | None = None,
    ) -> list[SessionEvent]:
        """Return retained events after a cursor, optionally waiting for a match."""
        if timeout < 0:
            raise ValueError("timeout must be non-negative")

        stream_filter = set(streams) if streams is not None else None
        kind_filter = set(kinds) if kinds is not None else None
        deadline = time.monotonic() + timeout

        with self._event_condition:
            while True:
                self._validate_cursor_locked(after_seq)
                result = [
                    event
                    for event in self._events
                    if event.seq > after_seq
                    and (kind_filter is None or event.kind in kind_filter)
                    and (stream_filter is None or event.stream in stream_filter)
                ]
                if result or timeout == 0:
                    return result

                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return []
                self._event_condition.wait(timeout=remaining)

    def lines_after(self, after_seq: int = 0) -> list[SessionLine]:
        """Return completed LF-terminated lines whose terminating event is newer."""
        with self._event_condition:
            self._validate_cursor_locked(after_seq)
            self._prune_lines_locked()
            return [line for line in self._lines if line.seq_last > after_seq]

    def observation_after(
        self,
        after_seq: int,
    ) -> tuple[list[SessionEvent], list[SessionLine]]:
        """Return one cursor-consistent raw-event and logical-line snapshot."""
        with self._event_condition:
            self._validate_cursor_locked(after_seq)
            self._prune_lines_locked()
            events = [event for event in self._events if event.seq > after_seq]
            lines = [line for line in self._lines if line.seq_last > after_seq]
            return events, lines

    def wait_connected(self, timeout: float | None = None) -> bool:
        return self.connected_event.wait(timeout=timeout)

    def queue_line(self, line: str, *, line_ending: str | None = None) -> int:
        if self.stop_event.is_set():
            raise SessionClosedError("managed session is stopped")
        ending = self.line_ending if line_ending is None else line_ending
        data = encode_line(line, ending)
        # Резервируем accepted TX id только после локальной подготовки payload:
        # ошибка кодирования не должна создавать phantom pending TX для fence.
        with self._tx_condition:
            tx_id = self._next_tx()
            item = _QueuedLine(line, tx_id=tx_id, data=data)
            self._tx_items[tx_id] = item
            self.outgoing.put(item)
            self._record_event(
                "tx",
                _notify=False,
                tx_id=tx_id,
                tx_state="queued",
                data=item.data,
                text=str(item),
                device_key=self._current_transport().device_key,
            )
        self._notify_event_notifier()
        return tx_id

    def queue_bytes(self, data: bytes) -> int:
        if self.stop_event.is_set():
            raise SessionClosedError("managed session is stopped")
        payload = bytes(data)
        with self._tx_condition:
            tx_id = self._next_tx()
            item = _QueuedBytes(payload, tx_id=tx_id)
            self._tx_items[tx_id] = item
            self.outgoing.put(item)
            self._record_event(
                "tx",
                _notify=False,
                tx_id=tx_id,
                tx_state="queued",
                data=item.data,
                device_key=self._current_transport().device_key,
            )
        self._notify_event_notifier()
        return tx_id

    def on_waiting(self) -> None:
        """Frontend hook called once for each disconnected retry interval."""

    def on_connected(self, transport: Transport) -> None:
        """Frontend hook called after transport connect and connect preamble."""

    def on_connect_failed(self, description: str, error: str) -> None:
        """Frontend hook called for a new actionable connect failure."""

    def on_received(self, chunk: ReceivedChunk) -> None:
        """Frontend hook called after an RX event is recorded."""

    def on_disconnected(self, description: str, error: str | None) -> None:
        """Frontend hook called for an unexpected/send-failure disconnect."""

    def on_tx_written(self, item: QueuedTx) -> None:
        """Frontend hook called after one queued item is written to transport."""

    def on_send_failed(self, error: str | None) -> None:
        """Frontend hook called before retrying the same TX item after reconnect."""

    def _connect(self) -> bool:
        with self._connection_lock:
            if self.connected_event.is_set():
                return True
            return self._connect_locked()

    def _connect_locked(self) -> bool:
        if self.connection_paused.is_set() or self.stop_event.is_set():
            return False

        transport = self._current_transport()
        if not transport.connect():
            error = transport.connect_error
            if error is not None and error != self._last_connect_error:
                self._last_connect_error = error
                self._record_event(
                    "error",
                    error=error,
                    state="connect-failed",
                    device_key=transport.device_key,
                    description=transport.description,
                )
                self.on_connect_failed(transport.description, error)
            return False

        self._last_connect_error = None
        if (
            self.connection_paused.is_set()
            or self.stop_event.is_set()
            or transport is not self._current_transport()
        ):
            transport.disconnect()
            return False

        if self.connect_preamble is not None:
            try:
                preamble = self.connect_preamble(transport)
                if preamble:
                    transport.write(preamble)
                    self._record_event(
                        "tx",
                        tx_state="connect-preamble-written",
                        data=preamble,
                        device_key=transport.device_key,
                        description=transport.description,
                    )
            except (TransportError, OSError) as exc:
                transport.disconnect()
                self._record_event(
                    "error",
                    error=str(exc),
                    state="connect-preamble-failed",
                    device_key=transport.device_key,
                    description=transport.description,
                )
                return False

        self._reset_event_decoders()
        self.connected_event.set()
        self._record_event(
            "state",
            state="connected",
            device_key=transport.device_key,
            description=transport.description,
        )
        self.on_connected(transport)
        return True

    def _disconnect(self, error: str | None = None, *, generation: int | None = None) -> None:
        with self._connection_lock:
            if not self.connected_event.is_set() or (
                generation is not None and generation != self.connection_generation()
            ):
                return
            transport = self._current_transport()
            description = transport.description
            self.connected_event.clear()
            transport.disconnect()
            self._reset_event_decoders()
            self._record_event(
                "state",
                state="disconnected",
                error=error,
                device_key=transport.device_key,
                description=description,
            )
            self.on_disconnected(description, error)

    def _io_connection(self) -> tuple[Transport, int] | None:
        with self._connection_lock:
            if not self.connected_event.is_set():
                return None
            return self._current_transport(), self.connection_generation()

    def _receive_chunk(self, transport: Transport, generation: int, chunk: ReceivedChunk) -> None:
        with self._connection_lock:
            if not self.connected_event.is_set() or generation != self.connection_generation():
                return
            self._record_timing(
                "transport_read_chunk",
                stream=chunk.stream,
                bytes=len(chunk.data),
                device_key=transport.device_key,
            )
            text = self._decode_event_text(chunk.stream, chunk.data)
            self._record_event(
                "rx",
                stream=chunk.stream,
                data=chunk.data,
                text=text,
                device_key=transport.device_key,
                description=transport.description,
            )
            self.on_received(chunk)

    def rx_loop(self) -> None:
        waiting_printed = False

        while not self.stop_event.is_set():
            if self.connection_paused.is_set():
                time.sleep(0.05)
                continue

            if not self.connected_event.is_set():
                if not waiting_printed:
                    self._record_event(
                        "state",
                        state="reconnecting",
                        device_key=self._current_transport().device_key,
                        description=self._current_transport().description,
                    )
                    self.on_waiting()
                    waiting_printed = True

                if self._connect():
                    waiting_printed = False
                else:
                    time.sleep(self.reconnect_delay)
                    continue

            connection = self._io_connection()
            if connection is None:
                continue
            transport, generation = connection
            try:
                chunk = transport.read_chunk(512)
                if chunk.data:
                    self._receive_chunk(transport, generation, chunk)
            except (TransportError, OSError) as exc:
                if self.stop_event.is_set():
                    break
                self._disconnect(str(exc), generation=generation)
                time.sleep(0.3)

    def tx_loop(self) -> None:
        """Write queued items in order; retry only failures known safe to repeat."""
        while not self.stop_event.is_set():
            try:
                item = self.outgoing.get(timeout=0.1)
            except queue.Empty:
                continue

            try:
                while not self.stop_event.is_set():
                    with self._tx_condition:
                        if item.tx_id not in self._pending_tx_ids:
                            break
                    if not self.connected_event.wait(timeout=0.1):
                        continue

                    connection = self._io_connection()
                    if connection is None:
                        continue
                    transport, generation = connection
                    try:
                        self._record_timing(
                            "transport_write_start",
                            tx_id=item.tx_id,
                            bytes=len(item.data),
                            device_key=transport.device_key,
                        )
                        with self._tx_condition:
                            if item.tx_id not in self._pending_tx_ids:
                                break
                            self._writing_tx_ids.add(item.tx_id)
                        try:
                            transport.write(item.data)
                        except TransportError:
                            raise
                        except Exception as exc:
                            raise TransportWriteOutcomeUnknown(str(exc)) from exc
                        self._record_timing(
                            "transport_write_done",
                            tx_id=item.tx_id,
                            bytes=len(item.data),
                            device_key=transport.device_key,
                        )
                        if not self._settle_tx(item.tx_id, "written"):
                            break
                        self._record_event(
                            "tx",
                            tx_id=item.tx_id,
                            tx_state="written",
                            data=item.data,
                            text=str(item) if isinstance(item, _QueuedLine) else None,
                            device_key=transport.device_key,
                            description=transport.description,
                        )
                        self.on_tx_written(item)
                        break
                    except TransportWriteOutcomeUnknown as exc:
                        if not self._settle_tx(item.tx_id, "unknown"):
                            break
                        self._record_timing(
                            "transport_write_unknown",
                            tx_id=item.tx_id,
                            bytes=len(item.data),
                            error=str(exc),
                        )
                        self._record_event(
                            "tx",
                            tx_id=item.tx_id,
                            tx_state="unknown",
                            data=item.data,
                            text=str(item) if isinstance(item, _QueuedLine) else None,
                            device_key=transport.device_key,
                            description=transport.description,
                        )
                        self._record_event(
                            "error",
                            error=str(exc),
                            state="send-outcome-unknown",
                            tx_id=item.tx_id,
                            device_key=transport.device_key,
                            description=transport.description,
                        )
                        self._disconnect(str(exc), generation=generation)
                        break
                    except TransportError as exc:
                        with self._tx_condition:
                            self._writing_tx_ids.discard(item.tx_id)
                        self._record_timing(
                            "transport_write_error",
                            tx_id=item.tx_id,
                            bytes=len(item.data),
                            error=str(exc),
                        )
                        self._disconnect(str(exc), generation=generation)
                        self._record_event(
                            "error",
                            error=str(exc),
                            state="send-failed",
                            tx_id=item.tx_id,
                            device_key=self._current_transport().device_key,
                        )
                        self.on_send_failed(str(exc))
                        time.sleep(self.reconnect_delay)
            finally:
                self.outgoing.task_done()

    def start(self) -> None:
        with self._thread_lock:
            if self.stop_event.is_set():
                raise SessionClosedError("managed session cannot be restarted after stop")
            if self._rx_thread is not None and self._rx_thread.is_alive():
                return

            self._rx_thread = threading.Thread(
                target=self._run_worker,
                args=(self.rx_loop, "rx"),
                name=f"serialterminal-rx-{id(self):x}",
                daemon=True,
            )
            self._tx_thread = threading.Thread(
                target=self._run_worker,
                args=(self.tx_loop, "tx"),
                name=f"serialterminal-tx-{id(self):x}",
                daemon=True,
            )
            self._rx_thread.start()
            self._tx_thread.start()

    def stop(self) -> None:
        with self._tx_condition:
            self.stop_event.set()
        self.connection_paused.clear()
        self.connected_event.clear()

        rx = self._rx_thread
        tx = self._tx_thread
        if rx is not None:
            rx.join(timeout=1.0)
        if tx is not None:
            tx.join(timeout=1.0)

        self._abort_pending_tx()
        transport = self._current_transport()
        transport.close()
        report = transport.release_report
        if report is not None:
            self._record_event(
                "state" if report["result"] == "disconnected" else "error",
                state="transport-release", text=json.dumps(report, ensure_ascii=False),
                error=None if report["result"] == "disconnected" else "transport release unconfirmed",
                device_key=transport.device_key, description=transport.description,
            )
        self._reset_event_decoders()
        self._record_event(
            "state",
            state="closed",
            device_key=self._current_transport().device_key,
            description=self._current_transport().description,
        )

    close = stop
