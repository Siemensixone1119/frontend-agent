---
name: typescript-best-practices
description: Контракты и состояние в TypeScript.
---
# typescript-best-practices
**Когда и зачем:** Контракты и состояние в TypeScript.

**Инструменты:** tsconfig и локальный tsc проекта.

**Порядок:** Проверь strict; пометь внешние данные unknown и сузь на границе. Раздели loading, success, error через discriminated union; проверь исчерпывающий switch.

**Ограничение:** Не используй any, non-null assertion и as вместо проверки. Не меняй глобально tsconfig в маленькой правке.

**Приёмка и проверка:** Прогони имеющийся typecheck и отрицательный случай некорректного API-ответа.
