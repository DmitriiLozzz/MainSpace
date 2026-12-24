/** How a result is checked; without `isAi` the person looks at it. */
export type Check = { isAi: boolean; isCareful: boolean; isStrong: boolean }
/** `isChecking`: a reviewer already has it. */
export type Task = { id: string; title: string; state: string; note: string; branch: string; session: string; need: boolean; check: Check; isChecking: boolean; area: string; level: string; reviewers: string[]; judges: string[] }
export type Stage = { title: string; tasks: Task[] }
/** `need`: it waits for the person in its own chat. An empty state: the plan has none. */
export type Helper = { state: string; session: string; need: boolean }
/** `others`: former leads and workers whose task went to somebody else. */
export type Plan = { goal: string; isConducted: boolean; lead: string; handover: { isUnder: boolean; to: string }; paused: string; finished: string; stages: Stage[]; final: { state: string; session: string }; tech: Helper; advisor: Helper; others: string[] }
export type Session = { id: string; parent: string; title: string; state: string; need: string }
/** The open sessions this chat started; `note` says why there are none to show; `self` is this chat, `parent` the one that started it, `fill` how full it is in percent, 0 when unknown; `dead` are chats of the plan that were deleted. */
export type Sessions = { list: Session[]; note: string; isKnown: boolean; self: string; parent: string; fill: number; dead: string[] }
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
      sessions: Shaped<Sessions>
      /** Branches of the trees the person turned from how they stand by default. */
      flipped: string[]
      isConducted: boolean
      hasAdvisor: boolean
      isOpen: boolean
      /** The task whose check is being set; empty for none. */
      tuned: string
      isHidden: boolean
      isSwapping: boolean
      /** The project's way to the archive: asking the person, or under way; empty for neither. */
      archiving: '' | 'ask' | 'busy'
      /** What was sent and still waits for its turn to end; empty for nothing. */
      sent: string
      /** What went from this chat straight to the lead's; empty for nothing. */
      relayed: string
    }
  }
}
