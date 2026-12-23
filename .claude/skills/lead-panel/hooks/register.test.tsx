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
function engine(on: any, files: Record<string, string>) {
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
    return { value: { isPlaced: true } }
  })
  on('ui.panes', () => ({ value: [] }))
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
  return { sent, opened, toasts }
}

const START = { cwd: '/p', surface: 'desktop', isInteractive: true } as const
const TEMPLATE = { '.claude/skills/lead/lead.py': '#', 'CLAUDE.md': '# Название проекта\n' }

for (const surface of SURFACES) {
  test(`a new project: the form sends its fields (${surface})`, async ($, on) => {
    const { sent, opened, toasts } = engine(on, TEMPLATE)
    await $.session.start(START)
    expect(opened).toEqual(['lead-panel'])

    const ui = await $.ui.mount({ ...PANE, surface })
    await ui.press({ key: 'start' })
    expect(sent.length).toBe(0)
    expect(toasts.length).toBe(1)

    await ui.input({ key: 'name', text: 'Сад' })
    await ui.input({ key: 'goal', text: 'Сделать игру' })
    await ui.press({ key: 'start' })
    expect(sent.length).toBe(1)
    expect(sent[0]).toMatch(/название: Сад/)
    expect(sent[0]).toMatch(/Дирижирование включено/)
    expect(sent[0]).toMatch(/Цель:\nСделать игру/)
    expect(/claude-lead/.test(sent[0] ?? '')).toBe(false)
    expect(await ui.find({ key: 'start' })).toBe(undefined)
    await ui.unmount()
  })

  test(`a running goal: progress, approval and answer (${surface})`, async ($, on) => {
    const { sent, toasts } = engine(on, { ...TEMPLATE, 'docs/plan/plan.json': JSON.stringify(PLAN) })
    await $.session.start(START)
    const ui = await $.ui.mount({ ...PANE, surface })
    expect((await ui.find({ type: 'Text', text: /^1 из 3$/ }))?.text).toBe('1 из 3')
    expect(await ui.find({ type: 'Text', text: /Лишнее/ })).toBe(undefined)

    await ui.press({ key: 'answer-1-3' })
    expect(sent.length).toBe(0)
    expect(toasts.length).toBe(1)
    await ui.input({ key: 'reply-1-3', text: 'Ключа не будет' })
    await ui.press({ key: 'answer-1-3' })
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
  await ui.press({ key: 'start' })
  expect(sent[0]).toMatch(/DmitriiLozzz\/claude-lead/)
  await ui.unmount()
})

test('a broken plan file falls back to the form', async ($, on) => {
  engine(on, { ...TEMPLATE, 'docs/plan/plan.json': '{ half' })
  await $.session.start(START)
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await ui.find({ key: 'start' })) !== undefined).toBe(true)
  await ui.unmount()
})

test('the band row leaves once the pane is open', async ($, on) => {
  engine(on, {})
  await $.session.start(START)
  const props = { hasSurvey: false } as any
  const band = await $.ui.mount({ plugin: 'lead-panel', component: 'AbovePrompt', surface: 'desktop', props } as any)
  await (band as any).press({ key: 'open' })
  expect(await band.find({ key: 'open' })).toBe(undefined)
  await band.unmount()
})
