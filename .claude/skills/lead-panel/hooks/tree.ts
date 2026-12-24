// Turns the account's session list into the tree the panel draws.
import type { Session, Sessions, Task } from '../types'

export type Node = { session: Session; children: Node[] }
export type Group = { name: string; nodes: Node[] }

type Row = Record<string, unknown>

/** What parts a title: "Код · Воркер · Полив" belongs to the group "Код". */
const SEPARATOR = ' · '
export const UNGROUPED = 'Без направления'

const SESSION_ID = /^session_[A-Za-z0-9]+$/

const text = (value: unknown): string => (typeof value === 'string' ? value : '')
const row = (value: unknown): Row => (typeof value === 'object' && value !== null ? (value as Row) : {})

/** Reads the answer of `list_sessions`, whose JSON stands inside a note about its origin. */
export function toSessions(source: string): Pick<Sessions, 'list' | 'note' | 'isKnown'> {
  let list: unknown

  try {
    const raw = row(JSON.parse(source.slice(source.indexOf('{'), source.lastIndexOf('}') + 1)))
    // A chat that has started none is answered without the field.
    list = row(raw.ccr).data ?? raw.data ?? (typeof raw.ccr === 'object' ? [] : undefined)
  } catch {
    list = undefined
  }

  if (!Array.isArray(list)) return { list: [], note: 'Список сессий не получен', isKnown: false }

  const found = list
    .map(row)
    .filter(one => SESSION_ID.test(text(one.id)) && !text(one.session_status).endsWith('ARCHIVED'))
    .map(
      (one): Session => ({
        id: text(one.id),
        parent: text(one.parent_session_id),
        title: text(one.title) || 'Без названия',
        state: text(one.status_bucket).replace('SESSION_STATUS_BUCKET_', '').toLowerCase(),
        need: text(row(one.post_turn_summary).needs_action),
      }),
    )

  return { list: found, note: found.length > 0 ? '' : 'Открытых сессий у этого диалога нет', isKnown: true }
}

/** A child stands under its parent; one whose parent is not listed stands at the top. */
export function toGroups(list: readonly Session[]): Group[] {
  const nodes = new Map(list.map(session => [session.id, { session, children: [] } as Node]))
  const top: Node[] = []

  const isUnder = (id: string, ancestor: string): boolean => {
    const seen = new Set<string>()
    for (let at = id; at && !seen.has(at); at = nodes.get(at)?.session.parent ?? '') {
      if (at === ancestor) return true
      seen.add(at)
    }
    return false
  }

  for (const node of nodes.values()) {
    const parent = nodes.get(node.session.parent)
    if (parent && !isUnder(node.session.parent, node.session.id)) parent.children.push(node)
    else top.push(node)
  }

  const groups = new Map<string, Node[]>()

  for (const node of top) {
    const at = node.session.title.indexOf(SEPARATOR)
    const name = at > 0 ? node.session.title.slice(0, at).trim() : UNGROUPED
    groups.set(name, [...(groups.get(name) ?? []), node])
  }

  return [...groups]
    .map(([name, nodes]) => ({ name, nodes }))
    .sort((a, b) => Number(a.name === UNGROUPED) - Number(b.name === UNGROUPED))
}

/** Every chat that answers for a task now; none when nobody has one of their own. */
export function keepers(one: Task): { role: string; sessions: string[] } {
  // Without the conductor the person accepted it, and the worker's chat is where the result is.
  if ((one.state === 'merged' || one.state === 'approved') && one.judges.length > 0) return { role: 'Проверяющий', sessions: one.judges }
  if ((one.state === 'review' || one.state === 'plan_review') && one.reviewers.length > 0) {
    return { role: 'Проверяющий', sessions: one.reviewers }
  }

  return { role: 'Воркер', sessions: one.session && one.state !== 'waiting' ? [one.session] : [] }
}

/** The person checks the plans when there is no conductor, and the results they took over. */
export const isYours = (one: Task, isConducted: boolean): boolean =>
  (one.state === 'plan_review' && !isConducted) || (one.state === 'review' && !one.check.isAi)

/** Whether the check of the result may still be set: until the reviewer starts. */
export const isOpenToChoose = (one: Task): boolean =>
  ['waiting', 'planning', 'plan_review', 'work', 'blocked'].includes(one.state) || (one.state === 'review' && !one.isChecking)

/** Whose move a task waits for. */
export function holder(one: Task, isConducted: boolean): string {
  const { state } = one
  if (state === 'planning' || state === 'work') return 'воркер'
  if (state === 'review' || state === 'plan_review') return isYours(one, isConducted) ? 'вы' : 'проверяющий'
  if (state === 'blocked') return 'вы'
  if (state === 'waiting' || state === 'approved') return 'лид'

  return ''
}
