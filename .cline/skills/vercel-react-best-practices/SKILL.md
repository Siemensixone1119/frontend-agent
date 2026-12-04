---
name: vercel-react-best-practices
description: "Аудит последовательных независимых запросов в React и Next.js по рекомендациям Vercel."
---

Нарисуй зависимости между запросами. Объединяй только независимые операции, учитывай отмену и обработку частичных ошибок; сравни waterfall до и после.

Прочитай [выдержку](reference.md) перед рекомендацией. Верни конкретное место, предлагаемое изменение и способ проверки. Это локальная сокращённая редакция, не полный upstream-навык.

Источник: [vercel-labs contributors](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/react-best-practices/rules/async-parallel.md), [MIT](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/react-best-practices/SKILL.md); см. [лицензию](LICENSE). В reference.md оставлен один фрагмент оригинала, инструкции выше написаны для проекта.
