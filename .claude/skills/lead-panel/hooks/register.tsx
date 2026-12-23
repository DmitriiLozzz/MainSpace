import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, RenderChildren } from 'claude-code'

import type { Plan, Project, Sessions } from '../types'
import { PAGE_TITLE, toCards, toPage, toRecord, toSelf } from './board'
import { ADVISOR, CARD, DIM, FINAL, INK, LEVELS, LIME, LINE, MARK, RAISED, SESSION_STATES, STATES, SUB, TECH, TEXT, WARN } from './look'
import { EMPTY, chatsOf, count, isRunning, toProject, withoutDead } from './project'
import * as say from './prompts'
import { UNGROUPED, holder, keepers, toGroups, toSessions } from './tree'
import type { Node } from './tree'

const PANE = { id: 'lead-panel', title: 'Лид' }
/** The progress card of earlier versions: the app seated it as a second, empty tab. */
const OLD_CARD = 'lead-card'
const SETTLE_MS = 20_000
/** From here on the lead starts to lose details of the talk. */
const FULL = 60
/** A chat found alive is asked about again after this. */
const FRESH_MS = 600_000

const project = atom({ plugin: 'lead-panel', key: 'project' } as const, EMPTY, { shape: 'project-1' })
const sessions = atom({ plugin: 'lead-panel', key: 'sessions' } as const, { list: [], note: 'Загружаю', isKnown: false, self: '', parent: '', fill: 0, dead: [] } as Sessions, { shape: 'sessions-5' })
const flipped = atom({ plugin: 'lead-panel', key: 'flipped' } as const, [] as string[])
const isConducted = atom({ plugin: 'lead-panel', key: 'isConducted' } as const, true)
const hasAdvisor = atom({ plugin: 'lead-panel', key: 'hasAdvisor' } as const, true)
const isOpen = atom({ plugin: 'lead-panel', key: 'isOpen' } as const, false)
const isHidden = atom({ plugin: 'lead-panel', key: 'isHidden' } as const, false)
const isSwapping = atom({ plugin: 'lead-panel', key: 'isSwapping' } as const, false)
const sent = atom({ plugin: 'lead-panel', key: 'sent' } as const, '')
const relayed = atom({ plugin: 'lead-panel', key: 'relayed' } as const, '')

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

const words = (content: readonly { type: string; text?: unknown }[]) =>
  content.map(one => (one.type === 'text' ? String(one.text) : '')).join('\n')

/** When each chat was last found alive, and when the page was last swept. */
const seen = new Map<string, number>()
const swept = { at: 0 }

/** Which of these chats were deleted. Only a plain "not found" counts: any other failure says nothing. */
async function findDead($: EngineInterface, ids: readonly string[]): Promise<string[]> {
  const now = await $.clock.now()
  const isDead = async (id: string) => {
    if (now - (seen.get(id) ?? -FRESH_MS) < FRESH_MS) return false
    const problem = await $.mcp
      .call('claude-code-remote', 'get_session', { session_id: id })
      .then(({ content, isError }) => (isError ? words(content) : ''))
      .catch(error => String(error))
    if (/requested resource was not found/i.test(problem)) return true
    if (problem === '') seen.set(id, now)

    return false
  }
  const list = [...new Set(ids)]
  const answers = await Promise.all(list.map(isDead))

  return list.filter((_, i) => answers[i])
}

async function loadSessions($: EngineInterface) {
  const next = await $.mcp
    .call('claude-code-remote', 'list_sessions', { children: true, limit: 50 })
    .then(({ content }) => toSessions(words(content)))
    .catch(() => ({ list: [], note: 'Отдельные сессии есть только в облачном чате', isKnown: false }))
  const self = await $.mcp
    .call('claude-code-remote', 'get_session', {})
    .then(({ content }) => toSelf(words(content)))
    .catch(() => null)
  const { plan } = await read($, project)
  const known = [self?.id, ...next.list.map(one => one.id)]
  const dead = self && plan ? await findDead($, chatsOf(plan).filter(id => !known.includes(id))) : []
  await update($, sessions, () => ({ ...next, self: self?.id ?? '', parent: self?.parent ?? '', fill: self?.fill ?? 0, dead }))
}

