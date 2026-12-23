// Reads the project's files into what the panel draws.
import type { Claude, Plan, Project, Stage, Task } from '../types'

const PLACEHOLDER = '# Название проекта'

export const EMPTY: Project = { root: '', hasTemplate: false, isDescribed: false, plan: null }

type Row = Record<string, unknown>

const text = (value: unknown): string => (typeof value === 'string' ? value : '')
const rows = (value: unknown): Row[] =>
  Array.isArray(value) ? value.filter(one => typeof one === 'object' && one !== null) : []

/** A worker's or reviewer's own chat; empty when it runs inside the lead's. */
const toSession = (value: unknown): string => (/^session_[A-Za-z0-9]+$/.test(text(value)) ? text(value) : '')

export function parsePlan(source: string | null): Plan | null {
  if (source === null) return null

  let raw: Row

  try {
    raw = JSON.parse(source)
  } catch {
    return null
  }

  if (typeof raw !== 'object' || raw === null || !text(raw.goal)) return null

  return {
    goal: text(raw.goal),
    isConducted: raw.conductor === true,
    finished: text(raw.finished),
    final: { state: text(raw.final), session: toSession(raw.final_session) },
    stages: rows(raw.stages).map(
      (stage): Stage => ({
        title: text(stage.title),
        tasks: rows(stage.tasks)
          .map(
            (one): Task => ({
              id: text(one.id),
              title: text(one.title),
              state: text(one.state),
              note: text(one.note),
              branch: text(one.branch) || `task/${text(one.id)}`,
              session: toSession(one.session),
              area: text(one.area),
              level: text(one.level),
              reviewers: rows(one.reviewers).map(each => toSession(each.session)).filter(Boolean),
              judges: (Array.isArray(one.judges) ? one.judges : []).map(toSession).filter(Boolean),
            }),
          )
          .filter(one => one.state !== 'cancelled'),
      }),
    ),
  }
}

export function toProject(
  root: string,
  files: { script: string | null; claude: string | null; plan: string | null },
): Project {
  return {
    root,
    hasTemplate: files.script !== null,
    isDescribed: files.claude !== null && !files.claude.includes(PLACEHOLDER),
    plan: parsePlan(files.plan),
  }
}

export function count(tasks: readonly Task[]): { done: number; all: number } {
  return { done: tasks.filter(one => one.state === 'merged').length, all: tasks.length }
}

export const isRunning = (plan: Plan | null): plan is Plan => plan !== null && !plan.finished

const PROJECT_ID = /^chan_[A-Za-z0-9]+$/

/** Reads the answer of `resolve_project_session`: a list, or the only project there is. */
export function toClaude(source: string): Claude {
  let raw: Row

  try {
    raw = JSON.parse(source)
  } catch {
    return { projects: [], note: 'Список проектов не получен' }
  }

  const found = rows(raw?.projects).length > 0 ? rows(raw.projects) : rows([raw])
  const projects = found
    .map(one => ({ id: text(one.project_id), name: text(one.project_name) || 'Без названия' }))
    .filter(one => PROJECT_ID.test(one.id))

  return { projects, note: projects.length > 0 ? '' : 'Проектов не нашлось' }
}
