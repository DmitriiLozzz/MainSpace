// CRab's palette and mark.
export const INK = '#0B0B0C'
export const CARD = '#19191C'
export const RAISED = '#222226'
export const LINE = '#2A2A2F'
export const TEXT = '#EDEDEF'
export const SUB = '#A1A1A8'
export const DIM = '#8A8A93'
export const LIME = '#C5F36B'
export const OK = '#6BD49B'
export const WARN = '#F2B65C'

export const STATES: Record<string, { label: string; color: string }> = {
  waiting: { label: 'В очереди', color: DIM },
  planning: { label: 'Готовит план', color: TEXT },
  plan_review: { label: 'План на проверке', color: TEXT },
  work: { label: 'В работе', color: TEXT },
  review: { label: 'На проверке', color: TEXT },
  approved: { label: 'Ждёт слияния', color: LIME },
  merged: { label: 'Готово', color: OK },
  blocked: { label: 'Нужен ответ', color: WARN },
}

export const SESSION_STATES: Record<string, { label: string; color: string }> = {
  working: { label: 'В работе', color: LIME },
  blocked: { label: 'Ждёт вас', color: WARN },
  review_ready: { label: 'Готово к проверке', color: TEXT },
  completed: { label: 'Закончила ход', color: OK },
  failed: { label: 'Ошибка', color: WARN },
}

export const LEVELS: Record<string, string> = { simple: 'простая', normal: 'обычная', hard: 'сложная' }

export const TECH: Record<string, { label: string; color: string }> = {
  new: { label: 'В очереди', color: DIM },
  work: { label: 'Готовит проект', color: TEXT },
  ready: { label: 'На связи', color: OK },
}

export const ADVISOR: Record<string, { label: string; color: string }> = {
  work: { label: 'На связи', color: OK },
  ready: { label: 'На связи', color: OK },
}

export const FINAL: Record<string, { label: string; color: string }> = {
  pass: { label: 'Цель достигнута', color: OK },
  fail: { label: 'Новый цикл', color: WARN },
}

export const MARK =
  '<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 320 320"><rect width="320" height="320" rx="92" fill="#C5F36B"/><path d="M89 97L152 160L89 223M176 223H231" fill="none" stroke="#0B0B0C" stroke-width="38" stroke-linecap="round" stroke-linejoin="round"/></svg>'
