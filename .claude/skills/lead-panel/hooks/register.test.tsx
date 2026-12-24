import { expect, test } from 'claude-code/testing'

const PANE = {
  plugin: 'lead-panel',
  component: 'Pane',
  requestId: 'lead-panel',
  props: { title: 'Лид', isFocused: false, bodyColumns: 40, placement: 'dock', scroll: { offset: 0, bodyRows: 40 }, view: {} },
} as const
const SURFACES = ['terminal', 'desktop', 'vscode', 'mobile'] as const

const PLAN = {
  goal: 'Игра про сад',
  conductor: false,
  finished: '',
  stages: [
    {
      title: 'Основа',
      tasks: [
        { id: '1-1', title: 'Грядка', state: 'merged' },
        { id: '1-2', title: 'Лейка', state: 'plan_review' },
        { id: '1-3', title: 'Оплата', state: 'blocked', note: 'Нужен ключ' },
        { id: '1-4', title: 'Лишнее', state: 'cancelled' },
      ],
    },
  ],
}

const SELF = `Запись:\n${JSON.stringify({ ccr: { id: 'session_A', title: 'Сад', external_metadata: { context_usage: { used_tokens: 220, max_tokens: 400 }, autocompact_state: { threshold: 350 } }, status_bucket: 'SESSION_STATUS_BUCKET_BLOCKED', post_turn_summary: { needs_action: 'Какой стиль?' }, session_context: { sources: [{ git_repository: { url: 'https://github.com/a/garden' } }] } } })}`
const PAGES = JSON.stringify({ artifacts: [{ slug: 'чужая', rel: 'shared', title: 'Новый чат с лидом' }, { slug: 'page-1', rel: 'mine', title: 'Новый чат с лидом' }] })

const SESSIONS = `Чужая запись:\n<other-session nonce="1">\n${JSON.stringify({
  ccr: {
    data: [
      { id: 'session_A', title: 'Код · Лид · Сад', status_bucket: 'SESSION_STATUS_BUCKET_WORKING' },
      { id: 'session_B', title: 'Код · Воркер · Полив', parent_session_id: 'session_A', status_bucket: 'SESSION_STATUS_BUCKET_BLOCKED', post_turn_summary: { needs_action: 'Нужен ключ' } },
      { id: 'session_C', title: 'Разговор', parent_session_id: 'session_Gone', status_bucket: 'SESSION_STATUS_BUCKET_COMPLETED' },
      { id: 'session_D', title: 'Петля 1', parent_session_id: 'session_E' },
      { id: 'session_E', title: 'Петля 2', parent_session_id: 'session_D' },
      { id: 'session_F', title: 'Старое', session_status: 'SESSION_STATUS_ARCHIVED' },
      { id: 'x"><', title: 'Подделка' },
    ],
  },
})}\n</other-session nonce="1">`

