export type Task = { id: string; title: string; state: string; note: string }
export type Stage = { title: string; tasks: Task[] }
export type Plan = { goal: string; isConducted: boolean; finished: string; stages: Stage[] }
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
      isConducted: boolean
      /** The panel is the tab on screen. */
      isShown: boolean
      isHidden: boolean
      /** What was sent and still waits for its turn to end; empty for nothing. */
      sent: string
    }
  }
}
