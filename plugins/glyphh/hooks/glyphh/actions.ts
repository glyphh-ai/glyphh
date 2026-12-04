// What the Account, Org, Plan and Billing sections do: each reads or writes
// the API, then reloads what it changed. Errors land in the panel's note.
import type { RenderSurface } from 'claude-code'

import type { GlyphhSection, Json } from '../../types'
import { api, listOf } from './api'
import { act, forget, loadMe } from './account'
import { loadApps } from './apps'
import { linkRrotor, rrotorHealth } from './link'
import { rrotorShown } from './shelved'
import { openUrl } from './open'
import { say, setList } from './state'
import type { Host } from './host'

const enc = encodeURIComponent

/** This machine's rrotor, as the Account section shows it (one entry: its health). */
const loadRrotor = async (gh: Host) => setList(gh, 'rrotor', [await rrotorHealth(gh).catch((err: unknown): Json => ({ status: 'down', error: String(err) }))])

const LOADERS: Record<GlyphhSection, (gh: Host) => Promise<unknown>> = {
  account: async gh => {
    await api(gh, 'GET', '/v1/installs').then(b => setList(gh, 'installs', listOf(b, 'installs')))
    // The local rrotor is not asked after while it is switched off (./shelved).
    if (await rrotorShown(gh)) await loadRrotor(gh)
  },
  org: async gh => {
    await api(gh, 'GET', '/v1/org').then(b => setList(gh, 'org', [b]))
    await api(gh, 'GET', '/v1/org/members').then(b => setList(gh, 'members', listOf(b, 'members')))
    await api(gh, 'GET', '/v1/org/invites').then(b => setList(gh, 'invites', listOf(b, 'invites')))
  },
  plan: gh => api(gh, 'GET', '/v1/plans', undefined, { auth: false }).then(b => setList(gh, 'plans', listOf(b, 'plans'))),
  billing: gh => api(gh, 'GET', '/v1/plans', undefined, { auth: false }).then(b => setList(gh, 'plans', listOf(b, 'plans'))),
  apps: loadApps,
}

/** Opens a section and loads what it shows (signed out: nothing to load). */
export async function openSection(gh: Host, id: GlyphhSection) {
  await gh.state.section.set(() => id)
  if ((await gh.state.auth.get()).status !== 'in') return
  await act(gh, undefined, async () => {
    await loadMe(gh)
    await LOADERS[id](gh)
  })
}

const reload = (gh: Host) => LOADERS.account(gh)

export const rename = (gh: Host, name: string) =>
  act(gh, 'Name changed.', async () => {
    await api(gh, 'PATCH', '/v1/me', { name: name.trim() })
    await loadMe(gh)
  })

export const revokeInstall = (gh: Host, id: string) =>
  act(gh, 'Install revoked.', async () => {
    await api(gh, 'DELETE', `/v1/installs/${enc(id)}`)
    const a = await gh.state.auth.get()
    if (a.status === 'in' && a.install_id === id) return forget(gh, 'This install was revoked.')
    await reload(gh)
  })

/** The Account section's Link: this machine's rrotor linked to Glyphh (again), then shown as it stands. */
export const linkLocalRrotor = (gh: Host) =>
  act(gh, undefined, async () => {
    try {
      await say(gh, await linkRrotor(gh))
    } finally {
      await loadRrotor(gh)
    }
  })

const UPDATE_WAIT_MS = 10 * 60 * 1000 // a pull of the image over a slow line

/** The rrotor skill's script pulls the release this plugin pins and makes the container again on its volume, then
 *  links it; its one JSON line, in words. */