/** Stands for the engine: a repository with these files, and every prompt sent. */
function engine(on: any, files: Record<string, string>, up: any[] = [], sessions = SESSIONS, answer: { self: string; gone?: string[]; cards?: string; page?: string; requests?: string; stuck?: string[] } = { self: SELF }) {
  const mail: any[] = []
  const asked: string[] = []
  const written: any[] = []
  const archived: string[] = []
  const closed: string[] = []
  const sent: string[] = []
  const opened: string[] = []
  const toasts: string[] = []
  on('session.repo', () => ({ value: { root: '/p' } }))
  on('fs.read', (_: unknown, e: any) => {
    const found = files[String(e.path).replace('/p/', '')]
    if (found === undefined) throw new Error('ENOENT')
    return { value: found }
  })
  on('store.get', () => ({ value: undefined }))
  on('command.register', () => ({ value: { command: 'lid' } }))
  on('ui.open', (_: unknown, e: any) => {
    opened.push(e.id)
    if (!panes.some(one => one.id === e.id)) panes.push({ id: e.id, isShown: true })
    return { value: { isPlaced: true } }
  })
  const panes: any[] = up
  on('ui.panes', () => ({ value: panes.map(one => ({ title: '', isFocused: false, isPlaced: true, ...one })) }))
  on('session.surfaces', () => ({ value: ['desktop'] }))
  on('store.set', () => ({ value: undefined }))
  on('mcp.call', (_: unknown, e: any) => {
    asked.push(e.tool)
    if (e.tool === 'db_write') written.push(e.args)
    if (e.tool === 'send_message') mail.push(e.args)
    if (e.tool === 'archive_session') {
      if (answer.stuck?.includes(e.args.session_id)) return { value: { isError: true, content: [{ type: 'text', text: 'busy' }] } }
      archived.push(e.args.session_id)
    }
    if (e.tool === 'db_list' && e.args.collection === 'archive') return { value: { isError: false, content: [{ type: 'text', text: answer.requests ?? '' }] } }
    if (e.tool === 'get_session' && answer.gone?.includes(e.args.session_id)) {
      return { value: { isError: true, content: [{ type: 'text', text: 'failed to get session: the requested resource was not found' }] } }
    }
    if (e.tool === 'list_artifacts' && answer.page) {
      const mine = JSON.stringify({ artifacts: e.args.query === answer.page ? [{ slug: 'page-1', rel: 'mine', title: answer.page }] : [] })
      return { value: { isError: false, content: [{ type: 'text', text: mine }] } }
    }
    const answers: Record<string, string> = { db_list: answer.cards ?? '', list_sessions: sessions, get_session: answer.self, list_artifacts: PAGES, db_get: '{"exists":true,"version":7}' }
    return { value: { isError: false, content: [{ type: 'text', text: answers[e.tool] ?? '' }] } }
  })
  on('clock.every', () => ({ value: undefined }))
  on('clock.after', () => ({ value: undefined }))
  on('clock.now', () => ({ value: 1767225600000 }))
  on('ui.close', (_: unknown, e: any) => {
    closed.push(e.id)
    panes.splice(0, panes.length, ...panes.filter(one => one.id !== e.id))
    return { value: undefined }
  })
  on('ui.toast', (_: unknown, e: any) => {
    toasts.push(e.text)
    return { value: undefined }
  })
  on('session.start', (_: unknown, e: any) => ({ cwd: e.cwd }))
  on('turn.complete', (_: unknown, e: any) => ({ text: e.answer }))
  on('prompt.submit', (_: unknown, e: any) => {
    sent.push(e.text)
    return { text: e.text }
  })
  return { archived, mail, asked, written, sent, opened, toasts, closed, panes }
}

const START = { cwd: '/p', surface: 'desktop', isInteractive: true } as const
const TEMPLATE = { '.claude/skills/lead/lead.py': '#', 'CLAUDE.md': '# Название проекта\n' }

for (const surface of SURFACES) {
  test(`a new project: the form sends its fields (${surface})`, async ($, on) => {
    const { sent, opened, toasts } = engine(on, TEMPLATE)
    await $.session.start(START)
    expect(opened[0]).toBe('lead-panel')

    const ui = await $.ui.mount({ ...PANE, surface })
    await ui.input({ key: 'goal', text: '  ' })
    expect(sent.length).toBe(0)
    expect(toasts.length).toBe(1)
    await ui.input({ key: 'goal', text: 'Сделать игру' })
    expect(sent.length).toBe(1)
    expect(sent[0]).toMatch(/--advisor on/)
    expect(sent[0]).toMatch(/Дирижирование включено/)
    expect(sent[0]).toMatch(/^Сделать игру\n/)
    expect(/claude-lead/.test(sent[0] ?? '')).toBe(false)
    expect(await ui.find({ key: 'goal' })).toBe(undefined)
    await ui.unmount()
  })

  test(`a running goal: progress, approval and answer (${surface})`, async ($, on) => {
    const { sent } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(PLAN) })
    await $.session.start(START)
    const ui = await $.ui.mount({ ...PANE, surface })
    expect((await ui.find({ type: 'Text', text: /^1 из 3$/ }))?.text).toBe('1 из 3')
    expect(await ui.find({ type: 'Text', text: /Лишнее/ })).toBe(undefined)

    await ui.input({ key: 'reply-1-3', text: 'Ключа не будет' })
    await ui.press({ key: 'approve-1-2' })
    expect(sent[0]).toMatch(/задаче 1-3: Ключа не будет/)
    expect(sent[1]).toMatch(/reply 1-2 pass --by user/)
    await ui.unmount()
  })
}

test('no template: the pane stays shut and the form installs it', async ($, on) => {
  const { sent, opened } = engine(on, {})
  await $.session.start(START)
  expect(opened).toEqual([])
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.input({ key: 'goal', text: 'Сделать игру' })
  expect(sent[0]).toMatch(/DmitriiLozzz\/claude-lead/)
  await ui.unmount()
})

