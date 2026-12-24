// The look of the panel and of the page «Дирижёр»: CRab's palette and mark, and one meaning for each color.
// Amber waits for the person and nothing else is amber; lime is under way, green done, gray in the queue, red a failure.
import type { Task } from '../types'
import { isYours } from './tree'

export const INK = '#0B0B0C'
export const CARD = '#19191C'
export const RAISED = '#26262B'
export const LINE = '#34343A'
export const TEXT = '#EDEDEF'
export const SUB = '#A9A9B1'
export const DIM = '#8F8F98'
export const LIME = '#C5F36B'
export const OK = '#6BD49B'
export const WARN = '#F2B65C'
export const BAD = '#FF9384'
/** The card of what waits for the person, and its frame. */
export const NEED = '#2A2114'
export const NEED_LINE = '#76561F'

export const STATES: Record<string, { label: string; color: string }> = {
  waiting: { label: 'В очереди', color: DIM },
  planning: { label: 'Готовит план', color: LIME },
  plan_review: { label: 'План на проверке', color: LIME },
  work: { label: 'В работе', color: LIME },
  review: { label: 'На проверке', color: LIME },
  approved: { label: 'Ждёт слияния', color: LIME },
  merged: { label: 'Готово', color: OK },
  blocked: { label: 'Нужен ответ', color: WARN },
}

export const SESSION_STATES: Record<string, { label: string; color: string }> = {
  working: { label: 'В работе', color: LIME },
  blocked: { label: 'Ждёт вас', color: WARN },
  review_ready: { label: 'Готово к проверке', color: TEXT },
  completed: { label: 'Закончила ход', color: OK },
  failed: { label: 'Ошибка', color: BAD },
}

export const LEVELS: Record<string, string> = { simple: 'простая', normal: 'обычная', hard: 'сложная' }

export const TECH: Record<string, { label: string; color: string }> = {
  new: { label: 'В очереди', color: DIM },
  work: { label: 'Готовит проект', color: LIME },
  ready: { label: 'На связи', color: OK },
}

export const ADVISOR: Record<string, { label: string; color: string }> = {
  work: { label: 'На связи', color: OK },
  ready: { label: 'На связи', color: OK },
}

export const FINAL: Record<string, { label: string; color: string }> = {
  pass: { label: 'Цель достигнута', color: OK },
  fail: { label: 'Новый цикл', color: LIME },
}

export const MARK =
  '<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 320 320"><rect width="320" height="320" rx="92" fill="#C5F36B"/><path d="M89 97L152 160L89 223M176 223H231" fill="none" stroke="#0B0B0C" stroke-width="38" stroke-linecap="round" stroke-linejoin="round"/></svg>'

type Kind = 'you' | 'live' | 'done' | 'queue'

/** Whose move a task is, as its color says it. The page «Дирижёр» counts the same way. */
export function kindOf(one: Task, isConducted: boolean): Kind {
  if (one.state === 'merged') return 'done'
  if (one.need || one.state === 'blocked' || isYours(one, isConducted)) return 'you'

  return STATES[one.state] && one.state !== 'waiting' ? 'live' : 'queue'
}

const BARS: Record<Kind, { height: number; color: string }> = {
  you: { height: 32, color: WARN },
  live: { height: 24, color: LIME },
  done: { height: 16, color: OK },
  queue: { height: 6, color: '#5A5A63' },
}

/** The goal as a score: a bar for each task, a wider gap between stages. It holds no words of the plan. */
export function score(stages: readonly (readonly Kind[])[]): string {
  const parts = stages.filter(part => part.length > 0)
  const all = parts.reduce((sum, part) => sum + part.length, 0)
  const space = all > 60 ? 1 : 4
  const step = Math.min(60, (600 - (parts.length - 1) * 10) / Math.max(1, all))
  let x = 0
  const bars = parts.flatMap(part => {
    const row = part.map(kind => {
      const { height, color } = BARS[kind]
      const bar = `<rect x="${x.toFixed(1)}" y="${32 - height}" width="${Math.max(1, step - space).toFixed(1)}" height="${height}" rx="${Math.min(3, step / 4).toFixed(1)}" fill="${color}"/>`
      x += step
      return bar
    })
    x += 10
    return row
  })

  return `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="34" viewBox="0 0 600 34">${bars.join('')}<rect y="33" width="600" height="1" fill="${LINE}"/></svg>`
}
