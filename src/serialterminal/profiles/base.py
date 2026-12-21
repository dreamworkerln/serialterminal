from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Callable, Protocol, TypeAlias

from ..file_transfer.transport import BinaryUserTransport
from ..sweep import SweepAdapterFactory
from ..timing import TimingSink
from ..transports.base import Transport


@dataclass(frozen=True)
class SendLine:
    text: str


@dataclass(frozen=True)
class SendBytes:
    data: bytes


@dataclass(frozen=True)
class SelectView:
    name: str


ProfileAction: TypeAlias = SendLine | SendBytes | SelectView


@dataclass(frozen=True)
class ReceiveCharacteristic:
    uuid: str
    stream: str
    required: bool = True


@dataclass(frozen=True)
class BleProfileConfig:
    write_characteristic: str
    receive_streams: tuple[ReceiveCharacteristic, ...]
    chooser_requires_nus: bool = False


class ProfileBinaryUserAdapter(BinaryUserTransport, Protocol):
    def feed_line(self, stream: str, line: str) -> None:
        ...


BinaryCancelTx: TypeAlias = Callable[[int], bool]
BinarySendLine: TypeAlias = Callable[[str], Any]
BinaryWaitTxOutcome: TypeAlias = Callable[[int, float], str | None]
BinaryConnectionGeneration: TypeAlias = Callable[[], int]


class TuiProfilePanel(Protocol):
    def connected_actions(self) -> tuple[ProfileAction, ...]:
        ...

    def poll_actions(
        self, transport: Transport, *, connected: bool, connection_generation: int,
    ) -> tuple[ProfileAction, ...]:
        ...

    def consume_line(self, stream: str, line: str) -> None:
        ...

    def status_lines(self) -> tuple[str, ...]:
        ...

    def header_status(self) -> str:
        ...


class PresentationAdapter(Protocol):
    def submit_payload(self, text: str) -> bool:
        ...

    def cancel_unsent_payload(self, text: str) -> None:
        ...

    def mark_sent(self, text: str) -> None:
        ...

    def consume_firmware_line(self, line: str) -> str | None:
        ...

    def consume_sent_on_disconnect(self) -> list[str]:
        ...


class TerminalProfile(Protocol):
    name: str
    device_help_command: str | None
    default_serial_baud: int

    def connect_preamble(self) -> tuple[ProfileAction, ...]:
        ...

    def human_hotkeys(self) -> tuple[tuple[str, str], ...]:
        ...

    def human_actions(self) -> Mapping[str, ProfileAction]:
        ...

    def human_action_is_non_disruptive(self, action: ProfileAction) -> bool:
        ...

    def human_help_lines(self) -> tuple[str, ...]:
        ...

    def human_console_streams(self) -> tuple[str, ...]:
        ...

    def human_screen_text(self, text: str) -> str:
        ...

    def human_line_visible(self, stream: str, line: str, *, view: str | None = None) -> bool:
        ...

    def device_help_action(self) -> ProfileAction | None:
        ...

    def ble_config(self) -> BleProfileConfig | None:
        ...

    def make_presentation(self) -> PresentationAdapter | None:
        ...

    def make_tui_panel(self) -> TuiProfilePanel | None:
        ...

    def make_binary_user_transport(
        self,
        send_line: BinarySendLine,
        *,
        wait_tx_outcome: BinaryWaitTxOutcome | None = None,
        cancel_tx: BinaryCancelTx | None = None,
        connection_generation: BinaryConnectionGeneration | None = None,
        timing_sink: TimingSink | None = None,
    ) -> ProfileBinaryUserAdapter | None:
        ...

    def recognized_command(self, line: str) -> str | None:
        ...

    def sweep_adapters(self) -> Mapping[str, SweepAdapterFactory]:
        ...
