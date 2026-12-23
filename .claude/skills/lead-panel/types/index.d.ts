export type Task = { id: string; title: string; state: string; note: string; branch: string; session: string; area: string; level: string; reviewers: string[]; judges: string[] }
export type Stage = { title: string; tasks: Task[] }
export type Plan = { goal: string; isConducted: boolean; finished: string; stages: Stage[]; final: { state: string; session: string } }
/** The person's Claude Projects; `note` says why there are none to show. */
export type Claude = { projects: { id: string; name: string }[]; note: string }
export type Session = { id: string; parent: string; title: string; state: string; need: string }
/** The person's open sessions; `note` says why there are none to show. */
export type Sessions = { list: Session[]; note: string }
export type Project = {
  /** The repository's root; empty until read, or when the session runs in none. */
  root: string
  hasTemplate: boolean
  /** CLAUDE.md no longer holds the template's placeholder title. */
  isDescribed: boolean
  plan: Plan | null
}

declare module 'claude-code' {
  interface PluginState {
    'lead-panel': {
      project: Shaped<Project>
      claude: Shaped<Claude>
      sessions: Shaped<Sessions>
      /** Branches of the trees the person turned from how they stand by default. */
      flipped: string[]
      isConducted: boolean
      isOpen: boolean
      isHidden: boolean
      /** What was sent and still waits for its turn to end; empty for nothing. */
      sent: string
    }
  }
}
