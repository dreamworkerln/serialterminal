# TODO inventory

This file is the authoritative current-state index for engineering TODOs in this project.

## REVIEW_004 imported client triage — 2026-10-21

Общий Chatter REVIEW_006 зарегистрирован здесь как REVIEW_004 (тот же проход).
Client snapshot соответствует committed `a34631e861d1477c48f5ad2bc15dad15564f73f6`:
277/277 files. Verdict RED; supplied Windows results отделены от локальной
SHA/source сверки. При импорте rerun/fixes не выполнялись; последующая реализация
TODO_058 и её собственная software validation зафиксированы ниже.

### [TODO_058 — Достоверный разбор локального lifecycle Chatter](todos/TODO_058_CHATTER_LOCAL_LIFECYCLE_GRAMMAR.md)

Status: IMPLEMENTED / SOFTWARE VALIDATION PASS / INDEPENDENT RE-REVIEW OPEN; REVIEW_004/F001 = Chatter REVIEW_006/F001.
Один profile-owned parser локальных boot/reset/READY строк используется machine,
legacy, PHY cache и human presentation. USER/echo/quotes, включая first:, не
освобождают pending; цитаты output-mode response не восстанавливают ready.
Exact BASE+patch от `a34631e861d1477c48f5ad2bc15dad15564f73f6` сохранён в TODO.
83 regression cases PASS (BASE: 72 FAIL / 11 PASS); все software check-команды
workflow локально: compile/Ruff PASS, полный pytest 1374 PASS без skip; Lizard
advisory WARNING, новых threshold violations нет. New collection guard включён
в общий pytest. Independent re-review OPEN; hardware/commit/push не выполнялись.
TODO_051 остаётся отдельным инфраструктурным scope, старые FT1 hardware gates OPEN.

### [TODO_059 — Ownership queued TX при смене устройства](todos/TODO_059_TX_QUEUE_TARGET_OWNERSHIP.md)

Status: OPEN / P1; REVIEW_004/F003 = Chatter REVIEW_006/F003.
Queued item сохраняет ownership физической цели. Switch безопасно завершает/отменяет старую очередь либо ждёт разрешения операций. Уже начатая запись учитывается отдельно; команда A не уходит B.
Implementation/acceptance OPEN; validation gates перечислены в задаче.

### [TODO_060 — Неоднозначный первый BLE write без replay](todos/TODO_060_BLE_FIRST_WRITE_AMBIGUITY.md)

Status: OPEN / P1; REVIEW_004/F005 = Chatter REVIEW_006/F005.
Ошибка после потенциального submission первого chunk даёт TransportWriteOutcomeUnknown; session не replay логическую запись. Retryable остаются только доказанные pre-write failures.
Implementation/acceptance OPEN; validation gates перечислены в задаче.

### [TODO_061 — Платформенный расчёт ширины TUI](todos/TODO_061_WINDOWS_TUI_DISPLAY_WIDTH.md)

Status: OPEN / P2; REVIEW_004/F007 = Chatter REVIEW_006/F007.
Импорт и штатный запуск Windows TUI работают; Linux и ASCII/combining/wide/Unicode width сохраняют semantics соответствующего terminal backend.
Implementation/acceptance OPEN; validation gates перечислены в задаче.

### [TODO_062 — Освобождение ресурсов при failed open](todos/TODO_062_AGENT_OPEN_EXCEPTION_SAFE_OWNERSHIP.md)

Status: OPEN / P2; REVIEW_004/F008 = Chatter REVIEW_006/F008.
Все ресурсы имеют exception-safe owner от создания до передачи зарегистрированной session. Partial open освобождает свои ресурсы; конкурентный loser не закрывает winner.
Implementation/acceptance OPEN; validation gates перечислены в задаче.

SPP F004 дополняет OPEN TODO_013. Windows FT1 F006 дополняет TODO_049;
DEFERRED по решению оператора сохранён. Next new thematic TODO ID: `TODO_075`.

## DS-FHSS

- [TODO_074 — Chatter: команды частотного плана](todos/TODO_074_CHATTER_FHSS_PLAN.md) — IMPLEMENTED. Проверка на двух нодах открыта совместно с Chatter TODO_070.

Задача экспериментальной ветки. Выполняется параллельно с изменениями Chatter; приоритеты основных веток ведутся отдельно.

- [TODO_067 — SerialTerminal — доступность управления при потере связи](todos/TODO_067_FHSS_LINK_LOSS_TUI_CONTROL.md) — OPEN.
- [TODO_068 — Граница поколения соединения SerialTerminal](todos/TODO_068_TRANSPORT_CONNECTION_GENERATION.md) — CLOSED, CI, BLE reconnect и USB unplug PASS.
- [TODO_069 — Результат первого BLE GATT write](todos/TODO_069_BLE_GATT_WRITE_OUTCOME.md) — CLOSED, первый GATT exception и полный CI.
- [TODO_070 — Ограничение ожидания USB TX при закрытии](todos/TODO_070_USB_WRITE_DRAIN_SHUTDOWN.md) — CLOSED, CI и USB unplug под записью PASS.
- [TODO_071 — Бинарный MISSING с нумерацией частей](todos/TODO_071_FT1_REPAIR_REQUEST_EFFICIENCY.md) — IMPLEMENTED как экспериментальный режим. Сборка, повторы и сравнение с MRF2 проверены в модели. Аппаратная проверка и смена режима по умолчанию OPEN.
- [TODO_072 — Проверка полноты на END без перебора индексов](todos/TODO_072_FT1_END_COMPLETENESS.md) — CLOSED. Линейный проход убран, регрессия и 1481 тест в локальном CI PASS.
- [TODO_073 — Локализация повреждённого DATA для досылки](todos/TODO_073_FT1_DATA_CORRUPTION_LOCALIZATION.md) — OPEN. Выбрать способ локализации, сохранить итоговую верификацию файла.


## Active

### TODO_066 — [Исходящие сообщения и восстановление presentation queue](todos/TODO_066_HUMAN_TX_PRESENTATION_AND_QUEUE_RECOVERY.md)

Status: OPEN / PARTIAL: keeper fix implemented; general design/recovery NOT STARTED. После /keeper,
который нода распознавала, а ST считал USER, заполнились 4 presentation slots и
заблокировался обычный ввод. Нужны устойчивость при рассинхронизации command/
payload classification, finite/recoverable ожидания и понятные исходящие статусы
с момента Enter; queued/written/node/RF/delivery не смешивать. Узкий keeper
classification/local-echo fix выполнен в коммите с записью 2026-11-10
(parent `f350081b945c7b2801dd6236c23072dd61f7458e`); общую задачу он не закрывает.
Validation 2026-11-10: полный pytest 1472 PASS, compileall/Ruff PASS;
UI/recovery semantics сначала обсудить; hardware/operator retest OPEN.


### TODO_065 — [todos/TODO_065_TUI_CONCURRENT_OPERATIONS.md](todos/TODO_065_TUI_CONCURRENT_OPERATIONS.md)

Status: OPEN / P2. Отдельно разобрать совместные операции TUI: playback + F5/file
browser + FT1, приоритет окон, background indicators и адресацию Esc/Enter/Cancel.
Сохранять разрешённые сочетания; не заменять координацию blanket-запретом.
Implementation/validation NOT STARTED; оператор отложил эту работу до проверки
текущих voice panels. Новая панель/Cancel не закрывают этот TODO.

### TODO_064 — [todos/TODO_064_CODEC2_VOICE_LIFECYCLE_FIXES.md](todos/TODO_064_CODEC2_VOICE_LIFECYCLE_FIXES.md)

Status: IMPLEMENTED / SOFTWARE PASS / OPERATOR RETEST OPEN / P1.
REVIEW_006/F001–F005 fixes plus correction for normal arecord 1.2.6 SIGINT status 1.
The new production-classifier regression fails before correction; voice subset 39 PASS,
full pytest 1419 PASS / 124.20 s, compile/Ruff PASS, Lizard advisory WARNING.
Current BASE+patch and separate correction evidence are linked in TODO_064; initial
old/new differential evidence is preserved. Restart both ST before operator F12
microphone retest. TODO_063 full audio/radio gates remain OPEN. No commit/push/GitHub CI.

### TODO_063 — [todos/TODO_063_CODEC2_VOICE_MESSAGES.md](todos/TODO_063_CODEC2_VOICE_MESSAGES.md)

Status: IMPLEMENTED / LOCAL SOFTWARE VALIDATION PASS / CLEAN-ENV CI REQUIRED / REAL INTEGRATION OPEN

Operator-selected next integration: store-and-forward Codec2 voice messages in the
human TUI. The requested red recording panel and neutral preparation-to-FT1 handoff
are implemented; full local pytest 1432 PASS, operator visual/audio retest OPEN. F12 toggle records 8 kHz mono PCM directly into standard Codec2 3200
`*.stvoice.c2`; the finalized file is sent by the existing FT1 manager. Verified RX
completion uses the original wire filename plus validated `.c2` content and durable
`final_path` before asynchronous playback. Codec/audio stay in an application layer;
no concrete-profile branch, firmware change, FT1 wire change or realtime voice is in
this TODO. Planning checkpoint `184fabfb8088b5b3568a26883c0a71159468864e`;
implementation is now present from base `989118042f2c4030bcde8bc328540ac67e14faed`.
REVIEW_006/F001–F005 tracked by TODO_064 (F003 corrected in software, operator F12 retest open); real audio/radio
gates below remain open. REVIEW_005/F001–F003 are implemented as retained READY_FILE + normal F5 retry,
worker-side admission with early-terminal/lifetime handling, and mutually exclusive
local capture/playback with deferred autoplay/F12 busy. The first version intentionally
has no arbitrary recording duration/byte cap or auto-send; second F12 finalizes. Agent
JSONL, FT1 wire/radio and firmware remain unchanged. Local isolated voice tests and
compileall pass; clean-env CI plus exact SDK/real audio and paired-radio gates remain.

