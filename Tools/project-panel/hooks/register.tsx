import type { Register } from 'claude-code'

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
    const { Box, Text, Button } = $.ui.resolve(e)

    return (
      <Box flexDirection="column" gap={1}>
        {GROUPS.map(group => (
          <Box flexDirection="column" gap={1}>
            <Text bold>{group.title}</Text>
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
    )
  })
}
