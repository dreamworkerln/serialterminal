# AGENTS.md

## Branch

Work on `dev` unless the task explicitly says otherwise.

Do not switch branches, merge, rebase, reset, or pull unless the task explicitly requires it.

Do not force-push.

Normal commit and push to the current development branch are allowed only when the user's task explicitly requests commit/push or explicitly requests completing the change through GitHub.

## Scope

Implement only the requested change.

Do not invent architecture, APIs, abstractions, cleanup, transport behavior, BLE behavior, or CLI behavior beyond the task.

If the task requires an architectural or semantic decision that was not specified, report the ambiguity instead of silently inventing behavior.

Do not make unrelated refactors, formatting changes, renames, or cleanup.

Keep untouched source sections unchanged whenever practical.

The related firmware repository is `dreamworkerln/lora-sack-protocol`.

**SerialTerminal source agents must never modify the firmware repository.** From a
`serialterminal/dev` task, `dreamworkerln/lora-sack-protocol` is read-only even
when firmware behavior is relevant to analysis, compatibility checks or test design.

Do not create, update, delete, commit, push, merge, rebase, reset or otherwise mutate
files, branches, refs, issues, workflows or repository state in
`dreamworkerln/lora-sack-protocol` from this workstream.

A firmware change requires a separate firmware task explicitly started by the operator
outside the SerialTerminal source-agent task. Do not infer permission to change
firmware merely because a SerialTerminal TODO would be easier to implement by adding a
firmware command, mode, protocol flag or scheduler behavior.

When a task explicitly requires firmware source **inspection**, its local checkout path
is not fixed. Resolve the checkout from immediate sibling Git repositories by matching
`remote.origin.url` to that repository identity. Never infer a host username, use a
hard-coded `/home/...` path, assume a specific sibling directory name, or broaden the
search outside the workspace parent merely to locate it. Follow the firmware
repository's own `AGENTS.md` for interpretation constraints, but keep all access
read-only.

## Existing code and comments

Treat existing source comments as maintained project documentation.

Preserve existing comments unless the code or semantics they describe actually changed and the requested task requires the comment to be updated.

Do not delete, shorten, rewrite, simplify, relocate, or reformat comments merely for style, conciseness, cleanup, or because the comment appears obvious.

When code is moved or extracted into a helper, preserve its associated comments when applicable.

Before finishing an edit, review the diff specifically for unintended removed or modified comment lines.

Any change to an existing comment should be justified by a semantic change in the requested task.

## New source comments

Write new explanatory source comments in Russian while preserving established Python identifiers, BLE terminology, UUIDs, transport names, API names, protocol terms, and other technical terminology where translating them would reduce clarity.

Prefer comments that explain:

* why a non-obvious implementation exists;
* a contract or invariant that future changes must preserve;
* transport ownership, lifecycle, concurrency, buffering, ordering, or cleanup assumptions;
* BLE subscription or notification behavior;
* non-obvious failure modes;
* why a simpler-looking implementation would be incorrect.

Do not add comments that merely narrate obvious adjacent code.

Do not put temporary task names, branch names, Codex instructions, review-round labels, or development-history notes into long-lived source comments unless that historical information represents a permanent compatibility constraint.

New comments should read as maintained engineering documentation, not as notes from the current coding session.

## Local changes

Before editing, check:

`git branch --show-current`

`git status --short`

If the working tree contains unexpected local changes, do not overwrite or discard them. Report them.

Do not modify, stage, delete, or clean unrelated untracked files.

Only stage files intentionally changed by the current task.

Never use broad cleanup commands such as `git clean` unless explicitly requested.

## Project structure

This repository contains the host-side serial/BLE terminal and transport code used with the LoRa SACK Chatter firmware.

Important transport concepts include:

* the common `Transport` abstraction;
* USB serial transport;
* BLE transport;
* chat and telemetry streams;
* background telemetry handling.

Preserve the transport abstraction unless the task explicitly requires changing it.

Do not couple UI behavior directly to transport-specific implementation when the existing abstraction can express the behavior.

Do not silently change BLE UUIDs, stream semantics, connection behavior, or transport contracts.

## Architecture and profile segregation

[ARCHITECTURE.md](ARCHITECTURE.md) is the durable architecture document for ownership boundaries between generic discovery/session/transport code, controller profiles, frontends, and project-specific consuming skills.

Treat profile segregation as an architectural invariant:

