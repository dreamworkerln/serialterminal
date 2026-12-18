from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ...settings import DEFAULTS
from ...sweep import SweepAdapterFactory
from ...timing import TimingSink
from ...transports.ble_nus import NUS_RX_UUID, NUS_TX_UUID
from ..base import (
    BinaryCancelTx,
    BinaryConnectionGeneration,
    BinarySendLine,
    BinaryWaitTxOutcome,
    BleProfileConfig,
    PresentationAdapter,
    ProfileAction,
    ReceiveCharacteristic,
    SendBytes,
    SendLine,
    ProfileBinaryUserAdapter,
    TuiProfilePanel,
)
from .machine_client import ChatterMachineClient
from .binary_user import (
    is_binary_presentation_line,
    redact_binary_human_text,
)
from .presentation import ChatterPresentation, recognized_chatter_command
from .sweep import create_reliable_user_sweep_adapter
from .tui import ChatterTuiPanel


CHATTER_ECHO_TOGGLE = "\x14e"
CHATTER_OUTPUT_MODE_COMMANDS = {
    "output_chat": "\x141",
    "output_telemetry": "\x142",
    "output_both": "\x143",
}
CHATTER_HELP_COMMAND = "/help"
CHATTER_ID_COMMAND = "/id"
CHATTER_TELEMETRY_TX_UUID = "6e400004-b5a3-f393-e0a9-e50e24dcca9e"

# Raw Chatter controls являются двухбайтовым wire ABI. Human hotkeys отправляют
# их как exact bytes без configured EOL; текстовые /chat, /tele, /both и /echo
# по-прежнему идут через обычный line-oriented input path.
_HUMAN_ACTIONS = MappingProxyType(
    {
        **{
            action: SendBytes(command.encode("ascii"))
            for action, command in CHATTER_OUTPUT_MODE_COMMANDS.items()
        },
        "echo": SendBytes(CHATTER_ECHO_TOGGLE.encode("ascii")),
    }
)
_HUMAN_HOTKEYS = (
    ("1", "output_chat"),
    ("2", "output_telemetry"),
    ("3", "output_both"),
    ("c", "output_chat"),
    ("t", "output_telemetry"),
    ("b", "output_both"),
    ("e", "echo"),
)
_HUMAN_HELP_LINES = (
    "BLE 0004 telemetry is background/transcript-only; normal console follows 0003",
    "/chat /tele /both /echo /reboot are sent unchanged to Chatter",
    "/cancel /cancel all are sent unchanged to Chatter",
    "/id requests the canonical Chatter node identity",
    "/version (/firmware alias) requests firmware provenance",
    "/power and /power N query/set persisted radio power",
    "/freq and /freq MHz query/set persisted frequency",
    "/freq-oob and /freq-oob on|off control experimental frequency ranges",
    "/sf and /sf N query/set persisted spreading factor",
    "/bw and /bw kHz query/set persisted bandwidth",
    "/config and /config reset show/reset persisted settings",
    "/keeper shows current load-resistor settings and actual load state",
    "/keeper on|off and /keeper tx on|off change runtime resistor policy",
    "/keeper off-ms N and /keeper on-ms N set pause/pulse in milliseconds",
    "/keeper save|load|saved persist / apply saved / show saved settings",
    "/fhss [on|off|role master|role slave] controls frequency hopping",
    "/heartbeat and /heartbeat on|off control runtime heartbeat",
    "/diag and /diag on|off control diagnostics; /diag size N uses N=16..255",
    "/bin BASE64 is the local BINARY USER command used by profile applications",
    "TUI F5 sends a file; Esc/F6 asks to cancel; F7 background",
    "/help requests Chatter help",
    "Ctrl+T 1/c   Chatter human console: CHAT",
    "Ctrl+T 2/t   Chatter human console: TELEMETRY",
    "Ctrl+T 3/b   Chatter human console: BOTH",
    "Ctrl+T e     Chatter echo mode toggle",
    "Ctrl+T ?     full help (this list + Chatter /help)",
)
_SWEEP_ADAPTERS: Mapping[str, SweepAdapterFactory] = MappingProxyType(
    {"chatter.reliable_user": create_reliable_user_sweep_adapter}
)
_BLE_CONFIG = BleProfileConfig(
    write_characteristic=NUS_RX_UUID,
    chooser_requires_nus=True,
    receive_streams=(
        ReceiveCharacteristic(NUS_TX_UUID, "chat"),
        # 0004 опционален: отсутствие telemetry characteristic не должно
        # ронять connection; human console остаётся на standard NUS TX.
        ReceiveCharacteristic(
            CHATTER_TELEMETRY_TX_UUID,
            "telemetry",
            required=False,
        ),
    ),
)