/** Writes into other chats; true when every one of them took it. */
async function deliver($: EngineInterface, sessions: readonly string[], message: string): Promise<boolean> {
  const call = (name: string, input: Record<string, string>) =>
    $.mcp
      .call('claude-code-remote', name, input)
      .then(({ isError }) => !isError)
      .catch(() => false)
  const ask = (session: string) => call('send_message', { session_id: session, message, priority: 'next' })
  // The lead archives chats that are done: such a one has to come back before it can answer.
  const answers = await Promise.all(
    sessions.map(async session => (await ask(session)) || ((await call('unarchive_session', { session_id: session })) && ask(session))),
  )

  return answers.every(Boolean)
}

/** Asks a worker or a reviewer in its own chat; the lead spends nothing on it. */
async function account($: EngineInterface, sessions: readonly string[], what: string) {
  const isSent = await deliver($, sessions, say.account(what))
  $.ui.toast(isSent ? 'Отчёт запрошен. Откройте чат по ссылке: ответ появится там' : 'Не удалось спросить напрямую. Нажмите «Как дела?», спросит лид')
}

/** What the page was last told, and the write under way: one at a time, only on a change. */
const page = { last: '', write: Promise.resolve() as Promise<unknown> }

const caller = ($: EngineInterface) => async (server: string, tool: string, input: Record<string, unknown>) => {
  const { content, isError } = await $.mcp.call(server, tool, input)
  if (isError) throw new Error(words(content))
  return content
}

async function findPage($: EngineInterface): Promise<string> {
  const kept = await $.store.get('page')

  return typeof kept === 'string' && kept
    ? kept
    : toPage(words(await caller($)('claude-artifacts', 'list_artifacts', { query: PAGE_TITLE })))
}

/** Takes the cards of deleted chats off the page: a deleted chat cannot do it itself, so any other one does. */
async function sweep($: EngineInterface) {
  const now = await $.clock.now()
  if (!(await read($, project)).hasTemplate || now - swept.at < FRESH_MS) return
  swept.at = now
  const slug = await findPage($)
  if (!slug) return
  const call = caller($)
  const cards = toCards(words(await call('claude-artifacts', 'db_list', { slug, collection: 'chats' })))
  const dead = await findDead($, cards.map(card => card.id))
  const ops = cards.filter(card => dead.includes(card.id)).map(({ id, version }) => ({ op: 'delete', path: `chats/${id}`, ifVersion: version }))
  if (ops.length > 0) await call('claude-artifacts', 'db_write', { slug, ops: ops.slice(0, 50) })
}

/** Tells the person's page of every lead how this chat stands. Only the lead's own chat does: workers hold the plan too. */
async function tell($: EngineInterface, state: string) {
  const { plan } = await read($, project)
  if (!plan?.lead) return
  const call = caller($)
  const self = toSelf(words(await call('claude-code-remote', 'get_session', {})))
  if (self?.id !== plan.lead) return
  const { list, dead } = await read($, sessions)
  const record = toRecord(withoutDead(plan, dead), state ? { ...self, state } : self, list)
  // A chat that passed the goal on leaves the page: its successor stands there.
  const isGone = plan.handover.to !== ''
  const now = isGone ? 'gone' : JSON.stringify(record)
  if (now === page.last) return
  const slug = await findPage($)
  if (!slug) return
  const path = `chats/${self.id}`
  try {
    const [head] = await call('claude-artifacts', 'db_get', { slug, path })
    const { exists, version } = JSON.parse(head?.type === 'text' ? String(head.text) : '{}')
    const data = { ...record, updated: new Date(await $.clock.now()).toISOString() }
    const op = isGone ? { op: 'delete', path } : { op: 'set', path, data }
    if (exists || !isGone) await call('claude-artifacts', 'db_write', { slug, ops: [{ ...op, ...(exists ? { ifVersion: version } : {}) }] })
  } catch (error) {
    // The page may have been deleted and made anew: look for it next time.
    await $.store.set('page', '')
    throw error
  }
  await $.store.set('page', slug)
  page.last = now
}

/** The page is a convenience: a chat that cannot reach it works on. */
function publish($: EngineInterface, state = ''): Promise<unknown> {
  page.write = page.write.then(() => tell($, state)).catch(() => undefined)

  return page.write
}

/** Runs beside the conversation, so it may end after the panel is gone. */
const follow = ($: EngineInterface) => loadSessions($).then(() => publish($)).then(() => sweep($)).catch(() => undefined)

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

/** The lead's chat when this one is not it; empty in the lead's own chat, and where a new goal may start. */
function leadElsewhere(plan: Plan | null, open: Sessions): string {
  if (!plan?.lead || open.self === '' || open.self === plan.lead || open.dead.includes(plan.lead)) return ''
  // A closed goal binds only the chats that worked on it: in any other the form starts the next one.
  return isRunning(plan) || open.parent !== '' ? plan.lead : ''
}

