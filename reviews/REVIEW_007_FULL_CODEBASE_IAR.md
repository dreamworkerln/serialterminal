# Full-codebase ИАР review

REVIEW-ID: REVIEW_007
Status: COMPLETE
Verdict: RED (software source scope; один Medium функциональный дефект TUI, без Critical/High)
Date UTC: 2026-10-25
Reviewer: ZCode agent (GLM-5.3); независимый ревьюер, не автор реализации. Ядро (FT1/транспорты/сессии/agent/machine-слой, ~13K строк) прочитано рецензентом лично построчно; UI/voice/CLI слой (~5K строк) — фоновым субагентом с последующей перекрёстной проверкой ключевых находок рецензентом по коду.

## Reviewed state

Repository: https://github.com/dreamworkerln/serialterminal
Branch: dev_tui_exp_recursive_missing
Reviewed commit: [f350081b945c7b2801dd6236c23072dd61f7458e](https://github.com/dreamworkerln/serialterminal/commit/f350081b945c7b2801dd6236c23072dd61f7458e)
Base commit: N/A — snapshot review
Base selection: полный ИАР текущего HEAD по запросу оператора; diff-атрибуция не требуется
Range: snapshot
Checkout: clean (`git status --short` пуст)
Previous review: REVIEW_006 (voice Codec2, RED→TODO_064 software PASS, operator retest OPEN)
Task / TODO / spec: команда оператора «там тоже полный ИАР, с сохранением ревью по документам»; контракты: AGENT_API.md, FT1_RESUME.md, ARCHITECTURE.md, CHATTER_MACHINE_PROTOCOL_V1.md (репо-копия)

## Scope

Построчно прочитано рецензентом: весь `file_transfer/` (12 файлов, ~6.5K), `transports/{base,serial,ble_nus}`, `session.py`, `agent_core.py`, `sweep.py`, `profiles/chatter/{machine_codec,controller_lifecycle,machine_client,binary_pipeline,binary_user,radio_timing,profile,presentation}`, `settings.py`, `application_log.py`, `terminal.py` (первая половина + структура). Построчно субагентом с перекрёстной проверкой: `tui_core.py`, `cli.py`, `voice_service.py`, `voice_codec.py`, `voice_audio.py`, `file_browser.py`, `tui_file_transfer.py`, малые tui-модули.

Существенные исключения (частично/структурно, прикрыты 1448 тестами и прошлыми ревью): `transports/{bluetooth_spp,bluez_release,bluez_devices}`, `ble_discovery.py`, `bluetooth_scanner.py`, `runlog.py`, `log_redaction.py`, `device_cache.py`, `timing.py`, `profiles/chatter/{sweep,tui}`, `profiles/{base,generic}`, вторая половина `terminal.py`.

Сверки: machine-протокол ↔ `CHATTER_MACHINE_PROTOCOL_V1.md` и firmware-реализацией (read-only, как разрешено AGENTS.md); radio_timing ↔ firmware ToA/deadline-математикой (включая 115200-reference guard, совпал с Config.hpp прошивки до правок REVIEW_010).

## Findings

Критических и High дефектов не найдено. Ядро (FT1 wire/recovery/persistence, транспорты, сессия, agent JSONL, machine-клиент) — без материальных замечаний. Находки сосредоточены в human-фронтенде.

### F001 — Medium: заявленная клавиша выхода Ctrl+Q не работает в терминале по умолчанию (IXON съедает \x11)

Where: `src/serialterminal/tui_core.py:1238` (обработка `"\x11"`), `tui_core.py:1355-1363` (`run()`: cbreak без `curses.raw()` и без отключения IXON), статус-бар `tui_core.py:858-866` обещает «Ctrl+Q Quit». Grep по src: `curses.raw`/`noraw`/termios-IXON-манипуляций нет нигде.

Verified behavior: curses.wrapper ставит noecho+cbreak; cbreak не отключает программный flow control, и line discipline с включённым IXON (умолчание для свежего PTY, xterm, gnome-terminal, linux console) изымает \x11 (XON) до `get_wch`. Субагент воспроизвёл на PTY с точной production-последовательностью инициализации: после записи `\x11`+`a` приложение получило только `a`. Перекрёстно проверено рецензентом (код-пути подтверждены).

Failure scenario: оператор в любом стандартном терминале нажимает заявленный Ctrl+Q — выхода нет; попутно Ctrl+S (XOFF) замораживает вывод до Ctrl+Q. Фактический выход — только Ctrl+C (ISIG→KeyboardInterrupt, корректно обработан).

Impact: заявленная в UI единственная «мягкая» клавиша выхода нефункциональна; UX-дефект, не data-loss.

Evidence / repro: PTY-проба субагента + source inspection (места подтверждены рецензентом).

Test gap: `tests/test_tui_keyboard_pty.py` не отправляет `\x11`.

Confidence: VERIFIED.

Required acceptance: либо отключать IXON/использовать raw-режим с восстановлением termios, либо убрать Ctrl+Q из статус-бара/обработчика и задокументировать Ctrl+C как единственную клавишу выхода; добавить PTY-тест на `\x11`.

Follow-up TODO: not yet assigned

### F002 — Low: подсказка «F5 retry» для retained voice-файла ложная — F5 открывает браузер от cwd

Where: `voice_service.py:211` (`VOICE READY … · F5 retry`), `voice_service.py:480` («Voice retained for F5 retry»), `tui_core.py:1110-1135` (F5 → `browse_file(start_dir=Path.cwd())`). Кода, маршрутизирующего `ready_path` в повторный `start_send`, нет (grep `READY_FILE` — только статус).

Verified behavior: после неуспешного admit (FT1 busy) запись переходит в READY_FILE с путём в temp-каталоге; оператор по подсказке жмёт F5 и попадает в файловый браузер от cwd, а не к retained-файлу.

Impact: операторская ловушка; файл не теряется, но повторная отправка требует ручного поиска пути.

Confidence: VERIFIED (перекрёстно).

Required acceptance: либо реализовать retry retained-файла по F5, либо убрать «F5 retry» из статус-строк.

### F003 — Low: F5 (send) может блокировать UI до 10 с на TX-fence

Where: `tui_core.py:1127` (`manager.start_send` в UI-потоке) → `file_transfer/core.py` `_reserve_record` → claim → `tui_core.py:449` (`wait_tx_fence(fence, timeout=10.0)`).

Verified behavior: claim-fence синхронен; при unsettled TX предыдущей сессии curses не перерисовывается и не обрабатывает клавиши до 10 с. Голосовой admit сознательно вынесен из UI-потока (есть тест), ручной F5 — нет.

Impact: ограниченная заморозка UI в редком состоянии; данных не теряет.

Confidence: VERIFIED (путь вызова; 10 с — worst case).

Required acceptance: перенести claim в worker-поток (как voice admit) либо документировать bounded-задержку F5.

### F004 — Low: `_voice_available()` делает `shutil.which`×2 + stat на каждый кадр рендера

Where: `tui_core.py:862` (`_render`, ~10 Гц) → `tui_core.py:510` → `voice_service.py:166-170`, `voice_audio.py:199-203`.

Impact: постоянный PATH-скан/stat десятки раз в секунду весь сеанс; не correctness, фоновая нагрузка.

Confidence: VERIFIED.

Required acceptance: кэшировать результат availability с bounded TTL или пересчитывать по событию изменения возможностей.

### F005 — Low: перенос строк scrollback считается в символах, а не в ячейках (wide-char)

Where: `tui_core.py:112-119` (`visual_rows` срезает по символам).

Verified behavior: CJK/emoji (2 ячейки) дают визуально более широкую строку; отрисовка bounds-safe (хвост обрезается `fit_cells`), краша нет — некорректен только расчёт строк буфера вывода/скроллбар.

Confidence: HYPOTHESIS (механизм очевиден, живого CJK-терминала не гоняли).

Required acceptance: считать wrap по cell-width (wcwidth) в `visual_rows`; тест на wide-char.

### F006 — Low: `format_date` в файловом браузере без защиты от экстремального mtime

Where: `file_browser.py:38` (`datetime.fromtimestamp` без обработки), вызов из `draw()`.

Impact: файл с mtime вне time_t роняет отрисовку браузера; TUI живёт (ловится `_run_key_action`), выбор файла прерывается.

Confidence: HYPOTHESIS.

Required acceptance: try/except вокруг fromtimestamp с fallback-строкой.

### F007 — Low: в режиме поиска файлового браузера «лишние» клавиши (включая Ctrl+Q) глотаются

Where: `file_browser.py:244-246` + `handle_search_key` `file_browser.py:206-225`.

Impact: косметика; выход всё равно возможен через Ctrl+C (ISIG).

Confidence: VERIFIED (по коду).

### F008 — Low: `on_ft1_event` делает `display_snapshot()` (manager-lock + deepcopy) на каждое FT1-событие, включая per-chunk progress

Where: `voice_service.py:530-539`; вызов из `tui_core.py:401-406` без фильтра kinds (фильтр стоит позже, в `_event_loop`).

Impact: лишний contention на быстром линке; correctness сохраняется (bounded queue + reconciliation). На LoRa-скоростях несущественно.

Confidence: VERIFIED (код); практическое влияние HYPOTHESIS.

### F009 — Low: `C2FileEncoder.finalize` отбрасывает всю запись при нечётном хвосте PCM

Where: `voice_codec.py:302-303` → `voice_service.py:415-437` (unlink partial, IDLE).

Impact: при редком нечётном остатке pipe валидная запись теряется целиком вместо отбрасывания 1 байта (архитектурно заявлен «zero padded once» — расхождение с ARCHITECTURE.md:488-489).

Confidence: HYPOTHESIS.

Required acceptance: усечь нечётный хвост до полной PCM-пары и паддить один раз, как задокументировано.

### F010 — Info: `run_terminal_tui` всегда возвращает 0

Where: `tui.py:79`, `tui_core.py:1448`. Фатальная ошибка сессии показывается оператору и в app log, но exit code не отражает её. Похоже на осознанный design; отмечено для полноты.

## Previous findings recheck

- REVIEW_006 (voice lifecycle → TODO_064): программная часть FIXED подтверждена на месте — матрица исходов arecord (status 1 только после нашего stop-запроса, без forced fallback и с пустым stderr), bounded terminate→kill, освобождение аудио-владельца, повторный вход; всё покрыто `test_voice_lifecycle_regressions.py`. Operator retest остаётся OPEN (аппаратная проверка вне scope).
- REVIEW_003 (transfer window → TODO_053): инварианты подтверждены — адресное подтверждение отмены (transfer_id+attempt), late-Enter guard, блокировки мутаций при активной передаче, `/clear`/F4 локальны, manager close drain; покрыто `test_tui_file_transfer_window.py`/`test_tui_transfer_lifecycle.py`.
- REVIEW_004 (imported client findings → TODO_049/058-062): точечные пункты NOT_CHECKED (непересекающийся scope); релевантная части serial exclusive-lock (`transports/serial.py`, `exclusive=True`) прочитана и соответствует контракту «serial device busy».
- REVIEW_001/002 (FT1 core → TODO_043-047, 049/050): ядро перечитано в текущем виде; регрессий исходных находок не наблюдается (FT1 recovery/persistence/recursive подтверждены тестами и чтением).

## Validation and evidence

| Check / command | Exact checkpoint | Result | Evidence type / pointer / limitations |
| --- | --- | --- | --- |
| Личное построчное чтение ядра (~13K строк: FT1-стек, transports base/serial/ble_nus, session, agent_core, sweep, machine-слой профиля, binary-адаптеры, protocol) | f350081b… | PASS (материальных дефектов ядра не найдено) | executed (source inspection) |
| Построчное чтение UI/voice/CLI субагентом + перекрёстная проверка F001/F002/F003/F006 рецензентом | тот же | 1×Medium + 8×Low + 1×Info (см. Findings) | executed; PTY-репро F001 |
| Кросс-чек machine-кодека/клиента ↔ CHATTER_MACHINE_PROTOCOL_V1.md и firmware (read-only) | тот же | PASS (header 18B LE, CRC-32/ISO-HDLC, canonical base64, resync, epoch/request/2 слота, credit-семантика — соответствие) | executed |
| `python3 -m ruff check src tests …` (ruff 0.17.2) | тот же | PASS («All checks passed») | executed |
| `python -m compileall -q src serialterminal.py tools scripts` | тот же | PASS | executed |
| `python3 -m pytest -q` (повышенные разрешения по AGENTS.md) | тот же | PASS — 1448 passed in 139.97s | executed |
| Lizard complexity | тот же | NOT RUN (локально lizard недоступен; в CI non-blocking) | not run |
| Physical/BLE hardware | — | NOT RUN | вне scope |

## Assessment

Ядро SerialTerminal без материальных дефектов в проверенном scope: FT1 (wire-формат со строгой валидацией, bounded recovery с типизированными ambiguous-исходами, durable resume c flock-lease/atomic-JSON/TTL/part-budget эвикцией, recursive repair c parity-разделёнными child-ID и лимитами), транспорты (generation-guard BLE, BlueZ MTU-резолв, типизированный unknown-write, serial exclusive-lock), ManagedSession (TX-fence/outcome, cursor-семантика, сброс line-сборки на границах), agent JSONL (fence-admission для sweep/FT1, async observe с дедупом id, кооперативный shutdown), machine-клиент (точное соответствие протоколу V1, идемпотентные QUERY, ordered 2-slot pipeline). radio_timing математически сходится с firmware. Profile segregation соблюдена (запрещённые обратные зависимости не найдены).

Все находки — human-фронтенд (TUI/voice/browser). Вердикт RED обусловлен F001 (VERIFIED функциональный дефект заявленной клавиши выхода) в соответствии со сложившейся практикой реестра (реальные функциональные находки → RED → TODO); Critical/High отсутствуют, data-integrity-путей дефекты не затрагивают. Частичные области scope перечислены выше и прикрыты тестами/прошлыми ревью.

## Result

Status: COMPLETE
Verdict: RED (software source scope)
Verdict scope: программный срез `src/` на snapshot f350081b + выполненные ruff/compileall/pytest; не распространяется на hardware, lizard-complexity и документы TODO/evidence
Remaining gates: lizard NOT RUN; REVIEW_006 operator retest OPEN; REVIEW_004→TODO_049 DEFERRED unchanged
Follow-up: F001–F010 в профильные TODO по команде оператора «разбери ревью на TODO»; исходники не менялись (review-only)