test('a broken plan file falls back to the form', async ($, on) => {
  engine(on, { ...TEMPLATE, 'docs/plan/plan.json': '{ half' })
  await $.session.start(START)
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await ui.find({ key: 'goal' })) !== undefined).toBe(true)
  await ui.unmount()
})

const BAND = { plugin: 'lead-panel', component: 'AbovePrompt', surface: 'desktop', props: { hasSurvey: false } } as any

test('the band button stays, whatever covers the panel', async ($, on) => {
  const { opened, closed } = engine(on, {})
  await $.session.start(START)
  const band: any = await $.ui.mount(BAND)
  expect((await band.find({ key: 'open' }))?.props.label).toBe('Вести проект через лида')
  await band.press({ key: 'open' })
  expect((await band.find({ key: 'open' }))?.props.label).toBe('Открыть панель лида')
  expect(await band.find({ key: 'hide' })).toBe(undefined)

  // The app reports its own tab over the panel as no change, so a press seats the panel anew.
  await band.press({ key: 'open' })
  expect(opened).toEqual(['lead-panel', 'lead-panel'])
  expect(closed).toEqual(['lead-panel'])

  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'remove' })
  expect((await band.find({ key: 'open' }))?.props.label).toBe('Вести проект через лида')
  await ui.unmount()
  await band.unmount()
})

test('a running goal opens one tab and clears the old card', async ($, on) => {
  const { opened, closed } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(PLAN) }, [{ id: 'lead-card', isShown: true }])
  await $.session.start(START)
  expect(opened).toEqual(['lead-panel'])
  expect(closed).toEqual(['lead-card'])
})

for (const surface of SURFACES) {
  test(`sessions stand in groups, children under their parent (${surface})`, async ($, on) => {
    const { sent } = engine(on, {})
    await $.session.start(START)
    const ui: any = await $.ui.mount({ ...PANE, surface })
    await ui.press({ key: 'refresh' })
    let drawn = JSON.stringify(await ui.drawn())
    expect(drawn).toMatch(/claude\.ai\/code\/session_B/)
    expect(drawn).toMatch(/Нужен ключ/)
    expect(drawn).toMatch(/Без направления/)
    for (const title of ['Разговор', 'Петля 1', 'Петля 2']) expect(drawn.includes(title)).toBe(true)
    for (const title of ['Старое', 'Подделка']) expect(drawn.includes(title)).toBe(false)

    await ui.press({ key: 'fold-session_A' })
    drawn = JSON.stringify(await ui.drawn())
    expect(drawn.includes('session_B')).toBe(false)
    expect(drawn.includes('session_A')).toBe(true)
    await ui.press({ key: 'fold-session_A' })
    expect(JSON.stringify(await ui.drawn())).toMatch(/session_B/)

    await ui.input({ key: 'reply-spawn', text: 'Сделай звук' })
    expect(sent[0]).toMatch(/^Запусти отдельную сессию: Сделай звук\n[^]*create_session/)
    await ui.unmount()
  })
}

test('a chat that started no sessions is told so, not a failure', async ($, on) => {
  engine(on, TEMPLATE, [], '<other-session>\n{"ccr":{}}\n</other-session>')
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  expect(JSON.stringify(await ui.drawn())).toMatch(/Открытых сессий у этого диалога нет/)
  await ui.unmount()
})

test('an unreadable session list leaves a note', async ($, on) => {
  engine(on, {}, [], 'Error: denied')
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  expect(JSON.stringify(await ui.drawn())).toMatch(/Список сессий не получен/)
  expect(await ui.find({ key: 'reply-spawn' })).toBe(undefined)
  await ui.unmount()
})

test('a finished stage is folded and opens by a press', async ($, on) => {
  const done = { title: 'Дизайн', tasks: [{ id: '0-1', title: 'Эскиз', state: 'merged' }] }
  const plan = { ...PLAN, stages: [done, ...PLAN.stages] }
  engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(plan) })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  let drawn = JSON.stringify(await ui.drawn())
  expect(drawn.includes('Эскиз')).toBe(false)
  expect(drawn).toMatch(/Воркер 1-2 · сейчас ход: вы/)
  await ui.press({ key: 'fold-stage:0:Дизайн' })
  drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toMatch(/Эскиз/)
  await ui.unmount()
})

/** How many boxes stand around the text that holds these words. */
function depth(tree: any, words: string, at = 0): number {
  if (typeof tree === 'string') return tree.includes(words) ? at : -1
  if (typeof tree !== 'object' || tree === null) return -1
  const next = tree.type === 'Box' ? at + 1 : at
  return Math.max(-1, ...Object.values(tree).map(one => depth(one, words, next)))
}

