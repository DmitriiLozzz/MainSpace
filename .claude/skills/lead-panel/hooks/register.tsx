import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, RenderChildren } from 'claude-code'

import type { Claude, Plan, Project, Sessions } from '../types'
import { CARD, DIM, FINAL, INK, LEVELS, LIME, LINE, MARK, RAISED, SESSION_STATES, STATES, SUB, TEXT, WARN } from './look'
import { EMPTY, count, isRunning, toClaude, toProject } from './project'
import * as say from './prompts'
import { UNGROUPED, holder, keepers, toGroups, toSessions } from './tree'
import type { Node } from './tree'

const PANE = { id: 'lead-panel', title: 'Лид' }
/** The small seat the desktop app gives a minimized pane, below the session's own cards. */
const CARD_PANE = { id: 'lead-card', title: 'Лид', placement: 'widget' } as const

const project = atom({ plugin: 'lead-panel', key: 'project' } as const, EMPTY, { shape: 'project-1' })
const claude = atom({ plugin: 'lead-panel', key: 'claude' } as const, { projects: [], note: 'Загружаю' } as Claude, { shape: 'claude-1' })
const sessions = atom({ plugin: 'lead-panel', key: 'sessions' } as const, { list: [], note: 'Загружаю' } as Sessions, { shape: 'sessions-1' })
const flipped = atom({ plugin: 'lead-panel', key: 'flipped' } as const, [] as string[])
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

/** The list comes from the cloud session's own tool, so a session without it has none. */
async function loadClaude($: EngineInterface) {
  const next = await $.mcp
    .call('claude-code-remote', 'resolve_project_session', {})
    .then(({ content }) => toClaude(content.map(one => (one.type === 'text' ? String(one.text) : '')).join('')))
    .catch((): Claude => ({ projects: [], note: 'Список проектов доступен только в облачном чате' }))
  await update($, claude, () => next)
}

async function loadSessions($: EngineInterface) {
  const next = await $.mcp
    .call('claude-code-remote', 'list_sessions', { mine: true, limit: 50 })
    .then(({ content }) => toSessions(content.map(one => (one.type === 'text' ? String(one.text) : '')).join('')))
    .catch((): Sessions => ({ list: [], note: 'Список сессий доступен только в облачном чате' }))
  await update($, sessions, () => next)
}

/** Asks a worker or a reviewer in its own chat; the lead spends nothing on it. */
async function account($: EngineInterface, sessions: readonly string[], what: string) {
  const answers = await Promise.all(
    sessions.map(session =>
      $.mcp
        .call('claude-code-remote', 'send_message', { session_id: session, message: say.account(what), priority: 'next' })
        .then(({ isError }) => !isError)
        .catch(() => false),
    ),
  )
  const isSent = answers.every(Boolean)
  $.ui.toast(isSent ? 'Отчёт запрошен. Откройте чат по ссылке: ответ появится там' : 'Не удалось спросить напрямую. Нажмите «Как дела?», спросит лид')
}

async function look($: EngineInterface) {
  const isUp = (await $.ui.panes()).some(pane => pane.id === PANE.id && pane.isPlaced)
  await update($, isOpen, () => isUp)
}

async function open($: EngineInterface) {
  await refresh($)
  // Opening an open pane only renames it, and the app does not say when a tab of its own covers it.
  if ((await $.ui.panes()).some(pane => pane.id === PANE.id)) await $.ui.close({ id: PANE.id })
  const opened = await $.ui.open(PANE)
  await look($)
  if (!opened.isPlaced) $.ui.toast('Здесь панель показать негде. Откройте чат в программе Claude на ПК или в браузере')
}

