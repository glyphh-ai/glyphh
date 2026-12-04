// The organisation's Glyphh-hosted rrotor (server/docs/specs/hosting.md): one an org, run by Glyphh on Fly at
// https://<slug>.glyphh.app, on a hosted plan (Hosted Micro, Small, Standard or Performance, a month each, from
// GET /v1/plans). Shown to anyone in the org; made, resized, started, stopped and deleted by its admin.
//
// Making one moves the org to the size's hosted plan first, as the platform does: POST /v1/billing/plan with the card
// on file, or, for an org not subscribed yet, Stripe Checkout (POST /v1/billing/checkout), whose page opens and the
// rrotor is made once it is paid. Made, it is connected in Claude Code as the self-hosted rrotor is (`claude mcp add`,
// user scope), at its /mcp, where its people sign in through Glyphh. `/glyphh host ...` and Claude's `glyphh_hosting`
// tool both come here.
import type { RenderSurface } from 'claude-code'

import type { Json } from '../../types'
import { ApiError, api, describe, listOf } from './api'
import type { Host } from './host'
import { openUrl } from './open'

export const SIZES = ['micro', 'small', 'standard', 'performance'] as const

export type HostedPlan = { name: string; size: string; price_cents: number | null }

export type HostingAction = 'show' | 'create' | 'resize' | 'start' | 'stop' | 'delete'
export const ACTIONS: HostingAction[] = ['show', 'create', 'resize', 'start', 'stop', 'delete']

/** What an action asks: `size` a size or a hosted plan's name; `confirm` its slug typed again (delete);
 *  `agreed` the person said yes to the plan's monthly price (create and resize, from Claude). */
export type HostingInput = { action: HostingAction; slug?: string; size?: string; confirm?: string; agreed?: boolean }

/** What it answers: one line or a few, `state` the outcome as a word, `url` a page to open (a checkout). */
export type HostingResult = { text: string; isError: boolean; state: string; url?: string; rrotor?: Json | null }

export const USAGE_HOST = '/glyphh host [show | create [<slug>] <size> | resize <size> | start | stop | delete <slug>]'

const enc = encodeURIComponent

/** Cents as dollars: $29.99, $99. */
export const money = (cents: number) => `$${cents % 100 ? (cents / 100).toFixed(2) : String(cents / 100)}`

const priced = (p: HostedPlan) => (p.price_cents === null ? `${p.name} (by contract)` : `${p.name} (${money(p.price_cents)} a month)`)

/** The hosted plans from GET /v1/plans, smallest first. */
export async function hostedPlans(gh: Host): Promise<HostedPlan[]> {
  const all = listOf(await api(gh, 'GET', '/v1/plans', undefined, { auth: false }), 'plans')
  const plans = all
    .filter(p => typeof p.hosted_size === 'string' && p.hosted_size)
    .map(p => ({ name: String(p.name), size: String(p.hosted_size), price_cents: typeof p.price_cents === 'number' ? p.price_cents : null }))
  return plans.sort((a, b) => SIZES.indexOf(a.size as never) - SIZES.indexOf(b.size as never))
}

/** The plan a size names: `micro`, `Hosted Micro`, `hosted-micro` all name Hosted Micro. */
export function planFor(plans: HostedPlan[], asked: string | undefined): HostedPlan | undefined {
  const word = String(asked ?? '').trim().toLowerCase().replace(/^hosted[\s_-]+/, '')
  return plans.find(p => p.size === word || p.name.toLowerCase() === `hosted ${word}`)
}

const sizesSaid = (plans: HostedPlan[]) =>
  plans.length ? plans.map(p => `${p.size}: ${priced(p)}`).join('; ') : 'no hosted plans are sold on this server now'

/** GET /v1/hosting/rrotor: `{on, plan_size, sizes, rrotor}`. */
export const hosting = (gh: Host) => api<Json>(gh, 'GET', '/v1/hosting/rrotor')

/** The MCP server's name in Claude Code: the local rrotor is `rrotor`, a hosted one `rrotor-<slug>`. */
export const mcpName = (slug: string) => `rrotor-${slug}`

