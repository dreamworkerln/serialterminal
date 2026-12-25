# ST: ревизия таймаутов и интервалов

Ревизия production Python: `src/`, entrypoints и `tools/`. Тестовые mock deadlines не являются runtime настройками. Начальный AST список: 114 строк; hotkey `self.retry="?"` исключён как ложное совпадение. Дополнены TTL, вложенные poll waits, CLI defaults, sweep phase returns и новые профильные формулы. JSON с контекстом и исходный dirty snapshot хранятся в журнале `ST_TIMING_REVISION_20261012T131217Z`. Строки первоначального списка относятся к BASE; дополненные — к текущим исходникам. Дубликаты применения одной policy оставлены для проверки всех мест.

Физические deadlines принадлежат ChatterProfile. Generic FT1 получает optional `timing_budget_s(control/resume/drain)` и не импортирует LoRa. Профиль читает `/config` и реальные SPI registers через `/radio read config`; cache привязан к connection generation, controller epoch и configuration revision. При local boot последний проверенный PHY оценивает control/idle deadline уже принятого файла, но не даёт RF admission: новая отправка требует READY и fresh readback. После SAVED/repair старый PHY не используется даже для boot deadline. Нет достоверного readback — нет RF submission, ошибка `radio_timing_unavailable`. Явные caller deadlines сохраняются.

Расчёт следует SX127x/RadioLib и retry policy RF v6. Tss = 2^SF / BW.
LDRO, CR и преамбула берутся из readback. PL включает 12 байт radio header.
SACK_REQ занимает 17 байт, SACK — 22 (включая TX16). Окно ответа учитывает ToA ответа,
преамбулу, разворот и бюджет обслуживания.

Для дедлайна SACK учитываются два возможных DATA в очереди /m1, отдельные
пределы запросов маски и раундов DATA, а также backoff запроса. В S-FHSS
бюджет учитывает длительность прыжка из `CFG FHSS`, ожидание очереди
начала обмена и окна синхронизации. При повторной встрече последний
снимок доступен для расчёта idle/control уже принятого файла. Для нового
SUBMIT требуется подтверждённая сессия либо фиксированная частота.

Binary budget резервирует два firmware slots и ограниченное ожидание
`OUTPUT_BUSY`. FT1 control/resume учитывает оба направления обмена.
Idle = (max_control_replays + 1) × control + drain. Drain существующих
M1 tickets ограничен оставшимся временем допущенных запросов и локальным
запасом. Cancel ждёт границу уже начатого TX. Boot READY сохраняет расчёт
от ToA однобайтового аппаратного self-test.

Это верхние сроки ожидания, не задержки: LINK_OK, RESULT, RESUME и notifications будят немедленно. ST не создаёт новых RF retry. Непрерывный посторонний RF traffic может удерживать firmware channel busy дольше модели; finite host deadline тогда даёт явный fail/unknown, а не доказанную потерю пакета. В этой ревизии не добавлен отдельный RF scheduler.

Фиксированная частота, 243 байта USER, LDRO в примерах по длительности
символа. Значения рассчитаны через [RadioTiming](src/serialterminal/profiles/chatter/radio_timing.py).
В `binary` и `drain` каждый из двух слотов резервирует до 96 с на
`OUTPUT_BUSY`. В `control` и `resume` четыре слота без этой добавки.
При активном S-FHSS к одной транзакции прибавляется
`(1 + attempts²) × 3 × dwell_us / 1_000_000` секунд.

При промахе кэша `RadioTimingReader` сопоставляет `/config` и `/radio read config`.
Строка `CFG FHSS` сообщает `off`, `acquiring` или `hopping`. При поиске
возвращается `radio_fhss_acquiring`. Для прыжков требуется положительный
`dwell_us`, для фиксированной частоты — ноль. Если строки нет, профиль
использует совместимый режим фиксированной частоты. Изменение состояния
сбрасывает кэш для следующего чтения.

Пример для длительности прыжка 100 мс и пяти попыток: запас одной
транзакции растёт на 7.8 с, `binary` — на 15.6 с, `control` — на 31.2 с.
Это подстановка в формулу, а не измеренная длительность прыжка.

| PHY, CR4/5, preamble8, explicit, CRC, attempts5 | ToA255 | Binary bound | Control/RESUME bound |
|---|---:|---:|---:|
| SF7 BW500 | 0.100 s | 203.264000 s | 17.528000 s |
| SF12 BW500 | 1.928 s | 330.119000 s | 271.238000 s |
| SF12 BW7.8 | 144.542 s | 9349.496576 s | 18309.993151 s |

