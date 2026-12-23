// What the panel's buttons say to Claude.
const TEMPLATE = 'DmitriiLozzz/claude-lead'

const LEAD =
  'Скрипт журнала: .claude/skills/lead/lead.py. Если навык lead в этом диалоге ещё не запускался, сначала запусти его.'

/** Parts what the person said from what the panel adds for Claude: the chat shows the first and unfolds the rest. */
const SEAM = '\n\n— Указания для Claude от панели лида —\n'

const join = (words: string, details: string): string => `${words.trim()}${SEAM}${details}`

/** The person's own words of a message this panel sent; null when it holds nothing more. */
export function toWords(message: string): string | null {
  const at = message.lastIndexOf(SEAM)

  return at > 0 ? message.slice(0, at) : null
}

export function start(
  goal: string,
  project: { hasTemplate: boolean },
  isConducted: boolean,
  hasAdvisor: boolean,
): string {
  const steps: string[] = []

  if (!project.hasTemplate) {
    steps.push(
      `Поставь шаблон лида из репозитория ${TEMPLATE}: получи его копию вне папки проекта (в облаке сначала подключи репозиторий к сессии) и запусти из копии «python3 .claude/skills/lead/lead.py copy <корень этого проекта>» (на Windows python). Закоммить поставленные файлы.`,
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
  steps.push(
    hasAdvisor
      ? 'Проект сам не изучай и цель со мной не обсуждай. Первым запусти советчика (lead.py init … --advisor on): он расспросит меня и передаст тебе задачу, технический отдел — после него. Мне напиши не больше трёх строк со ссылкой на чат советчика, ход установки не описывай. Отдельных сессий здесь нет — работай без советчика.'
      : 'Советчик не нужен (lead.py init … --advisor off). Проект сам не изучай и CLAUDE.md не заполняй: первым запусти воркера технического отдела, это его работа. Мне напиши не больше трёх строк со ссылкой на его чат, ход установки не описывай.',
  )

  return join(goal, `Это цель из формы панели лида. Сделай по порядку:\n${steps.map((step, i) => `${i + 1}. ${step}`).join('\n')}`)
}

export const resume = join('Продолжай', `Если стоит пауза, сними её (lead.py resume). Веди текущую цель дальше навыком lead. ${LEAD}`)

export const report = join('Как дела? Какой сейчас этап?', `Выполни lead.py report, попроси ответственных отчитаться в их чатах и дай мне только ссылки. Данные и пересказ сюда не пиши. ${LEAD}`)

/** Goes straight to the responsible session, past the lead. */
export const account = (what: string): string =>
  `Отчёт для заказчика. ${what}. Напиши здесь, в своём чате: какой этап, что готово и чем подтверждено, что осталось, что мешает. Готовый отчёт или данные приложи файлом. Лиду ответ не пересылай.`

export const setMode = (isConducted: boolean): string =>
  isConducted
    ? join('Включи дирижёра', `Включи дирижирование (lead.py mode on) и продолжай сам. ${LEAD}`)
    : join('Планы задач теперь согласую я', `Выключи дирижирование (lead.py mode off). ${LEAD}`)

export const approve = (id: string): string =>
  join(`Согласую план задачи ${id}`, `Запиши это (lead.py verdict ${id} plan pass --by user) и продолжай. ${LEAD}`)

export const rework = (id: string, note: string): string =>
  join(`План задачи ${id} не согласую: ${note}`, `Запиши (lead.py verdict ${id} plan fail --by user) и передай замечания воркеру. ${LEAD}`)

export const answer = (id: string, text: string): string =>
  join(`Ответ по задаче ${id}: ${text}`, `Учти его и продолжай. ${LEAD}`)

export const ask = (text: string): string =>
  join(text, `Это поручение прямо лиду, без советчика. Своими руками не делай, даже мелкое. Показать готовое (видео, картинки, файл) — lead.py show <id> попросит воркера, который это делал. Новая работа или правка — задача воркеру. Вопрос — ответь коротко или дай ссылку. ${LEAD}`)

/** Goes into the lead's chat from a worker's or a reviewer's one. It claims no consent: any session could send the same words. */
export const relay = (text: string): string =>
  `Поручение из панели лида: заказчик нажал кнопку в чате исполнителя.\n${text}\n\nДействуй по разделу «Поручения пользователя» навыка lead, пункт «Поручение из чата исполнителя».`

export const advisor = join('Добавь советчика', `К текущей цели: lead.py advisor add, затем запусти его по разделу «Советчик» навыка lead. Начатую работу не останавливай. Если такой команды в lead.py нет, шаблон старый: возьми копию репозитория ${TEMPLATE} вне папки проекта, запусти из неё «python3 .claude/skills/lead/lead.py copy --update <корень этого проекта>», закоммить, отправь ветку, перечитай .claude/skills/lead/SKILL.md и повтори. ${LEAD}`)

export const swap = join('Передай цель новому лиду', `Действуй по разделу «Смена лида» навыка lead: lead.py handover --note "…", отправь ветку, lead.py launch lead worker, create_session, lead.py session lead worker <номер>, сообщения исполнителям. Мне напиши только строку со ссылкой на новый чат. Команды handover нет — шаблон старый: сначала обнови его (копия ${TEMPLATE} вне папки проекта, из неё «python3 .claude/skills/lead/lead.py copy --update <корень этого проекта>», закоммить). ${LEAD}`)

export const spawn = (text: string): string =>
  join(`Запусти отдельную сессию: ${text}`, `Она вложенная, под этот диалог (инструмент create_session).
Название: «Направление · Роль · Задача», например «Код · Воркер · Полив грядок». Репозиторий тот же, ветка своя. В сообщении для неё дай всё нужное: цель, проверяемые пункты «Готово, когда», какие файлы можно менять. Этого диалога она не видит. Не давай ей файлы, занятые задачами лида. Если такого инструмента здесь нет, ничего не запускай и скажи об этом.`)
