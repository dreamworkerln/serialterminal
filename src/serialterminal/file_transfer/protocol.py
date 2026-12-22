from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
import struct


MAGIC = b"FT"
VERSION = 3

_COMMON = struct.Struct(">2sBBQ")
_META_FIXED = struct.Struct(">QQBH32sBQBQ")
_DATA_FIXED = struct.Struct(">I")
_END_FIXED = struct.Struct(">I32sQ")
_MISSING_COUNT = struct.Struct(">B")
_MISSING_RANGE = struct.Struct(">II")
_MISSING_PART_FIXED = struct.Struct(">QQHH")
_RESULT_FIXED = struct.Struct(">BBB")
_RESUME_FIXED = struct.Struct(">I")


class MessageType(IntEnum):
    META = 1
    DATA = 2
    END = 3
    RESULT = 4
    MISSING = 5
    RESUME = 6
    MISSING_PART = 7


class Compression(IntEnum):
    NONE = 0
    GZIP = 1


_RESULT_CODE_TO_INT = {
    "ok": 0,
    "busy": 1,
    "invalid_metadata": 2,
    "invalid_chunk": 3,
    "missing_chunks": 4,
    "wire_hash_mismatch": 5,
    "decompression_failed": 6,
    "original_hash_mismatch": 7,
    "storage_failed": 8,
    "cancelled": 9,
    "protocol_error": 10,
    "remote_failed": 11,
    "repair_too_large": 12,
    "missing_percent_exceeded": 13,
    "recursion_depth_limit": 14,
    "repair_no_progress": 15,
}
_RESULT_INT_TO_CODE = {value: key for key, value in _RESULT_CODE_TO_INT.items()}


class FileProtocolError(ValueError):
    pass


class FilenameTooLong(FileProtocolError):
    def __init__(self, actual: int, maximum: int):
        self.actual = actual
        self.maximum = maximum
        super().__init__(f"META filename is {actual} UTF-8 bytes; maximum is {maximum}")


def meta_filename_capacity(capacity: int) -> int:
    return max(0, min(255, capacity - _COMMON.size - _META_FIXED.size))


def encode_filename(filename: str, capacity: int) -> bytes:
    try:
        encoded = filename.encode("utf-8")
    except UnicodeError as exc:
        raise FileProtocolError("META filename is not valid UTF-8") from exc
    if not encoded:
        raise FileProtocolError("META filename is empty")
    maximum = meta_filename_capacity(capacity)
    if len(encoded) > maximum:
        raise FilenameTooLong(len(encoded), maximum)
    return encoded


@dataclass(frozen=True)
class MetaMessage:
    transfer_id: int
    filename: str
    original_size: int
    wire_size: int
    compression: Compression
    chunk_size: int
    original_sha256: bytes
    parent_transfer_id: int = 0
    depth: int = 0
    previous_repair_id: int = 0


@dataclass(frozen=True)
class DataMessage:
    transfer_id: int
    chunk_index: int
    payload: bytes


@dataclass(frozen=True)
class EndMessage:
    transfer_id: int
    chunk_count: int
    wire_sha256: bytes
    repair_id: int = 0


@dataclass(frozen=True)
class MissingRange:
    start_chunk: int
    count: int


@dataclass(frozen=True)
class MissingMessage:
    transfer_id: int
    ranges: tuple[MissingRange, ...]
    request_id: int = 0


@dataclass(frozen=True)
class MissingPartMessage:
    transfer_id: int
    previous_repair_id: int
    request_id: int
    part_number: int
    part_count: int
    ranges: tuple[MissingRange, ...]


@dataclass(frozen=True)
class ResultMessage:
    transfer_id: int
    ok: bool
    code: str
    reason: str


@dataclass(frozen=True)
class ResumeMessage:
    """Receiver-proven earliest chunk the sender should transmit.

    RESUME is FT1 application flow control, not a firmware/radio ACK. A value
    equal to chunk_count means every DATA chunk is already durable and the
    sender may proceed directly to END.
    """

    transfer_id: int
    next_chunk: int


