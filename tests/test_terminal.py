from datetime import datetime

import serialterminal.terminal as terminal_module
from serialterminal.profiles.chatter import (
    CHATTER_ECHO_TOGGLE,
    CHATTER_HELP_COMMAND,
    CHATTER_PROFILE,
)
from serialterminal.terminal import TerminalSession
from serialterminal.transports.base import ReceivedChunk, Transport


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


class DummyBleLikeTransport(DummyTransport):
    @property
    def stream_capabilities(self):
        return ("chat", "telemetry")


class FakeStdout:
    def __init__(self):
        self.writes = []
        self.flush_count = 0

    def write(self, text):
        self.writes.append(text)
        return len(text)

    def flush(self):
        self.flush_count += 1


def _chatter_session(transport, **kwargs):
    return TerminalSession(transport, profile=CHATTER_PROFILE, **kwargs)


def test_stream_visibility_and_hotkeys_are_profile_driven(tmp_path):
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )
    try:
        assert session._console_view is None
        assert session._received_visible("chat")
        assert not session._received_visible("telemetry")
        assert session._received_visible("main")
        assert len(session._build_key_bindings().bindings) == 13
    finally:
        session.log_file.close()


def test_output_hotkeys_filter_new_log_records_locally(tmp_path):
    screen = []
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
        screen_writer=screen.append,
    )
    log = ('@log {"v":1,"logger":"radio.rx","level":"WARN","ts_us":1,'
           '"priority":"background","event":"message","data":{"message":"a\u2028b"}}\n')
    chat = "< [10/9 Q100] hello\n"
    system = "[SYS] LOG override radio.rx WARN ble\n"
    try:
        payload = (log + chat + system).encode()
        session.write_received(ReceivedChunk("chat", payload))
        assert screen == [chat, system]

        for action, expected in (
            ("output_log", [log, system]),
            ("output_both", [log, chat, system]),
            ("output_chat", [chat, system]),
        ):
            session._handle_control(action)
            assert session.outgoing.empty()
            screen.clear()
            split = payload.index("\u2028".encode()) + 1
            session.write_received(ReceivedChunk("chat", payload[:split]))
            session.write_received(ReceivedChunk("chat", payload[split:]))
            assert screen == expected

        session._submit_interactive_line("/log set radio.rx WARN ble")
        assert session.outgoing.get_nowait() == "/log set radio.rx WARN ble"
        assert session._presentation.pending_count() == 0
        transcript = (tmp_path / "terminal.log").read_text()
        assert transcript.count(log.removesuffix("\n")) == 4
    finally:
        session.log_file.close()


def test_echo_hotkey_queues_chatter_control_sequence(tmp_path):
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )
    try:
        session._handle_control("echo")
        assert session.outgoing.get_nowait() == CHATTER_ECHO_TOGGLE.encode("ascii")
        transcript = (tmp_path / "terminal.log").read_text()
        assert "Chatter echo toggle queued" not in transcript
    finally:
        session.log_file.close()


def test_full_help_prints_local_hotkeys_before_requesting_controller(tmp_path):
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )
    order = []
    try:
        session._print_hotkey_help = lambda: order.append("local")

        def fake_send_line(line):
            order.append(line)
            return True

        session.send_line = fake_send_line
        session._show_full_help()
        assert order == ["local", CHATTER_HELP_COMMAND]
    finally:
        session.log_file.close()


def test_help_hotkey_is_equivalent_to_full_help(tmp_path):
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )
    try:
        session._handle_control("help")
        assert session.outgoing.get_nowait() == CHATTER_HELP_COMMAND
        transcript = (tmp_path / "terminal.log").read_text()
        assert "[serialterminal hotkeys]" in transcript
        assert "/chat /tele /both /echo /reboot" in transcript
        assert "BLE 0003 carries CHAT, SYS and JSON LOG" in transcript
        assert "full help (this list + Chatter /help)" in transcript
    finally:
        session.log_file.close()


def test_chat_prompt_erases_committed_console_echo(tmp_path, monkeypatch):
    captured = {}

    class FakePromptSession:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr(terminal_module, "PromptSession", FakePromptSession)

    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )
    try:
        prompt = session._make_prompt_session()
        assert isinstance(prompt, FakePromptSession)
        assert captured["erase_when_done"] is True
        assert captured["key_bindings"] is not None
    finally:
        session.log_file.close()


