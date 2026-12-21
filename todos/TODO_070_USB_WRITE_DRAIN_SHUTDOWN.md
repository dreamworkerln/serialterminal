# Ограничение ожидания USB TX при закрытии

TODO-ID: TODO_070
Status: CLOSED

## Purpose

Отработать [находки REVIEW_008 F004](../reviews/REVIEW_008_CHATTER_TRANSPORT_SYNCHRONIZATION.md).

## Current behavior

SerialTransport держит активный writer на flush. POSIX tcdrain не ограничен настройкой write_timeout.

## Target behavior

Закрытие и переподключение имеют ограниченное ожидание. Если доставка записи стала неизвестной, Session не повторяет её автоматически.

## Scope

SerialTransport, ожидание завершения записи и закрытие.

## Non-goals

Менять USB framing и протокол FT1.

## Invariants

Записи сохраняют порядок, RX не блокируется штатным TX, частичный write остаётся unknown.

## Design

Использовать проверяемый ограниченный путь ожидания завершения передачи, сохранить классификацию unknown.

## Implementation

- [x] Исправить текущий тракт и добавить регрессии.

## Validation

- [x] Детерминированный stalled writer и штатный write.
- [x] Два аппаратных USB-файла, закрытие сессий, захваты без пробелов.
- [x] Физический unplug во время записи, unknown без повтора и переподключение той же сессии.
- [x] Полный штатный локальный CI.

## Findings

Исходный снимок и воспроизведения приведены в связанном ревью.

## Known limitations

Для проверки поведения физического транспорта нужен стенд.

## Result

Implemented: [точный снимок ST](../../../journal_of_experiments/20261220T210714Z_chatter_st_transport_record_queue/checkpoint.json)  
Validated: [CI Python 3.12 и USB smoke](../../../journal_of_experiments/20261220T210714Z_chatter_st_transport_record_queue/summary.json)  
Status: CLOSED

Физический USB unplug на LoRa-Chatter-1B44 прошёл. Маркерная запись завершилась `unknown` с одной попыткой, сессия переподключилась, свежий `/version` подтверждён. [Результат и захват](../../../journal_of_experiments/20261220T222449Z_chatter_st_unplug_journal/usb-unplug-A-attempt-3/result.json).