### TODO_057 — [todos/TODO_057_NODE_RUNTIME_STATUS.md](todos/TODO_057_NODE_RUNTIME_STATUS.md)

Status: OPEN / external firmware implementation / hardware validation OPEN

Operator requested a full read-only node readiness/current-work query before file
runs. Existing M1 STATUS exposes interface credits/counters, not radio readiness or
scheduler activity. Runner records this gate as SKIPPED with its evidence boundary;
SF/BW/power/frequency config and register validation remain separate mandatory gates.
Firmware implementation requires a separate firmware task. No firmware changes or
physical-node status validation in this SerialTerminal source task.

### TODO_056 — [todos/TODO_056_FT1_MISSING_PARTIAL_RECOVERY.md](todos/TODO_056_FT1_MISSING_PARTIAL_RECOVERY.md)

Status: IMPLEMENTED / SOFTWARE VALIDATION PASS / HARDWARE VALIDATION OPEN

Operator's paired BLE 2.png attempt hit a valid suspended RX manifest whose .part
was absent; restored sender ID remained trapped in storage_failed on each retry.
Matching receiving/suspended missing-part recovery now durably resets proof before
creating an empty part and returns RESUME 0 under the same ID. Rollback and cached
suspended runtime progress cannot resurrect old received ranges; existing useful
partials, quarantine/publishing, unsafe paths and live owners remain protected.
Byte-budget cleanup now removes manifest before bytes; the prior process-interruption
window is source-confirmed, but not proven as the cause in the historical log.
13 new cases: baseline 9 FAIL / 4 PASS; fixed relevant subset 212 PASS; full suite
1131 PASS / 110.48 s, no skips. Compile/changed-file Ruff/diff/comment review PASS;
full Ruff retains 3 baseline F401. Exact cumulative source/test patch, logs and
software evidence are recorded in the TODO/journal. Restart both ST and retry F5
without manual journal cleanup for physical acceptance. No hardware run, firmware
change, source commit/push/merge or CI; TODO remains open for hardware validation.

### TODO_055 — [todos/TODO_055_CHATTER_USB_STARTUP_IDENTITY.md](todos/TODO_055_CHATTER_USB_STARTUP_IDENTITY.md)

Status: IMPLEMENTED / SOFTWARE VALIDATION PASS / HARDWARE VALIDATION OPEN

Intermittent human Chatter TUI USB startup identity: saved logs show an initial
`gB/id` concatenation and another preamble-written/no-NODE startup; manual `/id`
recovers canonical identity. Profile-owned polling now retries the read-only query
at 1-second intervals, up to 3 times after the preamble, stopping on NODE. BLE,
generic, classic and JSONL initialization retain their behavior. F2 identity seeding
runs before receive resumes, fixing a separate fast-response overwrite race.
New regressions: 8 FAIL / 2 PASS at baseline; fixed subset 93 PASS; final full suite
1118 PASS / 109.85 s, no skips. Changed-file Ruff/compile/diff/comment review PASS;
full Ruff has the same 3 baseline F401. Exact cumulative source/test patch SHA256
and copied historical log evidence are recorded in the TODO/journal. No physical
startup revalidation, firmware work, commit, push or CI; hardware gate remains open.

### TODO_053 — [todos/TODO_053_TUI_FILE_TRANSFER_WINDOW_LIFECYCLE.md](todos/TODO_053_TUI_FILE_TRANSFER_WINDOW_LIFECYCLE.md)

Status: IMPLEMENTED / operator hardware validation OPEN

Follow-up to TODO_052 and REVIEW_003/F001–F004. Runtime-owned, attempt-bound
window modes; no F7 for suspended/unowned history; same-ID readmission and real
recovery restore foreground. One compact background line, one ROOT snapshot per
redraw, lifecycle chat summaries. Latest operator rule supersedes local-cancel
autoclose in TODO_052: only success autocloses; cancel/error stay until Esc.
Original base regressions: 12 FAIL / 7 PASS. Final full software pass: 1081 PASS /
103.18 s; TUI/PTY subset 197 PASS; compile/diff/comment review PASS. Full Ruff has
the same 3 baseline F401, no new findings. Exact source/test patch and evidence
are recorded in TODO_053. Operator performs hardware validation; no hardware run here.

### TODO_052 — [todos/TODO_052_TUI_FILE_TRANSFER_PROGRESS.md](todos/TODO_052_TUI_FILE_TRANSFER_PROGRESS.md)

Status: IMPLEMENTED / hardware validation OPEN

The window lifecycle/cancel/background refinements below are superseded by
TODO_053's latest operator contract; historical software/hardware evidence remains.

Wide centered internal TUI ROOT progress window, resize/Unicode filename layout
and dedicated Dracula palette implemented. F10 removed with no replacement key.
Esc/F6 asks for cancellation: No left / Yes right,
default Yes, arrows/Enter; repeat Esc continues. F7 hides/shows the frame; F8
mouse/selection/scroll remains unchanged. Late confirmation cannot cancel a newer
ROOT. Ordinary Enter/output selection preserves manager/session/transfer identity;
profile-owned classification rejects radio mutations/RF text/device/profile changes
until completion/cancel. Filename UTF-8 preflight rejects over-budget names before
preparation/claim/journal (Chatter: 162 bytes), with a console error.
Selector redraw regression fixed: linear Unicode layout; 240×60 render 974→22 ms,
real PTY arrows 29–32 ms. Deterministic regression fails on the old implementation.
Success automatically closes progress/header. F7 toggles active transfers only;
terminal windows cannot be reopened.
TUI `/clear` is the local F4 alias, available during active/settling FT1 without
controller TX. F9 help includes it; bottom shortcuts start with `F4 Clear`.
 Each ROOT terminal event writes one white chat
status (TX/RX, filename, success/failure/user cancel and failure reason), independently
of window visibility/closure. Recursive service results do not create false success.
Accepted local cancellation closes progress without a second Esc (TX/RX, including
asynchronous cleanup); terminal compact headers are hidden. Result stays in chat/history.
Rejected cancellation and other failed/cancelled outcomes stay visible; cleanup
failure reopens the overlay. Success during confirmation retains a visible stale-input guard.
Full pytest after local /clear/F4/help: 1054 PASS / 98.08 s, no skips;
compile and changed-file Ruff PASS. Selected TUI/window/real curses PTY: 165 PASS.
An initial unrelated observe-test race (65 RX + one background TX) and successful
isolated/full reruns are recorded in TODO_052; agent/test code was not changed. Regression first failed on both TX/RX;
real curses/PTY checks both roles, plus asynchronous RX settlement/error cases.
Full Ruff has
three base-HEAD F401; full CI parity remains TODO_051. Exact runtime/test
fingerprints and PTY/bad_logs replay evidence are in the TODO.
Luna task: `/home/dream/coding/luna_runs/017_tui_file_transfer`, specification and
offline plan check ready; PTY hardware harness not implemented, execution guarded.
Physical TUI TX/RX + RESULT/cancel validation remains OPEN. No hardware run here.

### TODO_051 — [todos/TODO_051_LOCAL_GITHUB_CI_PARITY.md](todos/TODO_051_LOCAL_GITHUB_CI_PARITY.md)

Status: OPEN

Goal: one shared full CI entrypoint and identical local/GitHub checks, arguments,
dependencies and skip/blocking policy. Current pytest discovers the common suite,
but local compile/lint docs omit some GitHub paths and GitHub installs dev without
the local BLE extra; DBus-dependent mock tests can skip when dependencies are absent.
Finding checkpoint: `dev_tui_exp_recursive_missing@ee9e954339f37a541f303aeec98d560b09794758`
plus existing local changes. Configuration inspection only; no tests or fixes run.

### TODO_011 — `todos/TODO_011_CHATTER_PRESENTATION_CORRELATION.md`

Status: OPEN

Goal: make Chatter human presentation correlate queue-full and cancellation outcomes with the correct one or many pending submissions instead of resolving one FIFO item for every failure-like line.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`.

### TODO_012 — `todos/TODO_012_SPP_CAPABILITY_CACHE_UNKNOWN.md`

Status: OPEN

Goal: preserve prior definitive SPP capability and RFCOMM channel across a transient UNKNOWN probe while retaining truthful newest probe diagnostics.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`.

### TODO_013 — `todos/TODO_013_SERIAL_SPP_WRITE_AMBIGUITY.md`

Status: OPEN

Goal: prevent reconnect-safe automatic retry from blindly repeating Serial/SPP writes whose side effects may already have partially occurred.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`; REVIEW_004/F004 добавил supplied partial/full-before-error SPP replay software repro на `a34631e861d1477c48f5ad2bc15dad15564f73f6`. Physical duplicate не заявляется.

### TODO_014 — `todos/TODO_014_TERMINAL_CANONICAL_LINE_ASSEMBLY.md`

Status: OPEN

Goal: remove the human frontend's semantically different line parser so controller/presentation reasoning uses the same canonical logical-line semantics as `ManagedSession`.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`. The later BLE burst anomaly is tracked separately in `TODO_024`: its raw `RX chat` evidence already contains missing byte ranges, so it must not be misattributed to this line-assembly cleanup.

### TODO_015 — `todos/TODO_015_PROFILE_PREAMBLE_SCOPE.md`

Status: OPEN

Goal: resolve the architecture mismatch between profile-owned connect preamble semantics and the human frontend's concrete-transport-specific preamble suppression.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`; design/ownership ambiguity, no behavior change selected yet.

