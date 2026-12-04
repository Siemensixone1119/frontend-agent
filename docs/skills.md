# Проектные навыки Cline: аудит и подключение

Откройте корень `frontend-agent` как рабочую папку. Пять каталогов ниже уже находятся в `.cline/skills/`: установка через npm, Marketplace или домашний каталог не нужна. Это **сокращённые локальные навыки**, а не полные дистрибутивы. Запрос лучше формулировать по задаче, например: «Примени feature-sliced-design: где хранить PDF-шаблон счёта?».

## Где искать и как проверить

- [Документация расширения на теге v4.1.28](https://github.com/cline/cline/blob/v4.1.28/docs/customization/skills.mdx): рекомендуемый путь — `.cline/skills/<name>/SKILL.md`; альтернативы — `.clinerules/skills/` и `.claude/skills/`. Имя директории должно совпадать с `name` в YAML, а `description` определяет, когда навык нужен. Cline сначала читает метаданные, а не все материалы сразу. `.clinerules/workflows/` — не каталог навыков.
- В расширении откройте значок весов → **Skills** и проверьте имена и переключатели. Согласно этой версии документации, при совпадении имён глобальный навык приоритетнее проектного. Глобальные пути: `~/.cline/skills/` (macOS/Linux), `C:\Users\USERNAME\.cline\skills\` (Windows). Мы в них ничего не устанавливаем.
- [Руководство Desktop 0.0.51](https://github.com/cline/cline/blob/desktop-v0.0.51/docs/usage/cline-desktop.mdx) показывает **Customize → Installed** и называет macOS и Windows (beta). Это список платформ в руководстве, не результат проверки Linux. Здесь `dpkg-query -W cline` показал установленный Linux-пакет `0.0.51`. В `/usr/lib/Cline/bin/desktop-backend/index.js` функции `urs` и `sat` задают четыре проектных корня: `.clinerules/skills/`, `.cline/skills/`, `.claude/skills/`, `.agents/skills/`; глобальные — `~/.cline/skills/` (либо `$CLINE_DIR/skills/` при переопределении) и `~/.agents/skills/`. Это пути поиска, не утверждение о приоритете Desktop. Для этого комплекта нужен только `.cline/skills/`.

**Проверка установленным сканером Desktop.** Из корня проекта команда ниже использует поставляемый с этим Linux-пакетом `@cline/core`, читает только проектные навыки и не запускает GUI. Проверено: разобраны 22 `SKILL.md`, включая все пять имён из таблицы. Это проверка обнаружения и метаданных, не активации в диалоге. Для проверки в GUI откройте тот же корень и найдите имена в Installed → Skills.

```sh
node --input-type=module - <<'JS'
import { createSkillsConfigDefinition as scanner } from '/usr/lib/Cline/bin/desktop-backend/plugin-runtime/node_modules/@cline/core/dist/index.js';
import { readFile } from 'node:fs/promises';
const root = process.cwd(), skills = scanner({ workspacePath: root });
const dir = `${root}/.cline/skills`;
if (!skills.directories.includes(dir)) throw Error('Нет проектного пути');
for (const f of await skills.discoverFiles(dir)) {
  const item = skills.parseFile({ ...f, content: await readFile(f.filePath, 'utf8') });
  console.log(skills.resolveId(item));
}
JS
```

## Что включено

Каждая ссылка на источник фиксирует полный SHA коммита. В каждом каталоге `SKILL.md` — местная инструкция и атрибуция, `reference.md` — неизменённый содержательный фрагмент указанного раздела, `LICENSE` — условия использования. Английский текст выдержек оставлен для сверки с оригиналом.

| Каталог в `.cline/skills/` | Источник, лицензия | Проверенный фрагмент и граница применения |
|---|---|---|
| `hallmark` | [Nutlope/Hallmark](https://github.com/Nutlope/hallmark/blob/04977e15f3dfd6ee4b74c887dac3eb52665d6c92/skills/hallmark/references/responsive.md), [MIT](https://github.com/Nutlope/hallmark/blob/04977e15f3dfd6ee4b74c887dac3eb52665d6c92/skills/hallmark/LICENSE) | [Роли шрифтов](https://github.com/Nutlope/hallmark/blob/04977e15f3dfd6ee4b74c887dac3eb52665d6c92/skills/hallmark/references/fonts.md#the-rule): проверить заголовок и основной текст на реальном контенте. «Fluid and discrete»: для новой страницы отличать плавный размер от смены компоновки, учитывать возможности указателя. Не запускает генерацию тем и sloplint. |
| `unslop` | [0design/unslop-skill — аудит](https://github.com/0design/unslop-skill/blob/12a35cc5f003ec08dcb6dd828ed0d059904902cd/skills/audit/SKILL.md), [MIT](https://github.com/0design/unslop-skill/blob/12a35cc5f003ec08dcb6dd828ed0d059904902cd/LICENSE) | «Phase 3 — Verification»: перепроверить место, контекст и дубликаты перед планом. Локальное имя `unslop`, исходное — `audit`. Не включены MCP, детектор, режим исполнения и [отдельно лицензированный канон CC BY 4.0](https://github.com/0design/unslop-skill/blob/12a35cc5f003ec08dcb6dd828ed0d059904902cd/LICENSE-RULES.md). |
| `feature-sliced-design` | [команда Feature-Sliced](https://github.com/feature-sliced/skills/blob/5e95aaebb84541742686e56352b7569acf4306f1/feature-sliced-design/references/asset-handling.md), [MIT в README](https://github.com/feature-sliced/skills/blob/5e95aaebb84541742686e56352b7569acf4306f1/README.md#license) | «Decision tree»: различать ресурсы слайса, общие, глобальные и обслуживаемые по фиксированному URL. Не предписывает переход проекта на FSD. |
| `vercel-react-best-practices` | [Vercel Engineering](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/react-best-practices/rules/async-parallel.md), [MIT в метаданных навыка](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/react-best-practices/SKILL.md) | «Promise.all() for Independent Operations»: пример устранения последовательного ожидания. Не распространяется на зависимые операции. Нет деплоя, токенов или CLI. |
| `web-design-guidelines` | [Навык Vercel](https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/web-design-guidelines/SKILL.md), [правила](https://github.com/vercel-labs/web-interface-guidelines/blob/434b7f91364665f2f733b310ec54809bf8f37937/command.md), [MIT](https://github.com/vercel-labs/web-interface-guidelines/blob/434b7f91364665f2f733b310ec54809bf8f37937/LICENSE) | Не React-оптимизация: ревью поведения UI. Оригинал включает формы, доступность, анимацию и др.; оставлен раздел «Focus States» для ручной проверки Tab. Полный `command.md` в исходном навыке сверен с зафиксированной версией правил: SHA-256 `d246b026f4f29b5823a9cc857f9edf3d2507002e055e32040cadeaf3b38e0234`. |

## Границы аудита и обновление

Проверены выбранные тексты, не все файлы upstream. В сокращённый комплект не вошли оригинальные управляющие промпты, исполняемые скрипты, плагины и зависимости. У выдержек нет шагов установки или обращений к сети; ссылки на GitHub служат для проверки происхождения. Примеры CSS/TypeScript — иллюстрации для чтения. Для Hallmark, Unslop и Web Interface Guidelines включён текст лицензии авторов; для FSD и React Best Practices основание MIT указано выше, локально приложены стандартные условия MIT.

Обновлять вручную: выбрать новый SHA, сравнить конкретный раздел и лицензию со старым, проверить новые команды, ссылки и побочные действия, затем одновременно обновить выдержку, атрибуцию и таблицу. Не заменять каталог целиком. Для отключения одного навыка использовать переключатель; для удаления из проекта убрать только его каталог, не затрагивая соседние навыки и workflows.
