from serialterminal.profiles.chatter import CHATTER_PROFILE
from serialterminal.terminal import TerminalSession
from serialterminal.transports.base import Transport


class DummyBleLikeTransport(Transport):
    @property
    def is_connected(self):
        return False

    @property
    def description(self):
        return "dummy"

    @property
    def stream_capabilities(self):
        return ("chat", "telemetry")

    def connect(self):
        return False

    def disconnect(self):
        pass

    def read(self, size=512):
        return b""

    def write(self, data):
        pass


def test_ble_session_uses_profile_console_streams(tmp_path):
    session = TerminalSession(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
        profile=CHATTER_PROFILE,
    )
    try:
        assert not hasattr(session, "view_mode")
        assert session._received_visible("chat")
        assert not session._received_visible("telemetry")
        assert session._received_visible("main")
    finally:
        session.log_file.close()

def test_chatter_local_commands_are_echoed_and_queued_uniformly(
    tmp_path, capsys, monkeypatch
):
    session = TerminalSession(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
        profile=CHATTER_PROFILE,
    )
    sent = []
    monkeypatch.setattr(
        session,
        "send_line",
        lambda line: sent.append(line) or True,
    )
    monkeypatch.setattr(
        session,
        "_show_full_help",
        lambda: (_ for _ in ()).throw(
            AssertionError("typed /help must not expand SerialTerminal help")
        ),
    )
    try:
        session._submit_interactive_line("/help")
        session._submit_interactive_line("/version")
        session._submit_interactive_line("/firmware")
        session._submit_interactive_line("/power")
        session._submit_interactive_line("/power 20")
        session._submit_interactive_line("/freq 480.355")
        session._submit_interactive_line("/freq-limit on")
        session._submit_interactive_line("/sf 9")
        session._submit_interactive_line("/bw 31.25")
        session._submit_interactive_line("/config reset")
        session._submit_interactive_line("/heartbeat off")
        session._submit_interactive_line("/diag")
        session._submit_interactive_line("/diag size 100")
        session._submit_interactive_line("/diag size 1")
        session._submit_interactive_line("/diag off")
        session._submit_interactive_line("/freq-limit")
        session._submit_interactive_line("/freq-limit off")
        session._submit_interactive_line("/fhss ch")
        session._submit_interactive_line("/fhss ch 4")
        session._submit_interactive_line("/fhss range")
        session._submit_interactive_line("/fhss range 475.125 482.875")
        session._submit_interactive_line("/fhss range broken")
        session._submit_interactive_line("/fhss on")

        assert capsys.readouterr().out == (
            "/help\n/version\n/firmware\n"
            "/power\n/power 20\n/freq 480.355\n"
            "/freq-limit on\n/sf 9\n/bw 31.25\n/config reset\n"
            "/heartbeat off\n/diag\n/diag size 100\n"
            "/diag size 1\n/diag off\n"
            "/freq-limit\n/freq-limit off\n/fhss ch\n/fhss ch 4\n"
            "/fhss range\n/fhss range 475.125 482.875\n/fhss range broken\n/fhss on\n"
        )
        assert sent == [
            "/help",
            "/version",
            "/firmware",
            "/power",
            "/power 20",
            "/freq 480.355",
            "/freq-limit on",
            "/sf 9",
            "/bw 31.25",
            "/config reset",
            "/heartbeat off",
            "/diag",
            "/diag size 100",
            "/diag size 1",
            "/diag off",
            "/freq-limit",
            "/freq-limit off",
            "/fhss ch",
            "/fhss ch 4",
            "/fhss range",
            "/fhss range 475.125 482.875",
            "/fhss range broken",
            "/fhss on",
        ]
        assert session._presentation is not None
        assert session._presentation.pending_count() == 0
    finally:
        session.log_file.close()