### TODO_016 — `todos/TODO_016_BLE_RX_LIFECYCLE_BOUNDARY.md`

Status: OPEN

Goal: prevent BLE RX bytes buffered under one connection generation from being silently delivered across a disconnect/reconnect lifecycle boundary.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`; static lifecycle risk.

### TODO_017 — `todos/TODO_017_AGENT_ACTIVE_STREAMS.md`

Status: OPEN

Goal: expose configured versus actually active receive streams so an agent can detect optional subscription loss instead of treating silence as evidence.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`.

### TODO_019 — `todos/TODO_019_AGENT_REQUEST_VALIDATION.md`

Status: OPEN

Goal: make JSONL request field types/ranges strict and deterministic instead of relying on Python coercion/truncation or leaking malformed input into generic internal errors.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`.

### TODO_020 — `todos/TODO_020_AGENT_SCANNER_WORKFLOW_DOCS.md`

Status: OPEN

Goal: document an exact non-interactive scanner/prober recovery workflow for autonomous agents and surface critical `unknown` TX / forensic-gap semantics in the agent overview.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`.

### TODO_021 — `todos/TODO_021_NODE_EXECUTOR_PROVENANCE_BOUNDARY.md`

Status: PARTIAL

Goal: keep physical-node execution separate from source/history/provenance selection, prohibit flashing in ordinary node validation, and forbid inferred deployed firmware revisions.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`.

Partial implementation: root delegation rules added at `dev@37925c48b6646c3e70d0f11e9a47abda5e9b357e`; node-skill/policy alignment remains open. Live run `node_observations@649352f2a53329c4dbed933b586822e306d0916a` correctly used `Firmware: unknown` but still discussed source-SHA workspace availability, reinforcing the remaining executor/provenance boundary work.

### TODO_022 — `todos/TODO_022_BLE_CONNECT_TIMEOUT_OWNERSHIP.md`

Status: OPEN

Goal: ensure a timed-out BLE connect coroutine is cancelled/retired or otherwise prevented from overlapping later reconnect attempts.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`; static lifecycle risk.

### TODO_023 — `todos/TODO_023_DEVICE_CACHE_CONCURRENT_WRITERS.md`

Status: OPEN

Goal: make capability-cache read-modify-write safe across concurrent SerialTerminal/scanner processes without lost updates or shared-temp-file races.

Finding checkpoint: `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`; static concurrency risk.

### TODO_024 — `todos/TODO_024_BLE_BURST_RX_COMPLETENESS.md`

Status: PARTIAL

Goal: isolate the byte-loss boundary seen during high-rate BLE `/help` + `/id` output, where exact raw `RX chat` / `data_b64` evidence already contains missing byte ranges before canonical logical-line assembly.

Initial live finding: `node_observations@649352f2a53329c4dbed933b586822e306d0916a`, run `RUN_20260914T235131Z_radio-interface-smoke`, using SerialTerminal `dev@159f7a1ab52fb8f615af33b175545f13e04dd989`.

Host-side isolation: a deterministic 1001-callback / 10005-byte burst test proves exact byte/order preservation from the SerialTerminal Bleak notification callback through `_queue_notify`, `read_chunk` and `ManagedSession` raw events. Test introduced at `dev@a8b6c1974242df0bb267fa7156c704f8aeb0f6c0`; validated tree `dev@bb48db1709ab66df3f4492f25a51b997fe23c357`, GitHub Actions `34992221772` SUCCESS.

Controlled physical reproduction: `node_observations@ccab9e37747c564c5f238cf6e5eef83fd8760ea1`, run `RUN_20260915T170402Z_ble-burst-rx-completeness-take2`, SerialTerminal `dev@276aeee2ca90e6ee964120153bf72e5dbafcf307`, result INCONCLUSIVE. Isolated `/help` was already malformed on one node; concurrent `/help` produced `10/10` malformed/baseline-inconclusive session-cases and `/help` + `/id` produced `10/10`, with no `forensic_gap` and no disconnect/reconnect in affected intervals.

Next boundary test: capture a controlled reproduction with exact Linux HCI/BlueZ evidence (for example `btmon`) in parallel with SerialTerminal raw events, persist the exact HCI capture as an optional same-RUN artifact, and compare the first missing SerialTerminal byte range against the corresponding HCI/ATT notification sequence. `btmon` is opt-in diagnostic instrumentation for this scenario, not an automatic part of ordinary hardware runs.

Impact: low-rate radio evidence can still be usable when its required exact evidence is complete, but high-rate/burst BLE human-console output must not be assumed lossless until the first proven physical loss boundary is isolated.

### TODO_025 — `todos/TODO_025_MATERIAL_FOLLOWUP_EVIDENCE.md`

Status: PARTIAL

Goal: keep materially used follow-up/control evidence reviewable while allowing non-evidentiary scratch experiments to remain temporary, and provide a bounded same-run namespace for exact auxiliary diagnostic captures.

Live finding checkpoint: `RUN_20260914T235131Z_radio-interface-smoke` cited a fresh isolated `/help` control case as complete while its logs remained only in `/tmp`.

Partial implementation: optional same-run `artifacts/` publication added at `dev@a7e567783169cbd0ba626e0dc809960e83e55230`; follow-up test fix/validated tree `dev@4e8ac48e39232d75c774c87d9f1878a3ffb242b7`; GitHub Actions `35039172751` SUCCESS. The four canonical RUN files remain required, manifest schema v1 is unchanged, auxiliary files are accepted only below `artifacts/`, symlinks are rejected, and push-failure retry preserves atomic append-only publication. `NODE_RUN_AUXILIARY_ARTIFACTS.md` explicitly makes diagnostic capture opt-in; helper support does not start `btmon` automatically.

Remaining work: align the primary `NODE_OBSERVATION_RECORDING_POLICY.md` and node-agent skill so they distinguish same-run auxiliary captures from separately executed material control/reproduction runs, while not requiring publication of every scratch experiment.

TODO_026 logging-contract investigation is also OPEN and may be scheduled independently when log-format work is selected.

Current operator order (2026-11-10): сохранить одним коммитом узкие исправления ST — сохранение
F8 в локальный JSON и распознавание /keeper с immediate local echo. TODO_066
оформлен для общей устойчивости очереди и понятных статусов исходящих сообщений;
общие design/recovery ещё не запускались; keeper fix отмечен как частично выполненная работа. Firmware SESSION formatting/mode
filtering обсуждается отдельно, ноды из этой source-задачи не изменяются.

Previous operator order (2026-10-22): TODO_064 software fixes по REVIEW_006/F001–F005
реализованы; исправлена также F003-регрессия штатного arecord stop по F12, software PASS. Операторский retest после перезапуска ST OPEN. Исторические результаты и BASE+patch evidence сохранены. Gates полной voice feature
TODO_063 остаются OPEN. Красная панель записи реализована по следующему поручению; software PASS, визуальная проверка оператора OPEN. Аппаратный запуск не выполнялся.

Previous operator order (2026-10-21): реализовать ST TODO_058. Implementation
и software checks завершены; independent re-review exact checkpoint остаётся OPEN.
Рекомендуемый порядок при следующем выборе implementation:

1. TODO_058: independent re-review и acceptance; TODO_059 target ownership
   остаётся OPEN. Firmware cancellation ведётся отдельно в Chatter TODO_032.
2. TODO_013 SPP, TODO_060 BLE ambiguity и TODO_062 partial-open cleanup.
3. TODO_061 Windows TUI; TODO_049 не возобновлять без отдельного решения.
4. На exact fix checkpoint — общий CI, regressions и independent re-review;
   затем прежние физические acceptance gates по отдельному заданию.

Текущий TODO_058 fix не выполняет commit/push или hardware runs.

Previous operator order (2026-10-16, historical): TODO_056 missing-part recovery has completed
software validation; next physical acceptance is the operator's paired ST file retry
without journal cleanup. TODO_055 USB startup identity fix has completed software
validation; physical startup/reconnect revalidation remains open. TODO_053
hardware validation remains operator-owned. TODO_054 Chatter-only NUS chooser
filtering is implemented and CLOSED after full software PASS. No further implementation
task is selected here. Earlier TODO_053 publication authorization belongs to that
task; TODO_054–056 work did not commit/push/publish or run hardware.

Previous operator task: implement TODO_052 with regression tests and prepare Luna hardware task. Implementation/software evidence recorded; physical TUI validation remains OPEN.

Previous operator task (2026-10-15): implement TODO_050 after REVIEW_002 breakdown.
TODO_050 is implemented on `ee9e954` + patch; targeted validation66 PASS,
entire FT1 suite287 PASS; full suite816 PASS outside sandbox, independent re-review OPEN. Related TODO_041 is unchanged;
TODO_049 remains DEFERRED. Hardware runs and commit/push are not requested.

Previous operator task (2026-10-15): TODO_048 graceful BLE release implementation and local validation completed; physical validation remains OPEN. Orphan discovery/recovery is DEFERRED. No commit/push requested.

Previous operator order (2026-10-14): TODO_040, then TODO_041 through TODO_047 numerically, with regression tests and one implementation commit per task. Physical hardware runs and firmware changes are excluded; push is not requested. Deferred protocol designs require explicit agreement before dependent implementation. Earlier priority guidance below is historical.

