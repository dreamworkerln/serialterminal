# Исходящие сообщения: понятные статусы и восстановление presentation queue

TODO-ID: TODO_066
Status: OPEN / PARTIAL: keeper and LDRO classification implemented; general design/recovery not started
Created: 2026-11-07
Updated: 2026-12-07
Source: прямой запрос оператора после блокировки human ввода командами /keeper.
Observed source base: `dev_tui_exp_recursive_missing@f350081b945c7b2801dd6236c23072dd61f7458e`.

## Проблема и evidence

В открытом SerialTerminal оператор отправлял `/keeper` и варианты. Нода отвечала
`[SYS] KEEPER ...`, но ST не знал нового семейства команд и классифицировал его
как USER payload. Введённая строка не отображалась сразу: ST удерживал её до
обычного `> ...`/error результата передачи. Command reply не закрывал ожидание,
и четыре слота `PENDING_PRESENTATION_LIMIT` заполнились. После этого как
`/keeper`, так и обычный текст отклонялись:

```text
/keeper
[serialterminal] pending presentation queue full; line not sent
```

Это сообщение локального ST, не свидетельство RF queue/memory exhaustion ноды.
Нода /keeper распознавала; сам по себе симптом не доказывает передачу команды
по радио. Источник наблюдения — предоставленный оператором transcript этого
диалога; новые hardware logs в рамках оформления задачи не собирались.

Source path: `TerminalSession._submit_interactive_line()` →
`profile.recognized_command()` → либо immediate local echo, либо
`ChatterPresentation.submit_payload()` и ожидание firmware result. Неполный список
команд стал бесконечно живущим ожиданием USER. Source-чтение подтверждает механизм;
отдельный hardware differential repro ещё не выполнен.

## Выполненная часть в текущем коммите

В коммите, содержащем эту запись (parent `f350081b945c7b2801dd6236c23072dd61f7458e`),
по непосредственному указанию оператора выполнен узкий fix: `/keeper` и его
варианты распознаются профилем Chatter, отображаются сразу и не занимают USER
presentation slots. Regression tests проверяют повторные команды и их работу при
уже полной очереди настоящих USER. Read-only keeper/saved и mutating варианты
разделены существующим transfer guard. Это не реализация общей устойчивости
очереди и не новая UI-модель сообщений; данный TODO остаётся OPEN.
Сохранение mouse capture по F8 — независимая текущая UI-правка, не scope TODO_066.

## Требования оператора

### Устойчивость при расхождении ST и ноды

- [ ] Спроектировать контракт, при котором новая/нераспознанная ST команда,
  обработанная нодой локально, не может навсегда занять USER presentation slot.
  Не сводить решение к постоянному ручному расширению whitelist или росту лимита.
- [ ] Проверить все доступные семейства команд и ошибочные аргументы, version/
  capability differences. Обсудить, как profile определяет command-versus-payload,
  что делает с неизвестным вводом и как распознаётся несовпадение ожидания/ответа.
- [ ] Разделить transport TX admission, firmware acceptance/response и только
  экранный presentation bookkeeping. Ошибка экранного учёта не должна бесконечно
  блокировать дальнейший ввод либо выдавать его за отправленный/доставленный.
- [ ] Определить finite lifetime и восстановление зависших ожиданий: cancel/reset/
  retry пользователя, disconnect/reconnect, controller epoch и штатный shutdown.
  При неоднозначном результате сохранять UNKNOWN; timeout не разрешает слепой
  повтор уже возможно исполненной передачи.
- [ ] При заполнении очереди объяснять причину и безопасные доступные действия,
  показывать pending операции, а не только строку queue full. Команды локального
  управления/диагностики не должны зависеть от свободного USER presentation slot.

### Понятное отображение исходящего сообщения

Оператору сейчас неясно, принято ли набранное сообщение на передачу: после Enter
оно исчезает, а затем появляется при определённом firmware результате. Требуется
видимая запись/статус уже с момента локального принятия, с дальнейшими обновлениями.

- [ ] Согласовать отображение и состояния: принято ST / ожидает подключения или
  записи / передано transport / подтверждено нодой / получен результат передачи /
  ошибка / отменено / неизвестно — только там, где соответствующее доказательство
  действительно доступно. Названия и оформление пока не выбраны.
