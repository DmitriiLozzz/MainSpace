// Puts every chat of a goal into the archive. Nothing is deleted: branches and the talk itself stay.
import type { EngineInterface } from 'claude-code'

import type { Plan } from '../types'
import { chatsOf } from './project'

const SESSION_ID = /^session_[A-Za-z0-9]+$/
const PAGE_SIZE = 100
const MAX_PAGES = 10

type Answer = { text: string; isError: boolean }

async function ask($: EngineInterface, tool: string, input: Record<string, unknown>): Promise<Answer> {
  try {
    const { content, isError } = await $.mcp.call('claude-code-remote', tool, input)

    return { text: content.map(one => (one.type === 'text' ? String(one.text) : '')).join('\n'), isError: isError === true }
  } catch (error) {
    return { text: String(error), isError: true }
  }
}

const isGone = ({ text, isError }: Answer) => isError && /requested resource was not found/i.test(text)

/** Every chat this one started, past the fifty the panel shows. Null when the list could not be read whole. */
export async function childrenOf($: EngineInterface): Promise<string[] | null> {
  const found: string[] = []
  let after = ''

  for (let i = 0; i < MAX_PAGES; i++) {
    const { text, isError } = await ask($, 'list_sessions', { children: true, limit: PAGE_SIZE, ...(after ? { after_id: after } : {}) })
    if (isError) return null
    try {
      const { ccr } = JSON.parse(text.slice(text.indexOf('{'), text.lastIndexOf('}') + 1))
      for (const one of ccr.data ?? []) if (!String(one.session_status).endsWith('ARCHIVED')) found.push(String(one.id))
      if (!ccr.has_more || !ccr.last_id || ccr.last_id === after) return found.filter(id => SESSION_ID.test(id))
      after = String(ccr.last_id)
    } catch {
      return null
    }
  }

  return null
}

/** Everyone who worked on the goal, its lead aside. */
export const teamOf = (plan: Plan, children: readonly string[]): string[] =>
  [...new Set([...chatsOf(plan), ...plan.others, ...children])].filter(id => SESSION_ID.test(id) && id !== plan.lead)

/** True when the chat is out of the list: archived now, archived before, or deleted. */
export async function archiveOne($: EngineInterface, id: string): Promise<boolean> {
  const answer = await ask($, 'archive_session', { session_id: id })
  if (!answer.isError || isGone(answer)) return true
  const now = await ask($, 'get_session', { session_id: id })

  return isGone(now) || (!now.isError && now.text.includes('SESSION_STATUS_ARCHIVED'))
}

/** Archives the team; returns the chats that would not go. */
export async function archiveTeam($: EngineInterface, team: readonly string[]): Promise<string[]> {
  const answers = await Promise.all(team.map(id => archiveOne($, id)))

  return team.filter((_, i) => !answers[i])
}

/** Reads the page's requests: `archive/<lead>` with the chats of that goal. */
export function toRequests(source: string): { lead: string; chats: string[]; version: number }[] {
  return source.split('\n').flatMap(line => {
    try {
      const { id, version, data } = JSON.parse(line)
      if (!SESSION_ID.test(id) || !(version > 0)) return []
      const chats = Array.isArray(data?.chats) ? data.chats.filter((one: unknown) => typeof one === 'string' && SESSION_ID.test(one) && one !== id) : []

      return [{ lead: id, chats, version }]
    } catch {
      return []
    }
  })
}