Historical suggested next work: after a separate operator start, resolve REVIEW_001 software blockers before hardware/merge acceptance: triage TODO_043 findings 7–14 and remaining S2 memory/queue bounds, agree the peer-ownership design in TODO_046 and safe live-retention boundaries in TODO_044 together with TODO_043/F012, include TODO_045 chunk-space admission and TODO_047 timing identities/documentation in implementation and re-review, then implement and validate critical TODO_043 review fixes on dev_tui_exp_recursive_missing: original recursive findings 3+4+5, restore/retry findings 1+2, bounded processed history 6 plus the additional findings, deterministic regression/stress tests, full software validation and independent re-review of the diff from cb891540451df7c864a40d06618213f10235477a. That reviewed checkpoint is RED / not merge-ready. Then continue TODO_042 broad hardware acceptance for recursive missing-list files: depth8, ROOT missing-percent default30% with service-file exemption, and three consecutive no-progress cycles per file with reset on any decrease. Preserve stage8 evidence and merge into dev_tui only after acceptance and operator instruction. Then address TODO_041's remaining FT1 failure/recovery and RX observability scope, retaining the existing throughput evidence and without enabling TODO_038. Then finish the current firmware/BlueZ throughput characterization without enabling TODO_038, so the pre-progress-checkpoint baseline remains clean. Then physically validate the implemented TODO_033 child workstream at the exact current `dev_tui` checkpoint: `TODO_034` BLE/USB controller lifecycle, `TODO_035` same-process FT1 reboot/reconnect recovery, `TODO_036` receiver process-restart durability, and `TODO_037` sender/receiver/both-process persistent resume plus lost-RESULT tombstone behavior. After the current firmware/baud work settles, implement TODO_040's centralized settings/single-source foundation together with TODO_039's discoverable F9 menu and profile-aware/runtime baud policy, so the UI does not introduce another independent set of defaults. After that, implement/validate `TODO_038` as the rare FT1 ST-to-ST remote application-progress watchdog, measuring its overhead against the preserved baseline. Then rerun the broader TODO_029 two-node reconnect/MISSING validation against the recovery stack. Independently finish the HCI boundary isolation in TODO_024; then continue correctness/evidence boundaries (`TODO_011`, `TODO_013`, `TODO_016`, `TODO_017`, `TODO_021`, remaining `TODO_025` docs), lifecycle/API robustness (`TODO_019`, `TODO_022`, `TODO_023`), and consistency/docs follow-ups (`TODO_012`, `TODO_014`, `TODO_015`, `TODO_020`). Re-evaluate ordering if physical validation exposes a regression.

### TODO_026 — `todos/TODO_026_UNIFIED_LOGGING_CONTRACT.md`

Status: IMPLEMENTED / AGENT PHYSICAL VALIDATION OPEN

Goal: unify or explicitly standardize interactive and agent logging so manual and machine-driven runs have a documented, comparable timestamp/session/direction contract without weakening forensic evidence.

Implementation: `dev@5965d576c3bb124d85adf7842282684e755894c7`; GitHub Actions `35733796357` SUCCESS; 156 tests PASS.

Selected contract: both frontends create the same timestamped `.console.log` logical timeline. Human primary `.log` remains the compatibility transcript; agent primary `.log` remains forensic/API/transport truth. Interactive output uses canonical `ManagedSession` completed lines for companion records.

Physical interactive smoke: PASS on 2026-09-22 with `Profile: chatter`; companion timestamps/session/direction/logical-line behavior confirmed. Remaining gate: physical agent smoke and timing-format comparison.

### TODO_029 — `todos/TODO_029_FILE_TRANSFER_RECONNECT_REPAIR.md`

Status: IMPLEMENTED / PHYSICAL VALIDATION OPEN

Goal: FT1/BINARY USER file transfer over current Chatter USER+ACK supports local reconnect repair with stable chunk IDs, compact MISSING ranges, idempotent META/END replay and selective resend when the missing set fits the transport application MTU.

Original implementation checkpoint: `dev_tui@aa2d3cc1fd65cbe228efbee6cdab4dccdbc62ada`; GitHub Actions `36655735769` SUCCESS; 313 tests PASS. The historical temporary `BOTH`/DELIVERY settlement design was superseded by TODO_030: current FT1 never mutates output mode and uses exact local BINARY presentation only as controller-local backpressure. TUI suppresses ordinary transfer protocol noise while preserving adapter/panel/log consumption and file-progress rendering. Oversized missing-range sets still terminate with stable `repair_too_large`; v1 does not silently invent MISSING pagination.

Key boundary after TODO_033 implementation: radio transport is still ordinary opaque Chatter USER + ACK only, with no per-chunk file ACK and no firmware file-aware offset. Persistent process-restart resume now exists entirely at the FT1 host layer under TODO_036/037 and is specified by `FT1_RESUME.md`; existing END/MISSING/RESULT remains the exact final repair/completion contract. LoRa SACK remains out of scope. Physical two-node reconnect/MISSING validation of the combined stack remains open.

### TODO_030 — `todos/TODO_030_CHATTER_FT1_NO_TELEMETRY.md`

Status: IMPLEMENTED / PHYSICAL VALIDATION OPEN

Goal: ordinary FT1 is now independent of Chatter TELEMETRY and emits no transfer-owned output-mode commands. Chatter `send_binary()` settles on exact local BINARY presentation; FT1 MISSING/RESULT remains end-to-end truth.

Implementation: `dev_tui@9ede53de6317774866097d0df8780e62200dc3c7` + `14b9a80044461910e4a19ee63accbf7507183daf`; GitHub Actions `36665521352` SUCCESS; 323 tests PASS. Physical reproduction on 2026-09-30 exposed two host-side recovery gaps: firmware reboot can leave USB connected while invalidating pending local BINARY presentation, and a peer that stops after META can leave RX ownership stale. Follow-up fixes are `28b849e49f97b7787fe180eb5e0fca870ea0ee97`, `a05b885854ec98b7a2ee2a771f96ae223510cf81` and `ab7933ab7c55b0091b823824aed9ea71945d91e5`; TODO_034–037 now extend that host recovery model, but combined physical revalidation remains open.

### TODO_031 — `todos/TODO_031_SERIAL_RX_LOW_LATENCY.md`

Status: IMPLEMENTED / PHYSICAL VALIDATION OPEN

Goal: Serial RX now blocks only for the first byte when idle and then drains already-available bytes up to the caller limit, removing the `read(512)` timeout batching defect without busy-spin or losing full-duplex behavior.

Implementation: `dev_tui@a6581f0655a5c15d538b7511ec6b2a67fc9bb693`; GitHub Actions `36665201283` SUCCESS. Physical throughput regression against the ~4.8 kbit/s baseline remains open.

### TODO_033 — `todos/TODO_033_FT1_RESUMABLE_TRANSFER_AND_CONTROLLER_RECOVERY.md`

Status: OPEN / UMBRELLA — MANDATORY HOST IMPLEMENTATION COMPLETE, PHYSICAL VALIDATION OPEN

Goal: architectural umbrella for controller reboot resilience, same-process FT1 recovery and persistent process-restart resume. Mandatory host implementation is split into TODO_034 through TODO_037; optional future exact pre-DATA file-chunk SACK remains outside those mandatory child scopes unless separately promoted.

Key boundary: resume is FT1 application behavior above opaque Chatter reliable USER. Firmware RF ACK stays unchanged and never carries file offset/chunk state. Generic ambiguous writes are not blindly replayed; only operation-owned idempotent semantics may recover.

Finding/design checkpoint: `dev_tui@98fc5856cdc816b52629a334f4bd47e34e00c2a1`. Historical `TODO_032` existed briefly and was removed at that checkpoint; its ID is not reused per TODO policy.

Current recovery/resume contract: `FT1_RESUME.md`. Automated implementation/hardening checkpoint before the final docs-only synchronization: `dev_tui@2952d1e09ad550a60b25418dd10bb49e4aa73a4c`, GitHub Actions `37158286307` SUCCESS, 400 tests PASS. Child closure still requires physical validation.

### TODO_034 — `todos/TODO_034_CHATTER_CONTROLLER_LIFECYCLE_RECOVERY.md`

Status: IMPLEMENTED / PHYSICAL VALIDATION OPEN

Parent: TODO_033.

Goal: establish controller epoch/reboot/recovery as a bounded first-class Chatter/SerialTerminal lifecycle distinct from transport generation, covering BLE reconnect and USB reboot-with-port-open while preserving conservative ambiguous-write semantics.

Automated contract is implemented and validated in the TODO_033 checkpoint above. Required real BLE and USB reboot lifecycle cases remain open.

### TODO_035 — `todos/TODO_035_FT1_SAME_PROCESS_PAUSE_RESUME.md`

Status: IMPLEMENTED / PHYSICAL VALIDATION OPEN

Parent: TODO_033. Depends on TODO_034.

Goal: active FT1 pauses during local-node reset/reconnect, preserves exact transfer/current-message identity, replays only the current idempotent FT1 message after controller recovery, and continues existing END/MISSING/RESULT repair without creating a new transfer.

Automated recovery/cancellation/identity tests pass. Real two-node sender/receiver reboot/reconnect, repair-round reset and bounded-failure cases remain open.

### TODO_036 — `todos/TODO_036_FT1_PERSISTENT_RECEIVER_RESUME_STATE.md`

Status: IMPLEMENTED / PHYSICAL VALIDATION OPEN

Parent: TODO_033. Depends on TODO_035.

Goal: persist receiver `.part` identity, META, durable received-chunk ranges and completed-transfer tombstone across SerialTerminal restart with safe-lag checkpoint ordering, suspended-transfer lifecycle, bounded cleanup and filesystem hardening.

Automated restart/sparse/safe-lag/tombstone/corruption/symlink tests pass. Physical receiver-process restart durability remains open.

### TODO_037 — `todos/TODO_037_FT1_PERSISTENT_SENDER_AND_RESUME_HANDSHAKE.md`

Status: IMPLEMENTED / PHYSICAL VALIDATION OPEN

Parent: TODO_033. Depends on TODO_036.

Goal: persist sender transfer/source identity, revalidate/rebuild identical wire data after restart, and complete META-driven resume using receiver-proven earliest-missing chunk followed by existing END/MISSING/RESULT repair. Completed receiver tombstones prevent duplicate final publication/full resend after lost RESULT.