- [ ] Ясно различать queued, written, RF start/TxDone, matching link ACK и приём
  удалённым приложением. Не отображать delivered по одному host write и не
  придумывать отсутствующие firmware confirmations.
- [ ] Сохранять узнаваемый исходный текст, связь статуса с конкретным вводом и
  порядок, включая одинаковые повторные payloads, retries и поздние результаты.
  Предотвратить исчезновение, дублирование и ошибочное закрытие соседнего сообщения.
- [ ] Обсудить local echo команд и payloads, classic/TUI presentation, scrollback/
  follow/clear, reconnect/reboot и реальные ошибки. Обновление строки не должно
  портить читаемую историю или скрывать результат отказа.
- [ ] Логи сохраняют фактические события независимо от экранного отображения;
  один UI статус не заменяет forensic evidence и API transport outcome.

## Ограничения

Generic transport/session/agent не узнают команды Chatter. Protocol-specific
классификация и доказательства принадлежат profile; generic UI получает общий
контракт состояний. Сохранить независимые USB/BLE streams, FT1/machine admission,
credits и bounded resources. Строка `[SYS]` без корреляции не считается ответом
на произвольный pending USER; нельзя освободить все слоты по чужому сообщению.
Не превращать presentation timeout/clear в подтверждение доставки или повтор RF.

Scope — SerialTerminal. Изменение firmware/protocol при необходимости требует
отдельной firmware-задачи; здесь нельзя обходить эту границу. До реализации
обсудить конкретные recovery и UI semantics. Оформление не запускает audit,
новые TODO, hardware run, commit/push или автоматическое изменение нод.

## Validation / acceptance

- [ ] Tests команд известного/нового семейства и неверных аргументов: много
  повторов без накопления presentation slots; ответ ноды не ошибочно закрывает USER.
- [ ] Lost/delayed/duplicate/reordered responses, идентичные сообщения, no result,
  full queue, cancel/retry/reconnect/epoch; bound и безопасное восстановление.
- [ ] UI/PTTY tests: ввод сразу виден с верным статусом, успешный/неуспешный/UNKNOWN
  переходы наблюдаемы, scrollback/history/clear и concurrent FT1 не регрессируют.
- [ ] Проверить generic и Chatter профили, classic/TUI, USB/BLE behavior через mocks;
  полный общий local/server software suite, syntax/lint и semantic diff review.
- [ ] Операторский retest на exact ST/node checkpoints для исходного сценария и
  наблюдаемости статусов; hardware запускается отдельно, сырые логи остаются в
  journal_of_experiments, в чат — сводки Python-анализатора.
- [ ] README/ARCHITECTURE/LOGGING/AGENT_API и skills синхронизировать только по
  изменившимся контрактам; сохранить существующие frame и payload semantics.

## Связи и результат

[TODO_058](TODO_058_CHATTER_LOCAL_LIFECYCLE_GRAMMAR.md) — controller epoch/result
parsing; [TODO_059](TODO_059_TX_QUEUE_TARGET_OWNERSHIP.md) — generic TX ownership.
Эта задача не объявляет их закрытыми и не переносит их scope автоматически.

Implemented: PARTIAL — keeper classification/local echo и transfer guard реализованы
в коммите с этой записью; общая модель статусов и восстановления NOT STARTED.
Validated: keeper fix — full pytest 1472 PASS (123.52 s), compileall/Ruff PASS
на текущем checkpoint; общая recovery/UI-модель NOT IMPLEMENTED / NOT VALIDATED.
Status: OPEN.

## Checkpoint 2026-11-10

- [x] `/keeper` и его варианты, включая неверные аргументы, классифицируются
  профилем как локальные команды и сразу отображаются без USER presentation slot.
- [x] Regression coverage: повторные команды, уже полная USER-очередь, сохранение
  настоящих pending USER; read-only keeper/saved и mutation guard разделены.
- [ ] Общая устойчивость к новым неизвестным командам, finite lifetime, recovery
  и новая UI-модель исходящих сообщений — остаются открытыми.