test('trees stay shallow: the desktop app leaves deeper rows blank', async ($, on) => {
  engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(PLAN) })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  const drawn = await ui.drawn()
  for (const words of ['Лейка', 'Полив']) {
    expect(depth(drawn, words) > 0).toBe(true)
    expect(depth(drawn, words) <= 6).toBe(true)
  }
  await ui.unmount()
})

test('a task whose worker has its own chat links to it', async ($, on) => {
  const task = { id: '1-1', title: 'Полив', state: 'review', branch: 'task/ab12-1-1', area: 'Код', level: 'simple', session: 'session_W', reviewers: [{ session: 'session_R' }, { session: 'session_R2' }, { session: 'x/../evil' }] }
  const done = { id: '1-3', title: 'Лейка', state: 'merged', session: 'session_Old', judges: ['session_J'] }
  const forged = { id: '1-2', title: 'Чужое', state: 'work', session: 'x/../evil' }
  const plan = { ...PLAN, conductor: true, stages: [{ title: 'Основа', tasks: [task, forged, done] }], final_session: 'session_G' }
  const { asked, sent } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(plan) })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  const drawn = JSON.stringify(await ui.drawn())
  // Under review the reviewer answers; for a finished task, the one who accepted it.
  for (const id of ['session_R', 'session_R2', 'session_J', 'session_G']) expect(drawn.includes(`claude.ai/code/${id}`)).toBe(true)
  for (const id of ['session_W', 'session_Old']) expect(drawn.includes(`code/${id}`)).toBe(false)
  expect(await ui.find({ key: 'account-1-2' })).toBe(undefined)
  await ui.press({ key: 'account-1-1' })
  expect(asked.filter(one => one === 'send_message').length).toBe(2)
  expect(drawn).toMatch(/Код, простая/)
  expect(sent.length).toBe(0)
  expect(drawn.includes('evil')).toBe(false)
  await ui.unmount()
})

test('who needs the person is shown with a link, not a field', async ($, on) => {
  const task = { id: '1-1', title: 'Полив', state: 'work', session: 'session_W', need: true }
  const plan = { ...PLAN, stages: [{ title: 'Основа', tasks: [task] }], tech: { state: 'work', session: 'session_T', need: true } }
  engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(plan) })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toMatch(/Технический отдел/)
  expect(drawn).toMatch(/code\/session_T/)
  expect(drawn).toMatch(/Ждут вас: 2/)
  expect(drawn).toMatch(/ждёт вас в своём чате/)
  expect(await ui.find({ key: 'reply-1-1' })).toBe(undefined)
  await ui.unmount()
})

test('the lead chat tells the page how it stands; a worker with the same plan does not', async ($, on) => {
  const files = (lead: string) => ({ ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify({ ...PLAN, lead }) })
  const plan = files('session_A')
  const { written, asked } = engine(on, plan)
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  expect(written.length).toBe(1)
  const [op] = written[0].ops
  expect(written[0].slug).toBe('page-1')
  expect(op.path).toBe('chats/session_A')
  expect(op.ifVersion).toBe(7)
  expect(op.data.ask).toBe('Какой стиль?')
  expect(op.data.repo).toBe('garden')
  expect(op.data.stages[0].tasks.length).toBe(3)
  expect(op.data.updated).toBe('2026-01-01T00:00:00.000Z')

  await ui.press({ key: 'refresh' })
  expect(written.length).toBe(1)
  plan['docs/plan/plan.json'] = files('session_Other')['docs/plan/plan.json']
  await ui.press({ key: 'refresh' })
  expect(written.length).toBe(1)
  expect(asked.includes('resolve_project_session')).toBe(false)
  expect(/Проекты Claude/.test(JSON.stringify(await ui.drawn()))).toBe(false)
  await ui.unmount()
})