FT1 v1 uses optional RESUME message type 6 with bounded old/new-host compatibility fallback. Multiple matching sender journals fail as `ambiguous_resume_state`; changed source is never sent under the old transfer identity. Full pre-DATA arbitrary missing-range SACK remains an optional future optimization. Physical sender/receiver/both-process restart and lost-RESULT scenarios remain open.

### TODO_038 — `todos/TODO_038_FT1_REMOTE_PROGRESS_WATCHDOG.md`

Status: OPEN / DEFERRED UNTIL CURRENT BLE/BLUEZ THROUGHPUT CHARACTERIZATION COMPLETES

Depends on: TODO_037.

Goal: add a rare, rate-limited FT1 ST-to-ST application-progress checkpoint so sender can detect a silent remote receiver/ST stall before streaming an arbitrarily large remainder, while keeping firmware reliable USER ACK unchanged and avoiding per-chunk FT1 acknowledgement.

Selected design direction: firmware ACK remains the frequent firmware-to-firmware transport acknowledgement. FT1 progress is a separate rare host application exchange, initially targeting roughly one checkpoint per 10 seconds of active DATA subject to post-baseline tuning. Receiver replies with receiver-proven durable earliest-missing/next-chunk state, not merely an `alive` bit. Timeout/retry is bounded; a detected stall retains resumable sender identity/state and integrates with TODO_036/037 recovery. Existing END/MISSING/RESULT remains final correctness/completion authority.

Implementation is intentionally deferred until the current firmware/BlueZ speed investigation establishes an uncontaminated throughput baseline. Physical acceptance must measure checkpoint overhead against that baseline.

### TODO_039 — `todos/TODO_039_TUI_MAIN_MENU_AND_BAUD_SELECTOR.md`

Status: OPEN

Goal: make the curses TUI discoverable through an F9 Midnight-Commander-style main menu while keeping Fx keys as shortcuts to the same canonical actions, and add menu-driven Serial baud selection with safe same-device reconnect.

Selected baud policy: explicit `-b/--baud` wins; when omitted, `chatter` defaults to 921600 and `generic/default` to 115200. The current global 921600 defaults at finding checkpoint `dev_tui@268710b97660eeb073dc94390eda7b3e531ff0b3` are treated as temporary speed-work state to be refactored into one profile-aware resolver. Runtime baud selection lives under `F9 -> Connection -> Baud rate...`; non-Serial transports expose a truthful serial-only/disabled state. F10 is not required because terminal emulators commonly reserve it.

### TODO_040 — `todos/TODO_040_CENTRALIZED_SETTINGS_SINGLE_SOURCE.md`

Status: IMPLEMENTED / LOCAL VALIDATION PASS / CI OPEN

Goal: refactor important shared operational defaults/policy into one authoritative settings source so a single decision such as Serial baud is not independently hardcoded in transport, selector, CLI and UI layers.

Selected boundary: centralize only genuinely shared user/runtime-facing configuration and policy. Do not create a giant constants dump; protocol/wire constants and module-local implementation invariants remain with their owners. Prefer one small immutable typed settings/defaults object plus pure resolver helpers over many mutable globals. TODO_039's profile-aware baud policy (`explicit -b wins`, otherwise `chatter=921600`, `generic/default=115200`) must consume this single source.


Implementation baseline: `368378f`; frozen shared defaults, profile-aware Serial baud and common scan/reconnect policies implemented. Targeted software suite 101 PASS; full local suite 634 PASS/59.83s; compileall/diff-check PASS. Ruff unavailable locally. No hardware or push/CI.

### TODO_041 — `todos/TODO_041_FT1_FAILURE_RECOVERY_AND_RX_OBSERVABILITY.md`

Status: PARTIAL / REMAINING IMPLEMENTATION OPEN / PHYSICAL VALIDATION OPEN

Goal: preserve valid FT1 chunks/resume state on recoverable message or local-presentation failure, react promptly to negative remote RESULT, and expose RX handler/checkpoint/worker failures instead of unexplained stopped progress.

Historical [CODEX](todos/TODO_041_CODEX_REVIEW.md) and
[GPT](todos/TODO_041_GPT_REVIEW.md) reviews at
`ea4a0d8362fa4163e181e4d5a878a6cf80c3a0be` are explicitly mapped into TODO_041
as of 2026-10-14, including missing design/acceptance gates. Related generic write
ambiguity stays in TODO_013 and presentation correlation in TODO_011. FLOW/CAPS/QUERY,
checked control/DATA, scalability and remote progress remain unselected/deferred
work for this implementation series; no historical finding is declared fixed by
this breakdown and no firmware work is authorized.

Finding checkpoint: `dev_tui@b838ecbc5fa27039455480e2c7c5dfbdbe462371` + uncommitted wrong-length DATA fix. That narrow fix has 5 regression cases PASS and 427 full-suite tests PASS with isolated device cache; no post-fix physical run yet. TODO_041 records exact file hashes, source findings and temporary QUICK log references from 2026-10-10.

Remaining findings: bad DATA index/conflicting duplicate and malformed END still destroy partials; failed MISSING submission and oversized missing sets also terminate RX destructively. Lost local BINARY echo is not automatically retried even when the peer ST received the DATA. A received negative RESULT does not interrupt DATA submission immediately. Some RX exceptions are swallowed, while an idle-checkpoint exception can terminate the FT1 worker. Ordinary RX idle timeout already retains durable state; preserve that distinction. Selected design now adds negotiated host-to-host midstream repair/progress control: stop new DATA, drain the two-message pipeline, repair bounded missing-range batches, confirm durable reception, then return to the saved original cursor. Trigger by range capacity, missing-chunk count/age and periodic time/credit checkpoint; explicit capability/fallback, tokens and bounded retry protect against lost/stale control. Coordinate this one exchange with TODO_038; legacy one-message MISSING and firmware USER ACK stay unchanged. Architecture is documented only; runtime implementation/compatibility/physical throughput validation remain OPEN.

Current host-only scope confirmed by operator 2026-10-14. Negative RESULT now interrupts
cancellation-aware send/readiness/pipeline waits without operator cancellation;
secondary cleanup errors preserve remote cause and ambiguous drain ownership.
RX overflow-handling exceptions are visible and no longer kill the shared worker.
New regressions: targeted 60 PASS; full isolated-cache suite 647 PASS/65.15s; compileall/diff-check PASS. FLOW/CAPS/QUERY,
checked DATA and remote progress stay deferred. REVIEW_001 fixes remain TODO_043–047.

## Closed

### TODO_054 — [todos/TODO_054_CHATTER_DEVICE_CHOOSER_NUS_FILTER.md](todos/TODO_054_CHATTER_DEVICE_CHOOSER_NUS_FILTER.md)

Status: CLOSED

Chatter-only BLE chooser requires advertised NUS or confirmed NUS cache evidence
across scan, remembered/cache and connected BlueZ sources, including F2/profile
switches. Names and busy state do not grant eligibility. Generic human discovery,
JSONL discover, capability scanner and Serial/SPP eligibility retain their behavior.
Advertisement metadata survives address deduplication and busy refresh. New suite:
27 PASS (baseline 15 FAIL / 12 PASS); relevant subset 95 PASS; final full pytest
1108 PASS / 143.69 s, no skips. Initial full suite had the previously recorded
observe 66-vs-65 event race; isolated and full reruns PASS, agent/test unchanged.
Changed-file Ruff/compileall/diff/comment review PASS; full Ruff retains the 3
baseline F401. Base `3ba8e4bd09efefd34f5cab15d9cfdd46d5a2d545` plus exact
source/test hashes and commands in the TODO. Offline acceptance only; no hardware,
commit, push or CI. Physical gates of other TODOs remain open.

### TODO_028 — `todos/TODO_028_GENERIC_SWEEP_AGENT_API.md`

Bundled adapter follow-up (2026-10-15): `chatter.reliable_user` is deprecated and
rejected before device mutations with `deprecated_sweep_adapter`; its echo preflight
is incompatible with current firmware. Generic sweep API remains implemented.
Replacement hardware USER scenarios are specified in luna_runs/007_user_ack;
no replacement adapter or physical acceptance is implied.

Status: CLOSED

Goal: generic long-running sweep jobs implemented entirely in SerialTerminal, with exact repetitions, safe session ownership/TX fencing, profile-owned quiet-state preparation, bounded lifecycle/cancellation and no firmware sweep-mode dependency.

Final host-only implementation: `dev@ed685dc15b4ee2232c9e01d2379ce094bd796c26`; implementation CI `36327209517` SUCCESS. Final validation tree: `dev@f689d2590ee0e42affd65761516185ac3494cb85`; GitHub Actions `36327613962` SUCCESS; compile/ruff/complexity PASS; **225 tests PASS**.

The Chatter adapter uses existing commands only: `/cancel all`, `/diag off`, `/heartbeat off`, `/echo-loop stop`, conditional `/echo`, and `/both`. SerialTerminal sweep ownership plus the pre-sweep TX fence provides local host orchestration; no firmware `/sweep` command, scheduler mode, wire flag or firmware-repository change is part of the accepted TODO.

Hardware executor alignment: `node_observations@8e9dd00a11b2e832e161722eff4f98ae2dd6e312`.

External RF isolation remains operator/coordinator responsibility. Physical two-node sweep validation is **NOT RUN**.

### TODO_018 — `todos/TODO_018_OBSERVE_THREAD_RETENTION.md`

Status: CLOSED

Goal: keep long-lived continuous-observe agent runs from retaining an unbounded history of completed observe/sweep_observe thread objects.