export const mcpAddCommand = (slug: string, address: string) =>
  `claude mcp add --transport http --scope user ${mcpName(slug)} ${address.replace(/\/+$/, '')}/mcp`

const obj = (v: unknown): Json => (v && typeof v === 'object' ? (v as Json) : {})

/** One hosted rrotor as a line. */
export function hostedLine(r: Json): string {
  const size = obj(r.size)
  const said = size.said ? ` (${String(size.said)})` : ''
  const hours = typeof r.month_seconds === 'number' ? `${Math.round((r.month_seconds / 3600) * 10) / 10} h` : ''
  const cents = typeof r.month_cents === 'number' ? money(r.month_cents) : ''
  const month = hours || cents ? `; this month ${[hours && `${hours} running`, cents && `${cents} of running time`].filter(Boolean).join(', ')}` : ''
  const version = r.version ? `, rrotor ${String(r.version)}` : ''
  const resize = r.plan_size && r.plan_size !== size.size ? `\nYour plan sells ${String(r.plan_size)} now: resize it to ${String(r.plan_size)}.` : ''
  return (
    `Hosted rrotor ${String(r.slug)} at ${String(r.address)}: ${String(r.state ?? 'unknown')}, ${String(size.size ?? '')}${said}, ` +
    `link ${String(r.linked ?? 'not yet')}${version}${month}. Its tools in Claude Code: ${mcpName(String(r.slug))} (/mcp).${resize}`
  )
}

const fail = (err: unknown, state = 'refused'): HostingResult => ({ text: describe(err), isError: true, state })

/** Show: the hosted rrotor (or none) and the hosted plans with their prices. */
export async function showHosting(gh: Host): Promise<HostingResult> {
  try {
    const [h, plans] = await Promise.all([hosting(gh), hostedPlans(gh)])
    const r = h.rrotor ? obj(h.rrotor) : null
    const lines = [r ? hostedLine(r) : 'No hosted rrotor in your org yet.']
    if (h.on === false) lines.push('Glyphh hosting is off on this server now: a hosted rrotor cannot be made, resized or started.')
    else lines.push(`Hosted plans, each a paid monthly plan: ${sizesSaid(plans)}.`)
    if (!r && h.on !== false) lines.push('Make one: /glyphh host create [<slug>] <size> (its address is <slug>.glyphh.app).')
    return { text: lines.join('\n'), isError: false, state: r ? 'hosted' : 'none', rrotor: r }
  } catch (err) {
    return fail(err)
  }
}

/** The org moved to `plan`: with the card on file, or Stripe Checkout's page opened (the answer's `url`). */
async function moveToPlan(gh: Host, plan: HostedPlan, surface?: RenderSurface): Promise<HostingResult | null> {
  try {
    await api(gh, 'POST', '/v1/billing/plan', { plan: plan.name })
    return null
  } catch (err) {
    if (!(err instanceof ApiError) || err.detail.reason !== 'not_subscribed') throw err
  }
  const page = await api<Json>(gh, 'POST', '/v1/billing/checkout', { plan: plan.name })
  const url = String(page.url ?? '')
  if (!url) throw new ApiError('E_BAD_REPLY', "The server's checkout named no page.", 200)
  const opened = await openUrl(gh, url, surface)
  const where = opened ? 'Checkout is open in the browser pane' : `Open the checkout: ${url}`
  return {
    text: `${priced(plan)} starts with a checkout. ${where}; once it is paid, ask again to make the hosted rrotor.`,
    isError: false,
    state: 'checkout',
    url,
  }
}

/** Connected in Claude Code as the self-hosted rrotor is: user scope, at its /mcp; no token, its people sign in
 *  through Glyphh (Claude Code asks at /mcp). False where `claude` could not do it. */
