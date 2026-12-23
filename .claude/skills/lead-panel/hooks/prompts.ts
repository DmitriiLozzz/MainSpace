// What the panel's buttons say to Claude.
const TEMPLATE = 'DmitriiLozzz/claude-lead'

export type Draft = { name: string; about: string; check: string; goal: string }

const LEAD =
  'Скрипт журнала: .claude/skills/lead/lead.py. Если навык lead в этом диалоге ещё не запускался, сначала запусти его.'

export function start(
  draft: Draft,
  project: { hasTemplate: boolean; isDescribed: boolean },
  isConducted: boolean,
): string {
  const steps: string[] = []

  if (!project.hasTemplate) {
    steps.push(
      `Поставь шаблон лида из репозитория ${TEMPLATE}: получи его копию вне папки проекта (в облаке сначала подключи репозиторий к сессии) и запусти из копии «python3 .claude/skills/lead/lead.py copy <корень этого проекта>» (на Windows python). Закоммить поставленные файлы.`,
    )
  }

  if (!project.isDescribed) {
    steps.push(
      [
        'Заполни CLAUDE.md, остальные разделы не меняй, и закоммить:',
        `   - название: ${draft.name.trim() || 'предложи сам по описанию'}`,
        `   - что это и для кого: ${draft.about.trim() || 'возьми из цели'}`,
        `   - команда проверки: ${draft.check.trim() || 'подбери сам по проекту; если проверять пока нечем, так и напиши'}`,
      ].join('\n'),
    )
  }

  steps.push(
    'Если это главный диалог проекта Claude (Projects): запиши текст docs/PROEKT-INSTRUKCIYA.md в инструкции проекта, режим в его первой строке поставь как ниже, и дальше веди работу потоками по этой инструкции. В обычной сессии этот шаг пропусти.',
  )
  steps.push(
    `Запусти навык lead и веди цель. Если навык ещё не виден, прочитай .claude/skills/lead/SKILL.md и действуй по нему. ${
      isConducted
        ? 'Дирижирование включено: веди сам, планы принимает проверяющий.'
        : 'Дирижирование выключено: план каждой задачи показывай мне и жди согласия.'
    }`,
  )

  return `Форма из панели лида. Сделай по порядку:\n${steps
    .map((step, i) => `${i + 1}. ${step}`)
    .join('\n')}\n\nЦель:\n${draft.goal.trim()}`
}

export const resume = `Продолжай вести текущую цель навыком lead. ${LEAD}`

export const report =
  'Коротко расскажи, как идёт цель: что готово, что в работе, что мешает и нужно ли что-то от меня. Ничего не запускай.'

export const setMode = (isConducted: boolean): string =>
  isConducted
    ? `Включи дирижирование (lead.py mode on) и продолжай сам. ${LEAD}`
    : `Выключи дирижирование (lead.py mode off): планы задач теперь согласую я. ${LEAD}`

export const approve = (id: string): string =>
  `Я согласую план задачи ${id}. Запиши это (lead.py verdict ${id} plan pass --by user) и продолжай. ${LEAD}`

export const rework = (id: string, note: string): string =>
  `План задачи ${id} не согласую. Замечания: ${note}\nЗапиши (lead.py verdict ${id} plan fail --by user) и передай их воркеру. ${LEAD}`

export const answer = (id: string, text: string): string =>
  `Ответ по задаче ${id}: ${text}\nУчти его и продолжай. ${LEAD}`

export const ask = (text: string): string =>
  `Просьба лиду: ${text}\nРеши, это новая задача, правка плана или вопрос, и действуй. ${LEAD}`