/** Hands the lead what was typed in a worker's chat. False when it did not arrive. */
async function relay($: EngineInterface, label: string, text: string): Promise<boolean> {
  const lead = leadElsewhere((await read($, project)).plan, await read($, sessions))
  const isSent = lead !== '' && (await deliver($, [lead], say.relay(text)))
  if (isSent) await update($, relayed, () => label)
  $.ui.toast(isSent ? 'Отправлено лиду. Откройте его чат по ссылке в панели' : 'Не удалось отправить. Откройте чат лида и напишите там')

  return isSent
}

async function send($: EngineInterface, label: string, text: string) {
  // Until the chat knows itself, a press here could land in a worker's chat.
  if ((await read($, project)).plan?.lead && (await read($, sessions)).self === '') await loadSessions($)
  if (leadElsewhere((await read($, project)).plan, await read($, sessions))) {
    $.ui.toast('Это чат исполнителя. Откройте чат лида: ссылка в панели')

    return
  }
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
    if ((await $.ui.panes()).some(pane => pane.id === OLD_CARD)) await $.ui.close({ id: OLD_CARD })
    void follow($)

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

    return next(e)
  })

  on('tool.call', async ($, e, next) => {
    const result = await next(e)
    if (['Bash', 'PowerShell', 'Write', 'Edit'].includes(e.tool)) {
      const before = JSON.stringify((await read($, project)).plan)
      if (JSON.stringify((await refresh($)).plan) !== before) void publish($, 'working')
    }

    return result
  })

  on('turn.complete', async ($, e, next) => {
    await refresh($)
    await update($, sent, () => '')
    await update($, relayed, () => '')
    void loadSessions($).catch(() => undefined)
    // The app settles whether the chat waits for the person only after the turn.
    $.clock.after(SETTLE_MS, () => void follow($))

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

  // Claude reads the whole message; the chat shows what the person wrote and unfolds the rest.
  on('ui.render', { component: 'UserMessage' }, async ($, e, next) => {
    const { origin, text, isExpanded } = e.props
    const words = origin.kind === 'plugin' && origin.name === 'lead-panel' ? say.toWords(text) : null
    // The terminal's full transcript shows everything as it is.
    if (words === null || (e.surface === 'terminal' && isExpanded)) return next(e)

    const { Box, Button } = $.ui.resolve(e)
    const key = `message:${e.requestId}`
    const isFull = (await read($, flipped)).includes(key)

    return (
      <Box flexDirection="column" gap="xs">
        {await next(isFull ? e : { ...e, props: { ...e.props, text: words } })}
        <Button
          key="message-full"
          label={isFull ? '▾ Свернуть' : '▸ Что прочитал Claude'}
          plain
          onPress={() => void update($, flipped, keys => (keys.includes(key) ? keys.filter(one => one !== key) : [...keys, key]))}
        />
      </Box>
    )
  })

  on('ui.render', { component: 'Pane', requestId: PANE.id }, async ($, e) => {
    const { Box, Button, Input, Link, Progress, Select, Text } = $.ui.resolve(e)
    // The terminal keeps the person's own colors.
    const isApp = e.surface !== 'terminal'
    const paint = (color: string) => (isApp ? color : undefined)
    const found = await read($, project)
    const conducted = await read($, isConducted)
    const advised = await read($, hasAdvisor)
    const waiting = await read($, sent)
    const open = await read($, sessions)
    const turned = await read($, flipped)
    const swapping = await read($, isSwapping)
    const passed = await read($, relayed)
    const lead = leadElsewhere(found.plan, open)
    /** The lead's chat was deleted, and this one only worked for it. */
    const isOrphan = found.plan !== null && open.parent !== '' && open.dead.includes(found.plan.lead)
    const now = { ...found, plan: found.plan && withoutDead(found.plan, open.dead) }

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
            {/* No card here: one more box and the desktop app leaves the rows blank. */}
            {isUnfolded && nodes.flatMap(node => leaves(node, 1))}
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

    const leadLink = (key: string) => <Link key={key} href={`https://claude.ai/code/${lead}`} label="Открыть чат лида" />

    /** The field of a worker's chat: its words go to the lead's chat, not here. */
    const toLead = () => (
      <Box flexDirection="column" gap="xs">
        {caption('Написать лиду. Сообщение уйдёт в его чат, не сюда')}
        <Input
          key="reply-lead"
          placeholder="Новая задача, правка или вопрос"
          value={replies.get('lead') ?? ''}
          rows={2}
          submitLabel="Отправить"
          onInput={value => {
            replies.set('lead', value)
          }}
          onSubmit={async value => {
            if (!value.trim()) return $.ui.toast('Сначала напишите текст в поле')
            if (await relay($, value.trim(), value.trim())) replies.delete('lead')
          }}
        />
        {passed !== '' && card([caption(`Отправлено лиду: ${passed}`), leadLink('lead-sent')])}
      </Box>
    )

    /** A closed goal in the chat of one who worked on it. */
    const closed = (plan: Plan) => (
      <Box flexDirection="column" gap="md">
        {header('Цель завершена', 'Это чат исполнителя. Новую цель начинают в новом чате')}
        {card([<Text color={paint(TEXT)}>{plan.finished}</Text>])}
        {leadLink('lead-chat')}
        {toLead()}
      </Box>
    )

    const orphan = (plan: Plan) => (
      <Box flexDirection="column" gap="md">
        {header('Чат лида удалён', 'Эту цель больше никто не ведёт')}
        <Text color={paint(TEXT)}>{plan.goal}</Text>
        {caption('Чтобы продолжить, откройте новый чат в той же ветке и напишите «прими цель». Не нужна — уберите этот чат в архив.')}
      </Box>
    )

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
        {/* The adviser talks in a chat of its own, which only a cloud chat can start. */}
        {open.isKnown && (
          <Box flexDirection="column" gap="xs">
            {caption('Советчик')}
            <Select
              key="advisor"
              value={advised ? 'on' : 'off'}
              options={[
                { value: 'on', label: 'Сначала обсудить цель' },
                { value: 'off', label: 'Без советчика' },
              ]}
              onSelect={value => void update($, hasAdvisor, () => value === 'on')}
            />
          </Box>
        )}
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
                await send($, 'Начать', say.start(value, now, await read($, isConducted), await read($, hasAdvisor)))
              }}
            />
          )}
        </Box>
      </Box>
    )

    const running = (plan: Plan) => {
      const tasks = plan.stages.flatMap(stage => stage.tasks)
      const { done, all } = count(tasks)
      const mine = tasks.filter(one => one.need || one.state === 'blocked' || (one.state === 'plan_review' && !plan.isConducted))
      const isLead = open.self !== '' && open.self === plan.lead
      const waits = mine.length + (plan.tech.need ? 1 : 0) + (plan.advisor.need ? 1 : 0)

      if (plan.handover.to !== '') {
        return (
          <Box flexDirection="column" gap="md">
            {header('Лид сменился', 'Этот чат цель больше не ведёт')}
            <Text color={paint(TEXT)}>{plan.goal}</Text>
            <Link key="successor" href={`https://claude.ai/code/${plan.handover.to}`} label="Открыть чат нового лида" />
          </Box>
        )
      }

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
            plan.paused !== '' && caption(`Пауза: ${plan.paused}. «Продолжить» её снимет`),
          ])}
          {lead !== '' && (
            <Box gap="sm" alignItems="center" flexWrap="wrap">
              {leadLink('lead-chat')}
              {button('report', 'Как дела?', () => relay($, 'Как дела?', say.report))}
            </Box>
          )}
          {lead !== '' ? null : pending || (
            <Box gap="sm" flexWrap="wrap">
              {button('resume', 'Продолжить', () => send($, 'Продолжить', say.resume), true)}
              {button('report', 'Как дела?', () => send($, 'Как дела?', say.report))}
              {button('mode', plan.isConducted ? 'Согласовывать самому' : 'Включить дирижёра', () =>
                send($, plan.isConducted ? 'Согласовывать самому' : 'Включить дирижёра', say.setMode(!plan.isConducted)),
              )}
              {plan.advisor.state === '' && open.isKnown && button('advisor', 'Добавить советчика', () => send($, 'Добавить советчика', say.advisor))}
              {plan.advisor.session !== '' && (
                <Link key="advisor-chat" href={`https://claude.ai/code/${plan.advisor.session}`} label="Обсудить с советчиком" />
              )}
            </Box>
          )}
          {isLead && !pending && (
            <Box flexDirection="column" gap="xs">
              {open.fill > 0 && (
                <Text size="footnote" color={paint(open.fill >= FULL ? WARN : SUB)}>
                  {`Чат лида заполнен на ${open.fill}%${open.fill >= FULL ? ', пора сменить лида' : ''}`}
                </Text>
              )}
              {plan.handover.isUnder
                ? caption('Цель передаётся новому лиду')
                : swapping
                  ? caption('Новый лид продолжит в другом чате, исполнители перейдут к нему. Этот чат цель вести перестанет.')
                  : null}
              {!plan.handover.isUnder && (
                <Box gap="sm" flexWrap="wrap">
                  {swapping
                    ? [
                        button('swap-yes', 'Да, сменить', async () => {
                          await update($, isSwapping, () => false)
                          await send($, 'Сменить лида', say.swap)
                        }, true),
                        button('swap-no', 'Отмена', () => update($, isSwapping, () => false)),
                      ]
                    : button('swap', 'Сменить лида', () => update($, isSwapping, () => true))}
                </Box>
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
                  one.need
                    ? caption('Исполнитель ждёт вас в своём чате')
                    : one.state === 'blocked'
                    ? caption(one.note || 'Лиду нужно ваше решение')
                    : caption(`План: docs/plan/${one.id}.md в ветке ${one.branch}`),
                  one.need
                    ? keepers(one).sessions.map(session => (
                        <Link key={session} href={`https://claude.ai/code/${session}`} label="Открыть чат" />
                      ))
                    : lead !== ''
                    ? leadLink(`lead-${one.id}`)
                    : one.state === 'blocked'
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
              waits > 0 ? { label: `Ждут вас: ${waits}`, color: WARN } : plan.paused ? { label: 'На паузе', color: WARN } : { label: 'Ведёт цель', color: LIME },
            )}
            {plan.advisor.state !== '' && (
              <Box key="advisor-row" flexDirection="column" paddingLeft={2}>
                {line(
                  plan.advisor.session ? (
                    <Link href={`https://claude.ai/code/${plan.advisor.session}`} label="Советчик" />
                  ) : (
                    <Text color={paint(TEXT)}>Советчик</Text>
                  ),
                  plan.advisor.need
                    ? { label: 'Ждёт вас в чате', color: WARN }
                    : plan.advisor.session
                      ? ADVISOR[plan.advisor.state] ?? { label: plan.advisor.state, color: DIM }
                      : { label: 'Создаётся', color: DIM },
                )}
              </Box>
            )}
            {plan.tech.state !== '' && (plan.tech.session !== '' || plan.tech.state !== 'ready') && (
              <Box key="tech" flexDirection="column" paddingLeft={2}>
                {line(
                  plan.tech.session ? (
                    <Link href={`https://claude.ai/code/${plan.tech.session}`} label="Технический отдел" />
                  ) : (
                    <Text color={paint(TEXT)}>Технический отдел</Text>
                  ),
                  plan.tech.need ? { label: 'Ждёт вас в чате', color: WARN } : TECH[plan.tech.state] ?? { label: plan.tech.state, color: DIM },
                )}
              </Box>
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
          {lead !== '' ? toLead() : <Box flexDirection="column" gap="xs">
            {caption(plan.advisor.state ? 'Поручить лиду напрямую' : 'Поручить лиду')}
            {reply('ask', plan.advisor.state ? 'Срочное: пауза, стоп, правка' : 'Новая задача, правка или вопрос', 'Отправить', 'Поручение', say.ask)}
          </Box>}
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
          : isOrphan && now.plan
            ? orphan(now.plan)
            : isRunning(now.plan)
            ? running(now.plan)
            : now.plan && lead !== ''
              ? closed(now.plan)
              : form()}
        <Box flexDirection="column" gap="xs" marginTop="lg">
          {caption('Сессии этого диалога')}
          {sessionTree()}
          {open.isKnown &&
            lead === '' &&
            !isOrphan &&
            reply('spawn', 'Что сделать в отдельной сессии', 'Запустить', 'Вложенная сессия', say.spawn)}
        </Box>
        <Box gap="sm" flexWrap="wrap" marginTop="lg">
          {button('refresh', 'Обновить', async () => {
            seen.clear()
            swept.at = 0
            await refresh($)
            await loadSessions($)
            await publish($)
            await sweep($).catch(() => undefined)
          })}
          {button('remove', 'Убрать панель', async () => {
            await $.ui.close({ id: PANE.id })
            await look($)
          })}
        </Box>
      </Box>
    )
  })
}
