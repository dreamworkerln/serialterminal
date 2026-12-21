from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..settings import DEFAULTS
from ..sweep import SweepAdapterFactory
from ..timing import TimingSink
from ..transports.ble_nus import NUS_RX_UUID, NUS_TX_UUID
from .base import (
    BinaryCancelTx,
    BinaryConnectionGeneration,
    BinarySendLine,
    BinaryWaitTxOutcome,
    BleProfileConfig,
    PresentationAdapter,
    ProfileAction,
    ProfileBinaryUserAdapter,
    TuiProfilePanel,
    ReceiveCharacteristic,
)


_EMPTY_ACTIONS: Mapping[str, ProfileAction] = MappingProxyType({})
_EMPTY_SWEEP_ADAPTERS: Mapping[str, SweepAdapterFactory] = MappingProxyType({})
_BLE_CONFIG = BleProfileConfig(
    write_characteristic=NUS_RX_UUID,
    receive_streams=(ReceiveCharacteristic(NUS_TX_UUID, "main"),),
)


@dataclass(frozen=True)
class GenericProfile:
    name: str = "generic"
    device_help_command: str | None = None
    default_serial_baud: int = DEFAULTS.serial.generic_baud

    def connect_preamble(self) -> tuple[ProfileAction, ...]:
        return ()

    def human_hotkeys(self) -> tuple[tuple[str, str], ...]:
        return ()

    def human_actions(self) -> Mapping[str, ProfileAction]:
        return _EMPTY_ACTIONS

    def human_action_is_non_disruptive(self, action: ProfileAction) -> bool:
        return False

    def human_help_lines(self) -> tuple[str, ...]:
        return ()

    def human_console_streams(self) -> tuple[str, ...]:
        return ("main",)

    def human_screen_text(self, text: str) -> str:
        return text

    def human_line_visible(self, stream: str, line: str, *, view: str | None = None) -> bool:
        del line, view
        return stream in self.human_console_streams()

    def device_help_action(self) -> ProfileAction | None:
        return None

    def ble_config(self) -> BleProfileConfig | None:
        return _BLE_CONFIG

    def make_presentation(self) -> PresentationAdapter | None:
        return None

    def make_tui_panel(self) -> TuiProfilePanel | None:
        return None

    def make_binary_user_transport(
        self,
        send_line: BinarySendLine,
        *,
        wait_tx_outcome: BinaryWaitTxOutcome | None = None,
        cancel_tx: BinaryCancelTx | None = None,
        connection_generation: BinaryConnectionGeneration | None = None,
        timing_sink: TimingSink | None = None,
    ) -> ProfileBinaryUserAdapter | None:
        del send_line, wait_tx_outcome, cancel_tx, connection_generation, timing_sink
        return None

    def recognized_command(self, line: str) -> str | None:
        return None

    def sweep_adapters(self) -> Mapping[str, SweepAdapterFactory]:
        return _EMPTY_SWEEP_ADAPTERS


GENERIC_PROFILE = GenericProfile()