Implementation: `dev@dd9856bd540f66c8ca601cc92688a9539a1e0002`.

Validated tree: `dev@4792fc2bdc357ce3eaee2755ccfb39fa4144a855`; GitHub Actions `36314768924` SUCCESS; compile/ruff/complexity PASS; **222 tests PASS**. Completed async observation workers now remove themselves from runner bookkeeping; the stress regression exercises 1000 sequential short observations and requires retained worker bookkeeping to return to zero.

### TODO_027 — `todos/TODO_027_REDUCE_AGENT_CONTEXT_AMPLIFICATION.md`

Status: CLOSED

Goal: reduce agent context/token amplification without weakening forensic evidence.

```text
implementation:       dev@b7686b809ff4f7121d59b74903a8fa2251c1b4b5
implementation CI:    35847984847 SUCCESS (157 tests)
executor alignment:   node_observations@1dd53cdf121d2acdcc86dba8c8aea24ecde56655
measured projection:  732,122 -> 99,492 bytes across six recorded observe responses
reduction:             86.4% / 7.36x smaller
```

Default `observe` now returns logical lines/cursors/timeout state; raw `events/data_b64` require `include_events:true`. Forensic `.log` raw evidence is unchanged. Executor guidance also prohibits accumulated stdout replay and whole-log model-context dumps unless bounded forensics require them.

### TODO_010 — `todos/TODO_010_TERMINAL_VISIBILITY_PREDICATE.md`

Status: CLOSED

Goal: remove the unreachable terminal `system_line_prefix` visibility fallback and keep stream visibility explicitly owned by profiles.

```text
implementation checkpoint: dev@a8a6c48b807865713412389bd61e1bb5bfb6f575
implementation CI:         34909003012 SUCCESS
regression checkpoint:     dev@9d9525dc0a0563bff47a6e903c4c39d8aebe91d6
regression CI:             34909632781 SUCCESS
manual/hardware:           NOT RUN
agent/node scenarios:      NOT RUN
```

Dedicated host-side regression tests now cover ordinary and `[SYS]`-like text on both human-console and background streams, including transcript-only behavior for background SYSTEM-like lines. These tests run automatically in the normal GitHub Actions pytest stage.

### TODO_009 — `todos/TODO_009_BLE_RX_CHUNK_ORDERING.md`

Status: CLOSED

Goal: preserve arrival order when an oversized BLE notification is split by `read_chunk(size)`.

```text
accepted checkpoint: dev@69cc1e4157471f69718dbb9fbb46ef5b8d945ab7
GitHub Actions:      34908096672 SUCCESS
hardware:            NOT RUN
```

### TODO_008 — `todos/TODO_008_BLE_WRITE_TIMEOUT_AMBIGUITY.md`

Status: CLOSED

Goal: make timed-out BLE write ownership explicit so a possibly-late GATT side effect is not silently treated as a definite failure followed by automatic duplicate retry.

```text
accepted checkpoint: dev@441fc99d3f123e9133253c820f59f54e37d23f88
GitHub Actions:      34907924472 SUCCESS
hardware:            NOT RUN
```

Selected contract: BLE write timeout may produce `tx_state="unknown"`; that TX is not automatically retried. Ordinary definite transport failures retain reconnect-safe retry.

### TODO_007 — `todos/TODO_007_FORENSIC_LOG_CURSOR_GAPS.md`

Status: CLOSED

Goal: ensure bounded event retention cannot produce a silently incomplete persisted forensic log.

```text
accepted checkpoint: dev@4182390d73d9a8a5d02c6fd9b6b601e40fb5ae63
GitHub Actions:      34907393048 SUCCESS
hardware:            NOT RUN
```

Persisted event sequence discontinuities now emit an explicit `forensic_gap` error record with the lost sequence range.

### TODO_006 — `todos/TODO_006_BLE_CAPABILITY_CACHE_UNKNOWN.md`

Status: CLOSED

Goal: preserve prior definitive BLE NUS capability across a transient UNKNOWN probe while keeping newest diagnostics truthful.

```text
accepted checkpoint: dev@522180cf92d573a51020eeb6e84c2edb528ad5d3
GitHub Actions:      34907044192 SUCCESS
hardware:            NOT RUN
```

### TODO_005 — `todos/TODO_005_CHATTER_PRESENTATION_OUTCOMES.md`

Status: CLOSED

Goal: align Chatter human presentation with current local-command and SYSTEM-outcome behavior so supported controls are not tracked as payloads and rejection/cancellation cannot leave stale pending state.

```text
accepted checkpoint: dev@4f06f9a21dfd4263a0729e8ade5c58132f8ecdc4
GitHub Actions:      34906863308 SUCCESS
hardware:            NOT RUN
```

### TODO_004 — `todos/TODO_004_NODE_RUN_BUNDLES.md`

Status: CLOSED

Goal: automate complete hardware-run publication so a reviewer can fetch the curated report, exact SerialTerminal forensic log, human-console companion log, manifest, and optional observation directly from GitHub.

```text
accepted implementation/static checkpoint:
  dev@4d50eb1aec50bfb4a71d1d8e63f95fbc7a0f436c
  GitHub Actions 34263084088 SUCCESS

recorded-observation hardware publication:
  SerialTerminal dev@c9c6d4099c3532494bac8bfecb9fead37e27fe1e
  node_observations@f5020fd63e3cfdcf45244ff2dd6b0d86b963d7a0
  result INCONCLUSIVE; publication path PASS

RUN-only hardware publication:
  SerialTerminal dev@c9c6d4099c3532494bac8bfecb9fead37e27fe1e
  node_observations@b22ee446d96e9fa9047d52f4d309830fca688893
  result PASS; A->B PASS; B->A PASS; BLE stability PASS
```

Future hardware evidence continues under `NODE_OBSERVATION_RECORDING_POLICY.md` and `.agents/skills/node-agent/SKILL.md`.

### TODO_003 — `todos/TODO_003_AGENT_CODE_QUALITY.md`

Status: CLOSED

Goal: reduce accidental complexity in agent receive/wait orchestration, JSON dispatch, or JSONL runner lifecycle without changing the documented machine API.

```text
accepted checkpoint: dev@a74b46585b3f2c0e032b6b444b2d1089b4fde1e9
GitHub Actions:      33785730259 SUCCESS
```

### TODO_002 — `todos/TODO_002_AGENT_EVENT_WAIT.md`

Status: CLOSED

Goal: provide multi-session asynchronous receive waiting while ordinary JSONL commands continue and responses remain correlated by request ID.

The historical `wait_events` operation was later superseded by canonical `observe`; current machine clients must follow `AGENT_API.md`.

```text
accepted historical checkpoint: dev@aaeab3002e60bd1e85595d73e3248d42c3141c1f
GitHub Actions:              33782252791 SUCCESS
post-closure physical smoke: PASS / two BLE nodes / 2026-09-03
```

### TODO_001 — `todos/TODO_001_AGENT_INTERFACE.md`

Status: CLOSED

Goal: provide a generic machine-facing interface over shared SerialTerminal session/transport logic without duplicating Serial/BLE/SPP implementations or changing normal human-console ownership.

```text
accepted documented checkpoint: dev@396f499305c7ab1c425483b5a5f10e8521125f4f
GitHub Actions:               33764159009 SUCCESS
post-closure hardware smoke: PASS / physical BLE multi-device / 2026-09-03
```

## Critical final-repair follow-up

### TODO_042 — [todos/TODO_042_FT1_BATCHED_FINAL_REPAIR.md](todos/TODO_042_FT1_BATCHED_FINAL_REPAIR.md)

Status: OPEN / CRITICAL / PROTOTYPE IMPLEMENTED / REVIEW AND BROAD VALIDATION OPEN

Review checkpoint: `8cf689e0edd286ac9e48df9ab3c6990fc1bf0f79` — RED / not merge-ready; reviewer independently reconfirmed all six findings from the initial `cb891540451df7c864a40d06618213f10235477a` review. Findings are tracked in [TODO_043](todos/TODO_043_FT1_RECURSIVE_LIFECYCLE_REVIEW_FIXES.md); resolve and re-review them before hardware matrix/merge readiness. Earlier PASS evidence does not settle these defects.

Selected design: transmit the full missing list as an internal FT1 file in the
reverse direction; recursively repair that file with another missing-list file
when needed. Reuse the ST file engine and unwind parent/child sessions sequentially.
ROOT depth0, service depths1..8; attempting depth9 fails the ROOT operation.
uint32 ranges/missing_total and unique child IDs preserve full-list diagnostics
and suppress repeated processing. Firmware remains opaque BINARY transport.

Agreed policy: future configurable ROOT missing-percent default30%; service files
are exempt from that percent gate. Three consecutive completed repair cycles with
no decrease in missing count fail the operation, with a separate counter for each
file and reset on any decrease. Slow progress is permitted. No new ST PHY/RTT/radio
retry layer, mandatory pacing or fixed one-hour repair budget is selected.
Prototype uses FT1 v2 META parent/depth and END repair_id, MRF2 full lists.
Current recursive software suite:571 PASS. USB↔USB targeted radio smoke:128KiB each way, controlled80 isolated ROOT holes + service DATA loss, depth2/unwind PASS both ways; explicit persistent resume after receiver reboot PASS. SF12 CRC/retry/LINK_FAIL remain under investigation; full hardware matrix OPEN. Firmware unchanged in this ST timing/test revision.
Backward compatibility is not required. Prior portion-based MISSING design is superseded by this recursive design.