def test_human_terminal_creates_shared_timestamped_console_log(tmp_path):
    log_path = tmp_path / "terminal.log"
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=log_path,
    )
    try:
        assert session.console_path == tmp_path / "terminal.console.log"
        assert session.console_path.exists()

        assert session.send_line("/id")
        session._record_event(
            "rx",
            stream="chat",
            data=b"REA",
            text="REA",
            device_key="dummy",
        )
        assert "[O]" not in session.console_path.read_text()

        session._record_event(
            "rx",
            stream="chat",
            data=b"DY\n",
            text="DY\n",
            device_key="dummy",
        )
        session._record_event(
            "rx",
            stream="telemetry",
            data=b"MACHINE ONLY\n",
            text="MACHINE ONLY\n",
            device_key="dummy",
        )

        lines = session.console_path.read_text().splitlines()
        assert len(lines) == 2
        assert lines[0].endswith(" [s1] [I] /id")
        assert lines[1].endswith(" [s1] [O] READY")
        assert "MACHINE ONLY" not in "\n".join(lines)

        primary = log_path.read_text()
        assert "[I] /id" in primary

        for line in lines:
            timestamp = line.split(" [s1] ", 1)[0]
            parsed = datetime.fromisoformat(timestamp)
            assert parsed.utcoffset() is not None
            fraction = timestamp.split(".", 1)[1].split("+", 1)[0].split("-", 1)[0]
            assert len(fraction) == 3
    finally:
        session.log_file.close()


def test_human_console_log_escapes_control_characters_in_queued_input(tmp_path):
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )
    try:
        assert session.send_line("one\ntwo\r")
        console = session.console_path.read_text()
        assert " [s1] [I] one\\ntwo\\r\n" in console
        assert console.count("\n") == 1
    finally:
        session.log_file.close()


def test_human_primary_log_timestamps_queued_input(tmp_path):
    log_path = tmp_path / "terminal.log"
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=log_path,
    )
    try:
        assert session.send_line("hello over radio")
        primary = log_path.read_text()
        line = next(item for item in primary.splitlines() if "[I] hello over radio" in item)
        timestamp = line.split(" [s1] ", 1)[0]
        assert datetime.fromisoformat(timestamp).utcoffset() is not None
    finally:
        session.log_file.close()


def test_scanner_keeps_terminal_reconnect_paused(tmp_path, monkeypatch):
    from serialterminal import bluetooth_scanner

    observed = []
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )

    def fake_scanner():
        observed.append(session.connection_paused.is_set())
        observed.append(session.connected_event.is_set())

    monkeypatch.setattr(
        bluetooth_scanner,
        "run_interactive_scanner",
        fake_scanner,
    )

    try:
        session.connected_event.set()
        session._run_bluetooth_scanner()
        assert observed == [True, False]
        assert not session.connection_paused.is_set()
        assert not session.connected_event.is_set()
    finally:
        session.log_file.close()


def test_received_ble_chunks_are_committed_as_complete_lines(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    log_path = tmp_path / "terminal.log"
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=log_path,
    )
    try:
        first = ReceivedChunk("telemetry", b"TX HEARTBEAT seq=18")
        session._record_event(
            "rx",
            stream="telemetry",
            data=first.data,
            text="TX HEARTBEAT seq=18",
            device_key="dummy",
        )
        session.write_received(first)
        assert fake_stdout.writes == []

        second = ReceivedChunk("telemetry", b" frame=12B\n")
        session._record_event(
            "rx",
            stream="telemetry",
            data=second.data,
            text=" frame=12B\n",
            device_key="dummy",
        )
        session.write_received(second)

        assert fake_stdout.writes == []
        primary = log_path.read_text()
        assert "[O telemetry] TX HEARTBEAT seq=18 frame=12B" in primary
        assert fake_stdout.flush_count == 0
    finally:
        session.log_file.close()


