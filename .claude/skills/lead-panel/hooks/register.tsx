import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, RenderChildren } from 'claude-code'

import type { Plan, Project } from '../types'
import { CARD, DIM, INK, LIME, LINE, MARK, RAISED, STATES, SUB, TEXT, WARN } from './look'
import { EMPTY, count, isRunning, toProject } from './project'
import * as say from './prompts'

const PANE = { id: 'lead-panel', title: 'Лид' }

const project = atom({ plugin: 'lead-panel', key: 'project' } as const, EMPTY, { shape: 'project-1' })
const isConducted = atom({ plugin: 'lead-panel', key: 'isConducted' } as const, true)
const isOpen = atom({ plugin: 'lead-panel', key: 'isOpen' } as const, false)
const isHidden = atom({ plugin: 'lead-panel', key: 'isHidden' } as const, false)
const sent = atom({ plugin: 'lead-panel', key: 'sent' } as const, '')

async function refresh($: EngineInterface): Promise<Project> {
  const root = (await $.session.repo())?.root ?? ''
  const load = (path: string) => $.fs.read(`${root}/${path}`).catch(() => null)
  const [script, claude, plan] = root
    ? await Promise.all([load('.claude/skills/lead/lead.py'), load('CLAUDE.md'), load('docs/plan/plan.json')])
    : [null, null, null]
  const next = toProject(root, { script, claude, plan })
  const now = await read($, project)

  if (JSON.stringify(now) !== JSON.stringify(next)) await update($, project, () => next)

  return next
}

/** A plugin's own open does not reach its `ui.open` hook, so the mark is set here. */
async function show($: EngineInterface) {
  const opened = await $.ui.open(PANE)
  await update($, isOpen, () => opened.isPlaced)

  return opened
}

async function open($: EngineInterface) {
  await refresh($)
  const opened = await show($)
  if (!opened.isPlaced) $.ui.toast('Здесь панель показать негде. Откройте чат в программе Claude на ПК или в браузере')
}

async function send($: EngineInterface, label: string, text: string) {
  await update($, sent, () => label)
  $.ui.toast(`Отправлено: ${label}`)
  void $.prompt
    .submit({ text, asUser: true, consent: `Нажата кнопка «${label}»` })
    .catch(() => update($, sent, () => ''))
}