* generic discovery and physical identity must remain controller-agnostic and capability-based;
* generic transports must not import concrete controller profiles, recognize controller aliases/commands, or re-export controller constants;
* `ManagedSession` and generic agent/session mechanics must not branch on concrete profile names;
* controller-specific preamble, command classification, human actions/hotkeys, presentation, console-stream selection, and BLE characteristic-to-stream layout belong to the selected `TerminalProfile`;
* profile selection is explicit and per session; do not introduce one-off generic API flags that override isolated pieces of profile behavior;
* project/protocol acceptance semantics belong in consuming skills and authoritative firmware/docs, not in generic transport/session behavior.

When a change touches discovery, profiles, transport construction, session lifecycle, human presentation, or the agent `open` path, explicitly review the dependency direction in `ARCHITECTURE.md`. If the generic core would need to know a controller advertised-name prefix, alias, command, application identity, or protocol result, first move that behavior to a profile or consuming project-specific layer unless the task explicitly changes the architecture.

## Agent interface documentation

[AGENT_API.md](AGENT_API.md) is the canonical repository documentation for the general machine-facing SerialTerminal JSONL interface. It owns the API schema, operations, request/response semantics, errors, session/cursor behavior, concurrency guarantees, logging contract, and CLI invocation.

For the controller-recovery and FT1 persistent-resume semantics implemented by TODO_034 through TODO_037, [FT1_RESUME.md](FT1_RESUME.md) is the current authoritative contract. It supersedes older file-transfer prose that describes SerialTerminal process restart as non-resumable. Keep future edits to `AGENT_API.md`, `FILE_TRANSFER.md`, the repo-local agent skill and `FT1_RESUME.md` consistent with that contract.

The active generic SerialTerminal source/runtime skill is [.agents/skills/serialterminal-agent/SKILL.md](.agents/skills/serialterminal-agent/SKILL.md). Keep it concise and consistent with AGENT_API.md; AGENT_API.md remains the generic API source of truth, while `FT1_RESUME.md` owns the current TODO_034–037 recovery/resume semantics until the long-form file-transfer sections are fully consolidated.

Physical LoRa-Chatter execution no longer bootstraps from this source workspace. Its lightweight executor instructions, evidence policy and project-specific hardware skill live on branch node_observations in the independent sibling clone serialterminal-observations.

Do not copy the full hardware executor policy back into dev. Source/runtime documentation owns API implementation truth; the observation workspace owns physical-executor operating context and evidence rules.

## Delegating hardware work to the node agent

Keep source-development and physical execution as separate Codex workspaces.

The source-development agent runs from:

```text
serialterminal/                 branch dev
```

The physical hardware executor runs from:

```text
serialterminal-observations/    branch node_observations
```

Start the hardware Codex session with serialterminal-observations as its working directory. This intentionally prevents serialterminal/AGENTS.md from entering the hardware executor's automatic project-instruction chain.

The observation workspace supplies its own short AGENTS.md plus the lora-chatter-hardware skill. The hardware executor uses `../serialterminal` as read-only runtime/API source. It does **not** inspect firmware source/docs. Any firmware implementation facts required by a physical test must be supplied by the operator/source-development task through the prompt or maintained executor references; if absent, the hardware executor reports an evidence boundary instead of opening `dreamworkerln/lora-sack-protocol`.

When preparing a hardware prompt:

* state the concrete scenario and acceptance criteria;
* identify QUICK vs canonical evidence work when useful;
* default LoRa-Chatter transport to BLE unless the operator/scenario requires another transport;
* supply any implementation constants/semantics needed to judge the scenario; derive them in the source-development workspace, not by telling the hardware executor to inspect firmware source;
* do not paste the full AGENT_API.md, source AGENTS.md, publication policy or large scripts into the prompt;
* let the observation-workspace skill load only the task-specific references it needs;
* do not authorize firmware source/docs inspection, source/docs/tests/TODO/CI edits or flashing unless the operator explicitly starts a separate source-development task outside the hardware run;
* require factual PASS | FAIL | BLOCKED | INCONCLUSIVE outcomes and evidence-boundary behavior.

The full generic API remains here in AGENT_API.md and should be read by the hardware executor only when the lightweight hardware skill cannot resolve a direct JSONL/API semantic question or structured API error. For file-transfer recovery/resume behavior, pass or reference the `FT1_RESUME.md` contract rather than relying on obsolete restart-from-zero guidance.

For every SerialTerminal source-code change, explicitly review both AGENT_API.md and .agents/skills/serialterminal-agent/SKILL.md for consistency with changed generic behavior.