@dataclass(frozen=True)
class ChatterProfile:
    name: str = "chatter"
    device_help_command: str | None = CHATTER_HELP_COMMAND
    default_serial_baud: int = DEFAULTS.serial.chatter_baud

    def connect_preamble(self) -> tuple[ProfileAction, ...]:
        return (SendLine(CHATTER_ID_COMMAND),)

    def human_hotkeys(self) -> tuple[tuple[str, str], ...]:
        return _HUMAN_HOTKEYS

    def human_actions(self) -> Mapping[str, ProfileAction]:
        return _HUMAN_ACTIONS

    def human_action_is_non_disruptive(self, action: ProfileAction) -> bool:
        # Классификация принадлежит контроллеру, без знания FT1 или его состояний.
        if isinstance(action, SendBytes):
            return action.data in {value.encode("ascii") for value in CHATTER_OUTPUT_MODE_COMMANDS.values()}
        if isinstance(action, SendLine):
            command = recognized_chatter_command(action.text)
            return command in {
                "/chat", "/tele", "/both", "/help", "/id", "/version", "/firmware",
                "/config", "/power", "/freq", "/freq-oob", "/sf", "/bw",
                "/keeper", "/keeper saved",
                "/fhss", "/heartbeat", "/diag", "/errors", "/radio read config", "/radio validate config",
            }
        return False

    def human_help_lines(self) -> tuple[str, ...]:
        return _HUMAN_HELP_LINES

    def human_console_streams(self) -> tuple[str, ...]:
        return ("main", "chat")

    def human_screen_text(self, text: str) -> str:
        return redact_binary_human_text(text)

    def human_line_visible(self, stream: str, line: str) -> bool:
        # Firmware отделяет machine frames пустыми строками. Они не несут
        # human output и не должны прокручивать экран после скрытого /m1.
        return (
            stream in self.human_console_streams()
            and bool(line.strip())
            and not is_binary_presentation_line(line)
        )

    def device_help_action(self) -> ProfileAction | None:
        return SendLine(CHATTER_HELP_COMMAND)

    def ble_config(self) -> BleProfileConfig | None:
        return _BLE_CONFIG

    def make_presentation(self) -> PresentationAdapter | None:
        return ChatterPresentation()

    def make_tui_panel(self) -> TuiProfilePanel | None:
        return ChatterTuiPanel()

    def make_binary_user_transport(
        self,
        send_line: BinarySendLine,
        *,
        wait_tx_outcome: BinaryWaitTxOutcome | None = None,
        cancel_tx: BinaryCancelTx | None = None,
        connection_generation: BinaryConnectionGeneration | None = None,
        timing_sink: TimingSink | None = None,
    ) -> ProfileBinaryUserAdapter | None:
        return ChatterMachineClient(
            send_line,
            radio_timing=True,
            wait_tx_outcome=wait_tx_outcome,
            cancel_tx=cancel_tx,
            connection_generation=connection_generation,
            timing_sink=timing_sink,
        )

    def recognized_command(self, line: str) -> str | None:
        return recognized_chatter_command(line)

    def sweep_adapters(self) -> Mapping[str, SweepAdapterFactory]:
        return _SWEEP_ADAPTERS


CHATTER_PROFILE = ChatterProfile()
