# Ревизия синхронизации транспорта Chatter в SerialTerminal

REVIEW-ID: REVIEW_008  
Разобрано в TODO: [TODO_068](../todos/TODO_068_TRANSPORT_CONNECTION_GENERATION.md), [TODO_069](../todos/TODO_069_BLE_GATT_WRITE_OUTCOME.md), [TODO_070](../todos/TODO_070_USB_WRITE_DRAIN_SHUTDOWN.md)  
Status: COMPLETE  
Verdict: RED  
Date UTC: 2026-12-20  
Reviewer: Codex, ревизия исходников и целевые воспроизведения

## Reviewed state

- Репозиторий SerialTerminal, ветка `dev_tui_exp_recursive_missing_fhss`, чистый снимок [a19fadb7d3497b192511e369d4aec70504649d60](https://github.com/dreamworkerln/serialterminal/commit/a19fadb7d3497b192511e369d4aec70504649d60). Историческая база не выбиралась. [SHA-256 входных файлов](../../../c++/lora-sack/chatter/reviews/evidence/REVIEW_016/st-source-inputs.sha256).
- Парное ревью Chatter — [REVIEW_016](../../../c++/lora-sack/chatter/reviews/REVIEW_016_BLE_USB_TRANSPORT_SYNCHRONIZATION.md). Контракт — [Chatter Machine Protocol V1](../CHATTER_MACHINE_PROTOCOL_V1.md).

## Scope

BLE NUS и USB pyserial, публикация подключения и отключения, приём порций и сборка строк, границы автоматического повтора, связь событий соединения со ST machine client, BINARY-входом FT1 и чтением профиля радио. Проверка охватывает общий путь ST, используемый TUI и agent. Драйверы ОС и работа протокола FT1 после принятия входящего BINARY за пределами этого прохода.

## Findings

### F001 — HIGH. Буфер BLE RX переносит байты между поколениями подключения

Notify callback проверяет generation, затем кладёт в общую очередь `ReceivedChunk(stream, data)` без generation. Проверка и постановка также разделены. `read_chunk()` извлекает уже накопленные записи или их частично прочитанный хвост из `_rx_pending`; старые записи не очищаются на переходе соединения и не проверяются при выдаче. Сброс декодеров в `ManagedSession` очищает состояние уровня сборки строки, но не эту очередь. В тесте в старом подключении читаются четыре байта `old-`, после disconnect и публикации нового подключения первой выдаётся старая порция `tail`, затем `fresh`. [Очередь notify](../src/serialterminal/transports/ble_nus.py#L238), [чтение порций](../src/serialterminal/transports/ble_nus.py#L882), [сброс Session](../src/serialterminal/session.py#L636).

Старые байты могут попасть в обработку новым поколением клиента. При накопившемся backlog обнаружение отключения чтением также откладывается до опустошения очереди. Побочный эффект на конкретный FT1 в полевых данных не атрибутирован. Критерий исправления — поколение сопровождает каждый chunk, включая tail, устаревшие данные отсекаются до декодера, поздний callback покрыт отдельной проверкой. Исправление — [TODO_068](../todos/TODO_068_TRANSPORT_CONNECTION_GENERATION.md).

### F002 — HIGH. Запоздалое отключение Session публикуется после нового подключения по USB или BLE

`_disconnect()` сбрасывает `connected_event`, закрывает транспорт, затем сбрасывает декодеры и публикует событие. `_connect()` может опубликовать новое соединение после освобождения внутреннего lifecycle lock транспорта, но до событий старого disconnect. Эти операции вызываются из RX/TX-потоков. Детерминированный тест держит старый вызов на этой границе и получает `connected → connected → disconnected`. Флаг Session и mock-транспорт при этом остаются подключёнными, счётчик поколения уже продвинут запоздалым событием. В Chatter-адаптере поколение участвует в обновлении состояния владельца и ожидающих machine-записей. [ManagedSession](../src/serialterminal/session.py#L585), [обработка отключения](../src/serialterminal/session.py#L647), [подключение адаптера в agent](../src/serialterminal/agent_core.py#L657).

Критерий исправления — публиковать transport/decoder/client lifecycle согласованно или валидировать поколение перед публикацией. Событие старого поколения не сбрасывает новый декодер и не делает видимое состояние отключённым. Проявление на реальных клиентах не измерялось. Исправление — [TODO_068](../todos/TODO_068_TRANSPORT_CONNECTION_GENERATION.md).

### F003 — MEDIUM. Исключение первого GATT write допускает автоматический повтор при неизвестном результате

`_write_async()` считает завершённые GATT-фрагменты после возврата из backend. Если первый вызов `write_gatt_char(response=False)` бросит исключение после собственного побочного эффекта, счётчик останется нулевым и ошибка классифицируется как обычная `TransportError`. Session разрешает безопасный автоматический повтор для этого класса, в отличие от `TransportWriteOutcomeUnknown`. Макет backend принимает байты перед исключением и подтверждает классификацию в текущем коде. У pyserial обычное исключение записи уже считается неизвестным исходом. [BLE write](../src/serialterminal/transports/ble_nus.py#L947), [повторы Session](../src/serialterminal/session.py#L767), [USB write](../src/serialterminal/transports/serial.py#L457).

Возможность такого исхода у конкретного backend/версии Bleak требует отдельного физического доказательства. Тест оценивает политику обёртки. Критерий исправления — после начала вызова считать результат неизвестным, пока ошибка явно не гарантирует, что backend его отверг до передачи. Исправление — [TODO_069](../todos/TODO_069_BLE_GATT_WRITE_OUTCOME.md).

### F004 — MEDIUM. USB close ждёт завершения flush без общего дедлайна

После `ser.write()` выполняется `ser.flush()` в том же активном writer. У установленного POSIX pyserial 3.5 этот вызов выполняет `tcdrain()`. Настройка `write_timeout=1` применяется к write и не ограничивает drain. `disconnect()` отменяет read, сбрасывает видимый объект и ждёт активные операции в цикле без общего предела. Детерминированный mock показывает задержку close до разблокирования flush. Физическое зависание tty в этом ревью не наблюдалось. [Настройка порта](../src/serialterminal/transports/serial.py#L340), [disconnect](../src/serialterminal/transports/serial.py#L370), [flush](../src/serialterminal/transports/serial.py#L457).

Критерий исправления — задать ограниченную процедуру закрытия для зависшего backend и сообщать неизвестный результат записи без скрытого повторного исполнения. Покрыть unplug/задержанный drain, работоспособное переподключение и обычный успешный flush. Исправление — [TODO_070](../todos/TODO_070_USB_WRITE_DRAIN_SHUTDOWN.md).

## Previous findings recheck

Исторические находки по другим подсистемам не переоценивались. Потери readback `RADIO_CONFIG phase=read` и входящего `/m1 RX` в записанном аппаратном BLE-прогоне относятся к очереди на ноде. Клиенту для первого ответа требуется финальная строка, а `LINK_OK` исходящей машины подтверждает радио-ACK. [Соответствующая находка в отчёте Chatter](../../../c++/lora-sack/chatter/reviews/REVIEW_016_BLE_USB_TRANSPORT_SYNCHRONIZATION.md#f001--high-общую-ble-tx-очередь-перегружают-диагностика-и-искусственно-мелкие-фрагменты).

## Validation and evidence

| Проверка | Результат | Evidence |
| --- | --- | --- |
| Целевые pytest BLE, Session, Chatter machine и FT1 binary integration | 181 passed, включая первые три воспроизведения | [Вывод pytest](../../../c++/lora-sack/chatter/reviews/evidence/REVIEW_016/st-tests.log) |
| Набор из четырёх детерминированных воспроизведений, включая USB drain | 4 passed, проверки утверждают проявление дефектов | [Скрипт](../../../c++/lora-sack/chatter/reviews/evidence/REVIEW_016/test_st_transport_review.py), [вывод](../../../c++/lora-sack/chatter/reviews/evidence/REVIEW_016/st-witnesses.log) |
| Физическая проверка BLE reconnect, GATT-исключения и USB drain | NOT RUN | Ноды и OS backend не использовались |

Команда для отдельного набора из каталога вне checkout — `PYTHONPATH=<serialterminal>/src python -m pytest -q -p no:cacheprovider <chatter>/reviews/evidence/REVIEW_016/test_st_transport_review.py`.

## Assessment

Два проверенных дефекта нарушают границу поколения между транспортом, декодером и machine client. Риски повторной BLE-записи и задержки USB закрытия воспроизведены с управляемыми backend. Существующие аппаратные логи показывают отдельный источник потерь на ноде, поэтому по ним нельзя приписать потери найденным клиентским гонкам.

## Result

Status: COMPLETE  
Verdict: RED  
Verdict scope: программный тракт BLE и USB SerialTerminal для Chatter  
Remaining gates: физический reconnect под входящей нагрузкой, статистика поведения GATT backend при отказе, unplug при активной записи  
Follow-up: F001/F002 → TODO_068, F003 → TODO_069, F004 → TODO_070