test('the adviser: added by a button, which then becomes a link to its chat', async ($, on) => {
  const files: Record<string, string> = { ...TEMPLATE }
  const set = (advisor?: object) => {
    files['docs/plan/plan.json'] = JSON.stringify({ ...PLAN, lead: 'session_A', advisor })
  }
  set({ state: 'off', session: 'session_Old' })
  const { sent, written } = engine(on, files)
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  expect(JSON.stringify(await ui.drawn()).includes('session_Old')).toBe(false)
  await ui.press({ key: 'advisor' })
  expect(sent[0]).toMatch(/lead\.py advisor add/)
  await $.turn.complete({ answer: 'Готово' } as any)

  set({ state: 'work', session: 'session_Adv', first: true })
  await ui.press({ key: 'refresh' })
  let drawn = JSON.stringify(await ui.drawn())
  expect(await ui.find({ key: 'advisor' })).toBe(undefined)
  expect(drawn).toMatch(/code\/session_Adv/)
  expect(drawn).toMatch(/Ждут вас: 3/)
  expect(written.at(-1).ops[0].data.advisor).toEqual({ state: 'work', session: 'session_Adv', need: true })

  set({ state: 'ready', session: 'session_Adv', first: true })
  await ui.press({ key: 'refresh' })
  drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toMatch(/Ждут вас: 2/)
  expect(drawn).toMatch(/Поручить лиду напрямую/)
  await ui.unmount()
})

test('a new goal can start without the adviser', async ($, on) => {
  const { sent } = engine(on, TEMPLATE)
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  await ui.select({ key: 'advisor', value: 'off' })
  await ui.input({ key: 'goal', text: 'Сделать игру' })
  expect(sent[0]).toMatch(/--advisor off/)
  await ui.unmount()
})

for (const surface of SURFACES) {
  test(`a message from the panel shows the person's words and unfolds the whole (${surface})`, async ($, on) => {
    const { sent } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(PLAN) })
    on('ui.render', { component: 'UserMessage' }, (engine: any, e: any) => {
      const { Text } = engine.ui.resolve(e)
      return <Text>{e.props.text}</Text>
    })
    await $.session.start(START)
    const ui: any = await $.ui.mount({ ...PANE, surface })
    await ui.input({ key: 'reply-ask', text: 'Пришли видео' })
    await ui.unmount()
    const text = sent[0] ?? ''
    expect(text).toMatch(/^Пришли видео\n[^]*lead\.py/)

    const row = (origin: object, words = text) =>
      ({ plugin: 'lead-panel', component: 'UserMessage', requestId: 'row-1', surface, props: { text: words, origin, isExpanded: false } }) as any
    const mine: any = await $.ui.mount(row({ kind: 'plugin', name: 'lead-panel', asUser: true }))
    let drawn = JSON.stringify(await mine.drawn())
    expect(drawn).toMatch(/Пришли видео/)
    expect(drawn.includes('lead.py')).toBe(false)
    await mine.press({ key: 'message-full' })
    drawn = JSON.stringify(await mine.drawn())
    expect(drawn).toMatch(/lead\.py/)
    await mine.press({ key: 'message-full' })
    expect(JSON.stringify(await mine.drawn()).includes('lead.py')).toBe(false)
    await mine.unmount()

    // Another's message stays whole, whatever it says.
    const other: any = await $.ui.mount(row({ kind: 'plugin', name: 'other' }))
    expect(JSON.stringify(await other.drawn())).toMatch(/lead\.py/)
    expect(await other.find({ key: 'message-full' })).toBe(undefined)
    await other.unmount()
  })
}

test('a pause is seen, a dropped stage is not', async ($, on) => {
  const plan = { ...PLAN, lead: 'session_A', paused: 'Ждём решения', stages: [{ title: 'Основа', tasks: [{ id: '1-1', title: 'Грядка', state: 'merged' }] }, { title: 'Лишний', tasks: [], dropped: true }] }
  const { sent, written } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(plan) })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toMatch(/На паузе/)
  expect(drawn).toMatch(/Пауза: Ждём решения/)
  expect(drawn.includes('Лишний')).toBe(false)
  expect(written.at(-1).ops[0].data.paused).toBe('Ждём решения')
  await ui.press({ key: 'resume' })
  expect(sent[0]).toMatch(/lead\.py resume/)
  await ui.unmount()
})