If a source change materially changes how physical LoRa-Chatter execution must operate or validate behavior, review the sibling observation-workspace hardware skill/policies for consistency. Updating those files is an explicit executor-infrastructure maintenance change on node_observations, not a hidden side effect of a normal hardware run.

## Preparing experiment runners

При подготовке или изменении runner/plan аппаратного прогона соблюдать
[контракт подготовки runner и evidence](../../AGENTS.md#контракт-подготовки-runner-и-evidence-serialterminal--lora-sack)
в workspace AGENTS.md. Это обязанность автора оснастки, до передачи hardware
executor; она не переносит полный operating policy исполнителя в source workspace.

Для каждого критерия приёмки определить обязательные данные и режимы их записи
по [AGENT_API.md](AGENT_API.md). Если нужны точные bytes или содержимое файлов
в ST-логах, передавать явный `serialterminal.py agent --log-base64`.
Без него persisted `data_b64` и BINARY payload редактируются в `<base64>`;
точные live JSONL responses и `include_events:true` не заменяют сохранение bytes
на диск. Host-флаг независим от firmware logging settings/profiles.
Стандартный режим записи допустим, когда его данных достаточно для критериев.

В общий offline check включать regression фактического subprocess argv и
анализатора для полных и неполных обязательных источников. В план включать
разрешённую проверку сохранённого evidence до основной нагрузки и финальный
анализ четырёх ST-логов после graceful close. Число и названия режимов, ожидаемые
image/capabilities, настройки и физические gates участвующих нод задаёт план.
При невыполненных предпосылках блокировать зависимый режим; успех другого
режима не заменяет его проверку и не разрешает прошивку.
Сохранять границы source/runtime и hardware executor, описанные выше.

## BLE behavior

The Chatter firmware exposes separate BLE streams for human chat output and machine telemetry.

Preserve independent stream handling and subscription behavior.

Do not merge chat and telemetry streams merely for implementation convenience.

When changing BLE receive, notification, scanner, or connection behavior, preserve existing transport contracts unless the task explicitly changes it.

Do not hard-code device-specific assumptions beyond what is already established by the project unless the task requires it.

## Validation

Запускай тесты с явным запросом повышенных разрешений
(`sandbox_permissions="require_escalated"`), вне ограничивающего sandbox.
Это относится как к targeted pytest, так и к полному test suite.
Sandbox может запрещать `socketpair.send()`, необходимый для пробуждения
`asyncio` event loop из другого потока, и вызывать ложные BLE connect/cleanup
timeouts даже с mock transport. Не меняй код или tests ради обхода такого
ограничения среды. Повышенные разрешения для тестов не разрешают аппаратные
прогоны: правила раздела Hardware interaction сохраняются.

Use the fastest validation that reasonably covers the requested change before commit.

For routine Python changes, normally run the relevant pytest tests.

When the change affects broadly shared behavior, transport abstractions, BLE behavior, scanner behavior, terminal behavior, or multiple modules, run the full test suite:

`pytest -q`

For syntax/import validation when appropriate, use:

`python -m compileall -q src serialterminal.py tools`

Do not automatically run unrelated tests when a narrow targeted test is sufficient during development.

Before commit/push, ensure the relevant tests for the changed behavior pass.

GitHub Actions is the authoritative clean-environment validation after push.

Never claim a test, compile check, or other validation was executed if it was not actually run.

## Test expectations

When modifying behavior that already has tests, update or extend those tests as part of the task when needed.

Prefer deterministic tests.

Do not weaken, delete, skip, or broadly relax existing tests merely to make a change pass.

Do not replace meaningful assertions with weaker assertions unless the requested behavior explicitly changed.

When fixing a bug, add or update a regression test when practical.

When changing scanner, BLE, transport, or terminal behavior, verify both the changed path and relevant existing behavior.

## Hardware interaction

Do not assume physical hardware is available unless the task explicitly says it is.

Do not claim USB or BLE hardware behavior was tested if only mocks or unit tests were run.

Source-development work around a hardware smoke may require **reading** the related
firmware repository `dreamworkerln/lora-sack-protocol`, but this SerialTerminal
source-agent workstream must never modify it. The separate hardware executor must not
inspect that firmware checkout. Resolve/read firmware source only in the source-
development workspace when the operator's task actually requires it, then pass the
necessary test contract/facts to the hardware executor. Any firmware edit belongs to a
separate operator-authorized firmware task.

Only perform hardware-facing actions when explicitly requested.

Do not flash devices, open serial ports, connect to BLE devices, or run long-lived interactive hardware sessions unless the task explicitly requires it.

## Git operations

Before committing:

* inspect `git status --short`;
* review the relevant diff;
* confirm that only intended files are staged;
* run the relevant local validation.

When commit and push are explicitly requested:

* create a normal commit with a concise task-specific message;
* push normally to the current development branch.

Never use:

* `git push --force`;
* `git push --force-with-lease`;
* `git reset --hard`;
* history rewriting;

unless the user explicitly requests the specific destructive operation.

If a push is rejected because the remote branch changed, do not automatically rewrite, reset, merge, or rebase history.

Fetch and inspect the divergence first, then report the situation or follow explicit task instructions.

## GitHub Actions

GitHub Actions is the authoritative clean-environment validation after push.

The current CI performs clean-environment Python validation, including compile checks and pytest.

A successful local test does not imply that CI succeeded.

When the task includes completing a change through GitHub and the environment provides a way to inspect the resulting workflow, check the relevant GitHub Actions result when practical.

If CI fails:

* identify the failing step;
* distinguish failures introduced by the current change from unrelated infrastructure problems;
* do not make unrelated code changes merely to make CI green.

## Implementation engineering audit (ИАР)

`ИАР` means **implementation engineering audit**: a broad software correctness,
regression and implementation-quality review. Treat operator requests such as
`ИАР`, `проведи ИАР`, `ИАР BASE..HEAD` or `полный ИАР текущего HEAD` as a request
to independently verify whether the implementation is technically correct and
acceptable, not merely whether tests are green.

Unless the operator narrows the scope, an ИАР includes:

* checking implementation against the task, specification, documented contracts and
  claimed behavior;
* finding regressions relative to the accepted base and distinguishing newly
  introduced regressions from pre-existing defects or debt;
* checking state transitions, error handling, recovery, partial-failure behavior,
  concurrency/races, timing, boundaries, data preservation and compatibility of
  internal/public contracts;
* identifying incomplete, contradictory or materially incorrect implementation;
* identifying excessive complexity, brittle design, poor dependency direction,
  maintainability problems and accumulated technical debt;
* checking observability and diagnostics where they are needed to establish behavior;
* checking whether relevant tests exist, whether they test the real contract, and
  whether important paths are missing or only superficially covered;
* using targeted repros, differential tests, fault injection or focused test cases
  when those are useful to prove or disprove a correctness claim;
* treating green CI as evidence, not as proof of correctness;
* reporting severity, trigger conditions, consequences, evidence/confidence and a
  concrete acceptance criterion for substantial findings.

By default, an ИАР is **not a security audit or penetration-testing task**. Do not
reinterpret ordinary requests to inspect regressions, malformed-input handling, fault
recovery, races or failure modes as authorization to attack external systems. If the
operator wants a security-specific assessment, that must be requested separately and
scoped explicitly.

An ИАР is review work. It does not by itself authorize source fixes, commits, pushes,
firmware changes or hardware runs. Follow the normal review-record policy below unless
the operator explicitly requests chat-only/read-only output.

## Review records

For SerialTerminal review tasks, follow [REVIEWER.md](REVIEWER.md) and
[REVIEW_MANAGEMENT_POLICY.md](REVIEW_MANAGEMENT_POLICY.md). Unless the user requests
chat-only/read-only output, save each review pass in
`reviews/REVIEW_<NNN>_<SHORT_STABLE_NAME>.md` and update
[REVIEW_INVENTORY.md](REVIEW_INVENTORY.md) using its next independent REVIEW-ID.
Record the exact reviewed commit and link, base, scope, findings, evidence and scoped
verdict. A new review pass receives a new ID; preserve previous results.
Track fixes in linked TODOs according to [TODO_MANAGEMENT_POLICY.md](TODO_MANAGEMENT_POLICY.md).
Writing review records does not authorize source fixes, commit/push, firmware changes
or hardware runs. Existing firmware and observation-workspace boundaries still apply.


Команду оператора «разбери ревью на TODO» выполнять по разделу 5.1 политики
`REVIEW_MANAGEMENT_POLICY.md`: после оформления задач записать в шапку каждого
обработанного ревью строку `Разобрано в TODO: TODO_…` с номерами созданных и
дополненных задач. Отметка — обычный текст после REVIEW-ID, без гиперссылок;
она находится в шапке файла, а не в нижнем итоговом отчёте.

## Reporting

At the end of a task, report concisely:

* files changed;
* important implementation decisions;
* tests or validation commands actually executed;
* validation results;
* hardware validation performed, if any;
* commit SHA, if a commit was created;
* push result, if a push was performed;
* GitHub Actions result, if it was checked.

Do not claim work that was not performed.