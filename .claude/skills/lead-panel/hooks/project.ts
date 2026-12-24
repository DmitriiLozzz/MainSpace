// Reads the project's files into what the panel draws.
import type { Check, Helper, Plan, Project, Stage, Task } from '../types'

const PLACEHOLDER = '# Название проекта'

export const EMPTY: Project = { root: '', hasTemplate: false, isDescribed: false, plan: null }

type Row = Record<string, unknown>

const text = (value: unknown): string => (typeof value === 'string' ? value : '')
const rows = (value: unknown): Row[] =>
  Array.isArray(value) ? value.filter(one => typeof one === 'object' && one !== null) : []

/** A worker's or reviewer's own chat; empty when it runs inside the lead's. */
const toSession = (value: unknown): string => (/^session_[A-Za-z0-9]+$/.test(text(value)) ? text(value) : '')

/** The technical department, which prepares the project; an empty state for plans made before it. */
function toTech(value: unknown): Helper {
  const [one = {}] = rows([value])

  return { state: text(one.state), session: toSession(one.session), need: one.need === true }
}

/** The adviser, with whom the person settles what to do. The first talk holds all work, so it waits for the person. */
function toAdvisor(value: unknown): Helper {
  const [one = {}] = rows([value])
  const helper = toTech(one)
  if (helper.state === 'off') return { state: '', session: '', need: false }

  return { ...helper, need: helper.session !== '' && (helper.need || (one.first === true && helper.state === 'work')) }
}

/** The usual check of the mode, over it the lead's choice (with the conductor alone), over it the person's. */
function toCheck(isConducted: boolean, one: Row): Check {
  const usual = isConducted ? { ai: 'yes', depth: 'careful', model: 'strong' } : { ai: 'yes', depth: 'quick', model: 'cheap' }
  const set = { ...usual, ...(isConducted ? rows([one.check])[0] : {}), ...rows([one.choice])[0] }

  return { isAi: set.ai !== 'no', isCareful: set.depth === 'careful', isStrong: set.model === 'strong' }
}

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
    lead: toSession(raw.lead),
    handover: { isUnder: rows([raw.handover]).length > 0, to: toSession(rows([raw.handover])[0]?.to) },
    paused: text(raw.paused),
    finished: text(raw.finished),
    tech: toTech(raw.tech),
    advisor: toAdvisor(raw.advisor),
    others: [raw.leads, raw.opened].flatMap(list => (Array.isArray(list) ? list : [])).map(toSession).filter(Boolean),
    final: { state: text(raw.final), session: toSession(raw.final_session) },
    stages: rows(raw.stages).filter(stage => stage.dropped !== true).map(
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
              need: one.need === true,
              check: toCheck(raw.conductor === true, one),
              isChecking: one.checking === true || rows(one.reviewers).length > 0,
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

/** Every chat the plan names. */
export function chatsOf(plan: Plan): string[] {
  const tasks = plan.stages.flatMap(stage => stage.tasks)

  return [
    plan.lead, plan.handover.to, plan.final.session, plan.tech.session, plan.advisor.session,
    ...tasks.flatMap(one => [one.session, ...one.reviewers, ...one.judges]),
  ].filter(Boolean)
}

/** The plan without links to deleted chats: they would open an error page. */
export function withoutDead(plan: Plan, dead: readonly string[]): Plan {
  if (dead.length === 0) return plan
  const keep = (session: string) => (dead.includes(session) ? '' : session)
  const isAlive = (session: string) => !dead.includes(session)

  return {
    ...plan,
    lead: keep(plan.lead),
    final: { ...plan.final, session: keep(plan.final.session) },
    tech: { ...plan.tech, session: keep(plan.tech.session), need: plan.tech.need && isAlive(plan.tech.session) },
    advisor: { ...plan.advisor, session: keep(plan.advisor.session), need: plan.advisor.need && isAlive(plan.advisor.session) },
    stages: plan.stages.map(stage => ({
      ...stage,
      tasks: stage.tasks.map(one => ({
        ...one,
        session: keep(one.session),
        reviewers: one.reviewers.filter(isAlive),
        judges: one.judges.filter(isAlive),
      })),
    })),
  }
}