Удалены общий default 3600 s и sweep cap 3600 s. ROOT/child не имеют общего часового срока; unanswered control ограничен 3 replay, каждый child — собственным budget, глубина — 8, отсутствие прогресса — 3 завершённых цикла. Generic opaque transport без timing capability сохраняет application fallback (30 s control, 1 s resume, 10 s drain, 120 s idle); это не физическая оценка LoRa. Host discovery/connect/write/poll/fsync/TTL constants сохранены по назначениям ниже.

## Реестр исходной ревизии

Строки с номерами относятся к снимку ревизии. Для действующих расчётов
профиля используйте функции выше. Номера строк в таблице не являются
стабильными идентификаторами после изменений исходников.

| Файл:строка | Константа / параметр / ожидание | До | После / действующая policy | ToA | Назначение и решение |
|---|---|---|---|---|---|
| src/serialterminal/agent_core.py:168 | `__init__.default_scan_seconds` | 3.0 | 3.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/agent_core.py:169 | `__init__.reconnect_delay` | 0.5 | 0.5 | нет | Пауза после host disconnect/ошибки, не между успешными DATA. |
| src/serialterminal/agent_core.py:473 | `discover.scan_seconds` | None | None | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/agent_core.py:563 | `session.events_after.timeout` | 0.2 | 0.2 | нет | Long-poll событий: максимум ожидания API, новые события будят сразу. |
| src/serialterminal/agent_core.py:598 | `thread.join.timeout` | 1.0 | 1.0 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/agent_core.py:944 | `observe.timeout_ms` | 0 | 0 | нет | Long-poll событий: максимум ожидания API, новые события будят сразу. |
| src/serialterminal/agent_core.py:1681 | `thread.join.timeout` | 1.0 | 1.0 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/ble_discovery.py:51 | `scan_all_ble_devices.timeout` | 3.0 | 3.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/ble_discovery.py:121 | `discover_terminal_ble_devices.timeout` | 3.0 | 3.0 | нет | Host/API ограничение, передаваемое caller; не предположение о PHY. |
| src/serialterminal/ble_discovery.py:243 | `asyncio.sleep` | 0 | 0 | нет | Yield event loop без задержки (0). |
| src/serialterminal/ble_discovery.py:248 | `probe_ble_nus.timeout` | 8.0 | 8.0 | нет | Проверка Bluetooth capability/сервиса; не ожидание LoRa ACK. |
| src/serialterminal/bluetooth_scanner.py:53 | `_scan_ble_async.scan_seconds` | 5.0 | 5.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/bluetooth_scanner.py:54 | `_scan_ble_async.probe_timeout` | 8.0 | 8.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/bluetooth_scanner.py:101 | `scan_ble.scan_seconds` | 5.0 | 5.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/bluetooth_scanner.py:102 | `scan_ble.probe_timeout` | 8.0 | 8.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/bluetooth_scanner.py:117 | `scan_spp.scan_seconds` | 5.0 | 5.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/bluetooth_scanner.py:118 | `scan_spp.probe_timeout` | 8.0 | 8.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/bluetooth_scanner.py:176 | `run_scanner.scan_seconds` | 5.0 | 5.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/bluetooth_scanner.py:177 | `run_scanner.probe_timeout` | 8.0 | 8.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/cli.py:42 | `__init__.scan_seconds` | 3.0 | 3.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/cli.py:612 | `'--scan-seconds'` | дополнено при ревизии | 3.0 | нет | CLI host discovery/probe default; не ожидание радио. |
| src/serialterminal/cli.py:632 | `'--scan-seconds'` | дополнено при ревизии | 3.0 | нет | CLI host discovery/probe default; не ожидание радио. |
| src/serialterminal/cli.py:652 | `'--scan-seconds'` | дополнено при ревизии | 5.0 | нет | CLI host discovery/probe default; не ожидание радио. |
| src/serialterminal/cli.py:657 | `'--probe-timeout'` | дополнено при ревизии | 8.0 | нет | CLI host discovery/probe default; не ожидание радио. |
| src/serialterminal/cli.py:718 | `'--scan-seconds'` | дополнено при ревизии | 3.0 | нет | CLI host discovery/probe default; не ожидание радио. |
| src/serialterminal/cli.py:743 | `_run_session.reconnect_delay` | 0.5 | 0.5 | нет | Пауза после host disconnect/ошибки, не между успешными DATA. |
| src/serialterminal/cli.py:832 | `_run_session.reconnect_delay` | 1.0 | 1.0 | нет | Пауза после host disconnect/ошибки, не между успешными DATA. |
| src/serialterminal/cli.py:861 | `_run_session.reconnect_delay` | 1.0 | 1.0 | нет | Пауза после host disconnect/ошибки, не между успешными DATA. |
| src/serialterminal/file_transfer/core.py:46 | `FILE_RESULT_TIMEOUT_S` | 3600.0 | None; profile-derived при ожидании | да | Итоговый RESULT и recursive repair: общего срока по умолчанию нет; явный параметр ограничивает control wait. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/core.py:47 | `FILE_LOCAL_TX_DRAIN_TIMEOUT_S` | 10.0 | 10.0 только fallback opaque транспорта без timing capability; Chatter получает profile budget | да | Не отпускать lease, пока admitted host/machine writes не settled. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/core.py:48 | `FILE_CONTROL_REPLAY_INTERVAL_S` | 30.0 | 30.0 только fallback opaque транспорта без timing capability; Chatter получает profile budget | да | Обратный RESULT/служебный файл после END: budget radio roundtrip. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/core.py:52 | `FILE_INCOMING_IDLE_TIMEOUT_S` | 120.0 | 120.0 только fallback opaque транспорта без timing capability; Chatter получает profile budget | да | Исчезновение удалённого sender: ждать весь control replay цикл и drain. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/core.py:54 | `FILE_RX_IDLE_SWEEP_S` | дополнено при ревизии | 1.0 | нет | Хранение durable state (TTL) либо частота idle sweep; не timeout радио. |
| src/serialterminal/file_transfer/core.py:480 | `__init__.result_timeout_s` | FILE_RESULT_TIMEOUT_S | None; profile-derived при ожидании | да | Итоговый RESULT и recursive repair: общего срока по умолчанию нет; явный параметр ограничивает control wait. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/core.py:481 | `__init__.control_replay_interval_s` | FILE_CONTROL_REPLAY_INTERVAL_S | None; profile-derived при ожидании | да | Обратный RESULT/служебный файл после END: budget radio roundtrip. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/core.py:485 | `__init__.incoming_idle_timeout_s` | FILE_INCOMING_IDLE_TIMEOUT_S | None; profile-derived при ожидании | да | Исчезновение удалённого sender: ждать весь control replay цикл и drain. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/core.py:751 | `_send_message.deadline` | None | None | нет | Явный абсолютный monotonic deadline caller; сам не добавляет fixed delay. |
| src/serialterminal/file_transfer/core.py:787 | `_send_message_direct.deadline` | None | None | нет | Явный абсолютный monotonic deadline caller; сам не добавляет fixed delay. |
| src/serialterminal/file_transfer/core.py:997 | `_send_requested_chunks.deadline` | None | None | нет | Явный абсолютный monotonic deadline caller; сам не добавляет fixed delay. |
| src/serialterminal/file_transfer/core.py:1822 | `observe.timeout_ms` | 0 | 0 | нет | Long-poll событий: максимум ожидания API, новые события будят сразу. |
| src/serialterminal/file_transfer/core.py:1935 | `self._rx_thread.join.timeout` | 1.0 | 1.0 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/file_transfer/core.py:1978 | `close: self._rx_thread.join` | дополнено при ревизии | 1.0 | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/file_transfer/manager.py:15 | `_PUBLIC_RESUME_HANDSHAKE_TIMEOUT_S` | 1.0 | None; profile-derived при ожидании | да | Обратный FT1 RESUME после META: radio roundtrip. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/outbox.py:47 | `call.deadline` | None | None | нет | Явный абсолютный monotonic deadline caller; сам не добавляет fixed delay. |
| src/serialterminal/file_transfer/outbox.py:62 | `self.queue.get.timeout` | 0.1 | 0.1 | нет | Poll host worker: проверка shutdown/connection; не задержка активного RF. |
| src/serialterminal/file_transfer/outbox.py:110 | `close.timeout` | 1.0 | 1.0 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/file_transfer/outbox.py:115 | `close: self.worker.join` | дополнено при ревизии | max(0.0, timeout) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/file_transfer/recursive.py | `recursive active child wait` | новая модель или дополнение | condition notification, no independent parent deadline | да | Child ограничен собственными control/progress/depth limits; завершение/отмена уведомляют parent. Child ограничен собственными control/progress/depth limits; завершение/отмена уведомляют parent. |
| src/serialterminal/file_transfer/recursive.py:127 | `_send_message_direct.deadline` | None | None | нет | Явный абсолютный monotonic deadline caller; сам не добавляет fixed delay. |
| src/serialterminal/file_transfer/resumable.py:29 | `FILE_LOCAL_RECOVERY_TIMEOUT_S` | 60.0 | 60.0 | нет | Ограничение восстановления host/controller. RF send после prepare получает отдельный профильный бюджет. |
| src/serialterminal/file_transfer/resumable.py:30 | `FILE_LOCAL_RECOVERY_RETRY_S` | 0.25 | 0.25 | нет | Ограничение восстановления host/controller. RF send после prepare получает отдельный профильный бюджет. |
| src/serialterminal/file_transfer/resumable.py:31 | `FILE_RESUME_HANDSHAKE_TIMEOUT_S` | 3.0 | удалено (неиспользуемый старый default) | да | Обратный FT1 RESUME после META: radio roundtrip. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/resumable.py:33 | `FILE_RESUME_CHECKPOINT_S` | 1.0 | 1.0 | нет | Частота durable checkpoint/fsync; не radio deadline. |
| src/serialterminal/file_transfer/resumable.py:45 | `initialize.local_recovery_timeout_s` | FILE_LOCAL_RECOVERY_TIMEOUT_S | FILE_LOCAL_RECOVERY_TIMEOUT_S | нет | Ограничение восстановления host/controller. RF send после prepare получает отдельный профильный бюджет. |
| src/serialterminal/file_transfer/resumable.py:46 | `initialize.local_recovery_retry_s` | FILE_LOCAL_RECOVERY_RETRY_S | FILE_LOCAL_RECOVERY_RETRY_S | нет | Ограничение восстановления host/controller. RF send после prepare получает отдельный профильный бюджет. |
| src/serialterminal/file_transfer/resumable.py:47 | `initialize.resume_handshake_timeout_s` | FILE_RESUME_HANDSHAKE_TIMEOUT_S | None; profile-derived при ожидании | да | Обратный FT1 RESUME после META: radio roundtrip. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/file_transfer/resumable.py:49 | `initialize.resume_checkpoint_s` | FILE_RESUME_CHECKPOINT_S | FILE_RESUME_CHECKPOINT_S | нет | Частота durable checkpoint/fsync; не radio deadline. |
| src/serialterminal/file_transfer/resumable.py:71 | `_send_message_direct.deadline` | None | None | нет | Явный абсолютный monotonic deadline caller; сам не добавляет fixed delay. |
| src/serialterminal/file_transfer/resumable.py:80 | `recovery_deadline` | None | None | нет | Ограничение восстановления host/controller. RF send после prepare получает отдельный профильный бюджет. |
| src/serialterminal/file_transfer/resumable.py:932 | `display_snapshot: self._records.get` | дополнено при ревизии | self._suspended_ids[-1] | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/file_transfer/resumable.py:953 | `self._rx_thread.join.timeout` | 1.0 | 1.0 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/file_transfer/resumable.py:958 | `close: self._rx_thread.join` | дополнено при ревизии | 1.0 | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/file_transfer/resume_store.py:14 | `DEFAULT_STATE_TTL_S` | дополнено при ревизии | 7 * 24 * 3600.0 | нет | Хранение durable state (TTL) либо частота idle sweep; не timeout радио. |
| src/serialterminal/profiles/chatter/binary_pipeline.py:277 | `settle_binary: self._condition.wait` | дополнено при ревизии | min(0.1, remaining) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/binary_user.py:23 | `BINARY_PRESENTATION_TIMEOUT_S` | 30.0 | 30.0 только прямой adapter с отключённой timing capability; production ChatterProfile использует ToA | да | Ожидание LINK_OK/FAIL и освобождения двух firmware slots. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/profiles/chatter/binary_user.py:24 | `BINARY_MODE_QUERY_TIMEOUT_S` | 5.0 | 5.0 | нет | Локальная команда/help по USB/BLE, без LoRa передачи. |
| src/serialterminal/profiles/chatter/binary_user.py:25 | `CONTROLLER_READY_TIMEOUT_S` | 15.0 | 15 s host base + 1.5 × ToA boot self-test + UART guard; явный override сохраняется | да | Host boot + радиопередача boot self-test перед READY. Добавлен физический boot self-test; неизвестный PHY оценивается самым медленным допустимым. |
| src/serialterminal/profiles/chatter/binary_user.py:159 | `__init__.presentation_timeout_s` | BINARY_PRESENTATION_TIMEOUT_S | BINARY_PRESENTATION_TIMEOUT_S только прямой adapter с отключённой timing capability; production ChatterProfile использует ToA | да | Ожидание LINK_OK/FAIL и освобождения двух firmware slots. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/profiles/chatter/binary_user.py:160 | `__init__.mode_query_timeout_s` | BINARY_MODE_QUERY_TIMEOUT_S | BINARY_MODE_QUERY_TIMEOUT_S | нет | Локальная команда/help по USB/BLE, без LoRa передачи. |
| src/serialterminal/profiles/chatter/binary_user.py:161 | `__init__.controller_ready_timeout_s` | CONTROLLER_READY_TIMEOUT_S | 15 s host base + 1.5 × ToA boot self-test + UART guard; явный override сохраняется | да | Host boot + радиопередача boot self-test перед READY. Добавлен физический boot self-test; неизвестный PHY оценивается самым медленным допустимым. |
| src/serialterminal/profiles/chatter/binary_user.py:228 | `_submit_line.deadline` | None | None | нет | Явный абсолютный monotonic deadline caller; сам не добавляет fixed delay. |
| src/serialterminal/profiles/chatter/binary_user.py:242 | `_bounded_lock: lock.acquire` | дополнено при ревизии | max(0.0, deadline - time.monotonic()) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/binary_user.py:467 | `_wait_until_controller_ready.timeout_s` | None | 15 s host base + 1.5 × ToA boot self-test + UART guard; явный override сохраняется | да | Host boot + радиопередача boot self-test перед READY. Добавлен физический boot self-test; неизвестный PHY оценивается самым медленным допустимым. |
| src/serialterminal/profiles/chatter/binary_user.py:468 | `_wait_until_controller_ready.deadline` | None | 15 s host base + 1.5 × ToA boot self-test + UART guard; явный override сохраняется | да | Host boot + радиопередача boot self-test перед READY. Добавлен физический boot self-test; неизвестный PHY оценивается самым медленным допустимым. |
| src/serialterminal/profiles/chatter/binary_user.py:520 | `wait_controller_ready.timeout_s` | None | 15 s host base + 1.5 × ToA boot self-test + UART guard; явный override сохраняется | да | Host boot + радиопередача boot self-test перед READY. Добавлен физический boot self-test; неизвестный PHY оценивается самым медленным допустимым. |
| src/serialterminal/profiles/chatter/binary_user.py:543 | `_ensure_binary_presentation_available.deadline` | None | None | нет | Явный абсолютный monotonic deadline caller; сам не добавляет fixed delay. |
| src/serialterminal/profiles/chatter/binary_user.py:555 | `_wait_until_controller_ready: self._condition.wait` | дополнено при ревизии | min(0.1, remaining) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/binary_user.py:659 | `_ensure_binary_presentation_available: self._condition.wait` | дополнено при ревизии | min(0.1, remaining) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/binary_user.py:832 | `send_binary_until: self._condition.wait` | дополнено при ревизии | min(0.1, remaining) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/machine_client.py | `settle CREDIT query guard` | новая модель или дополнение | 0.1 s after hints | нет | Локальная recovery/correlation policy, не physical retry. |
| src/serialterminal/profiles/chatter/machine_client.py | `settle QUERY lead-in` | новая модель или дополнение | last 1 s of ticket budget | нет | QUERY читает cached local outcome того же M1 request; не повторяет RF. |
| src/serialterminal/profiles/chatter/machine_client.py:71 | `time.monotonic + constant` | 5.0 | 5.0 | нет | Локальная M1 negotiation/QUERY (5 s) или CLOSE (0.5 s), без RF retry. |
| src/serialterminal/profiles/chatter/machine_client.py:78 | `self.closed.wait` | 0.1 | 0.1 | нет | Poll controller reconnect lifecycle на host. |
| src/serialterminal/profiles/chatter/machine_client.py:88 | `time.monotonic + constant` | 5.0 | 5.0 | нет | Локальная M1 negotiation/QUERY (5 s) или CLOSE (0.5 s), без RF retry. |
| src/serialterminal/profiles/chatter/machine_client.py:113 | `_negotiate: self.condition.wait` | дополнено при ревизии | min(remaining, 0.1) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/machine_client.py:118 | `_negotiate: self.condition.wait` | дополнено при ревизии | min(remaining, 0.1) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/machine_client.py:160 | `_ready: self.condition.wait` | дополнено при ревизии | min(remaining, 0.1) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/machine_client.py:320 | `settle_binary: self.condition.wait` | дополнено при ревизии | min(remaining, 0.1) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/machine_client.py:365 | `time.monotonic + constant` | 0.5 | 0.5 | нет | Локальная M1 negotiation/QUERY (5 s) или CLOSE (0.5 s), без RF retry. |
| src/serialterminal/profiles/chatter/machine_client.py:369 | `drain_binary: self.condition.wait` | дополнено при ревизии | min(remaining, 0.1) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/machine_client.py:378 | `self.start_thread.join.timeout` | 0.5 | 0.5 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/profiles/chatter/machine_client.py:397 | `close: self.start_thread.join` | дополнено при ревизии | 0.5 | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/presentation.py:40 | `: ''.join` | дополнено при ревизии | (chr(value) for value in range(33)) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/radio_timing.py | `sack_response_window_s()` | ACK guard | ToA(SACK) + ceil(max(10% × ToA пары, 4 мс), мс) + преамбула + 2 мс | да | Окно после запроса маски. |
| src/serialterminal/profiles/chatter/radio_timing.py | `SACK_OUTPUT_WAIT_S` | — | 96 с на слот | нет | Ожидание handoff при занятом выводе. |
| src/serialterminal/profiles/chatter/radio_timing.py | `LOCAL_COMMAND_TIMEOUT_S` | новая модель или дополнение | 5 s | нет | Локальная metadata команда USB/BLE, без LoRa roundtrip. |
| src/serialterminal/profiles/chatter/radio_timing.py | `TX_TIMEOUT_TOA_FACTOR` | новая модель или дополнение | 1.5 | да | Firmware TxDone watchdog: множитель ToA, не фиксированное время. Firmware TxDone watchdog: множитель ToA, не фиксированное время. |
| src/serialterminal/profiles/chatter/radio_timing.py | `transaction_s()` | DATA backoff | Для A попыток: A × (2 × 1.5 × ToA(DATA) + A × (3.5 × ToA(SACK_REQ) + окно ответа)) + ожидание прыжков | да | Включает повтор запроса и отдельный бюджет раундов DATA. |
| src/serialterminal/profiles/chatter/radio_timing.py:158 | `get: self.condition.wait` | дополнено при ревизии | min(remaining, 0.1) | нет | Локальный poll/worker wait: ограничивает проверку отмены и shutdown; не pacing DATA. Физическое ожидание ограничено внешним deadline. |
| src/serialterminal/profiles/chatter/sweep.py:76 | `_CANCEL_SETTLEMENT_TIMEOUT_S` | 5.0 | удалено; single-TX watchdog + SACK response window + local command budget | да | Срок хранения durable state, не срок передачи. Заменено в ChatterProfile на opaque ToA/SACK/retry budget; generic core не знает PHY. |
| src/serialterminal/profiles/chatter/sweep.py:268 | `phase_timeout_s: 90.0 + RadioTiming(12, 7800, coding_rate=8).budget_s('cancel')` | дополнено при ревизии | 90.0 + RadioTiming(12, 7800, coding_rate=8).budget_s('cancel') | да | Sweep prepare/cleanup: host base + ToA текущего TX cancel; sample settlement: два firmware slot с retry. Apply/verify/start: host commands без RF. Sweep prepare/cleanup: host base + ToA текущего TX cancel; sample settlement: два firmware slot с retry. Apply/verify/start: host commands без RF. |
| src/serialterminal/profiles/chatter/sweep.py:270 | `phase_timeout_s: 45.0` | дополнено при ревизии | 45.0 | нет | Sweep prepare/cleanup: host base + ToA текущего TX cancel; sample settlement: два firmware slot с retry. Apply/verify/start: host commands без RF. |
| src/serialterminal/profiles/chatter/sweep.py:272 | `phase_timeout_s: 20.0` | дополнено при ревизии | 20.0 | нет | Sweep prepare/cleanup: host base + ToA текущего TX cancel; sample settlement: два firmware slot с retry. Apply/verify/start: host commands без RF. |
| src/serialterminal/profiles/chatter/sweep.py:274 | `phase_timeout_s: 10.0` | дополнено при ревизии | 10.0 | нет | Sweep prepare/cleanup: host base + ToA текущего TX cancel; sample settlement: два firmware slot с retry. Apply/verify/start: host commands без RF. |
| src/serialterminal/profiles/chatter/sweep.py:278 | `phase_timeout_s: 30.0 + phy.budget_s('cancel')` | дополнено при ревизии | 30.0 + phy.budget_s('cancel') | да | Sweep prepare/cleanup: host base + ToA текущего TX cancel; sample settlement: два firmware slot с retry. Apply/verify/start: host commands без RF. Sweep prepare/cleanup: host base + ToA текущего TX cancel; sample settlement: два firmware slot с retry. Apply/verify/start: host commands без RF. |
| src/serialterminal/profiles/chatter/sweep.py:288 | `phase_timeout_s: RadioTiming(sf, bw).budget_s('binary', payload)` | дополнено при ревизии | RadioTiming(sf, bw).budget_s('binary', payload) | да | Sweep prepare/cleanup: host base + ToA текущего TX cancel; sample settlement: два firmware slot с retry. Apply/verify/start: host commands без RF. Sweep prepare/cleanup: host base + ToA текущего TX cancel; sample settlement: два firmware slot с retry. Apply/verify/start: host commands без RF. |
| src/serialterminal/profiles/chatter/sweep.py:322 | `_observe_lines.deadline` | None | None | нет | Long-poll событий: максимум ожидания API, новые события будят сразу. |
| src/serialterminal/profiles/chatter/sweep.py:323 | `_observe_lines.timeout_phase` | None | None | нет | Long-poll событий: максимум ожидания API, новые события будят сразу. |
| src/serialterminal/profiles/chatter/sweep.py:685 | `cancel_deadline` | None | None | нет | Явный абсолютный monotonic deadline caller; сам не добавляет fixed delay. |
| src/serialterminal/profiles/chatter/tui.py:46 | `LINK_METRIC_TTL_S` | дополнено при ревизии | 15.0 | нет | Хранение durable state (TTL) либо частота idle sweep; не timeout радио. |
| src/serialterminal/session.py:127 | `__init__.reconnect_delay` | 0.5 | 0.5 | нет | Пауза после host disconnect/ошибки, не между успешными DATA. |
| src/serialterminal/session.py:464 | `events_after.timeout` | 0.0 | 0.0 | нет | Long-poll событий: максимум ожидания API, новые события будят сразу. |
| src/serialterminal/session.py:513 | `wait_connected.timeout` | None | None | нет | Host/API ограничение, передаваемое caller; не предположение о PHY. |
| src/serialterminal/session.py:663 | `time.sleep` | 0.05 | 0.05 | нет | Poll намеренно paused session на host. |
| src/serialterminal/session.py:708 | `time.sleep` | 0.3 | 0.3 | нет | Пауза после исключения/disconnect RX host transport. |
| src/serialterminal/session.py:714 | `self.outgoing.get.timeout` | 0.1 | 0.1 | нет | Poll host worker: проверка shutdown/connection; не задержка активного RF. |
| src/serialterminal/session.py:723 | `self.connected_event.wait.timeout` | 0.1 | 0.1 | нет | Poll host worker: проверка shutdown/connection; не задержка активного RF. |
| src/serialterminal/session.py:844 | `rx.join.timeout` | 1.0 | 1.0 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/session.py:846 | `tx.join.timeout` | 1.0 | 1.0 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/startup_controls.py:50 | `read.timeout` | 0.0 | 0.0 | нет | Host/API ограничение, передаваемое caller; не предположение о PHY. |
| src/serialterminal/sweep.py:20 | `SWEEP_MAX_PHASE_TIMEOUT_S` | 3600.0 | удалено; profile phase budget обязан быть finite и >0 | да | Общий потолок sweep phase ошибочно обрезал медленные PHY. Убрано обрезание физически допустимой длительности часом. |
| src/serialterminal/sweep.py:21 | `SWEEP_SESSION_FENCE_TIMEOUT_S` | 10.0 | 10.0 | нет | Settlement ранее принятых внешних host writes перед получением lease. |
| src/serialterminal/sweep.py:368 | `join.timeout` | None | None | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/terminal.py:45 | `__init__.reconnect_delay` | 0.5 | 0.5 | нет | Пауза после host disconnect/ошибки, не между успешными DATA. |
| src/serialterminal/transports/ble_nus.py:26 | `BLE_WRITE_SIZE_RESOLVE_INTERVAL_S` | 0.05 | 0.05 | нет | Ожидание разрешения размера ATT/GATT write и MTU; не RF. |
| src/serialterminal/transports/ble_nus.py:27 | `BLE_WRITE_SIZE_RESOLVE_TIMEOUT_S` | 0.75 | 0.75 | нет | Ожидание разрешения размера ATT/GATT write и MTU; не RF. |
| src/serialterminal/transports/ble_nus.py:28 | `BLE_BLUEZ_MTU_RESOLVE_TIMEOUT_S` | 1.0 | 1.0 | нет | Ожидание разрешения размера ATT/GATT write и MTU; не RF. |
| src/serialterminal/transports/ble_nus.py:70 | `_scan_raw_devices.timeout` | 3.0 | 3.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/transports/ble_nus.py:81 | `__init__.scan_timeout` | 3.0 | 3.0 | нет | Discovery: время поиска устройств на стороне host. |
| src/serialterminal/transports/ble_nus.py:82 | `__init__.connect_timeout` | 10.0 | 10.0 | нет | Подключение Bluetooth/инициализация host event loop. |
| src/serialterminal/transports/ble_nus.py:83 | `__init__.read_timeout` | 0.2 | 0.2 | нет | Ожидание локальных USB/BLE/RFCOMM bytes; доступные bytes возвращаются сразу. |
| src/serialterminal/transports/ble_nus.py:84 | `__init__.write_timeout` | 5.0 | 5.0 | нет | Запись host USB/BLE bytes; timeout означает возможный unknown outcome, не LoRa failure. |
| src/serialterminal/transports/ble_nus.py:144 | `self._loop_ready.wait.timeout` | 2.0 | 2.0 | нет | Подключение Bluetooth/инициализация host event loop. |
| src/serialterminal/transports/ble_nus.py:681 | `connect: future.result` | дополнено при ревизии | self.scan_timeout + self.connect_timeout + 2.0 | нет | Host Bluetooth discovery/connection command guard, не RF. |
| src/serialterminal/transports/ble_nus.py:715 | `future.result.timeout` | 5.0 | 5.0 | нет | Ограничение host async операции Bluetooth при закрытии. |
| src/serialterminal/transports/ble_nus.py:730 | `self._loop_thread.join.timeout` | 1.0 | 1.0 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |
| src/serialterminal/transports/bluetooth_spp.py:79 | `discover_classic_devices.timeout` | 5.0 | 5.0 | нет | Host/API ограничение, передаваемое caller; не предположение о PHY. |
| src/serialterminal/transports/bluetooth_spp.py:86 | `discover_classic_devices: _run` | дополнено при ревизии | timeout + 3.0 | нет | Host Bluetooth discovery/connection command guard, не RF. |
| src/serialterminal/transports/bluetooth_spp.py:108 | `discover_classic_devices: _run` | дополнено при ревизии | max(timeout, 8.0) + 2.0 | нет | Host Bluetooth discovery/connection command guard, не RF. |
| src/serialterminal/transports/bluetooth_spp.py:159 | `probe_spp_channel.timeout` | 8.0 | 8.0 | нет | Проверка Bluetooth capability/сервиса; не ожидание LoRa ACK. |
| src/serialterminal/transports/bluetooth_spp.py:214 | `test_rfcomm_connection.timeout` | 3.0 | 3.0 | нет | Host/API ограничение, передаваемое caller; не предположение о PHY. |
| src/serialterminal/transports/bluetooth_spp.py:248 | `probe_spp_device.timeout` | 8.0 | 8.0 | нет | Проверка Bluetooth capability/сервиса; не ожидание LoRa ACK. |
| src/serialterminal/transports/bluetooth_spp.py:255 | `probe_spp_device: test_rfcomm_connection` | дополнено при ревизии | min(timeout, 3.0) | нет | Host Bluetooth discovery/connection command guard, не RF. |
| src/serialterminal/transports/bluetooth_spp.py:270 | `discover_spp_devices.timeout` | 3.0 | 3.0 | нет | Host/API ограничение, передаваемое caller; не предположение о PHY. |
| src/serialterminal/transports/bluetooth_spp.py:311 | `__init__.read_timeout` | 0.2 | 0.2 | нет | Ожидание локальных USB/BLE/RFCOMM bytes; доступные bytes возвращаются сразу. |
| src/serialterminal/transports/bluetooth_spp.py:312 | `__init__.connect_timeout` | 5.0 | 5.0 | нет | Подключение Bluetooth/инициализация host event loop. |
| src/serialterminal/transports/serial.py:338 | `ser.timeout` | 0.2 | 0.2 | нет | Ожидание локальных USB/BLE/RFCOMM bytes; доступные bytes возвращаются сразу. |
| src/serialterminal/transports/serial.py:339 | `ser.write_timeout` | 1.0 | 1.0 | нет | Запись host USB/BLE bytes; timeout означает возможный unknown outcome, не LoRa failure. |
| src/serialterminal/transports/serial.py:391 | `self._state_changed.wait.timeout` | 0.05 | 0.05 | нет | Host/API ограничение, передаваемое caller; не предположение о PHY. |
| src/serialterminal/tui_core.py:399 | `self.session.wait_tx_fence.timeout` | 10.0 | 10.0 | нет | Settlement ранее принятых внешних host writes перед получением lease. |
| src/serialterminal/tui_core.py:980 | `self.session.wait_tx_fence.timeout` | 2.0 | 2.0 | нет | Settlement ранее принятых внешних host writes перед получением lease. |
| usb_timing_logger.py:19 | `READ_TIMEOUT_S` | 0.2 | 0.2 | нет | Ожидание локальных USB/BLE/RFCOMM bytes; доступные bytes возвращаются сразу. |
| usb_timing_logger.py:20 | `RECONNECT_DELAY_S` | 0.5 | 0.5 | нет | Host lifecycle/I/O policy; физический deadline рассчитывает profile. |
| usb_timing_logger.py:68 | `ser.write_timeout` | 1.0 | 1.0 | нет | Запись host USB/BLE bytes; timeout означает возможный unknown outcome, не LoRa failure. |
| usb_timing_logger.py:180 | `time.sleep` | 0.25 | 0.25 | нет | Poll/reconnect служебного host worker, не pacing DATA. |
| usb_timing_logger.py:186 | `thread.join.timeout` | 2.0 | 2.0 | нет | Ожидание завершения host worker при закрытии; не доказательство RF settlement. |

Проверка: 571 pytest tests passed; compileall и git diff --check прошли. Аппаратные результаты фиксируются отдельно в том же журнале, они не подменяются mock тестами.