def test_received_utf8_survives_ble_notification_boundary(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )
    try:
        text = "[ME] апршщдзжзжзхэ\n"
        encoded = text.encode("utf-8")

        prefix = "[ME] апршщдз".encode("utf-8")
        cut = len(prefix) + 1
        session.write_received(ReceivedChunk("chat", encoded[:cut]))
        session.write_received(ReceivedChunk("chat", encoded[cut:]))

        rendered = "".join(fake_stdout.writes)
        assert rendered == text
        assert "�" not in rendered

        # write_received() is presentation-only; durable RX logging is driven
        # by ManagedSession's completed logical-line notifier.
        assert "�" not in rendered
    finally:
        session.log_file.close()


def test_utf8_decoder_state_is_separate_per_ble_stream(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    log_path = tmp_path / "terminal.log"
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=log_path,
    )
    try:
        letter = "ж".encode("utf-8")

        session.write_received(ReceivedChunk("chat", letter[:1]))
        session.write_received(ReceivedChunk("telemetry", b"T\n"))
        session.write_received(ReceivedChunk("chat", letter[1:] + b"\n"))

        assert "".join(fake_stdout.writes) == "ж\n"
        assert "�" not in "".join(fake_stdout.writes)
        assert "T\n" in log_path.read_text()
    finally:
        session.log_file.close()