export async function runRrotorUpdate(gh: Host): Promise<{ ok: boolean; text: string }> {
  const script = `${gh.pluginRoot}/skills/rrotor/scripts/rrotor.sh`
  const r = await gh.process.run(['sh', script, 'update'], { timeoutMs: UPDATE_WAIT_MS })
  let out: Json = {}
  try {
    out = JSON.parse(r.stdout.trim().split('\n').pop() ?? '{}') as Json
  } catch {
    out = {}
  }
  if (r.exitCode !== 0 || out.ok !== true) {
    return { ok: false, text: `rrotor was not updated: ${String(out.error ?? r.stdout.trim() ?? '').slice(0, 300) || `the script exited ${r.exitCode}`}` }
  }
  const from = out.from ? ` from ${String(out.from)}` : ''
  return { ok: true, text: `rrotor updated${from} to ${String(out.to ?? '')}. Claude Code loads its tools again at /mcp or its next start.` }
}

/** The Account section's update: the script's answer becomes the panel's word. */
export const updateRrotor = (gh: Host) =>
  act(gh, undefined, async () => {
    try {
      const done = await runRrotorUpdate(gh)
      await say(gh, done.text, !done.ok)
    } finally {
      await loadRrotor(gh)
    }
  })

export const renameOrg = (gh: Host, name: string) =>
  act(gh, 'Org renamed.', async () => {
    await api(gh, 'PATCH', '/v1/org', { name: name.trim() })
    await loadMe(gh)
    await LOADERS.org(gh)
  })

export const removeMember = (gh: Host, userId: string) =>
  act(gh, 'Member removed.', async () => {
    await api(gh, 'DELETE', `/v1/org/members/${enc(userId)}`)
    await loadMe(gh)
    await LOADERS.org(gh)
  })

export const sendInvite = (gh: Host, email: string) =>
  act(gh, undefined, async () => {
    const r = await api<Json>(gh, 'POST', '/v1/org/invites', { email: email.trim() })
    const link = String(r.link ?? r.url ?? r.invite_url ?? '')
    await gh.state.inviteLink.set(() => link || null)
    await say(gh, `Invite sent to ${email.trim()}.${link ? ' Copy the link below to share it.' : ''}`)
    await LOADERS.org(gh)
  })

export const revokeInvite = (gh: Host, id: string) =>
  act(gh, 'Invite revoked.', async () => {
    await api(gh, 'DELETE', `/v1/org/invites/${enc(id)}`)
    await LOADERS.org(gh)
  })

/** A Stripe page from the server: opened in the browser pane, or linked. */
async function stripePage(gh: Host, path: string, body: unknown, what: string, surface?: RenderSurface) {
  await act(gh, undefined, async () => {
    const r = await api<Json>(gh, 'POST', path, body)
    const url = String(r.url ?? '')
    if (!url) return say(gh, `${what}: done.`)
    const opened = await openUrl(gh, url, surface)
    await say(gh, opened ? `${what} opened in the browser pane.` : `${what}: open this link.`, false, url)
  })
}

/** Stripe Checkout for a self-serve plan (Basic, Pro or Team): its monthly
 *  price and the reads past the month, metered, on one subscription. */
export const checkout = (gh: Host, plan: string, surface?: RenderSurface) =>
  stripePage(gh, '/v1/billing/checkout', { plan }, 'Checkout', surface)

export const portal = (gh: Host, surface?: RenderSurface) =>
  stripePage(gh, '/v1/billing/portal', undefined, "Stripe's billing portal", surface)

/** Another self-serve plan, prorated by Stripe; Free cancels the subscription. */
export const changePlan = (gh: Host, plan: string, surface?: RenderSurface) =>
  stripePage(gh, '/v1/billing/plan', { plan }, `Plan changed to ${plan}`, surface).then(() => loadMe(gh).catch(() => undefined))

export const SALES = 'sales@glyphh.ai'

/** Enterprise is by contract, never checked out: the sales address, copied. */
export async function talkToUs(gh: Host, surface?: RenderSurface) {
  const copied = await gh.copy(SALES, surface).catch(() => false)
  await say(gh, `Enterprise is by contract: write to ${SALES}${copied ? ' (copied)' : ''}.`)
}