test('the lead is swapped after a second press; the old chat then points to the new one', async ($, on) => {
  const files: Record<string, string> = { ...TEMPLATE }
  const set = (more: object) => {
    files['docs/plan/plan.json'] = JSON.stringify({ ...PLAN, lead: 'session_A', ...more })
  }
  set({})
  const { sent, written } = engine(on, files)
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  expect(JSON.stringify(await ui.drawn())).toMatch(/заполнен на 63%, пора сменить/)
  await ui.press({ key: 'swap' })
  await ui.press({ key: 'swap-no' })
  expect(sent.length).toBe(0)
  await ui.press({ key: 'swap' })
  await ui.press({ key: 'swap-yes' })
  expect(sent[0]).toMatch(/^Передай цель новому лиду\n[^]*lead\.py handover/)

  set({ handover: { note: 'x', to: 'session_New' } })
  await ui.press({ key: 'refresh' })
  expect(JSON.stringify(await ui.drawn())).toMatch(/code\/session_New/)
  expect(await ui.find({ key: 'reply-ask' })).toBe(undefined)
  expect(written.at(-1).ops[0]).toEqual({ op: 'delete', path: 'chats/session_A', ifVersion: 7 })
  await ui.unmount()
})

test('a worker chat: words go to the lead, decisions only through its link', async ($, on) => {
  const { sent, mail, toasts } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify({ ...PLAN, lead: 'session_Other' }) })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  for (const key of ['swap', 'resume', 'report', 'approve-1-2', 'reply-1-3', 'reply-ask', 'reply-spawn']) expect(await ui.find({ key })).toBe(undefined)
  expect(JSON.stringify(await ui.drawn())).toMatch(/code\/session_Other/)

  await ui.input({ key: 'reply-lead', text: 'Сделай видос' })
  expect(sent).toEqual([])
  expect(mail.map((one: any) => one.session_id)).toEqual(['session_Other'])
  expect(mail[0].message).toMatch(/Сделай видос/)
  expect(toasts.length).toBe(1)
  expect(JSON.stringify(await ui.drawn())).toMatch(/Отправлено лиду: Сделай видос/)
  await ui.unmount()
})

test('a closed goal: its worker writes to the lead, a new chat gets the form', async ($, on) => {
  const files = { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify({ ...PLAN, finished: 'Готово', lead: 'session_Other' }) }
  const answers = { self: SELF.replace('"title":"Сад"', '"title":"Сад","parent_session_id":"session_Other"') }
  engine(on, files, [], SESSIONS, answers)
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  expect(await ui.find({ key: 'goal' })).toBe(undefined)
  expect((await ui.find({ key: 'reply-lead' })) !== undefined).toBe(true)
  answers.self = SELF
  await ui.press({ key: 'refresh' })
  expect((await ui.find({ key: 'goal' })) !== undefined).toBe(true)
  await ui.unmount()
})

test('deleted chats: their cards leave the page, their links leave the panel', async ($, on) => {
  const task = { id: '1-1', title: 'Грядка', state: 'work', session: 'session_GoneWorker' }
  const plan = { ...PLAN, lead: 'session_A', stages: [{ title: 'Основа', tasks: [task] }] }
  const cards = '{"notice":"x","count":2}\n<untrusted-document-1>\n{"data":{"name":"a}"},"id":"session_GoneLead","version":3}\n{"data":{},"id":"session_Alive","version":5}\n</untrusted-document-1>'
  const { written } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(plan) }, [], SESSIONS, { self: SELF, cards, gone: ['session_GoneLead', 'session_GoneWorker'] })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toMatch(/Грядка/)
  expect(/session_GoneWorker/.test(drawn)).toBe(false)
  const ops = written.flatMap((one: any) => one.ops)
  expect(ops.find((op: any) => op.op === 'set').data.stages[0].tasks[0].session).toBe('')
  const removed = ops.filter((op: any) => op.op === 'delete')
  expect(removed.every((op: any) => op.path === 'chats/session_GoneLead' && op.ifVersion === 3)).toBe(true)
  expect(removed.length > 0).toBe(true)
  await ui.unmount()
})

test('a worker whose lead was deleted offers no dead link', async ($, on) => {
  const self = SELF.replace('"title":"Сад"', '"title":"Сад","parent_session_id":"session_Other"')
  engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify({ ...PLAN, lead: 'session_Other' }) }, [], SESSIONS, { self, gone: ['session_Other'] })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toMatch(/Чат лида удалён/)
  expect(/code\/session_Other/.test(drawn)).toBe(false)
  for (const key of ['reply-lead', 'resume', 'reply-ask', 'reply-spawn']) expect(await ui.find({ key })).toBe(undefined)
  await ui.unmount()
})

test('a chat without the template cleans the page too: the last lead chat may be the deleted one', async ($, on) => {
  const cards = '{"data":{},"id":"session_GoneLead","version":3}\n{"data":{},"id":"session_Alive","version":5}'
  const { written } = engine(on, {}, [], SESSIONS, { self: SELF, cards, gone: ['session_GoneLead'] })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  const ops = written.flatMap((one: any) => one.ops)
  expect(ops.length > 0).toBe(true)
  expect(ops.every((op: any) => op.op === 'delete' && op.path === 'chats/session_GoneLead')).toBe(true)
  await ui.unmount()
})

