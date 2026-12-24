// What the panel writes for the person's page of every chat with a lead.
import type { Plan, Session } from '../types'
import { teamOf } from './archive'

export const PAGE_TITLES = ['Дирижёр', 'Новый чат с лидом'] as const

/** The chat this panel stands in. */
export type Self = { id: string; parent: string; title: string; repo: string; state: string; need: string; fill: number }

type Row = Record<string, unknown>

const text = (value: unknown): string => (typeof value === 'string' ? value : '')
const row = (value: unknown): Row => (typeof value === 'object' && value !== null ? (value as Row) : {})

/** How full the chat is, in percent of what it holds before Claude compacts it. */
function toFill(value: unknown): number {
  const meta = row(value)
  const usage = row(meta.context_usage)
  const limit = Number(row(meta.autocompact_state).threshold) || Number(usage.max_tokens)
  const part = Math.round((Number(usage.used_tokens) / limit) * 100)

  return part > 0 && part < Infinity ? Math.min(part, 100) : 0
}

/** The JSON of an answer that may stand inside a note about its origin. */
function parse(source: string): Row {
  try {
    return row(JSON.parse(source.slice(source.indexOf('{'), source.lastIndexOf('}') + 1)))
  } catch {
    return {}
  }
}

/** Reads the answer of `get_session`; null when it names no session. */
export function toSelf(source: string): Self | null {
  const raw = parse(source)
  const one = row(raw.ccr ?? raw)
  const id = text(one.id)
  if (!/^session_[A-Za-z0-9]+$/.test(id)) return null
  const [first] = Array.isArray(row(one.session_context).sources) ? (row(one.session_context).sources as unknown[]) : []

  return {
    id,
    parent: text(one.parent_session_id),
    title: text(one.title),
    repo: text(row(row(first).git_repository).url).split('/').pop() ?? '',
    state: text(one.status_bucket).replace('SESSION_STATUS_BUCKET_', '').toLowerCase(),
    need: text(row(one.post_turn_summary).needs_action),
    fill: toFill(one.external_metadata),
  }
}

/** Reads the answer of `list_artifacts`: the person's own page, by one of its exact titles. */
export function toPage(source: string): string {
  const list = parse(source).artifacts
  const found = (Array.isArray(list) ? list : []).map(row).find(one => one.rel === 'mine' && PAGE_TITLES.some(title => title === one.title))

  return text(found?.slug)
}

/** Reads the answer of `db_list`: one record a line, inside a note about its origin. */
export function toCards(source: string): { id: string; version: number }[] {
  return source
    .split('\n')
    .map(parse)
    .map(one => ({ id: text(one.id), version: Number(one.version) }))
    .filter(one => /^session_[A-Za-z0-9]+$/.test(one.id) && one.version > 0)
}

/** What the page draws. `updated` is added on writing, so an unchanged record compares equal. */
export function toRecord(plan: Plan, self: Self, helpers: readonly Session[]) {
  return {
    name: self.title,
    repo: self.repo,
    state: self.state,
    ask: self.state === 'blocked' ? self.need : '',
    goal: plan.goal,
    conductor: plan.isConducted,
    paused: plan.paused,
    finished: plan.finished,
    final: plan.final.state,
    tech: plan.tech,
    advisor: plan.advisor,
    stages: plan.stages.map(({ title, tasks }) => ({
      title,
      tasks: tasks.map(({ id, title, state, note, need, session, check }) => ({ id, title, state, note, need, session, mine: !check.isAi })),
    })),
    // What the page's archive button hands over.
    chats: teamOf(plan, helpers.map(one => one.id)),
    helpers: helpers.map(({ id, title, state, need }) => ({ id, title, state, need })),
  }
}
