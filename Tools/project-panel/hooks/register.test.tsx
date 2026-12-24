import { expect, test } from 'claude-code/testing'

const PANE = {
  plugin: 'project-panel',
  component: 'Pane',
  requestId: 'project-panel',
  props: { title: 'Пульт', isFocused: false, bodyColumns: 40, placement: 'dock', scroll: { offset: 0, bodyRows: 20 }, view: {} },
} as const

test('a button sends its request, on every surface', async ($, on) => {
  const sent: string[] = []
  on('ui.toast', () => ({ value: undefined }))
  on('prompt.submit', (_, e) => {
    sent.push(e.text)
    return { text: e.text }
  })
  for (const surface of ['terminal', 'desktop', 'vscode', 'mobile'] as const) {
    const ui = await $.ui.mount({ ...PANE, surface })
    const scene = await ui.find({ type: 'Svg' })
    expect(scene !== undefined).toBe(surface !== 'terminal')
    await ui.press({ key: 'Хватит следить' })
    await ui.unmount()
  }
  expect(sent.length).toBe(4)
  expect(sent[0]).toMatch(/отпишись/)
})
