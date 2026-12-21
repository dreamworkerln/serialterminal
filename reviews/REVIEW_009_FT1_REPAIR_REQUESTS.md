# Ревизия рекурсивной досылки FT1

REVIEW-ID: REVIEW_009
Разобрано в TODO: TODO_071, TODO_072, TODO_073
Status: COMPLETE
Verdict: RED
Date UTC: 2026-12-21
Reviewer: Codex, software review

## Reviewed state

Repository: [SerialTerminal](https://github.com/dreamworkerln/serialterminal)
Branch: `dev_tui_exp_recursive_missing_fhss`
Reviewed commit: [52a6f82b2b173020d1da34f671e9b29607f08279](https://github.com/dreamworkerln/serialterminal/commit/52a6f82b2b173020d1da34f671e9b29607f08279)
Base: N/A, snapshot ревизии
Checkout: исходники совпадали с HEAD. Рабочий TODO 071 прочитан в незакоммиченном виде, SHA-256 `3361e2f22c57f94481e1a84be8a50dfbb793bed13585ccb98c0b00952ba03e1e`
Previous review: [REVIEW_002](REVIEW_002_DEV_TUI_EXP_RECURSIVE_MISSING_POST_FIX_IAR.md), новый узкий scope
Task: [TODO 071](../todos/TODO_071_FT1_REPAIR_REQUEST_EFFICIENCY.md)

## Scope

Проверены ветвления END, запросы досылки, связь child с родительским END,
дедупликация, persistent resume, проверка целостности и стоимость запроса.
Программная модель использует настоящий FT1 coordinator на двух сторонах
с транспортом в памяти. Она измеряет сообщения FT1 и их байты до инкапсуляции.
Она не измеряет время в эфире, нагрузку SerialTerminal TUI или транспортные
переподключения настоящих нод.

## Findings

### F001 — Medium. Полный END линейно обходит все полученные индексы

После проверки, что отсутствующих чанков ноль, рекурсивный обработчик передаёт
END в resumable. Тот строит список пропущенных индексов по всему диапазону
`range(chunks_total)` даже при одном непрерывном диапазоне и пустом результате.
Вызов идёт в общем RX worker до проверки хеша и публикации. На синтетических
картах с одним интервалом 100 тыс., 1 млн и 5 млн чанков обход занял 18,
195 и 1 112 мс соответственно. Время чтения файла и хеширования сюда не входит.
Для неполного файла с активным recursive context используется отдельный путь
через диапазоны. Существующий тест огромного META покрывает именно его.

Критерий исправления. При END полного файла проверять полноту по количеству
полученных чанков без обхода всех индексов. Защитить это тестом, который отличает
проверку по размеру карты от сканирования, и сохранить поведение повторного END.
[Recursive END](../src/serialterminal/file_transfer/recursive.py#L313),
[resumable END](../src/serialterminal/file_transfer/resumable.py#L753),
[обход индексов](../src/serialterminal/file_transfer/resumable.py#L806),
[измерения](evidence/REVIEW_009/end_scan.txt).

### F002 — Medium. Для одного пропуска активный путь всегда запускает дочерний FT1

Рекурсивный coordinator создаёт MRF2 даже для одного отсутствующего чанка.
Перед запросом нужен принудительный checkpoint, затем создание и синхронизация
служебного файла. Worker готовит обычный FT1 wire stream, включая попытку gzip,
а дочерний обмен проходит через META, RESUME, DATA, END и RESULT. Это 236 байт
FT1 в пяти сообщениях для одного диапазона, независимо от его длины. Старый
codec кодирует такой диапазон в 21 байт, но активный recursive runtime
отклоняет компактный MISSING с `protocol_error`.

Перед выбором оптимизации сравнить выигрыш в числе сообщений, времени и памяти
на реальных PHY с радиоканальным SACK. Короткий вариант должен сохранять
корреляцию с текущим END, дедупликацию и восстановление после потери запроса.
У старого wire MISSING отсутствует `request_id`. Поле есть в объекте Python,
но при сериализации оно теряется, а декодер оставляет его нулевым.
[Создание MRF2](../src/serialterminal/file_transfer/recursive.py#L271),
[приём compact MISSING](../src/serialterminal/file_transfer/recursive.py#L621),
[формат MISSING](../src/serialterminal/file_transfer/protocol.py#L353),
[проверка корреляции](../src/serialterminal/file_transfer/recursive.py#L190).

## Проверенное поведение

| Пропуски в основном файле | Байты исходного MRF2 | Байты MRF2 после подготовки FT1 | Сообщения / байты дочернего FT1 |
| --- | ---: | ---: | ---: |
| 1 чанк | 28 | 28 | 5 / 236 |
| 29 соседних чанков | 28 | 28 | 5 / 236 |
| 28 отдельных диапазонов | 244 | 97 | 5 / 305 |
| 29 отдельных диапазонов | 252 | 98 | 5 / 306 |
| 80 отдельных диапазонов | 660 | 218 | 5 / 426 |
| 240 отдельных диапазонов, потерян первый DATA списка | 1 940 | 517 | 8 / 1 056 на глубине 1, ещё 5 / 236 на глубине 2 |

Компактный codec вмещает 28 диапазонов в 237 байт при ёмкости 243 байта.
29 диапазонов требуют 245 байт и отклоняются. Это граница старого формата.
MRF2 хранит размер `20 + 8 × число диапазонов`, и FT1 режет его wire stream
на DATA с нагрузкой до 227 байт. Ограничения активного пути включают число
чанков родителя, конфиг диапазонов и порог 30% пропусков у ROOT. По умолчанию
предел глубины 8 и предел последовательных циклов без уменьшения числа
пропусков 3. Служебные файлы подчиняются пределам глубины и прогресса без
порога ROOT в 30%.

Потеря одного META списка восстановилась через control replay и repair
дочернего файла. После перезапуска процессы восстанавливают ROOT по durable
`RESUME(next_chunk)` от первого неподтверждённого индекса и заново строят
рекурсивный контекст. Соседние и более поздние сохранённые чанки за курсором
могут приехать повторно. Чистый перезапуск ROOT проверен существующими тестами.
Перезапуск физического соединения в середине child остаётся отдельным сценарием.

Потерянный DATA, неверный индекс или неверная длина оставляют соответствующий
валидный индекс отсутствующим, если ранее не было сохранено корректной копии.
Повтор с тем же индексом и другими байтами приводит к quarantine. Изменение
байтов при сохранённой длине прошло приём DATA и закончилось
`wire_hash_mismatch` без дочернего запроса. Итоговый SHA-256 защищает
публикацию, но не указывает повреждённый чанк. Возобновление из quarantine
текущим путём запрещено.
[DATA](../src/serialterminal/file_transfer/core.py#L1589),
[хеширование](../src/serialterminal/file_transfer/core.py#L1778),
[quarantine](../src/serialterminal/file_transfer/resumable.py#L739),
[RESUME](../src/serialterminal/file_transfer/resumable.py#L544).

## Previous findings recheck

REVIEW_002 целиком не переоткрывался. Проверены только актуальные механизмы
в рамках TODO 071.

## Validation and evidence

| Проверка | Результат |
| --- | --- |
| `PYTHONPATH=src pytest -q tests/test_file_transfer_protocol.py tests/test_file_transfer_core.py tests/test_ft1_recursive_review.py tests/test_ft1_received_ranges.py tests/test_file_transfer_resume.py tests/test_file_transfer_failure_retention.py` | 107 PASS |
| `PYTHONPATH=src pytest -q tests/test_ft1_recursive_missing.py tests/test_ft1_link_fail_repair.py tests/test_file_transfer_resume_compat.py tests/test_file_transfer_resume_edges.py` | 31 PASS |
| `PYTHONPATH=src:tests /usr/bin/python3 reviews/evidence/REVIEW_009/ft1_probe.py` | [Сводка](evidence/REVIEW_009/ft1_probe.jsonl). Потеря META/DATA списка и контроль целостности |
| Изолированный вызов `resumable._missing_indexes` на `ReceivedRanges` с одним непрерывным диапазоном | [Замер](evidence/REVIEW_009/end_scan.txt) |

## Result

Status: COMPLETE
Verdict: RED
Verdict scope: эффективность FT1 repair и обработки END в software
Remaining gates: аппаратное сравнение служебного трафика и времени, пиковая память, восстановление во время дочерней досылки на реальном транспорте
Follow-up: обсуждение [TODO 071](../todos/TODO_071_FT1_REPAIR_REQUEST_EFFICIENCY.md)