export async function connectHosted(gh: Host, slug: string, address: string): Promise<boolean> {
  const name = mcpName(slug)
  const url = `${address.replace(/\/+$/, '')}/mcp`
  try {
    await gh.process.run(['claude', 'mcp', 'remove', '--scope', 'user', name]).catch(() => undefined)
    const r = await gh.process.run(['claude', 'mcp', 'add', '--transport', 'http', '--scope', 'user', name, url])
    return r.exitCode === 0
  } catch {
    return false
  }
}

const SLUG = /^[a-z0-9](?:[a-z0-9]|-(?!-)){1,38}[a-z0-9]$/

/** Create: the plan first (changed, or a checkout), then the rrotor, then its connection in Claude Code. */
export async function createHosted(gh: Host, input: { slug?: string; size?: string }, surface?: RenderSurface): Promise<HostingResult> {
  try {
    const slug = input.slug?.trim().toLowerCase() || undefined
    if (slug && !SLUG.test(slug)) {
      return { text: `${slug} is not an address: 3 to 40 of a-z, 0-9 and -, starting and ending with a letter or digit, no --.`, isError: true, state: 'refused' }
    }
    const [h, plans] = await Promise.all([hosting(gh), hostedPlans(gh)])
    if (h.rrotor) return { text: `Your org has its hosted rrotor already (one an org).\n${hostedLine(obj(h.rrotor))}`, isError: true, state: 'exists', rrotor: obj(h.rrotor) }
    if (h.on === false) return { text: 'Glyphh hosting is off on this server now: a hosted rrotor cannot be made.', isError: true, state: 'hosting_off' }
    const plan = planFor(plans, input.size ?? (typeof h.plan_size === 'string' ? h.plan_size : undefined))
    if (!plan) return { text: `Say a size: ${sizesSaid(plans)}.`, isError: true, state: 'size_needed' }
    if (h.plan_size !== plan.size) {
      const checkout = await moveToPlan(gh, plan, surface)
      if (checkout) return checkout
    }
    const made = await api<Json>(gh, 'POST', '/v1/hosting/rrotor', slug ? { slug } : {})
    const address = String(made.address ?? '')
    const madeSlug = String(made.slug ?? slug ?? '')
    const connected = await connectHosted(gh, madeSlug, address)
    const how = connected
      ? `Connected in Claude Code as ${mcpName(madeSlug)}: open /mcp and sign in through Glyphh to load its tools.`
      : `Connect it in Claude Code yourself: ${mcpAddCommand(madeSlug, address)}, then sign in through Glyphh at /mcp.`
    return { text: `Hosted rrotor ${madeSlug} made at ${address} on ${priced(plan)}.\n${how}`, isError: false, state: 'created', rrotor: made }
  } catch (err) {
    return fail(err)
  }
}

/** Resize: the org's subscription moved to the size's plan (prorated) and the machine with it; Fly restarts it. */
export async function resizeHosted(gh: Host, size: string | undefined): Promise<HostingResult> {
  try {
    const plans = await hostedPlans(gh)
    const plan = planFor(plans, size)
    if (!plan) return { text: `Say a size: ${sizesSaid(plans)}.`, isError: true, state: 'size_needed' }
    const r = await api<Json>(gh, 'POST', '/v1/hosting/rrotor/resize', { plan: plan.name })
    return { text: `Resized to ${plan.size} on ${priced(plan)}, prorated; Fly restarts it.\n${hostedLine(r)}`, isError: false, state: 'resized', rrotor: r }
  } catch (err) {
    return fail(err)
  }
}

export async function startHosted(gh: Host): Promise<HostingResult> {
  try {
    const r = await api<Json>(gh, 'POST', '/v1/hosting/rrotor/start')
    return { text: `Started.\n${hostedLine(r)}`, isError: false, state: 'started', rrotor: r }
  } catch (err) {
    return fail(err)
  }
}

export async function stopHosted(gh: Host): Promise<HostingResult> {
  try {
    const r = await api<Json>(gh, 'POST', '/v1/hosting/rrotor/stop')
    return {
      text: `Stopped: its running time stops counting, its volume is still charged, and a request at its address starts it again.\n${hostedLine(r)}`,
      isError: false,
      state: 'stopped',
      rrotor: r,
    }
  } catch (err) {
    return fail(err)
  }
}