Docs checkpoint:991ff0e. Initial reviewed source HEAD: `cb891540451df7c864a40d06618213f10235477a`; machine-client/API/skill/test edits were then outside that checkpoint. Follow-up reviewed HEAD: `8cf689e0edd286ac9e48df9ab3c6990fc1bf0f79`; recursive/resumable/manager/coordinator source is unchanged between these checkpoints.
Luna medium prompt and new evidence live outside Git in
`/home/dream/coding/журнал экспериментов/Проверка dev_tui_exp_recursive_missing/`.
Operator authorized limited100KiB + receiver-reboot probes before Luna's matrix;
Luna has not been launched. Keep historical stage8 bundles immutable. No merge/push
or TODO closure until broad acceptance. Detailed contract/checklists in TODO.


Host-only extension on base `ae1ef7f` (2026-10-14): depth8/unwind and depth9 failure,
100% service-loss percent exemption, exact ROOT30% boundary and no-progress resets
beyond eight cycles now have deterministic tests. Targeted24 PASS;
full isolated-cache suite652 PASS/68.43s, diff-check PASS; production src unchanged. No runtime/hardware acceptance claim; TODO_043
lifecycle fixes and independent re-review remain required.

## Critical recursive lifecycle review follow-up

### TODO_043 — [todos/TODO_043_FT1_RECURSIVE_LIFECYCLE_REVIEW_FIXES.md](todos/TODO_043_FT1_RECURSIVE_LIFECYCLE_REVIEW_FIXES.md)

Status: IMPLEMENTED / LOCAL VALIDATION PASS / CI AND RE-REVIEW OPEN

Finding checkpoint: `dev_tui_exp_recursive_missing@8cf689e0edd286ac9e48df9ab3c6990fc1bf0f79`, base `fd94bdeb1fd878e072b0f852b3e8f461d928e3cd`; follow-up independent review received 2026-10-13 reconfirms all six findings from `cb891540451df7c864a40d06618213f10235477a`. Verdict: RED / do not merge this checkpoint into dev_tui.

Scope: all six SerialTerminal findings — non-atomic RX restore; automatic same-ID retry of quarantined/integrity-failed identity; ROOT END lost before child RESULT presentation; child-ID collision corrupting recursive context before admission; terminal ROOT frame leak; unbounded processed-child replay history. Preserve recursive repair, DATA LINK_FAIL → END → actual holes, normal same-ID resume and ROOT ownership/publication semantics.

Implementation: not started. Follow-up reviewer reports FT1/machine/timing subset 215 PASS, compileall and base-to-HEAD diff-check PASS; full pytest collection fails on 14 modules without pyserial. Repro includes 40 sequential ROOT transfers with 24 orphan frames on TX/RX and 5000 child settlements retaining 5000 processed entries in a live ROOT. Initial 114/98 subsets remain historical evidence. Results are reviewer evidence, not locally rerun validation; local documentation update only confirmed HEAD and unchanged four FT1 modules. Fix/regression/stress/full-suite/re-review gates remain OPEN. Related: TODO_041 recovery lifecycle and TODO_042 recursive acceptance; neither is closed by this update.

Operator-requested own review at `8cf689e` (2026-10-13): original six reproduced within documented handler/settlement/end-to-end boundaries; eight additional findings 7–14 recorded in TODO_043. Rejected ROOT META overwrites live frame; parent idle counts child duration/ignores duplicate META; failed foreground HELLO retry sticks in negotiating; concurrent publication overwrites one payload despite two RESULT OK; losing concurrent open leaks workers; startup cleanup deletes another manager's live partial; invalid cancel ID becomes internal_error; corrupt journal timestamp bypasses candidate validation. Static S1/S2 cover live durable retention and representability/memory/queue bounds. Review remains RED; publication/storage concurrency requires design before fixes.

Own software validation at the unchanged source HEAD: full pytest outside sandbox 601 PASS, related subset 284 PASS, compileall PASS. Initial sandbox run: 573 PASS/28 FAIL; 26 mocked BLE failures coincide with socketpair.send EPERM, other two passed isolated and in the full outside-sandbox run. This is separate from the reviewer's pyserial limitation and does not satisfy fix regression/re-review/hardware gates. Only review documents changed; no runtime fixes, commit, push or hardware actions.

Numbered [REVIEW_001](reviews/REVIEW_001_DEV_TUI_EXP_RECURSIVE_MISSING.md), target
`db740af94c700c7c4e6d96abef7e809dadfcaf1c`, is fully assigned as of 2026-10-14:
F001–F014 remain in TODO_043; F015–F018 are separate TODO_044–TODO_047 below.
The review's pre-existing vs introduced regression attribution is preserved.
Historical S1 is confirmed by F015; only the representability part of S2 is confirmed
by F016, while the remaining memory/queue/LIST boundaries stay in TODO_043.
No fix or validation status changed during this documentation-only breakdown.

## Additional numbered-review follow-ups

Current implementation (2026-10-15, base dbc3e10): F001–F014 host fixes and
permanent regressions implemented; bounded interval/manifest/LIST state completes
the remaining S2 memory policy. Targeted suites71+61 PASS, final full isolated-cache suite720 PASS/83.86s.
Historical RED verdicts above are preserved for their original revisions; an
independent post-fix review remains open. Runtime retention and uint32 admission
continue as TODO_044 and TODO_045. No hardware/push/merge.

### TODO_044 — [todos/TODO_044_FT1_LIVE_DURABLE_RETENTION.md](todos/TODO_044_FT1_LIVE_DURABLE_RETENTION.md)

Status: IMPLEMENTED / LOCAL VALIDATION PASS / CI AND RE-REVIEW OPEN

Source: REVIEW_001/F015 at `db740af94c700c7c4e6d96abef7e809dadfcaf1c`,
pre-existing at `fd94bdeb1fd878e072b0f852b3e8f461d928e3cd`.
Goal: enforce incoming/outgoing/completed count, TTL and partial-byte bounds during
one long-running process without deleting another manager's active-owned state.
Ownership/enforcement boundaries are implemented with TODO_043/F012 live leases.
Review repro is supplied evidence; it was not rerun during task creation.

Current implementation (2026-10-15, base45f4042): operator-selected cyclic
eviction of old inactive parts, count/TTL on live saves/release, cross-process
capacity fencing, ENOSPC/EDQUOT retry only after reclamation. Final/source files
and live owners remain protected. Final isolated-cache full suite739 PASS/104.94s; compileall/diff-check PASS.

### TODO_045 — [todos/TODO_045_FT1_CHUNK_SPACE_ADMISSION.md](todos/TODO_045_FT1_CHUNK_SPACE_ADMISSION.md)

Status: IMPLEMENTED / LOCAL VALIDATION PASS / CI AND RE-REVIEW OPEN

Source: REVIEW_001/F016 at `db740af94c700c7c4e6d96abef7e809dadfcaf1c`,
pre-existing at `fd94bdeb1fd878e072b0f852b3e8f461d928e3cd`.
Goal: reject META-derived chunk counts above uint32 before RX admission and enforce
the same representability during sender preparation. Boundary regression tests must
cover `0xffffffff` and `0x100000000` without huge allocations. No new wire format
or arbitrary smaller file limit is selected; remaining TODO_043/S2 bounds stay open.

Current implementation (2026-10-15, base4d732aa): exact integer derived-count
validation before RX admission and TX journal/META; max count and last index
verified with synthetic metadata only. Full isolated-cache suite748 PASS/85.11s; compileall/diff-check PASS.

### TODO_046 — [todos/TODO_046_FT1_PEER_SCOPED_SENDER_JOURNALS.md](todos/TODO_046_FT1_PEER_SCOPED_SENDER_JOURNALS.md)

Status: IMPLEMENTED / LOCAL VALIDATION PASS / CI AND RE-REVIEW OPEN

Source: REVIEW_001/F017 at `db740af94c700c7c4e6d96abef7e809dadfcaf1c`,
pre-existing at `fd94bdeb1fd878e072b0f852b3e8f461d928e3cd`.
Goal: prevent independent peers/sessions sending one local source from selecting or
deleting each other's outgoing journals. Stable peer key, reconnect/restart semantics
and old journal compatibility require an explicit design before implementation.
Preserve generic discovery/profile dependency boundaries and valid same-peer resume.

Current implementation (2026-10-15, base07ada40): opaque device_key binding
from frontends, scoped outgoing filename/lease and document verification. Same-key
restart is retained; old unbound/anonymous instances cannot claim another peer.
Aggregate retention honors scoped live leases. Full isolated-cache suite765 PASS/83.31s; compileall/diff-check PASS.

### TODO_047 — [todos/TODO_047_TIMING_APPEND_EVENT_IDENTITY.md](todos/TODO_047_TIMING_APPEND_EVENT_IDENTITY.md)

Status: IMPLEMENTED / LOCAL VALIDATION PASS / CI AND RE-REVIEW OPEN

Source: REVIEW_001/F018 at `db740af94c700c7c4e6d96abef7e809dadfcaf1c`, introduced
by the implementation after `fd94bdeb1fd878e072b0f852b3e8f461d928e3cd`.
Goal: unambiguous event identity across timing append/reopen and TUI replacement.
Choose file-global sequence or explicit segment correlation before implementation;
include reopen/TUI regression coverage and reconcile stale LOGGING.md timing prose.

Current implementation (2026-10-15, base5f35441): UUID segment_id + local seq,
POSIX serialized batch append and separation of truncated legacy tails. Actual
TUI profile replacement and concurrent process writes covered; LOGGING.md/API/
skill synchronized. Final cumulative suite775 PASS/97.88s; compileall/diff-check PASS. Exact F015 checkpoint
repro and candidate TTL received a dedicated TODO_044 follow-up.

### TODO_048 — [todos/TODO_048_BLE_SHUTDOWN_RELEASE_VERIFICATION.md](todos/TODO_048_BLE_SHUTDOWN_RELEASE_VERIFICATION.md)

