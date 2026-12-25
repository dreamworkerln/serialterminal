from __future__ import annotations

from dataclasses import dataclass
import math
import re
import threading
import time

from ...file_transfer.transport import BinaryUserCancelled, BinaryUserError
from .controller_lifecycle import parse_controller_lifecycle_line


# Размеры RF v6 с TX16, окно SACK и пределы попыток соответствуют Chatter.
FRAME_HEADER_BYTES = 12
SACK_REQUEST_BYTES = 17
SACK_RESPONSE_BYTES = 22
MAX_FRAME_BYTES = 255
MAX_ATTEMPTS = 5
# Доля суммарного ToA запроса и ответа. Нижняя граница покрывает опрос RX и main loop
# обеих нод по конфигурации прошивки.
RESPONSE_MARGIN_PERCENT = 10
MIN_RESPONSE_SERVICE_US = 2 * (1_000 + 1_000)
TX_TIMEOUT_TOA_FACTOR = 1.5
MACHINE_SLOTS = 2
# RADIO_TX_IRQ_POLL_INTERVAL_US + MAIN_LOOP_IDLE_DELAY_MS.
SACK_REPLY_SERVICE_S = 0.002
# Firmware ограничивает OUTPUT_BUSY на двухсекундную запись каждой из
# 16 очередных + максимум 32 кадров одного уже готового батча.
SACK_OUTPUT_WAIT_S = 2.0 * (16 + 32)
# Ожидание своего приоритета, полный рабочий прыжок и окно синхронизации.
HOPS_PER_ATTEMPT = 3
LOCAL_COMMAND_TIMEOUT_S = 5.0