FileMessage = (
    MetaMessage
    | DataMessage
    | EndMessage
    | MissingMessage
    | MissingPartMessage
    | ResultMessage
    | ResumeMessage
)


def transfer_id_text(transfer_id: int) -> str:
    return f"{transfer_id:016x}"


def parse_transfer_id(value: str | int) -> int:
    if isinstance(value, bool):
        raise FileProtocolError("transfer_id must not be boolean")
    if isinstance(value, int):
        if 0 <= value <= 0xFFFFFFFFFFFFFFFF:
            return value
        raise FileProtocolError("transfer_id integer is out of uint64 range")
    if not isinstance(value, str) or not value:
        raise FileProtocolError("transfer_id must be a non-empty hex string")
    try:
        parsed = int(value, 16)
    except ValueError as exc:
        raise FileProtocolError("transfer_id is not valid hex") from exc
    if not 0 <= parsed <= 0xFFFFFFFFFFFFFFFF:
        raise FileProtocolError("transfer_id is out of uint64 range")
    return parsed


def data_payload_capacity(binary_payload_capacity: int) -> int:
    if (
        isinstance(binary_payload_capacity, bool)
        or not isinstance(binary_payload_capacity, int)
    ):
        raise FileProtocolError("binary payload capacity must be an integer")
    capacity = binary_payload_capacity - _COMMON.size - _DATA_FIXED.size
    if capacity <= 0:
        raise FileProtocolError("binary payload capacity is too small for FT1 DATA")
    return capacity