Сохранение F8 в `serialterminal.json` включено в тот же коммит как независимая
UI-правка; это не выполнение требований TODO_066 и не централизация defaults TODO_040.
AGENT_API.md и repo-local agent skill сверены: JSONL contract не менялся,
изменений в них не требуется. REVIEW_007 сохраняется как исторический отчёт
на исходный checkpoint, его findings этим коммитом не объявляются исправленными.
Hardware/operator retest NOT RUN; аппаратный acceptance остаётся OPEN.

Software validation перед коммитом: `python -m compileall -q src serialterminal.py
usb_timing_logger.py tools scripts` — PASS; `ruff check src tests serialterminal.py
usb_timing_logger.py tools scripts` — PASS; `pytest -q` — 1472 PASS / 123.52 s;
`git diff --check` — PASS. Lizard с текущими workflow thresholds выполнен advisory:
149 warnings; они не объявлены исправленными. Это software checks, не полный единый
local/server CI: общий entrypoint ещё не реализован (TODO_051 OPEN). GitHub CI NOT RUN.

## Checkpoint 2026-12-07: LDRO command classification

По transcript оператора `/ldro auto` и `/ldro on` отклонялись локальным
`pending presentation queue full; line not sent`. В ST отсутствовало семейство
`/ldro`: команда ошибочно занимала USER presentation slot и ожидала RF result,
который локальный ответ LDRO не предоставляет. Конкретный состав четырёх уже
зависших строк в открытой сессии из transcript не установлен.

Узкое исправление на базе
`dev_tui_exp_recursive_missing@cb7fb7303c293c2c5dd5c373820b88d11df961f4`:

- [x] `/ldro`, `auto|on|off|table`, неверные аргументы и суффиксы распознаются
  Chatter profile как локальные команды, сразу отображаются и не занимают USER
  presentation slots; настоящие pending USER сохраняются, включая полную очередь.
- [x] Read-only `/ldro` разрешён существующим FT1 guard; изменения режима и
  невалидный ввод остаются disruptive. Generic terminal/session/transport не
  приобретают знания о команде или радиоконфигурации.
- [x] Regression до source-fix: 10 FAIL с прежним кодом. После source-fix:
  `pytest -q tests/test_presentation.py tests/test_terminal.py tests/test_profiles.py`
  — 63 PASS; compileall и Ruff — PASS. Проверки выполнены в изолированном
  `/tmp/serialterminal-ldro-check`, вне ограничивающего sandbox.
- [x] Полный `pytest -q` — 1482 PASS / 123.67 s; 7 DeprecationWarning о
  `multiprocessing`/fork в существующих многопоточных tests. `git diff --check` — PASS.
- [ ] Hardware/operator retest после перезапуска ST — NOT RUN.

Source+tests patch SHA256 (`git diff --binary -- src tests`):
`15a8c838f6146adfcd3f5e9b4fe8eb8495da2cf1b57eef463ebde3f956802b3f`.

Read-only сверка firmware выполнена через GitHub на
`dreamworkerln/lora-sack-protocol@470cde09b61bd2ac9428d0492bf3842434e8917a`:
`TerminalIo.cpp` обрабатывает `/ldro*` локально, в том числе INVALID. По
`RadioConfigValues.hpp` и `RadioService::configureLoRaRate()` AUTO использует
RadioLib и порог 16000 us; TABLE принудительно задаёт LDRO по правилу 4000 us.
При SF12/BW500 длительность символа 8192 us: AUTO даёт OFF, TABLE — ON.
`effective` в ответах Scheduler вычисляется из accepted/requested config;
это не аппаратный readback. Фактический LDRO bit проверяется отдельным radio
read/validate. Firmware и настройки нод этой задачей не менялись.

README.md дополнен описанием `/ldro` и необходимого перезапуска ST.
ARCHITECTURE.md, AGENT_API.md и repo-local agent skill сверены: классификация
остаётся profile-owned, общий JSONL/API contract не меняется. Общая recovery/UI
модель по-прежнему NOT IMPLEMENTED; исправление не очищает старую очередь в уже
запущенном процессе. Для загрузки изменения нужен перезапуск ST. Commit/push и
GitHub CI не выполнялись.
