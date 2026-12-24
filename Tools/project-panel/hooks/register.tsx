import type { Register } from 'claude-code'

import { MEADOW } from './meadow'

const PANE = { id: 'project-panel', title: 'Пульт' }

const GROUPS = [
  {
    title: 'Pull request',
    actions: [
      { label: 'Статус PR', text: 'Проверь состояние pull request текущей ветки и коротко расскажи: конфликты, комментарии, проверки, что нужно от меня.' },
      { label: 'Следить за PR', text: 'Следи за pull request текущей ветки и исправляй замечания.' },
      { label: 'Хватит следить', text: 'Хватит следить за pull request: отпишись и отмени запланированные проверки.' },
    ],
  },
  {
    title: 'Разработка',
    actions: [
      { label: 'Новая механика', text: 'Хочу добавить новую механику. Предложи варианты, подходящие проекту сейчас, и дай выбрать кнопками.' },
      { label: 'Проверить код', text: 'Проверь код проекта агентом ue-reviewer и покажи находки. Ничего не меняй без моего согласия.' },
      { label: 'Разобрать ошибку', text: 'Помоги разобрать ошибку Unreal. Скажи, какой лог прислать и где его найти.' },
    ],
  },
  {
    title: 'Общее',
    actions: [
      { label: 'Что дальше?', text: 'Посмотри на состояние проекта и предложи следующий шаг. Варианты дай кнопками.' },
    ],
  },
]

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'pult', description: 'Открыть панель с кнопками проекта' })
    void $.ui.open(PANE)

    return next(e)
  })

  on('command.run', { command: 'pult' }, async $ => {
    await $.ui.open(PANE)

    return { text: 'Панель «Пульт» открыта.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE.id }, ($, e) => {
    // The terminal has no Svg: there the panel keeps its plain look.
    const { Box, Text, Button } = $.ui.resolve(e)
    const hasScene = e.surface !== 'terminal'
    let scene = null
    if (e.surface !== 'terminal') {
      const { Svg } = $.ui.resolve(e)
      scene = (
        <Box position="absolute" top={0} left={0} right={0}>
          <Svg source={MEADOW} alt="Вечерний луг с цветами" />
        </Box>
      )
    }

    return (
      <Box flexDirection="column" position="relative" minHeight={hasScene ? 40 : undefined}>
        {scene}
        <Box flexDirection="column" gap={1} padding={1}>
          {GROUPS.map(group => (
            <Box flexDirection="column" gap={1}>
              <Text bold color={hasScene ? '#fff6d8' : undefined}>{group.title}</Text>
              <Box flexDirection="row" flexWrap="wrap" gap={1}>
                {group.actions.map(action => (
                  <Button
                    key={action.label}
                    label={action.label}
                    onPress={() => {
                      $.ui.toast(`Отправлено: ${action.label}`)
                      void $.prompt.submit({
                        text: action.text,
                        asUser: true,
                        consent: `Нажата кнопка «${action.label}»`,
                      })
                    }}
                  />
                ))}
              </Box>
            </Box>
          ))}
        </Box>
      </Box>
    )
  })
}
