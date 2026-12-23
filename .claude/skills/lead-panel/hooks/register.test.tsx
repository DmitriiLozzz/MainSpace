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

/** Stands for the engine: a repository with these files, and every prompt sent. */
function engine(on: any, files: Record<string, string>, up: any[] = []) {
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
  return { sent, opened, toasts, closed, panes }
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

test('the band row shows only while the panel is off screen', async ($, on) => {
  const { panes, closed } = engine(on, {})
  await $.session.start(START)
  const band: any = await $.ui.mount(BAND)
  await band.press({ key: 'open' })
  expect(await band.find({ key: 'open' })).toBe(undefined)

  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'remove' })
  expect(closed).toEqual(['lead-panel'])
  expect((await band.find({ key: 'open' })) !== undefined).toBe(true)
  expect(panes.length).toBe(0)
  await ui.unmount()
  await band.unmount()
})

test('a panel behind another tab is brought back by the band', async ($, on) => {
  const { opened, closed } = engine(on, {}, [{ id: 'lead-panel', isShown: false }])
  await $.session.start(START)
  const band: any = await $.ui.mount(BAND)
  await band.press({ key: 'open' })
  expect(closed).toEqual(['lead-panel'])
  expect(opened).toEqual(['lead-panel'])
  expect(await band.find({ key: 'open' })).toBe(undefined)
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

