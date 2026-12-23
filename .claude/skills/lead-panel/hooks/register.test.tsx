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

const PROJECTS = JSON.stringify({ note: '', projects: [{ project_id: 'chan_01Ab', project_name: 'Сад' }, { project_id: 'x"><', project_name: 'Чужой' }] })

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
function engine(on: any, files: Record<string, string>, up: any[] = [], projects = PROJECTS, sessions = SESSIONS) {
  const asked: string[] = []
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
    return { value: { isError: false, content: [{ type: 'text', text: e.tool === 'list_sessions' ? sessions : projects }] } }
  })
  on('clock.every', () => ({ value: undefined }))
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
  on('turn.complete', () => ({}))
  on('prompt.submit', (_: unknown, e: any) => {
    sent.push(e.text)
    return { text: e.text }
  })
  return { asked, sent, opened, toasts, closed, panes }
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
    expect(sent[0]).toMatch(/Заполни в CLAUDE.md/)
    expect(sent[0]).toMatch(/Дирижирование включено/)
    expect(sent[0]).toMatch(/Цель:\nСделать игру/)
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
    expect(sent[1]).toMatch(/verdict 1-2 plan pass --by user/)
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

test('a running goal puts up the small card', async ($, on) => {
  const { opened } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(PLAN) })
  await $.session.start(START)
  expect(opened.includes('lead-card')).toBe(true)
  const ui: any = await $.ui.mount({
    ...PANE, requestId: 'lead-card', surface: 'desktop', props: { ...PANE.props, placement: 'widget' } } as any)
  expect((await ui.find({ type: 'Text', text: /Ждут вас/ }))?.text).toBe('Ждут вас: 2')
  await ui.unmount()
})


test('the panel lists the Claude Projects with their codes', async ($, on) => {
  engine(on, {})
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'projects' })
  const drawn = JSON.stringify(await ui.drawn())
  expect(drawn).toMatch(/claude\.ai\/code\/project\/chan_01Ab/)
  expect(drawn).toMatch(/Сад/)
  expect(drawn.includes('Чужой')).toBe(false)
  await ui.unmount()
})

for (const surface of SURFACES) {
  test(`sessions stand in groups, children under their parent (${surface})`, async ($, on) => {
    const { sent } = engine(on, {})
    await $.session.start(START)
    const ui: any = await $.ui.mount({ ...PANE, surface })
    await ui.press({ key: 'projects' })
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
    expect(sent[0]).toMatch(/create_session\): Сделай звук/)
    await ui.unmount()
  })
}

test('an unreadable session list leaves a note', async ($, on) => {
  engine(on, {}, [], PROJECTS, 'Error: denied')
  await $.session.start(START)
  const ui: any = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'projects' })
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
  await ui.press({ key: 'projects' })
  const drawn = await ui.drawn()
  for (const words of ['Лейка', 'Полив']) {
    expect(depth(drawn, words) > 0).toBe(true)
    expect(depth(drawn, words) <= 7).toBe(true)
  }
  await ui.unmount()
})

test('a task whose worker has its own chat links to it', async ($, on) => {
  const task = { id: '1-1', title: 'Полив', state: 'review', branch: 'task/ab12-1-1', area: 'Код', level: 'simple', session: 'session_W', reviewers: [{ session: 'session_R' }, { session: 'session_R2' }, { session: 'x/../evil' }] }
  const done = { id: '1-3', title: 'Лейка', state: 'merged', session: 'session_Old', judges: ['session_J'] }
  const forged = { id: '1-2', title: 'Чужое', state: 'work', session: 'x/../evil' }
  const plan = { ...PLAN, stages: [{ title: 'Основа', tasks: [task, forged, done] }], final_session: 'session_G' }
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