/** Keeps the small card up while a goal runs, on the one surface that has a seat for it. */
async function placeCard($: EngineInterface, now: Project) {
  const isUp = (await $.ui.panes()).some(pane => pane.id === CARD_PANE.id)
  const isWanted = isRunning(now.plan) && (await $.session.surfaces()).includes('desktop')
  if (isWanted === isUp) return
  if (isUp) await $.ui.close({ id: CARD_PANE.id })
  else if ((await $.store.get('card')) !== 'off') await $.ui.open(CARD_PANE)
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
  const draft = { goal: '' }
  const replies = new Map<string, string>()

  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'lid', description: 'Открыть панель лида' })
    const found = await refresh($)
    await update($, isConducted, value => found.plan?.isConducted ?? value)
    const hidden = found.root ? await $.store.get(`hidden:${found.root}`) : true
    await update($, isHidden, () => hidden === true)
    if (found.hasTemplate) void $.ui.open(PANE).then(() => look($))
    else await look($)
    await placeCard($, found)
    void loadClaude($)
    void loadSessions($)

    return next(e)
  })

  on('command.run', { command: 'lid' }, async $ => {
    await open($)

    return { text: 'Панель лида открыта.' }
  })

  on('ui.close', async ($, e, next) => {
    // The panel leaves by its own button alone: the app's close mark does not take it away.
    if (e.id === PANE.id && e.origin.kind === 'person') {
      $.ui.toast('Панель убирается кнопкой «Убрать панель» внутри неё')

      return { value: undefined }
    }
    if (e.id === CARD_PANE.id && e.origin.kind === 'person') await $.store.set('card', 'off')

    return next(e)
  })

  on('tool.call', async ($, e, next) => {
    const result = await next(e)
    if (['Bash', 'PowerShell', 'Write', 'Edit'].includes(e.tool)) await refresh($)

    return result
  })

  on('turn.complete', async ($, e, next) => {
    await placeCard($, await refresh($))
    await update($, sent, () => '')
    void loadSessions($)

    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const now = await read($, project)
    const isUp = await read($, isOpen)
    const isQuiet =
      e.props.hasSurvey || !now.root || (!now.hasTemplate && !isUp && (await read($, isHidden)))
    if (isQuiet) return next(e)

    const { Box, Button, Text } = $.ui.resolve(e)
    const { done, all } = count(now.plan?.stages.flatMap(stage => stage.tasks) ?? [])

    return (
      <Box gap="sm" alignItems="center">
        {isRunning(now.plan) && <Text dimColor>{`Лид: готово ${done} из ${all}`}</Text>}
        <Button key="open" label={now.hasTemplate || isUp ? 'Открыть панель лида' : 'Вести проект через лида'} onPress={() => open($)} />
        {!now.hasTemplate && !isUp && (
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
    const { Box, Button, Input, Link, Progress, Select, Text } = $.ui.resolve(e)
    // The terminal keeps the person's own colors.
    const isApp = e.surface !== 'terminal'
    const paint = (color: string) => (isApp ? color : undefined)
    const now = await read($, project)
    const conducted = await read($, isConducted)
    const waiting = await read($, sent)
    const mine = await read($, claude)
    const open = await read($, sessions)
    const turned = await read($, flipped)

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

    const isShown = (key: string, byDefault = true) => turned.includes(key) !== byDefault

    const branch = (key: string, title: string, isUnfolded: boolean) => (
      <Button
        key={`fold-${key}`}
        label={`${isUnfolded ? '▾' : '▸'} ${title}`}
        plain
        onPress={() =>
          void update($, flipped, keys => (keys.includes(key) ? keys.filter(one => one !== key) : [...keys, key]))
        }
      />
    )

    const line = (left: RenderChildren, state: { label: string; color: string }) => (
      <Box justifyContent="space-between" gap="sm">
        <Box flexShrink={1}>{left}</Box>
        <Box flexShrink={0}>
          <Text size="footnote" color={paint(state.color)}>
            {state.label}
          </Text>
        </Box>
      </Box>
    )

    // The desktop app draws nothing in boxes nested too deep, so a tree is a flat run of indented rows.
    const leaves = ({ session, children }: Node, level = 0): RenderChildren[] => {
      const isUnfolded = isShown(session.id)

      return [
        <Box key={session.id} flexDirection="column" gap="xs" paddingLeft={level * 2}>
          {line(
            <Link href={`https://claude.ai/code/${session.id}`} label={session.title} />,
            SESSION_STATES[session.state] ?? { label: session.state, color: DIM },
          )}
          {session.state === 'blocked' && session.need !== '' && (
            <Text size="footnote" color={paint(SUB)} maxLines={2}>
              {session.need}
            </Text>
          )}
          {children.length > 0 && branch(session.id, `Вложенные: ${children.length}`, isUnfolded)}
        </Box>,
        ...(isUnfolded ? children.flatMap(child => leaves(child, level + 1)) : []),
      ]
    }

    const sessionTree = () => {
      const groups = toGroups(open.list)
      if (groups.length === 0) return caption(open.note)
      // Nobody has named a group yet: a lone "no group" heading would say nothing.
      if (groups.length === 1 && groups[0]?.name === UNGROUPED) return card(groups[0].nodes.flatMap(node => leaves(node)))

      return groups.map(({ name, nodes }) => {
        const isUnfolded = isShown(`group:${name}`)

        return (
          <Box key={`group-${name}`} flexDirection="column" gap="xs">
            {branch(`group:${name}`, name, isUnfolded)}
            {isUnfolded && card(nodes.flatMap(node => leaves(node)))}
          </Box>
        )
      })
    }

    // The app draws the field's own button, so it does the work and no second one stands beside it.
    const reply = (key: string, placeholder: string, label: string, title: string, build: (text: string) => string) => (
      <Input
        key={`reply-${key}`}
        placeholder={placeholder}
        value={replies.get(key) ?? ''}
        rows={2}
        submitLabel={label}
        onInput={value => {
          replies.set(key, value)
        }}
        onSubmit={async value => {
          if (!value.trim()) return $.ui.toast('Сначала напишите текст в поле')
          replies.delete(key)
          await send($, title, build(value.trim()))
        }}
      />
    )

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
        <Box flexDirection="column" gap="xs">
          {caption('Цель')}
          {pending || (
            <Input
              key="goal"
              placeholder={
                now.isDescribed
                  ? 'Что должно получиться в итоге'
                  : 'Что должно получиться в итоге. Если важно, добавьте название, для кого проект и чем его проверять'
              }
              value={draft.goal}
              rows={6}
              submitLabel="Начать"
              onInput={value => {
                draft.goal = value
              }}
              onSubmit={async value => {
                if (!value.trim()) return $.ui.toast('Напишите цель: без неё лид не начнёт')
                draft.goal = ''
                await send($, 'Начать', say.start(value, now, await read($, isConducted)))
              }}
            />
          )}
        </Box>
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
                    : caption(`План: docs/plan/${one.id}.md в ветке ${one.branch}`),
                  one.state === 'blocked'
                    ? reply(one.id, 'Ваш ответ', 'Ответить', `Ответ по ${one.id}`, text => say.answer(one.id, text))
                    : [
                        <Box>
                          {button(`approve-${one.id}`, 'Согласовать', () =>
                            send($, `Согласовать ${one.id}`, say.approve(one.id)), true)}
                        </Box>,
                        reply(one.id, 'Что исправить в плане', 'Вернуть', `Вернуть ${one.id}`, text =>
                          say.rework(one.id, text)),
                      ],
                ]),
              )}
            </Box>
          )}
          <Box flexDirection="column" gap="xs">
            {caption('Команда')}
            {line(
              <Text weight="semibold" color={paint(TEXT)}>
                Лид
              </Text>,
              mine.length > 0 ? { label: `Ждут вас: ${mine.length}`, color: WARN } : { label: 'Ведёт цель', color: LIME },
            )}
            {plan.stages.flatMap((stage, i) => {
              const part = count(stage.tasks)
              const key = `stage:${i}:${stage.title}`
              // A finished stage folds by itself, so the live one stays in sight.
              const isUnfolded = isShown(key, part.all === 0 || part.done < part.all)

              return [
                <Box key={key} justifyContent="space-between" gap="sm" paddingLeft={2}>
                  {branch(key, stage.title, isUnfolded)}
                  {caption(`${part.done} из ${part.all}`)}
                </Box>,
                ...(isUnfolded ? stage.tasks : []).map(one => {
                  const who = holder(one.state, plan.isConducted)
                  const { role, sessions } = keepers(one)
                  const about = [one.area, LEVELS[one.level]].filter(Boolean).join(', ')

                  return (
                    <Box key={`task-${one.id}`} flexDirection="column" paddingLeft={4}>
                      {line(
                        <Text color={paint(TEXT)}>{one.title}</Text>,
                        STATES[one.state] ?? { label: one.state, color: DIM },
                      )}
                      {caption([`Воркер ${one.id}`, about, who && `сейчас ход: ${who}`].filter(Boolean).join(' · '))}
                      {sessions.length > 0 && (
                        <Box gap="sm" alignItems="center" flexWrap="wrap">
                          {sessions.map((session, n) => (
                            <Link
                              key={session}
                              href={`https://claude.ai/code/${session}`}
                              label={sessions.length > 1 ? `${role} ${n + 1}` : role}
                            />
                          ))}
                          <Button
                            key={`account-${one.id}`}
                            label="Отчёт"
                            onPress={() => account($, sessions, `Задача ${one.id} «${one.title}»`)}
                          />
                        </Box>
                      )}
                    </Box>
                  )
                }),
              ]
            })}
            {(plan.final.session !== '' || plan.final.state !== '') && (
              <Box key="final" flexDirection="column" paddingLeft={2}>
                {line(
                  plan.final.session ? (
                    <Link href={`https://claude.ai/code/${plan.final.session}`} label="Главный проверяющий" />
                  ) : (
                    <Text color={paint(TEXT)}>Главный проверяющий</Text>
                  ),
                  FINAL[plan.final.state] ?? { label: 'Сверяет с целью', color: TEXT },
                )}
                {plan.final.session !== '' && (
                  <Button key="account-goal" label="Отчёт" onPress={() => account($, [plan.final.session], 'Приёмка цели')} />
                )}
              </Box>
            )}
          </Box>
          <Box flexDirection="column" gap="xs">
            {caption('Поручить лиду')}
            {reply('ask', 'Новая задача, правка или вопрос', 'Отправить', 'Поручение', say.ask)}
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
        <Box flexDirection="column" gap="xs" marginTop="lg">
          {caption('Сессии')}
          {sessionTree()}
          {open.list.length > 0 &&
            reply('spawn', 'Что сделать в отдельной сессии', 'Запустить', 'Вложенная сессия', say.spawn)}
        </Box>
        <Box flexDirection="column" gap="xs" marginTop="lg">
          {caption('Проекты Claude')}
          {mine.projects.length > 0
            ? card(
                mine.projects.map(one => (
                  <Box key={one.id} flexDirection="column">
                    <Link href={`https://claude.ai/code/project/${one.id}`} label={one.name} />
                    {caption(one.id)}
                  </Box>
                )),
              )
            : caption(mine.note)}
        </Box>
        <Box gap="sm" flexWrap="wrap" marginTop="lg">
          {button('projects', 'Обновить списки', () => Promise.all([loadClaude($), loadSessions($)]))}
          {button('remove', 'Убрать панель', async () => {
            await $.ui.close({ id: PANE.id })
            await look($)
          })}
        </Box>
      </Box>
    )
  })

  on('ui.render', { component: 'Pane', requestId: CARD_PANE.id }, async ($, e) => {
    const { Box, Progress, Text } = $.ui.resolve(e)
    const now = await read($, project)

    if (e.props.placement !== 'widget') {
      // Expanded by the person, or a surface with no small seat: the panel itself stands in.
      return <Text dimColor>Подробности в панели «Лид». Эту вкладку можно закрыть.</Text>
    }

    if (!isRunning(now.plan)) return <Text dimColor>Лид: цели нет</Text>
    const tasks = now.plan.stages.flatMap(stage => stage.tasks)
    const { done, all } = count(tasks)
    const mine = tasks.filter(one => one.state === 'blocked' || (one.state === 'plan_review' && !now.plan?.isConducted))

    return (
      <Box flexDirection="column" gap="xs" padding="sm">
        <Text maxLines={2}>{now.plan.goal}</Text>
        {all > 0 && <Progress label="Лид" value={done} max={all} valueText={`${done} из ${all}`} color={LIME} />}
        {mine.length > 0 && <Text color={WARN}>{`Ждут вас: ${mine.length}`}</Text>}
      </Box>
    )
  })
}
