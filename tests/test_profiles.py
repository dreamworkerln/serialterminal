from serialterminal.profiles import SelectView, SendBytes, SendLine
from serialterminal.profiles.chatter import (
    CHATTER_ECHO_TOGGLE,
    CHATTER_HELP_COMMAND,
    CHATTER_ID_COMMAND,
    CHATTER_PROFILE,
)
from serialterminal.profiles.chatter.presentation import ChatterPresentation
from serialterminal.terminal import TerminalSession
from serialterminal.transports.base import Transport
from serialterminal.transports.ble_nus import NUS_RX_UUID, NUS_TX_UUID
from serialterminal.transports.serial import SerialTransport


class DummyTransport(Transport):
    @property
    def is_connected(self):
        return False

    @property
    def description(self):
        return "dummy"

    def connect(self):
        return False

    def disconnect(self):
        pass

    def read(self, size=512):
        return b""

    def write(self, data):
        pass


def test_chatter_profile_preserves_current_controller_conveniences():
    assert CHATTER_PROFILE.name == "chatter"
    assert CHATTER_PROFILE.connect_preamble() == (SendLine(CHATTER_ID_COMMAND),)
    assert CHATTER_PROFILE.device_help_action() == SendLine(CHATTER_HELP_COMMAND)
    assert CHATTER_PROFILE.human_hotkeys() == (
        ("1", "output_chat"),
        ("2", "output_log"),
        ("3", "output_both"),
        ("c", "output_chat"),
        ("l", "output_log"),
        ("t", "output_log"),
        ("b", "output_both"),
        ("e", "echo"),
    )

    actions = CHATTER_PROFILE.human_actions()
    assert actions["output_chat"] == SelectView("CHAT")
    assert actions["output_log"] == SelectView("LOG")
    assert actions["output_both"] == SelectView("BOTH")
    assert actions["echo"] == SendBytes(CHATTER_ECHO_TOGGLE.encode("ascii"))

    assert CHATTER_PROFILE.recognized_command("  /reboot  ") == "/reboot"
    assert CHATTER_PROFILE.recognized_command("  /echo x  ") is None
    assert isinstance(CHATTER_PROFILE.make_presentation(), ChatterPresentation)


def test_chatter_raw_hotkey_actions_do_not_append_configured_eol(tmp_path):
    session = TerminalSession(
        DummyTransport(),
        log_path=tmp_path / "terminal.log",
        line_ending="\r\n",
        profile=CHATTER_PROFILE,
    )
    try:
        actions = CHATTER_PROFILE.human_actions()
        assert session._profile_action_bytes(actions["echo"]) == b"\x14e"
    finally:
        session.log_file.close()


def test_chatter_profile_describes_existing_ble_layout():
    config = CHATTER_PROFILE.ble_config()
    assert config is not None
    assert config.write_characteristic == NUS_RX_UUID
    assert tuple(
        (item.uuid, item.stream, item.required)
        for item in config.receive_streams
    ) == (
        (NUS_TX_UUID, "chat", True),
    )


def test_explicit_chatter_terminal_preserves_serial_preamble(tmp_path):
    session = TerminalSession(
        DummyTransport(),
        log_path=tmp_path / "terminal.log",
        profile=CHATTER_PROFILE,
    )
    try:
        assert session.profile is CHATTER_PROFILE
        assert session._human_connect_preamble(DummyTransport()) is None
        assert session._human_connect_preamble(
            SerialTransport(device="/dev/ttyPROFILE-TEST")
        ) == b"/id\n"
    finally:
        session.log_file.close()



def test_binary_user_capability_is_profile_owned():
    from serialterminal.profiles import GENERIC_PROFILE
    from serialterminal.profiles.chatter.machine_client import ChatterMachineClient

    generic = GENERIC_PROFILE.make_binary_user_transport(lambda text: None)
    chatter = CHATTER_PROFILE.make_binary_user_transport(lambda text: None)

    assert generic is None
    assert isinstance(chatter, ChatterMachineClient)
    assert CHATTER_PROFILE.recognized_command("/bin AA==") == "/bin AA=="



def test_chatter_profile_hides_binary_presentation_but_generic_does_not():
    from serialterminal.profiles import GENERIC_PROFILE
    from serialterminal.profiles.chatter import CHATTER_PROFILE

    line = "> [BINARY] QUJDRA==\n"

    assert CHATTER_PROFILE.human_line_visible("chat", line) is False
    assert GENERIC_PROFILE.human_line_visible("main", line) is True
    assert CHATTER_PROFILE.human_screen_text("/bin QUJDRA==\n") == (
        "/bin <base64>\n"
    )
    assert GENERIC_PROFILE.human_screen_text("/bin QUJDRA==\n") == (
        "/bin QUJDRA==\n"
    )


def test_chatter_machine_frames_are_hidden_and_default_logs_redact_payload():
    from serialterminal.profiles import GENERIC_PROFILE
    from serialterminal.profiles.chatter import CHATTER_PROFILE
    from serialterminal.log_redaction import redact_base64_text
    line="/m1 QUJDRA==\n"
    assert not CHATTER_PROFILE.human_line_visible("chat",line)
    assert GENERIC_PROFILE.human_line_visible("main",line)
    assert CHATTER_PROFILE.human_screen_text(line)=="/m1 <base64>\n"
    assert redact_base64_text(line)=="/m1 <base64>\n"


def test_keeper_readonly_actions_and_mutations_are_separate():
    from serialterminal.profiles.base import SendLine
    for command in ("/keeper", "/keeper saved"):
        assert CHATTER_PROFILE.human_action_is_non_disruptive(SendLine(command))
    for command in ("/keeper on", "/keeper off", "/keeper tx on", "/keeper tx off",
                    "/keeper off-ms 10000", "/keeper on-ms 1000", "/keeper save", "/keeper load"):
        assert not CHATTER_PROFILE.human_action_is_non_disruptive(SendLine(command))


def test_frequency_plan_queries_are_safe_during_transfer():
    for command in ("/freq-limit", "/fhss ch", "/fhss range"):
        assert CHATTER_PROFILE.human_action_is_non_disruptive(SendLine(command))
    for command in ("/freq-limit on", "/freq-limit off", "/fhss ch 1",
                    "/fhss range 475 495", "/fhss on", "/fhss off", "/fhss range invalid"):
        assert not CHATTER_PROFILE.human_action_is_non_disruptive(SendLine(command))