export const register: Register = on => {
  // Typing stays out of `$.state`: a write there would redraw the field under the person's hands.
  const draft = { name: '', about: '', check: '', goal: '' }
  const replies = new Map<string, string>()

  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'lid', description: 'Открыть панель лида' })
    const found = await refresh($)
    await update($, isConducted, value => found.plan?.isConducted ?? value)
    const hidden = found.root ? await $.store.get(`hidden:${found.root}`) : true
    await update($, isHidden, () => hidden === true)
    if (found.hasTemplate) void show($)
    else {
      // A reload keeps the pane that was up.
      const panes = await $.ui.panes()
      await update($, isOpen, () => panes.some(pane => pane.id === PANE.id && pane.isPlaced))
    }

    return next(e)
  })

  on('command.run', { command: 'lid' }, async $ => {
    await open($)

    return { text: 'Панель лида открыта.' }
  })

  on('ui.close', async ($, e, next) => {
    const result = await next(e)
    if (e.id === PANE.id) await update($, isOpen, () => false)

    return result
  })

  on('tool.call', async ($, e, next) => {
    const result = await next(e)
    if (['Bash', 'PowerShell', 'Write', 'Edit'].includes(e.tool)) await refresh($)

    return result
  })

  on('turn.complete', async ($, e, next) => {
    await refresh($)
    await update($, sent, () => '')

    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const now = await read($, project)
    const isQuiet =
      e.props.hasSurvey || !now.root || (await read($, isOpen)) || (!now.hasTemplate && (await read($, isHidden)))
    if (isQuiet) return next(e)

    const { Box, Button, Text } = $.ui.resolve(e)
    const { done, all } = count(now.plan?.stages.flatMap(stage => stage.tasks) ?? [])

    return (
      <Box gap="sm" alignItems="center">
        {isRunning(now.plan) && <Text dimColor>{`Лид: готово ${done} из ${all}`}</Text>}
        <Button key="open" label={now.hasTemplate ? 'Панель лида' : 'Вести проект через лида'} onPress={() => open($)} />
        {!now.hasTemplate && (
          <Button
            key="hide"
            label="Скрыть"
            dimColor
            onPress={async () => {
              await $.store.set(`hidden:${now.root}`, true)
              await update($, isHidden, () => true)
            }}
          />
        )}
      </Box>
    )
  })

  on('ui.render', { component: 'Pane', requestId: PANE.id }, async ($, e) => {
    const { Box, Button, Input, Progress, Select, Text } = $.ui.resolve(e)
    // The terminal keeps the person's own colors.
    const isApp = e.surface !== 'terminal'
    const paint = (color: string) => (isApp ? color : undefined)
    const now = await read($, project)
    const conducted = await read($, isConducted)
    const waiting = await read($, sent)

    const caption = (text: string) => (
      <Text size="footnote" color={paint(SUB)}>
        {text}
      </Text>
    )

    const card = (children: RenderChildren) => (
      <Box
        flexDirection="column"
        gap="sm"
        paddingX="md"
        paddingY="sm"
        borderStyle="round"
        borderColor={paint(CARD)}
        backgroundColor={paint(CARD)}
      >
        {children}
      </Box>
    )

    const button = (key: string, label: string, onPress: () => unknown, isMain = false) =>
      e.surface === 'desktop' ? (
        <Button key={key} label={label} plain onPress={() => void onPress()}>
          <Box
            justifyContent="center"
            paddingX="md"
            paddingY="sm"
            borderStyle="round"
            borderColor={isMain ? LIME : RAISED}
            backgroundColor={isMain ? LIME : RAISED}
          >
            <Text weight={isMain ? 'semibold' : 'medium'} color={isMain ? INK : TEXT}>
              {label}
            </Text>
          </Box>
        </Button>
      ) : (
        <Button key={key} label={label} variant={isMain ? 'primary' : 'secondary'} onPress={() => void onPress()} />
      )

    const field = (key: keyof typeof draft, label: string, placeholder: string, rows = 1) => (
      <Box flexDirection="column" gap="xs">
        {caption(label)}
        <Input
          key={key}
          placeholder={placeholder}
          value={draft[key]}
          rows={rows}
          submitLabel="сохранить"
          onInput={value => {
            draft[key] = value
          }}
          onSubmit={value => {
            draft[key] = value
          }}
        />
      </Box>
    )

    const reply = (key: string, placeholder: string) => (
      <Input
        key={`reply-${key}`}
        placeholder={placeholder}
        value={replies.get(key) ?? ''}
        rows={2}
        submitLabel="сохранить"
        onInput={value => {
          replies.set(key, value)
        }}
        onSubmit={value => {
          replies.set(key, value)
        }}
      />
    )

    async function sendReply(key: string, label: string, build: (text: string) => string) {
      const text = (replies.get(key) ?? '').trim()
      if (!text) return $.ui.toast('Сначала напишите текст в поле')
      replies.delete(key)
      await send($, label, build(text))
    }

    async function begin() {
      if (!draft.goal.trim()) return $.ui.toast('Напишите цель: без неё лид не начнёт')
      const text = say.start(draft, now, await read($, isConducted))
      Object.assign(draft, { name: '', about: '', check: '', goal: '' })
      await send($, 'Начать', text)
    }

    const header = (title: string, note: string) => {
      const words = (
        <Box flexDirection="column">
          <Text size="heading" weight="semibold" color={paint(TEXT)}>
            {title}
          </Text>
          <Text size="footnote" color={paint(DIM)}>
            {note}
          </Text>
        </Box>
      )
      if (e.surface === 'terminal') return words
      const { Svg } = $.ui.resolve(e)

      return (
        <Box gap="sm" alignItems="center">
          <Svg source={MARK} alt="Значок панели" width={28} height={28} />
          {words}
        </Box>
      )
    }

    const pending = waiting !== '' && caption(`Отправлено: ${waiting}. Claude работает, результат появится здесь и в диалоге.`)

    const form = () => (
      <Box flexDirection="column" gap="md">
        {header(
          now.isDescribed ? 'Новая цель' : 'Новый проект',
          now.hasTemplate ? 'Заполните форму, лид начнёт сам' : 'Шаблон лида поставится вместе с запуском',
        )}
        {now.plan?.finished &&
          card([caption('Прошлая цель завершена'), <Text color={paint(TEXT)}>{now.plan.finished}</Text>])}
        {!now.isDescribed && field('name', 'Название', 'Например, «Сад»')}
        {!now.isDescribed && field('about', 'Что это и для кого', 'Одно-два предложения', 3)}
        {field('goal', 'Цель', 'Что должно получиться в итоге', 5)}
        {!now.isDescribed && field('check', 'Чем проверять (можно пропустить)', 'Команда, например npm test')}
        <Box flexDirection="column" gap="xs">
          {caption('Кто согласует планы задач')}
          <Select
            key="mode"
            value={conducted ? 'on' : 'off'}
            options={[
              { value: 'on', label: 'Дирижёр: ИИ, без меня' },
              { value: 'off', label: 'Я сам' },
            ]}
            onSelect={value => void update($, isConducted, () => value === 'on')}
          />
        </Box>
        {pending || button('start', 'Начать', begin, true)}
      </Box>
    )

    const running = (plan: Plan) => {
      const tasks = plan.stages.flatMap(stage => stage.tasks)
      const { done, all } = count(tasks)
      const mine = tasks.filter(one => one.state === 'blocked' || (one.state === 'plan_review' && !plan.isConducted))

      return (
        <Box flexDirection="column" gap="md">
          {header('Лид', plan.isConducted ? 'Дирижирование включено' : 'Планы согласуете вы')}
          {card([
            <Text color={paint(TEXT)}>{plan.goal}</Text>,
            all > 0 ? (
              <Progress label="Готово задач" value={done} max={all} valueText={`${done} из ${all}`} color={paint(LIME)} />
            ) : (
              caption('Лид составляет этапы')
            ),
          ])}
          {pending || (
            <Box gap="sm" flexWrap="wrap">
              {button('resume', 'Продолжить', () => send($, 'Продолжить', say.resume), true)}
              {button('report', 'Как дела?', () => send($, 'Как дела?', say.report))}
              {button('mode', plan.isConducted ? 'Согласовывать самому' : 'Включить дирижёра', () =>
                send($, plan.isConducted ? 'Согласовывать самому' : 'Включить дирижёра', say.setMode(!plan.isConducted)),
              )}
            </Box>
          )}
          {mine.length > 0 && (
            <Box flexDirection="column" gap="sm">
              <Text size="footnote" color={paint(WARN)}>
                Ждут вас
              </Text>
              {mine.map(one =>
                card([
                  <Text color={paint(TEXT)}>{`${one.id}  ${one.title}`}</Text>,
                  one.state === 'blocked'
                    ? caption(one.note || 'Лиду нужно ваше решение')
                    : caption(`План: docs/plan/${one.id}.md в ветке task/${one.id}`),
                  reply(one.id, one.state === 'blocked' ? 'Ваш ответ' : 'Замечания, если возвращаете'),
                  <Box gap="sm" flexWrap="wrap">
                    {one.state === 'blocked'
                      ? button(`answer-${one.id}`, 'Ответить', () =>
                          sendReply(one.id, `Ответ по ${one.id}`, text => say.answer(one.id, text)), true)
                      : [
                          button(`approve-${one.id}`, 'Согласовать', () =>
                            send($, `Согласовать ${one.id}`, say.approve(one.id)), true),
                          button(`rework-${one.id}`, 'Вернуть', () =>
                            sendReply(one.id, `Вернуть ${one.id}`, text => say.rework(one.id, text))),
                        ]}
                  </Box>,
                ]),
              )}
            </Box>
          )}
          {plan.stages.map(stage => {
            const part = count(stage.tasks)

            return (
              <Box flexDirection="column" gap="xs">
                <Box justifyContent="space-between" gap="sm">
                  {caption(stage.title)}
                  {caption(`${part.done} из ${part.all}`)}
                </Box>
                {stage.tasks.length > 0 &&
                  card(
                    stage.tasks.map(one => {
                      const state = STATES[one.state] ?? { label: one.state, color: DIM }

                      return (
                        <Box justifyContent="space-between" gap="sm">
                          <Box flexShrink={1}>
                            <Text color={paint(TEXT)}>{one.title}</Text>
                          </Box>
                          <Box flexShrink={0}>
                            <Text size="footnote" color={paint(state.color)}>
                              {state.label}
                            </Text>
                          </Box>
                        </Box>
                      )
                    }),
                  )}
              </Box>
            )
          })}
          <Box flexDirection="column" gap="xs">
            {caption('Поручить лиду')}
            {reply('ask', 'Новая задача, правка или вопрос')}
            <Box>{button('ask', 'Отправить', () => sendReply('ask', 'Поручение', say.ask))}</Box>
          </Box>
        </Box>
      )
    }

    return (
      <Box
        flexDirection="column"
        padding={isApp ? 'md' : 0}
        minHeight={isApp ? 40 : undefined}
        backgroundColor={paint(INK)}
        borderColor={paint(LINE)}
      >
        {now.root === ''
          ? caption('Панель работает в папке с git-репозиторием. Откройте в Claude папку или репозиторий проекта.')
          : isRunning(now.plan)
            ? running(now.plan)
            : form()}
      </Box>
    )
  })
}