test('without the conductor the person checks the results they took and the goal, with it nobody asks', async ($, on) => {
  const task = { id: '1-1', title: 'Грядка', state: 'review', session: 'session_W', choice: { ai: 'no' } }
  const plan = (state: string, conductor = false) => ({ ...PLAN, conductor, lead: 'session_A', stages: [{ title: 'Основа', tasks: [{ ...task, state }] }] })
  const files: Record<string, string> = { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(plan('review')) }
  const { sent } = engine(on, files)
  await $.session.start(START)
  const show = async (next: unknown) => {
    files['docs/plan/plan.json'] = JSON.stringify(next)
    const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
    await ui.press({ key: 'refresh' })
    return ui
  }
  let ui = await show(plan('review'))
  expect(JSON.stringify(await ui.drawn())).toMatch(/Открыть результат/)
  await ui.input({ key: 'reply-1-1', text: 'Криво' })
  await ui.press({ key: 'accept-1-1' })
  expect(sent[0]).toMatch(/reply 1-1 fail --by user/)
  expect(sent[1]).toMatch(/reply 1-1 pass --by user/)
  await ui.unmount()

  ui = await show(plan('merged'))
  await ui.press({ key: 'accept-goal' })
  expect(sent[2]).toMatch(/reply goal pass --by user/)
  await ui.unmount()

  for (const state of ['review', 'merged']) {
    const next = plan(state, true)
    next.stages[0]!.tasks[0]!.choice.ai = 'yes'
    ui = await show(next)
    for (const key of ['accept-1-1', 'accept-goal']) expect(await ui.find({ key })).toBe(undefined)
    await ui.unmount()
  }
})

test('the check of a result is set from the first sight of a task to the start of that check, and costs no message', async ($, on) => {
  const plan = (task: object, conductor = false, lead = 'session_A') => ({ ...PLAN, conductor, lead, stages: [{ title: 'Основа', tasks: [{ id: '1-1', title: 'Грядка', ...task }] }] })
  const files: Record<string, string> = { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(plan({ state: 'work' })) }
  const { sent, toasts } = engine(on, files)
  const ran: string[][] = []
  let answer = { exitCode: 0, stdout: '1-1: результат проверит сам пользователь', stderr: '' }
  on('process.run', (_: unknown, e: any) => {
    ran.push([...e.argv])
    return { value: { ...answer, isStdoutTruncated: false, isStderrTruncated: false } }
  })
  await $.session.start(START)
  const show = async (next: unknown) => {
    files['docs/plan/plan.json'] = JSON.stringify(next)
    const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
    await ui.press({ key: 'refresh' })
    return ui
  }
  let ui = await show(plan({ state: 'work' }))
  expect(JSON.stringify(await ui.drawn())).toMatch(/быстрая, дешёвая модель/)
  await ui.press({ key: 'tune-1-1' })
  await ui.select({ key: 'ai-1-1', value: 'no' })
  expect(ran[0]).toEqual(['python3', '.claude/skills/lead/lead.py', 'verify', '1-1', '--ai', 'no', '--by', 'user'])
  expect(sent.length).toBe(0)
  await ui.unmount()

  ui = await show(plan({ state: 'planning', check: { depth: 'quick' }, choice: { model: 'cheap' } }, true))
  expect(JSON.stringify(await ui.drawn())).toMatch(/быстрая, дешёвая модель/)
  await ui.select({ key: 'depth-1-1', value: 'careful' })
  await ui.select({ key: 'model-1-1', value: 'strong' })
  expect(ran.slice(1).map(one => one.slice(4, 6))).toEqual([['--depth', 'careful'], ['--model', 'strong']])
  answer = { exitCode: 1, stdout: '', stderr: 'ОТКАЗ: автоматическая проверка уже началась' }
  await ui.select({ key: 'model-1-1', value: 'strong' })
  expect(toasts.at(-1)).toMatch(/Не получилось: автоматическая проверка уже началась/)
  answer = { exitCode: 2, stdout: '', stderr: "invalid choice: 'verify'" }
  await ui.select({ key: 'model-1-1', value: 'strong' })
  expect(toasts.at(-1)).toMatch(/Шаблон в проекте старый/)
  expect(sent.length).toBe(0)
  await ui.unmount()

  // The result already waits: the lead has to act, so it hears of it.
  const before = ran.length
  ui = await show(plan({ state: 'review', choice: { ai: 'no' } }))
  expect(await ui.find({ key: 'depth-1-1' })).toBe(undefined)
  await ui.select({ key: 'ai-1-1', value: 'yes' })
  expect(ran.length).toBe(before)
  expect(sent[0]).toMatch(/lead.py verify 1-1 --ai yes --by user/)
  await ui.unmount()

  ui = await show(plan({ state: 'waiting' }, true))
  expect(JSON.stringify(await ui.drawn())).toMatch(/внимательная, дорогая модель/)
  await ui.unmount()

  const shut = [plan({ state: 'review', checking: true }), plan({ state: 'review', reviewers: [{ session: 'session_R' }] }), plan({ state: 'merged' }), plan({ state: 'work' }, false, 'session_Other')]
  for (const one of shut) {
    ui = await show(one)
    expect(await ui.find({ key: 'tune-1-1' })).toBe(undefined)
    await ui.unmount()
  }
})