def missing_range_capacity(binary_payload_capacity: int) -> int:
    if (
        isinstance(binary_payload_capacity, bool)
        or not isinstance(binary_payload_capacity, int)
    ):
        raise FileProtocolError("binary payload capacity must be an integer")
    available = binary_payload_capacity - _COMMON.size - _MISSING_COUNT.size
    if available < _MISSING_RANGE.size:
        return 0
    return min(255, available // _MISSING_RANGE.size)


def canonical_missing_ranges(
    missing_chunks: list[int] | tuple[int, ...] | set[int],
    *,
    chunk_count: int,
) -> tuple[MissingRange, ...]:
    if isinstance(chunk_count, bool) or not isinstance(chunk_count, int):
        raise FileProtocolError("chunk_count must be an integer")
    if not 0 <= chunk_count <= 0xFFFFFFFF:
        raise FileProtocolError("chunk_count is out of uint32 range")

    ordered = sorted(set(missing_chunks))
    for index in ordered:
        if isinstance(index, bool) or not isinstance(index, int):
            raise FileProtocolError("missing chunk index must be an integer")
        if not 0 <= index < chunk_count:
            raise FileProtocolError(
                f"missing chunk index {index} is outside declared chunk_count"
            )
    if not ordered:
        return ()

    ranges: list[MissingRange] = []
    start = ordered[0]
    previous = ordered[0]
    for index in ordered[1:]:
        if index == previous + 1:
            previous = index
            continue
        ranges.append(MissingRange(start, previous - start + 1))
        start = previous = index
    ranges.append(MissingRange(start, previous - start + 1))
    return tuple(ranges)


def validate_missing_ranges(
    ranges: tuple[MissingRange, ...],
    *,
    chunk_count: int | None = None,
) -> None:
    if not ranges:
        raise FileProtocolError("MISSING must contain at least one range")
    previous_end = -1
    for item in ranges:
        if not isinstance(item, MissingRange):
            raise FileProtocolError("MISSING range has invalid type")
        if not 0 <= item.start_chunk <= 0xFFFFFFFF:
            raise FileProtocolError("MISSING range start is out of uint32 range")
        if not 1 <= item.count <= 0xFFFFFFFF:
            raise FileProtocolError("MISSING range count must be positive")
        end = item.start_chunk + item.count
        if end > 0x100000000:
            raise FileProtocolError("MISSING range exceeds uint32 chunk space")
        if item.start_chunk <= previous_end:
            raise FileProtocolError(
                "MISSING ranges must be sorted, non-overlapping and non-adjacent"
            )
        if chunk_count is not None and end > chunk_count:
            raise FileProtocolError(
                "MISSING range exceeds declared chunk_count"
            )
        previous_end = end


def _common(message_type: MessageType, transfer_id: int) -> bytes:
    if not 0 <= transfer_id <= 0xFFFFFFFFFFFFFFFF:
        raise FileProtocolError("transfer_id is out of uint64 range")
    return _COMMON.pack(MAGIC, VERSION, int(message_type), transfer_id)


def checked_chunk_count(wire_size: int, chunk_size: int) -> int:
    if type(wire_size) is not int or not 0 <= wire_size <= 0xFFFFFFFFFFFFFFFF:
        raise FileProtocolError("wire_size is out of uint64 range")
    if type(chunk_size) is not int or not 1 <= chunk_size <= 0xFFFF:
        raise FileProtocolError("chunk_size is out of uint16 range")
    count = (wire_size + chunk_size - 1) // chunk_size
    if count > 0xFFFFFFFF:
        raise FileProtocolError("derived chunk_count is out of uint32 range")
    return count


def encode_meta(message: MetaMessage, capacity: int) -> bytes:
    filename = encode_filename(message.filename, capacity)
    if not 0 <= message.parent_transfer_id <= 0xFFFFFFFFFFFFFFFF:
        raise FileProtocolError("META parent transfer_id is out of range")
    if not 0 <= message.depth <= 8 or bool(message.parent_transfer_id) != bool(message.depth):
        raise FileProtocolError("META parent/depth mismatch")
    if not 0 <= message.previous_repair_id <= 0xFFFFFFFFFFFFFFFF:
        raise FileProtocolError("META previous repair_id is out of range")
    if not message.parent_transfer_id and message.previous_repair_id:
        raise FileProtocolError("ROOT META must not carry previous repair_id")
    if len(message.original_sha256) != 32:
        raise FileProtocolError("META original_sha256 must be 32 bytes")
    if not 0 <= message.original_size <= 0xFFFFFFFFFFFFFFFF:
        raise FileProtocolError("META original_size is out of range")
    if not 0 <= message.wire_size <= 0xFFFFFFFFFFFFFFFF:
        raise FileProtocolError("META wire_size is out of range")
    if not 1 <= message.chunk_size <= 0xFFFF:
        raise FileProtocolError("META chunk_size is out of range")
    checked_chunk_count(message.wire_size, message.chunk_size)
    payload = (
        _common(MessageType.META, message.transfer_id)
        + _META_FIXED.pack(
            message.original_size,
            message.wire_size,
            int(message.compression),
            message.chunk_size,
            message.original_sha256,
            len(filename),
            message.parent_transfer_id,
            message.depth,
            message.previous_repair_id,
        )
        + filename
    )
    if len(payload) > capacity:
        raise FileProtocolError("META exceeds binary payload capacity")
    return payload


def encode_data(message: DataMessage, capacity: int) -> bytes:
    if not 0 <= message.chunk_index <= 0xFFFFFFFF:
        raise FileProtocolError("DATA chunk_index is out of range")
    usable = data_payload_capacity(capacity)
    if not message.payload or len(message.payload) > usable:
        raise FileProtocolError(
            f"DATA payload must be 1..{usable} bytes for this transport"
        )
    return (
        _common(MessageType.DATA, message.transfer_id)
        + _DATA_FIXED.pack(message.chunk_index)
        + bytes(message.payload)
    )


def encode_end(message: EndMessage, capacity: int) -> bytes:
    if not 0 <= message.chunk_count <= 0xFFFFFFFF:
        raise FileProtocolError("END chunk_count is out of range")
    if len(message.wire_sha256) != 32:
        raise FileProtocolError("END wire_sha256 must be 32 bytes")
    if not 0 <= message.repair_id <= 0xFFFFFFFFFFFFFFFF:
        raise FileProtocolError("END repair_id is out of range")
    payload = (
        _common(MessageType.END, message.transfer_id)
        + _END_FIXED.pack(message.chunk_count, message.wire_sha256, message.repair_id)
    )
    if len(payload) > capacity:
        raise FileProtocolError("END exceeds binary payload capacity")
    return payload


def encode_missing(message: MissingMessage, capacity: int) -> bytes:
    ranges = tuple(message.ranges)
    validate_missing_ranges(ranges)
    maximum = missing_range_capacity(capacity)
    if len(ranges) > maximum:
        raise FileProtocolError(
            "complete MISSING range set does not fit binary payload capacity"
        )
    body = bytearray(_common(MessageType.MISSING, message.transfer_id))
    body.extend(_MISSING_COUNT.pack(len(ranges)))
    for item in ranges:
        body.extend(_MISSING_RANGE.pack(item.start_chunk, item.count))
    if len(body) > capacity:
        raise FileProtocolError("MISSING exceeds binary payload capacity")
    return bytes(body)


def _encode_range_integer(value: int) -> bytes:
    result = bytearray()
    while value >= 128:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return bytes(result)


def _decode_range_integer(data: bytes, offset: int) -> tuple[int, int]:
    value = 0
    for shift in range(0, 35, 7):
        if offset == len(data):
            break
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if byte < 128:
            if value <= 0xFFFFFFFF and (shift == 0 or byte != 0):
                return value, offset
            break
    raise FileProtocolError("invalid MISSING_PART uint32 varint")


def split_missing_parts(transfer_id, previous_repair_id, request_id, ranges, capacity):
    validate_missing_ranges(ranges)
    available = capacity - _COMMON.size - _MISSING_PART_FIXED.size
    groups = []
    current = []
    used = previous_end = 0
    for item in ranges:
        length = len(_encode_range_integer(item.count))
        size = len(_encode_range_integer(item.start_chunk - previous_end)) + length
        if used + size > available and current:
            groups.append(tuple(current))
            current = []
            used = 0
            # Каждая часть декодируется независимо, даже вне порядка.
            size = len(_encode_range_integer(item.start_chunk)) + length
        if size > available:
            raise FileProtocolError("MISSING_PART range exceeds binary payload capacity")
        current.append(item)
        used += size
        previous_end = item.start_chunk + item.count
    groups.append(tuple(current))
    if len(groups) > 0xFFFF:
        raise FileProtocolError("too many MISSING_PART messages")
    return tuple(
        MissingPartMessage(transfer_id, previous_repair_id, request_id, part, len(groups), group)
        for part, group in enumerate(groups, 1)
    )


def _encode_missing_part(message: MissingPartMessage, capacity: int) -> bytes:
    if not 0 <= message.previous_repair_id <= 0xFFFFFFFFFFFFFFFF or not 1 <= message.request_id <= 0xFFFFFFFFFFFFFFFF:
        raise FileProtocolError("invalid MISSING_PART repair identity")
    if not 1 <= message.part_number <= message.part_count <= 0xFFFF:
        raise FileProtocolError("invalid MISSING_PART numbering")
    validate_missing_ranges(message.ranges)
    body = bytearray(_common(MessageType.MISSING_PART, message.transfer_id))
    body.extend(_MISSING_PART_FIXED.pack(
        message.previous_repair_id, message.request_id, message.part_number, message.part_count,
    ))
    previous_end = 0
    for item in message.ranges:
        body.extend(_encode_range_integer(item.start_chunk - previous_end))
        body.extend(_encode_range_integer(item.count))
        previous_end = item.start_chunk + item.count
    if len(body) > capacity:
        raise FileProtocolError("MISSING_PART exceeds binary payload capacity")
    return bytes(body)


def _decode_missing_part(data: bytes, offset: int, transfer_id: int) -> MissingPartMessage:
    if len(data) < offset + _MISSING_PART_FIXED.size + 2:
        raise FileProtocolError("truncated MISSING_PART")
    previous, request_id, part, part_count = _MISSING_PART_FIXED.unpack_from(data, offset)
    if not request_id or not 1 <= part <= part_count:
        raise FileProtocolError("invalid MISSING_PART identity or numbering")
    offset += _MISSING_PART_FIXED.size
    ranges = []
    previous_end = 0
    while offset < len(data):
        gap, offset = _decode_range_integer(data, offset)
        count, offset = _decode_range_integer(data, offset)
        start = previous_end + gap
        ranges.append(MissingRange(start, count))
        previous_end = start + count
    validate_missing_ranges(ranges)
    return MissingPartMessage(transfer_id, previous, request_id, part, part_count, tuple(ranges))


def encode_result(message: ResultMessage, capacity: int) -> bytes:
    code_value = _RESULT_CODE_TO_INT.get(message.code)
    if code_value is None:
        raise FileProtocolError(f"unknown RESULT code: {message.code}")
    reason = message.reason.encode("utf-8")
    max_reason = capacity - _COMMON.size - _RESULT_FIXED.size
    if len(reason) > min(255, max_reason):
        reason = reason[: min(255, max_reason)]
        while True:
            try:
                reason.decode("utf-8")
                break
            except UnicodeDecodeError:
                reason = reason[:-1]
    payload = (
        _common(MessageType.RESULT, message.transfer_id)
        + _RESULT_FIXED.pack(0 if message.ok else 1, code_value, len(reason))
        + reason
    )
    if len(payload) > capacity:
        raise FileProtocolError("RESULT exceeds binary payload capacity")
    return payload


def encode_resume(message: ResumeMessage, capacity: int) -> bytes:
    if not 0 <= message.next_chunk <= 0xFFFFFFFF:
        raise FileProtocolError("RESUME next_chunk is out of uint32 range")
    payload = (
        _common(MessageType.RESUME, message.transfer_id)
        + _RESUME_FIXED.pack(message.next_chunk)
    )
    if len(payload) > capacity:
        raise FileProtocolError("RESUME exceeds binary payload capacity")
    return payload


def encode_message(message: FileMessage, capacity: int) -> bytes:
    if isinstance(message, MetaMessage):
        return encode_meta(message, capacity)
    if isinstance(message, DataMessage):
        return encode_data(message, capacity)
    if isinstance(message, EndMessage):
        return encode_end(message, capacity)
    if isinstance(message, MissingMessage):
        return encode_missing(message, capacity)
    if isinstance(message, MissingPartMessage):
        return _encode_missing_part(message, capacity)
    if isinstance(message, ResultMessage):
        return encode_result(message, capacity)
    if isinstance(message, ResumeMessage):
        return encode_resume(message, capacity)
    raise TypeError(f"unsupported FT1 message: {type(message)!r}")


def _decode_common(data: bytes) -> tuple[MessageType, int] | None:
    if len(data) < _COMMON.size:
        return None
    magic, version, raw_type, transfer_id = _COMMON.unpack_from(data)
    if magic != MAGIC:
        return None
    if version != VERSION:
        raise FileProtocolError(f"unsupported file-transfer version: {version}")
    try:
        message_type = MessageType(raw_type)
    except ValueError as exc:
        raise FileProtocolError(f"unknown FT1 message type: {raw_type}") from exc
    return message_type, transfer_id


def decode_message(data: bytes) -> FileMessage | None:
    common = _decode_common(data)
    if common is None:
        return None
    message_type, transfer_id = common
    offset = _COMMON.size

    if message_type is MessageType.META:
        minimum = offset + _META_FIXED.size
        if len(data) < minimum:
            raise FileProtocolError("truncated META")
        (
            original_size,
            wire_size,
            compression_value,
            chunk_size,
            original_sha256,
            filename_len,
            parent_transfer_id,
            depth,
            previous_repair_id,
        ) = _META_FIXED.unpack_from(data, offset)
        if len(data) != minimum + filename_len:
            raise FileProtocolError("META filename length mismatch")
        try:
            compression = Compression(compression_value)
        except ValueError as exc:
            raise FileProtocolError(
                f"unknown META compression method: {compression_value}"
            ) from exc
        try:
            filename = data[minimum:].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise FileProtocolError("META filename is not UTF-8") from exc
        if not filename:
            raise FileProtocolError("META filename is empty")
        if chunk_size <= 0:
            raise FileProtocolError("META chunk_size must be positive")
        if depth > 8 or bool(parent_transfer_id) != bool(depth):
            raise FileProtocolError("META parent/depth mismatch")
        if not parent_transfer_id and previous_repair_id:
            raise FileProtocolError("ROOT META must not carry previous repair_id")
        return MetaMessage(
            transfer_id=transfer_id,
            filename=filename,
            original_size=original_size,
            wire_size=wire_size,
            compression=compression,
            chunk_size=chunk_size,
            original_sha256=original_sha256,
            parent_transfer_id=parent_transfer_id,
            depth=depth,
            previous_repair_id=previous_repair_id,
        )

    if message_type is MessageType.DATA:
        minimum = offset + _DATA_FIXED.size
        if len(data) <= minimum:
            raise FileProtocolError("truncated or empty DATA")
        (chunk_index,) = _DATA_FIXED.unpack_from(data, offset)
        return DataMessage(
            transfer_id=transfer_id,
            chunk_index=chunk_index,
            payload=bytes(data[minimum:]),
        )

    if message_type is MessageType.END:
        expected = offset + _END_FIXED.size
        if len(data) != expected:
            raise FileProtocolError("END length mismatch")
        chunk_count, wire_sha256, repair_id = _END_FIXED.unpack_from(data, offset)
        return EndMessage(
            transfer_id=transfer_id,
            chunk_count=chunk_count,
            wire_sha256=wire_sha256,
            repair_id=repair_id,
        )

    if message_type is MessageType.MISSING_PART:
        return _decode_missing_part(data, offset, transfer_id)

    if message_type is MessageType.MISSING:
        minimum = offset + _MISSING_COUNT.size
        if len(data) < minimum:
            raise FileProtocolError("truncated MISSING")
        (range_count,) = _MISSING_COUNT.unpack_from(data, offset)
        if range_count == 0:
            raise FileProtocolError("MISSING must contain at least one range")
        expected = minimum + range_count * _MISSING_RANGE.size
        if len(data) != expected:
            raise FileProtocolError("MISSING range count/length mismatch")
        ranges = []
        cursor = minimum
        for _ in range(range_count):
            start_chunk, count = _MISSING_RANGE.unpack_from(data, cursor)
            cursor += _MISSING_RANGE.size
            ranges.append(MissingRange(start_chunk, count))
        result = tuple(ranges)
        validate_missing_ranges(result)
        return MissingMessage(
            transfer_id=transfer_id,
            ranges=result,
        )

    if message_type is MessageType.RESUME:
        expected = offset + _RESUME_FIXED.size
        if len(data) != expected:
            raise FileProtocolError("RESUME length mismatch")
        (next_chunk,) = _RESUME_FIXED.unpack_from(data, offset)
        return ResumeMessage(
            transfer_id=transfer_id,
            next_chunk=next_chunk,
        )

    expected = offset + _RESULT_FIXED.size
    if len(data) < expected:
        raise FileProtocolError("truncated RESULT")
    failed, code_value, reason_len = _RESULT_FIXED.unpack_from(data, offset)
    if failed not in (0, 1):
        raise FileProtocolError("RESULT status is invalid")
    if (failed == 0) != (code_value == _RESULT_CODE_TO_INT["ok"]):
        raise FileProtocolError("RESULT status conflicts with code")
    if len(data) != expected + reason_len:
        raise FileProtocolError("RESULT reason length mismatch")
    try:
        reason = data[expected:].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FileProtocolError("RESULT reason is not UTF-8") from exc
    return ResultMessage(
        transfer_id=transfer_id,
        ok=failed == 0,
        code=_RESULT_INT_TO_CODE.get(code_value, f"code_{code_value}"),
        reason=reason,
    )