@dataclass(frozen=True)
class RadioTiming:
    sf: int
    bandwidth_hz: int
    coding_rate: int = 5
    preamble: int = 8
    crc: bool = True
    implicit_header: bool = False
    ldro: bool | None = None
    attempts: int = MAX_ATTEMPTS
    hop_dwell_us: int = 0

    def __post_init__(self):
        if not (6 <= self.sf <= 12 and 7800 <= self.bandwidth_hz <= 500000
                and 5 <= self.coding_rate <= 8 and 1 <= self.preamble <= 65535
                and 1 <= self.attempts <= MAX_ATTEMPTS and self.hop_dwell_us >= 0):
            raise ValueError("invalid Chatter PHY/retry configuration")

    def _toa_us(self, frame_bytes: int) -> int:
        if not 0 <= frame_bytes <= MAX_FRAME_BYTES:
            raise ValueError("radio frame outside SX127x capacity")
        symbol_s = (1 << self.sf) / self.bandwidth_hz
        de = self.ldro if self.ldro is not None else symbol_s >= 0.016
        numerator = 8 * frame_bytes - 4 * self.sf + 28 + 16 * self.crc - 20 * self.implicit_header
        payload_symbols = 8 + max(math.ceil(numerator / (4 * (self.sf - 2 * de))) * self.coding_rate, 0)
        quarter_symbols = 4 * (self.preamble + payload_symbols) + 17
        numerator_us = (quarter_symbols << self.sf) * 1_000_000
        denominator = 4 * self.bandwidth_hz
        return (numerator_us + denominator - 1) // denominator

    def toa_s(self, frame_bytes: int) -> float:
        # RadioLib SX127x getTimeOnAir округляет вверх до целой миллисекунды.
        return ((self._toa_us(frame_bytes) + 999) // 1_000) / 1_000

    def sack_response_window_s(self) -> float:
        response = self._toa_us(SACK_RESPONSE_BYTES)
        pair = self._toa_us(SACK_REQUEST_BYTES) + response
        service = max((pair * RESPONSE_MARGIN_PERCENT + 99) // 100, MIN_RESPONSE_SERVICE_US)
        rounded_service_s = ((service + 999) // 1_000) / 1_000
        preamble_s = (self.preamble + 4.25) * (1 << self.sf) / self.bandwidth_hz
        return response / 1_000_000 + rounded_service_s + preamble_s + SACK_REPLY_SERVICE_S

    def transaction_s(self, payload_bytes: int = MAX_FRAME_BYTES - FRAME_HEADER_BYTES) -> float:
        data = MACHINE_SLOTS * TX_TIMEOUT_TOA_FACTOR * self.toa_s(FRAME_HEADER_BYTES + payload_bytes)
        request = self.toa_s(SACK_REQUEST_BYTES)
        # SACK_REQ backoff ограничен двумя его ToA. Число запросов и раундов
        # DATA ограничивается раздельно, в том числе когда теряется сам ответ.
        query = (TX_TIMEOUT_TOA_FACTOR + 2) * request + self.sack_response_window_s()
        attempts = self.attempts
        hop_wait = (1 + attempts * attempts) * HOPS_PER_ATTEMPT * self.hop_dwell_us / 1_000_000
        return attempts * (data + attempts * query) + hop_wait

    def budget_s(self, purpose: str, payload_bytes: int = 243) -> float:
        if purpose == "cancel":
            # CANCEL ждёт границу уже начатого TX. Дальнейшие RF попытки
            # отменены и не требуют ожидания многократных прыжков.
            return (TX_TIMEOUT_TOA_FACTOR * self.toa_s(FRAME_HEADER_BYTES + payload_bytes)
                    + self.sack_response_window_s() + LOCAL_COMMAND_TIMEOUT_S)
        slots = {"binary": MACHINE_SLOTS, "drain": MACHINE_SLOTS,
                 "control": 2 * MACHINE_SLOTS, "resume": 2 * MACHINE_SLOTS}.get(purpose)
        if slots is None:
            raise ValueError(f"unknown timing purpose: {purpose}")
        # OUTPUT_BUSY удерживает уже принятый firmware SUBMIT. FT1 control
        # replay имеет собственный таймер после завершения локальной отправки.
        output_wait = SACK_OUTPUT_WAIT_S if purpose in {"binary", "drain"} else 0.0
        return slots * (self.transaction_s(payload_bytes) + output_wait) + LOCAL_COMMAND_TIMEOUT_S


_CFG_RADIO = re.compile(r"CFG RADIO .* sf=(\d+) bw=([\d.]+) kHz")
_CFG_LINK = re.compile(r"CFG LINK .*retry=(ON|OFF) attempts=(\d+)")
_CFG_FHSS = re.compile(r"^\[SYS\] CFG FHSS state=(off|acquiring|hopping) dwell_us=(\d+)$")
_FHSS_STATUS = re.compile(r"^\[SYS\] FHSS role=\w+ state=\w+ freq=\d+KHz grid_channels=\d+$")


class RadioTimingReader:
    """Кэш прочитанного PHY принадлежит controller epoch и transport generation."""

    def __init__(self, adapter):
        self.adapter = adapter
        self.condition = threading.Condition()
        self.query_lock = threading.Lock()
        self.snapshot: RadioTiming | None = None
        self.identity = None
        self.last_snapshot: RadioTiming | None = None
        self.reading = False
        self.revision = 0
        self.fields = {}
        self.completed = False

    def invalidate(self):
        with self.condition:
            self.revision += 1
            self.snapshot = None
            self.identity = None
            self.condition.notify_all()

    def feed_line(self, line: str):
        with self.condition:
            if (parse_controller_lifecycle_line(line) is not None or _FHSS_STATUS.fullmatch(line)
                or line.startswith("[SYS] S-FHSS active role=")
                or line == "[SYS] S-FHSS expired, returning to A-FHSS") or (
                line.startswith("[SYS]") and any(marker in line for marker in (" SAVED", "phase=repair", "phase=validate"))
            ):
                self.revision += 1
                self.snapshot = None
                self.identity = None
                if " SAVED" in line or "phase=repair" in line:
                    # После изменения PHY старый снимок уже не ограничивает
                    # время boot self-test; до нового readback нужен worst case.
                    self.last_snapshot = None
            if not self.reading:
                return
            radio = _CFG_RADIO.search(line)
            link = _CFG_LINK.search(line)
            fhss = _CFG_FHSS.fullmatch(line)
            if radio:
                self.fields.update(expected_sf=int(radio[1]), expected_bw=int(round(float(radio[2]) * 1000)))
            if link:
                self.fields["attempts"] = int(link[2]) if link[1] == "ON" else 1
            if fhss:
                self.fields.update(fhss_state=fhss[1], hop_dwell_us=int(fhss[2]))
            if "RADIO_CONFIG_REGS phase=read" in line or "RADIO_CONFIG_DECODE phase=read" in line:
                for key, value in re.findall(r"(\w+)=([^ ]+)", line.strip()):
                    self.fields[key] = value
            if "RADIO_CONFIG phase=read" in line:
                self.completed = True
            self.condition.notify_all()

    def get(self, *, cancel_event=None, deadline=None) -> RadioTiming:
        if not self.adapter._controller_ready:
            raise BinaryUserError("local_controller_reset", "radio timing is unavailable until controller READY")
        local_deadline = time.monotonic() + LOCAL_COMMAND_TIMEOUT_S
        if deadline is not None:
            local_deadline = min(local_deadline, deadline)
        with self.adapter._bounded_lock(self.query_lock, local_deadline):
            identity = (self.adapter._generation(), self.adapter._controller_epoch, self.revision)
            with self.condition:
                if self.snapshot is not None and self.identity == identity:
                    return self.snapshot
                self.reading = True
                self.fields = {}
                self.completed = False
            try:
                for command in ("/config", "/radio read config"):
                    result = self.adapter._submit_line(command, deadline=local_deadline)
                    tx_id = result.get("tx_id") if isinstance(result, dict) else None
                    self.adapter._wait_tx_written(tx_id, local_deadline, cancel_event=cancel_event)
                with self.condition:
                    while not (self.completed and "attempts" in self.fields and "expected_sf" in self.fields):
                        if cancel_event is not None and cancel_event.is_set():
                            raise BinaryUserCancelled()
                        if identity != (self.adapter._generation(), self.adapter._controller_epoch, self.revision):
                            raise BinaryUserError("local_controller_reset", "controller changed while reading radio timing")
                        remaining = local_deadline - time.monotonic()
                        if remaining <= 0:
                            raise BinaryUserError("radio_timing_unavailable", "no complete /config and radio readback; RF deadline cannot be calculated")
                        self.condition.wait(min(remaining, 0.1))
                    f = self.fields
                    try:
                        if f["bank"] != "LoRa" or int(f["sf"]) != f["expected_sf"] or int(f["bw_Hz"]) != f["expected_bw"]:
                            raise ValueError("radio readback differs from node PHY")
                        dwell = f.get("hop_dwell_us", 0)
                        state = f.get("fhss_state", "off")
                        if state == "acquiring":
                            raise BinaryUserError("radio_fhss_acquiring", "FHSS is still acquiring")
                        if (state == "hopping") != (dwell > 0):
                            raise ValueError("invalid FHSS dwell")
                        result = RadioTiming(sf=int(f["sf"]), bandwidth_hz=int(f["bw_Hz"]),
                                             coding_rate=int(f["cr"].split("/")[1]), preamble=int(f["preamble"]),
                                             crc=bool(int(f["crc"])), implicit_header=f["header"] == "implicit",
                                             ldro=bool(int(f["ldro"])), attempts=int(f["attempts"]),
                                             hop_dwell_us=dwell)
                    except (KeyError, ValueError, TypeError) as exc:
                        raise BinaryUserError("radio_timing_unavailable", f"invalid radio timing readback: {exc}") from exc
                    if identity != (self.adapter._generation(), self.adapter._controller_epoch, self.revision):
                        raise BinaryUserError("local_controller_reset", "radio timing belongs to old controller")
                    self.snapshot = result
                    self.last_snapshot = result
                    self.identity = identity
                self.adapter._timing("radio_timing_read", sf=result.sf, bandwidth_hz=result.bandwidth_hz,
                                     attempts=result.attempts, hop_dwell_us=result.hop_dwell_us,
                                     binary_budget_s=result.budget_s("binary"),
                                     control_budget_s=result.budget_s("control"))
                return result
            finally:
                with self.condition:
                    self.reading = False
