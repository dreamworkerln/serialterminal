# Граница поколения соединения SerialTerminal

TODO-ID: TODO_068
Status: CLOSED

## Purpose

Отработать [находки REVIEW_008 F001 и F002](../reviews/REVIEW_008_CHATTER_TRANSPORT_SYNCHRONIZATION.md).

## Current behavior

Отложенный notify и его tail могут пересечь reconnect. Старый disconnect способен сбросить декодер уже после CONNECTED нового соединения.

## Target behavior

Любая порция BLE сохраняет поколение. Ошибка старого I/O не меняет опубликованное состояние новой USB/BLE-сессии.

## Scope

BleNusTransport RX, ManagedSession, подключение профиля Chatter.

## Non-goals

Менять протокол файлов и формат клиентских команд.

## Invariants

Порядок порций внутри одного поколения сохраняется. USB и BLE используют общий lifecycle Session.

## Design

Маркировать RX, проверить поколение на выдаче. Согласовать публикацию lifecycle и идентичность операций.

## Implementation

- [x] Пометить BLE порции и хвост поколением. Сериализовать публикацию lifecycle в Session и игнорировать поздние ошибки старых операций.

## Validation

- [x] Детерминированные гонки на обеих границах.
- [x] Аппаратный BLE reconnect внутри той же сессии, свежий readback и два файла.
- [x] Физическое отключение USB во время записи. Та же сессия восстановилась.
- [x] Полный штатный локальный CI.

## Findings

Исходный снимок и воспроизведения приведены в связанном ревью.

## Known limitations

Границы с накопленным старым хвостом и отложенным I/O воспроизводятся детерминированно. На нодах прошёл BLE reconnect и штатный USB FT1.

## Result

Implemented: [точный снимок ST](../../../journal_of_experiments/20261220T210714Z_chatter_st_transport_record_queue/checkpoint.json)  
Validated: [CI](../../../journal_of_experiments/20261220T210714Z_chatter_st_transport_record_queue/ci/serialterminal-py312.log), [BLE reconnect и USB smoke](../../../journal_of_experiments/20261220T210714Z_chatter_st_transport_record_queue/RESULT.md)  
Status: CLOSED

Физический USB unplug на LoRa-Chatter-1B44 прошёл. Маркерная запись завершилась `unknown` с одной попыткой, сессия переподключилась, свежий `/version` подтверждён. [Результат и захват](../../../journal_of_experiments/20261220T222449Z_chatter_st_unplug_journal/usb-unplug-A-attempt-3/result.json).