for (const page of ['Дирижёр', 'Новый чат с лидом']) {
  test(`the page is found by its title: ${page}`, async ($, on) => {
    const { written } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify({ ...PLAN, lead: 'session_A' }) }, [], SESSIONS, { self: SELF, page })
    await $.session.start(START)
    const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
    await ui.press({ key: 'refresh' })
    expect(written.at(-1)?.slug).toBe('page-1')
    await ui.unmount()
  })
}

const TEAM = {
  ...PLAN,
  lead: 'session_A',
  leads: ['session_Old'],
  opened: ['session_Left'],
  tech: { state: 'ready', session: 'session_Tech' },
  stages: [{ title: 'Основа', tasks: [{ id: '1-1', title: 'Грядка', state: 'merged', session: 'session_W', judges: ['session_J'] }] }],
}

test('the project goes to the archive after a second press: the whole team, then its card, the lead last', async ($, on) => {
  const answers: any = { self: SELF, stuck: ['session_W'] }
  const { archived, written, sent } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(TEAM) }, [], SESSIONS, answers)
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  await ui.press({ key: 'archive' })
  expect(JSON.stringify(await ui.drawn())).toMatch(/Сейчас работают: 1/)
  await ui.press({ key: 'archive-no' })
  expect(archived).toEqual([])

  // One chat would not go: the lead stays, so the button is still there to press again.
  await ui.press({ key: 'archive' })
  await ui.press({ key: 'archive-yes' })
  expect(archived.includes('session_A')).toBe(false)
  expect(written.flatMap((one: any) => one.ops).some((op: any) => op.op === 'delete')).toBe(false)

  answers.stuck = []
  archived.length = 0
  await ui.press({ key: 'archive' })
  await ui.press({ key: 'archive-yes' })
  expect(archived.at(-1)).toBe('session_A')
  expect(archived.filter((id: string) => id === 'session_A').length).toBe(1)
  for (const id of ['session_Old', 'session_Left', 'session_Tech', 'session_W', 'session_J', 'session_B']) expect(archived.includes(id)).toBe(true)
  expect(archived.includes('session_F')).toBe(false)
  expect(written.at(-2).ops[0]).toEqual({ op: 'delete', path: 'chats/session_A', ifVersion: 7 })
  expect(sent).toEqual([])
  await ui.unmount()
})

test('only the lead chat offers the archive', async ($, on) => {
  engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify({ ...TEAM, lead: 'session_Other' }) })
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  expect(await ui.find({ key: 'archive' })).toBe(undefined)
  await ui.unmount()
})

test('a request left on the page is done by any panel, and stays there when a chat would not go', async ($, on) => {
  const requests = '{"data":{"chats":["session_W","session_L","bad"]},"id":"session_L","version":2}'
  const answers: any = { self: SELF, requests, stuck: ['session_W'] }
  const { archived, written } = engine(on, {}, [], SESSIONS, answers)
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'refresh' })
  expect(written).toEqual([])
  answers.stuck = []
  archived.length = 0
  await ui.press({ key: 'refresh' })
  expect([...archived].sort()).toEqual(['session_L', 'session_W'])
  expect(written.flatMap((one: any) => one.ops).map((op: any) => op.path)).toEqual(['chats/session_L', 'archive/session_L'])
  await ui.unmount()
})