def test_trimmed_command_is_visible_and_queued_unchanged(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    session = _chatter_session(DummyBleLikeTransport(), log_path=tmp_path / "terminal.log")
    try:
        session._submit_interactive_line("  /reboot  ")

        assert "".join(fake_stdout.writes) == "  /reboot  \n"
        assert session.outgoing.get_nowait() == "  /reboot  "
        assert session._presentation.pending_count() == 0
        assert "  /reboot  \n" in (tmp_path / "terminal.log").read_text()
    finally:
        session.log_file.close()


def test_unknown_command_like_text_remains_original_pending_payload(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    session = _chatter_session(DummyBleLikeTransport(), log_path=tmp_path / "terminal.log")
    try:
        line = "  /echo x  "
        session._submit_interactive_line(line)

        assert fake_stdout.writes == []
        assert session.outgoing.get_nowait() == line
        assert session._presentation.pending_count() == 1
        assert line + "\n" in (tmp_path / "terminal.log").read_text()
    finally:
        session.log_file.close()


def test_successful_payload_appears_once_as_firmware_marker(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    log_path = tmp_path / "terminal.log"
    session = _chatter_session(DummyBleLikeTransport(), log_path=log_path)
    try:
        session._submit_interactive_line("hello")
        assert fake_stdout.writes == []
        assert session.outgoing.get_nowait() == "hello"
        session._presentation.mark_sent("hello")

        session.write_received(ReceivedChunk("chat", b"> hello\n"))

        assert "".join(fake_stdout.writes) == "> hello\n"
        assert session._presentation.pending_count() == 0
        transcript = log_path.read_text()
        assert transcript.count("hello\n") == 2
    finally:
        session.log_file.close()


def test_rejected_payload_is_revealed_plain_before_firmware_failure(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    log_path = tmp_path / "terminal.log"
    session = _chatter_session(DummyBleLikeTransport(), log_path=log_path)
    try:
        session._submit_interactive_line("hello")
        assert session.outgoing.get_nowait() == "hello"
        session._presentation.mark_sent("hello")

        session.write_received(
            ReceivedChunk(
                "chat",
                b"[SYS] RADIO UNAVAILABLE, message not sent\n",
            )
        )

        assert "".join(fake_stdout.writes) == (
            "hello\n[SYS] RADIO UNAVAILABLE, message not sent\n"
        )
        assert session._presentation.pending_count() == 0
        transcript = log_path.read_text()
        assert transcript.count("hello\n") == 1
        assert "[SYS] RADIO UNAVAILABLE, message not sent\n" in transcript
    finally:
        session.log_file.close()


def test_split_rejection_waits_for_complete_line_then_reveals_payload(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    session = _chatter_session(DummyBleLikeTransport(), log_path=tmp_path / "terminal.log")
    try:
        session._submit_interactive_line("hello")
        assert session.outgoing.get_nowait() == "hello"
        session._presentation.mark_sent("hello")

        session.write_received(ReceivedChunk("chat", b"[SYS] RADIO UNAV"))
        assert fake_stdout.writes == []

        session.write_received(
            ReceivedChunk("chat", b"AILABLE, message not sent\n")
        )
        assert "".join(fake_stdout.writes) == (
            "hello\n[SYS] RADIO UNAVAILABLE, message not sent\n"
        )
    finally:
        session.log_file.close()


def test_interleaved_telemetry_does_not_duplicate_pending_payload(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    log_path = tmp_path / "terminal.log"
    session = _chatter_session(DummyBleLikeTransport(), log_path=log_path)
    try:
        session._submit_interactive_line("hello")
        assert session.outgoing.get_nowait() == "hello"
        session._presentation.mark_sent("hello")

        session.write_received(ReceivedChunk("telemetry", b"TX USER seq=7 OK\n"))
        session.write_received(ReceivedChunk("chat", b"> hello\n"))

        assert "".join(fake_stdout.writes) == "> hello\n"
        assert "TX USER seq=7 OK\n" in log_path.read_text()
        assert session._presentation.pending_count() == 0
    finally:
        session.log_file.close()


def test_disconnect_reveals_sent_pending_payload_without_relogging(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    log_path = tmp_path / "terminal.log"
    session = _chatter_session(DummyBleLikeTransport(), log_path=log_path)
    try:
        session._submit_interactive_line("hello")
        assert session.outgoing.get_nowait() == "hello"
        session._presentation.mark_sent("hello")

        session._reveal_sent_presentations()

        assert "".join(fake_stdout.writes) == "hello\n"
        assert session._presentation.pending_count() == 0
        assert log_path.read_text().count("hello\n") == 1
    finally:
        session.log_file.close()



def test_human_logs_redact_binary_base64_by_default(tmp_path):
    log_path = tmp_path / "terminal.log"
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=log_path,
    )
    try:
        assert session.send_line("/bin QUJDRA==")
        session._record_event(
            "rx",
            stream="chat",
            data=b"> [BINARY] QUJDRA==\n",
            text="> [BINARY] QUJDRA==\n",
            device_key="dummy",
        )
        session.write_received(
            ReceivedChunk("chat", b"> [BINARY] QUJDRA==\n")
        )

        primary = log_path.read_text(encoding="utf-8")
        console = session.console_path.read_text(encoding="utf-8")
        assert "QUJDRA==" not in primary
        assert "QUJDRA==" not in console
        assert "/bin <base64>" in primary
        assert "/bin <base64>" in console
        assert "[BINARY] <base64>" in primary
        assert "[BINARY] <base64>" in console
    finally:
        session.log_file.close()


def test_human_log_base64_opt_in_keeps_raw_payloads(tmp_path):
    log_path = tmp_path / "terminal.log"
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=log_path,
        log_base64=True,
    )
    try:
        assert session.send_line("/bin QUJDRA==")
        session._record_event(
            "rx",
            stream="chat",
            data=b"> [BINARY] QUJDRA==\n",
            text="> [BINARY] QUJDRA==\n",
            device_key="dummy",
        )
        assert "QUJDRA==" in log_path.read_text(encoding="utf-8")
        assert "QUJDRA==" in session.console_path.read_text(encoding="utf-8")
    finally:
        session.log_file.close()



def test_chatter_binary_presentation_is_not_rendered_on_human_screen(
    tmp_path,
    monkeypatch,
):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )
    try:
        session.write_received(
            ReceivedChunk("chat", b"> [BINARY] QUJDRA==\n")
        )
        session.write_received(
            ReceivedChunk(
                "chat",
                b"< [-116/-18 Q87] [BINARY] QUJDRA==\n",
            )
        )
        assert fake_stdout.writes == []
    finally:
        session.log_file.close()


def test_chatter_local_bin_command_is_redacted_on_screen_even_with_raw_log_opt_in(
    tmp_path,
    monkeypatch,
):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)
    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
        log_base64=True,
    )
    try:
        session._submit_interactive_line("/bin QUJDRA==")

        assert "".join(fake_stdout.writes) == "/bin <base64>\n"
        assert session.outgoing.get_nowait() == "/bin QUJDRA=="
        assert "QUJDRA==" in (tmp_path / "terminal.log").read_text(
            encoding="utf-8"
        )
    finally:
        session.log_file.close()



def test_human_presentation_queue_recovers_after_controller_reboot_without_disconnect(
    tmp_path, monkeypatch
):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)

    session = _chatter_session(
        DummyBleLikeTransport(),
        log_path=tmp_path / "terminal.log",
    )
    try:
        for text in ("one", "two", "three", "four"):
            session._submit_interactive_line(text)
            assert session.outgoing.get_nowait() == text
            session._presentation.mark_sent(text)

        assert session._presentation.pending_count() == 4

        session.write_received(
            ReceivedChunk(
                "chat",
                b"[SYS] RADIO FATAL RX_RESTART after TX (-16), rebooting\n",
            )
        )

        assert session._presentation.pending_count() == 0
        rendered = "".join(fake_stdout.writes)
        for text in ("one\n", "two\n", "three\n", "four\n"):
            assert text in rendered

        session._submit_interactive_line("after-reset")
        assert session.outgoing.get_nowait() == "after-reset"
        assert session._presentation.pending_count() == 1
        assert "pending presentation queue full" not in "".join(fake_stdout.writes)
    finally:
        session.log_file.close()


def test_human_terminal_renders_serial_busy_connect_error(tmp_path):
    output = []
    session = _chatter_session(
        DummyTransport(),
        log_path=tmp_path / "terminal.log",
        screen_writer=output.append,
    )
    try:
        session.on_connect_failed(
            "serial:/dev/fake @ 115200",
            "serial device busy: /dev/fake",
        )

        assert output == ["serial device busy: /dev/fake\n"]
        assert "serial device busy: /dev/fake" in (
            tmp_path / "terminal.log"
        ).read_text()
    finally:
        session.log_file.close()


def test_keeper_commands_echo_immediately_without_using_user_presentation_slots(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)
    session = _chatter_session(DummyBleLikeTransport(), log_path=tmp_path / "terminal.log")
    try:
        commands = ["/keeper", "/keeper on", "/keeper off", "/keeper tx on", "/keeper tx off",
                    "/keeper off-ms 10000", "/keeper on-ms 1000", "/keeper save",
                    "/keeper load", "/keeper saved", "/keeper nonsense"]
        for _ in range(3):
            for command in commands:
                session._submit_interactive_line(command)
                assert session.outgoing.get_nowait() == command
                assert session._presentation.pending_count() == 0
                session.write_received(ReceivedChunk("chat", b"[SYS] KEEPER enabled=ON tx=OFF off_ms=10000 on_ms=1000\n"))
        text = "".join(fake_stdout.writes)
        for command in commands:
            assert (command + "\n") in text
        assert "pending presentation queue full" not in text
        session._submit_interactive_line("ordinary text")
        assert session.outgoing.get_nowait() == "ordinary text"
        assert session._presentation.pending_count() == 1
    finally:
        session.close_logs()


def test_keeper_bypasses_full_presentation_queue_without_discarding_real_user_waiters(tmp_path, monkeypatch):
    fake_stdout = FakeStdout()
    monkeypatch.setattr(terminal_module.sys, "stdout", fake_stdout)
    session = _chatter_session(DummyBleLikeTransport(), log_path=tmp_path / "terminal.log")
    try:
        for text in ("one", "two", "three", "four"):
            session._submit_interactive_line(text)
            assert session.outgoing.get_nowait() == text
            session._presentation.mark_sent(text)
        assert session._presentation.pending_count() == 4
        for command in ("/keeper", "/keeper off", "/keeper saved", "/keeper nonsense"):
            session._submit_interactive_line(command)
            assert session.outgoing.get_nowait() == command
            assert session._presentation.pending_count() == 4
        assert "pending presentation queue full" not in "".join(fake_stdout.writes)
        session.write_received(ReceivedChunk("chat", b"> one\n"))
        assert session._presentation.pending_count() == 3
        session._submit_interactive_line("five")
        assert session.outgoing.get_nowait() == "five"
        assert session._presentation.pending_count() == 4
    finally:
        session.close_logs()