/** Delete, only with its slug typed again: its machine, its volume and the volume's snapshots go. */
export async function deleteHosted(gh: Host, confirm: string | undefined): Promise<HostingResult> {
  try {
    const h = await hosting(gh)
    if (!h.rrotor) return { text: 'Your org has no hosted rrotor.', isError: true, state: 'none' }
    const r = obj(h.rrotor)
    const slug = String(r.slug)
    const typed = String(confirm ?? '').trim()
    if (typed !== slug) {
      const said = typed ? `${typed} is not its name. ` : ''
      return {
        text: `${said}Deleting ${slug} takes its programs, data, volume and snapshots for good. To confirm, type its name: /glyphh host delete ${slug}`,
        isError: !!typed,
        state: 'confirm_needed',
        rrotor: r,
      }
    }
    await api(gh, 'DELETE', `/v1/hosting/rrotor?confirm=${enc(slug)}`)
    await gh.process.run(['claude', 'mcp', 'remove', '--scope', 'user', mcpName(slug)]).catch(() => undefined)
    const me = await api<Json>(gh, 'GET', '/v1/me').catch(() => ({}) as Json)
    const plan = String(obj(me.plan).name ?? '')
    const still = plan.startsWith('Hosted') ? ` Your plan is still ${plan}: change it with /glyphh billing if you no longer want it.` : ''
    return { text: `Deleted ${slug}: its machine, volume and snapshots are gone, and ${mcpName(slug)} is removed from Claude Code.${still}`, isError: false, state: 'deleted', rrotor: null }
  } catch (err) {
    return fail(err)
  }
}

/** Claude's tool: create and resize change what the org pays, so they wait for the person's yes to the price. */
export async function hostingTool(gh: Host, input: Partial<HostingInput>, surface?: RenderSurface): Promise<HostingResult> {
  const action = String(input.action ?? 'show') as HostingAction
  if (!ACTIONS.includes(action)) return { text: `action is one of ${ACTIONS.join(', ')}.`, isError: true, state: 'refused' }
  if ((action === 'create' || action === 'resize') && input.agreed !== true) {
    try {
      const plans = await hostedPlans(gh)
      const plan = planFor(plans, input.size)
      const price = plan ? `${priced(plan)}` : `a hosted plan (${sizesSaid(plans)})`
      return {
        text: `This costs money: it moves your org to ${price}, a paid monthly plan, charged to the card on file or through a checkout. Ask the person; call again with agreed: true once they say yes.`,
        isError: false,
        state: 'agreement_needed',
      }
    } catch (err) {
      return fail(err)
    }
  }
  return runHosting(gh, { ...input, action }, surface)
}

export function runHosting(gh: Host, input: HostingInput, surface?: RenderSurface): Promise<HostingResult> {
  switch (input.action) {
    case 'create': return createHosted(gh, input, surface)
    case 'resize': return resizeHosted(gh, input.size)
    case 'start': return startHosted(gh)
    case 'stop': return stopHosted(gh)
    case 'delete': return deleteHosted(gh, input.confirm)
    default: return showHosting(gh)
  }
}

/** `/glyphh host ...`: its words as an action. `create` takes a size and, before it, the address's slug. */
export function parseHostCommand(rest: string): HostingInput | null {
  const words = rest.trim().toLowerCase().split(/\s+/).filter(Boolean)
  const verb = (words.shift() ?? 'show') as HostingAction
  if (!ACTIONS.includes(verb)) return null
  if (verb === 'create') {
    const plain = words.filter(w => w !== 'hosted')
    const size = plain.find(w => (SIZES as readonly string[]).includes(w.replace(/^hosted-/, '')))
    const slug = plain.find(w => w !== size)
    return { action: 'create', size, slug }
  }
  if (verb === 'resize') return { action: 'resize', size: words.filter(w => w !== 'hosted').join(' ') || undefined }
  if (verb === 'delete') return { action: 'delete', confirm: words[0] }
  return { action: verb }
}