Status: IMPLEMENTED / LOCAL SOFTWARE VALIDATION PASS / HARDWARE OPEN

Goal: verify release of this ST instance's BLE connections during graceful close/
EOF/TUI shutdown; if BlueZ still reports Connected, perform a bounded exact-device
Disconnect and verify the outcome. Preserve explicit failure/unknown and logs;
never equate local session closure with confirmed host disconnection.
Source: operator request after luna_runs `003_restart/20261015T143812Z_a2e627`;
crash observation is not proof of a graceful-shutdown failure.
Future discovery of connected/non-advertising devices and orphan ownership/recovery
are explicitly DEFERRED; discovery must not disconnect other programs' devices.

Current implementation (2026-10-15, uncommitted on `6fdeb00`): bounded Bleak
cleanup plus independent exact-path BlueZ post-check/Disconnect, serialized lifecycle
and cancellation-safe retirement. Generic close.transport_release and forensic/
timing/application reports distinguish local closed from host release. New module
29 PASS; final isolated-cache full pytest804 PASS/84.71s; compileall/diff-check PASS.
Physical smoke remains OPEN; no firmware, commit/push or CI action. Future orphan
discovery/recovery stays DEFERRED. Exact source/test digest and evidence in TODO.
2026-10-15 physical observation: two 003_restart BLE sender SIGKILL attempts left
1B44 Connected=yes in BlueZ after ST exit, preventing discovery. UNRESOLVED by
graceful cleanup; manual exact-device disconnect restored Connected=no. In the
second run, companion B graceful EOF did exercise forced BlueZ release successfully
(ordinary disconnect timeout -> Connected=false). See TODO for exact runs/fingerprint;
this does not close the crash-recovery or complete physical-validation gates.

### TODO_049 — [todos/TODO_049_FT1_NON_POSIX_DURABLE_OWNERSHIP.md](todos/TODO_049_FT1_NON_POSIX_DURABLE_OWNERSHIP.md)

Status: DEFERRED / severity BLOCKER

Deferred by operator decision on 2026-10-15; resume only on a separate operator instruction.

Source: REVIEW_002/F001 at `6fdeb00c220b3e27219fb6b5bb34f078f3bb717a`; REVIEW_004/F006 добавил supplied Windows CPython 3.12 reproduction. DEFERRED сохранён.
Goal: preserve documented non-POSIX single-process best-effort FT1 admission and
cleanup without mandatory `fcntl`, retaining POSIX cross-process ownership and
publication guarantees. Backend/fallback design is not yet selected.
Required gates: deterministic no-`fcntl` TX/RX/recursive/cleanup coverage, POSIX
ownership/publication regressions, full pytest/compile and independent re-review.
Review repro is defect evidence; implementation and acceptance validation are OPEN.

### TODO_050 — [todos/TODO_050_FT1_TIMEOUT_RESUME_SETTLEMENT_RACE.md](todos/TODO_050_FT1_TIMEOUT_RESUME_SETTLEMENT_RACE.md)

Status: IMPLEMENTED / LOCAL VALIDATION PASS / RE-REVIEW OPEN

Source: REVIEW_002/F002 at `6fdeb00c220b3e27219fb6b5bb34f078f3bb717a`.
Goal: make terminal settlement and ownership/admission coherent so matching timeout
META can resume the same ID without spurious terminal `invalid_metadata` or sender
journal terminalization. Separate task, related to TODO_041 stage-4 same-ID revival;
TODO_041 is unchanged. Required gates: synchronized terminal→release regression,
retained chunks/cursor and sender journal checks, conflict/ownership/failure-path
regressions, full pytest/compile and independent re-review.
Implementation (2026-10-15, `ee9e954` + patch): coalesced matching META replay
through terminal outbox barrier back into RX after release/recursive cleanup.
Unsettled/competing ownership returns busy; release failure retains admission.
Runtime close waits for safe retirement through file_transfer_active.
Nine new deterministic cases plus adjacent regressions:66 PASS/26.26s;
entire FT1 + agent file-transfer suite287 PASS/81.71s; compileall/diff-check PASS.
Full isolated-cache pytest outside sandbox816 PASS/95.99s. Earlier37 BLE failures
were caused by sandbox denying socketpair.send, preventing asyncio loop wakeup;
all37 disappeared without BLE source changes.
Exact source/test digest and evidence in TODO.
Independent re-review remains OPEN; no hardware, firmware changes, commit/push or CI.

## Current validation posture

Repository CI is the normal per-change clean-environment gate. Physical-node claims remain separate: do not infer current-head hardware validity from older run bundles. TODO_034 through TODO_037 have completed host implementation/automated validation but remain explicitly open for the required physical BLE/USB/two-node process-restart matrix. TODO_038 is intentionally deferred until the current firmware/BlueZ throughput characterization establishes a stable pre-checkpoint baseline; its later acceptance must include measured overhead and real silent-remote-ST stall/recovery validation. TODO_040 central settings/profile baud policy is implemented and locally validated; TODO_039 F9/runtime baud work must consume that policy rather than introduce another copy of the same defaults. For the next build-level validation pass, continue to prefer one long-lived `serialterminal agent` process and a broad scenario matrix over repeated manual operator actions; only UI-specific behavior that the machine API cannot exercise should require a separate human pass.

## Experimental architecture-repair series

Demarcation baseline: SerialTerminal `b7f58f8`, Chatter `2d8723ca`.
Execution order: `lora-sack/chatter/ARCHITECTURE_REPAIR_EXECUTION_PLAN_2026-10-11.md`.
TODO_041 stages 1–3 passed local validation (477 pytest tests with an isolated
device cache): transport/session lifecycle, owned host write drain, visible RX
worker failures, shared monotonic deadlines, partial retention/quarantine and
negative RESULT stop, immutable wire snapshots, checkpoint-before-RESUME and
publication/tombstone-before-OK. Same-ID revival and later stages remain open. This
does not close TODO_041 or physical gates. FLOW/CAPS/QUERY remains deferred for this series.

Architecture repair experimental checkpoint (2026-10-11): stage 4 `f9c8a8f`
revalidated; machine contract, bounded outbox/RX/control and composed FT1 coordinator
implemented in the working tree, full isolated-cache pytest 543 PASS. This is local
software evidence; restart/reset, four-transport and performance gates remain open.
Local QUERY belongs only to `/m1`, not the deferred FT1 FLOW/CAPS/QUERY extension.

Manual-reset finding (2026-10-11): forward USB sender reset completed a verified
30 KiB same-ID transfer; reverse receiver reset gave bounded LINK_FAIL. Agent EOF
then removed the receiver .part through implicit user cancellation. Local shutdown
fix preserves the existing suspension path; regression reproduces the deletion on
v5 and passes EOF-retain/resume plus explicit-cancel on the fix. Updated isolated-cache full suite 545 PASS/48.56s; compileall/diff-check PASS.
Hardware retention/resume gate pending. Details/evidence in TODO_041; this does
not implement the deferred TODO_042 batched repair or close architecture stage 8.

Final experimental checkpoint 2026-10-11: v6 EOF-retain/same-ID resume physically
PASS; frozen-v5 normal transport matrix 16/16 application PASS; v6 USB/BLE
META/END resets, repeated reset and recovery cancel PASS; four-topology recovery
coverage and current HCI interval7.5ms/MTU247/DLE251/244+117 writes recorded.
Full software suite remains 545 PASS/48.56s. Results and evidence boundaries:
`/home/dream/coding/журнал экспериментов/ИТОГИ_ПУНКТОВ_1-8_2026-10-11.md`.
TODO_041 broader FLOW/midstream scope remains OPEN. TODO_042 was DEFERRED at
that experimental checkpoint. Current recursive implementation/review status is
recorded above under TODO_042 and TODO_043; this paragraph is historical evidence.
No new commit/push/current-head CI. Work stopped at experimental stage8.


Timing/recursive test revision 2026-10-12: актуальные tests проверяют recursive missing service files, >28 isolated ranges, nested loss и bounded control/resume; 571 pytest PASS, compileall/diff-check PASS. Radio deadlines Chatter derived from SPI PHY/LoRa ToA/ACK/retry; no implicit3600s or sweep hour cap. Detailed inventory: TIMING_AUDIT.md. Hardware smoke results and limitations: `журнал экспериментов/ST_TIMING_REVISION_20261012T131217Z`; full topology/reset matrix not claimed. Experimental policy: `/home/dream/coding/AGENTS.md`.

Final host-only repair series checkpoint (2026-10-15): TODO_043–TODO_047
implementations and local regression validation complete, including the exact
TODO_044 checkpoint-budget/TTL follow-up. Final isolated-cache pytest775 PASS
(97.88s), compileall/diff-check PASS. Independent post-fix review and CI remain
open; no hardware run, firmware change, push or merge. This does not close the
physical/review acceptance gates of TODO_041/TODO_042.

TODO_044 exact checkpoint-budget/TTL follow-up committed as9f7dc68;
TODO_047 retains the final cumulative implementation trees and validation evidence.

## Luna preparation and review triage — 2026-10-16

All canonical TODOs from both projects are accounted for in
[TODO_COVERAGE.md](/home/dream/coding/luna_runs/TODO_COVERAGE.md), including
software/documentation, CLOSED, SUPERSEDED and DEFERRED gates. New scenarios
018–027 fill missing physical planning; preparation does not resume deferred work.
Actual harness/analyzer readiness of every unrun suite is recorded in
[READINESS_AUDIT.md](/home/dream/coding/luna_runs/READINESS_AUDIT.md).
[REVIEW_TRIAGE.md](/home/dream/coding/luna_runs/REVIEW_TRIAGE.md) records all
numbered and legacy review triage; no new review verdict or hardware acceptance.
No hardware, build, flash, commit or push performed in this preparation task.
