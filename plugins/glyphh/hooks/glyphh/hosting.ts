// The organisation's Glyphh-hosted rrotor (server/docs/specs/hosting.md): one an org, run by Glyphh on Fly at
// https://<slug>.glyphh.app, on a hosted plan (Hosted Micro, Small, Standard or Performance, a month each, from
// GET /v1/plans). Shown to anyone in the org; made, resized, started, stopped and deleted by its admin.
//
// Making one moves the org to the size's hosted plan first, as the platform does: POST /v1/billing/plan with the card
// on file, or, for an org not subscribed yet, Stripe Checkout (POST /v1/billing/checkout), whose page opens and the
// rrotor is made once it is paid. Made, it is waited for until its /healthz answers (about 2 minutes at most), then
// connected in Claude Code as the self-hosted rrotor is (`claude mcp add`, user scope), at its /mcp, where its people
// sign in through Glyphh. `/glyphh host ...` and Claude's `glyphh_hosting` tool both come here.
//
// Claude's tool is made hard to fail: create needs nothing but the person's yes to the price. The size left out is
// the one the org's plan sells, else micro; the slug left out, the server makes it from the org's name. Every answer
// that is not the end names the exact call to make next (`next`), so Claude repeats it instead of guessing.
import type { RenderSurface } from 'claude-code'

import type { Json } from '../../types'
import { ApiError, api, describe, listOf } from './api'
import type { Host } from './host'
import { openUrl } from './open'

export const SIZES = ['micro', 'small', 'standard', 'performance'] as const

/** The size create uses when none is asked and the org's plan sells none. */
export const DEFAULT_SIZE = 'micro'

/** How long create waits for a made rrotor to answer at its address, and how often it looks. */
export const WAIT_MS = 120_000
export const POLL_MS = 5_000

export type HostedPlan = { name: string; size: string; price_cents: number | null }

export type HostingAction = 'show' | 'create' | 'resize' | 'start' | 'stop' | 'delete'
export const ACTIONS: HostingAction[] = ['show', 'create', 'resize', 'start', 'stop', 'delete']

/** What an action asks: `size` a size or a hosted plan's name; `confirm` its slug typed again (delete);
 *  `agreed` the person said yes to the plan's monthly price (create and resize, from Claude). */
export type HostingInput = { action: HostingAction; slug?: string; size?: string; confirm?: string; agreed?: boolean }

/** The call to make next, exactly: Claude repeats it as it is (after the person's yes where `agreed` is in it). */
export type HostingNext = { action: HostingAction; slug?: string; size?: string; agreed?: true }

/** What it answers: one line or a few, `state` the outcome as a word, `next` the call to make next (null once done),
 *  `url` a page to open (a checkout), `mcp_url` the rrotor's MCP, `running` whether a made one answers yet. */
export type HostingResult = {
  text: string
  isError: boolean
  state: string
  next?: HostingNext | null
  url?: string
  mcp_url?: string
  running?: boolean
  rrotor?: Json | null
}

export const USAGE_HOST = '/glyphh host [show | create [<slug>] [<size>] | resize <size> | start | stop | delete <slug>]'

const enc = encodeURIComponent

/** Cents as dollars: $29.99, $99. */
export const money = (cents: number) => `$${cents % 100 ? (cents / 100).toFixed(2) : String(cents / 100)}`

const priced = (p: HostedPlan) => (p.price_cents === null ? `${p.name} (by contract)` : `${p.name} (${money(p.price_cents)} a month)`)
const perMonth = (p: HostedPlan) => (p.price_cents === null ? `${p.name}, by contract` : `${p.name}, ${money(p.price_cents)}/month`)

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

/** The plan create uses: the size asked; none asked, the one the org's plan sells, else micro, else the smallest sold.
 *  `how` says which, for the answer. */
export function createPlan(
  plans: HostedPlan[],
  asked: string | undefined,
  planSize: unknown,
): { plan?: HostedPlan; how: 'asked' | 'plan' | 'default' } {
  if (asked?.trim()) return { plan: planFor(plans, asked), how: 'asked' }
  const onPlan = typeof planSize === 'string' ? planFor(plans, planSize) : undefined
  if (onPlan) return { plan: onPlan, how: 'plan' }
  return { plan: planFor(plans, DEFAULT_SIZE) ?? plans[0], how: 'default' }
}

const sizesSaid = (plans: HostedPlan[]) =>
  plans.length ? plans.map(p => `${p.size}: ${priced(p)}`).join('; ') : 'no hosted plans are sold on this server now'

/** GET /v1/hosting/rrotor: `{on, plan_size, sizes, rrotor}`. */
export const hosting = (gh: Host) => api<Json>(gh, 'GET', '/v1/hosting/rrotor')

/** The MCP server's name in Claude Code: the local rrotor is `rrotor`, a hosted one `rrotor-<slug>`. */
export const mcpName = (slug: string) => `rrotor-${slug}`

const bare = (address: string) => address.replace(/\/+$/, '')
export const mcpUrl = (address: string) => `${bare(address)}/mcp`

export const mcpAddCommand = (slug: string, address: string) => `claude mcp add --transport http --scope user ${mcpName(slug)} ${mcpUrl(address)}`

const obj = (v: unknown): Json => (v && typeof v === 'object' ? (v as Json) : {})

/** The slug the server makes from the org's name (glyphh_server.ops.hosting.machine.slug_of), to say it before. */
export const slugOf = (orgName: string) => orgName.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40).replace(/-+$/, '')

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

/** The org's one, plainly: its name, address, state and MCP. */
const hasOne = (r: Json) =>
  `Your org has a hosted rrotor: ${String(r.slug)} at ${String(r.address)}, ${String(r.state ?? 'unknown')}. Its MCP: ${mcpUrl(String(r.address))}.`

const fail = (err: unknown, state = 'refused'): HostingResult => ({ text: describe(err), isError: true, state, next: null })

/** The next call as words Claude can repeat. */
const callSaid = (n: HostingNext) => JSON.stringify(n)

const nextCreate = (slug: string | undefined, size: string | undefined, agreed: boolean): HostingNext => ({
  action: 'create',
  ...(slug ? { slug } : {}),
  ...(size ? { size } : {}),
  ...(agreed ? { agreed: true as const } : {}),
})

const HOSTING_OFF: HostingResult = {
  text: 'Glyphh hosting is off on this server now: a hosted rrotor cannot be made. Nothing to do now; call show later to see whether it is back.',
  isError: true,
  state: 'hosting_off',
  next: { action: 'show' },
}

function exists(r: Json): HostingResult {
  return {
    text:
      `Your org has its hosted rrotor already (one an org), so there is nothing to make: ${String(r.slug)} at ${String(r.address)}, ` +
      `${String(r.state ?? 'unknown')}. Its MCP: ${mcpUrl(String(r.address))} (in Claude Code: ${mcpName(String(r.slug))}). ` +
      'Use it, or resize, start, stop or delete it.',
    isError: false,
    state: 'exists',
    next: { action: 'show' },
    mcp_url: mcpUrl(String(r.address)),
    rrotor: r,
  }
}

function sizeNeeded(plans: HostedPlan[], asked: string, next: HostingNext | null): HostingResult {
  if (!plans.length) return { ...HOSTING_OFF, text: 'No hosted plans are sold on this server now: a hosted rrotor cannot be made. Call show later.' }
  const how = next ? ` Call again with one of them, or leave size out for ${String(next.size)}: ${callSaid(next)}.` : ''
  return { text: `${asked} is not a size. Sizes: ${sizesSaid(plans)}.${how}`, isError: true, state: 'size_needed', next }
}

/** Show: whether the org has one, its state and address, and the one-line next step to make one. */
export async function showHosting(gh: Host): Promise<HostingResult> {
  try {
    const [h, plans] = await Promise.all([hosting(gh), hostedPlans(gh)])
    const r = h.rrotor ? obj(h.rrotor) : null
    if (r) return { text: `${hasOne(r)}\n${hostedLine(r)}`, isError: false, state: 'hosted', next: null, mcp_url: mcpUrl(String(r.address)), rrotor: r }
    if (h.on === false) {
      return { text: 'Your org has no hosted rrotor.\nGlyphh hosting is off on this server now: a hosted rrotor cannot be made, resized or started.', isError: false, state: 'none', next: null, rrotor: null }
    }
    const { plan } = createPlan(plans, undefined, h.plan_size)
    const make = plan
      ? `To make one: create. It is ${perMonth(plan)} unless another size is asked, at an address made from your org's name unless a slug is (/glyphh host create [<slug>] [<size>]).`
      : 'No hosted plans are sold on this server now.'
    return {
      text: `Your org has no hosted rrotor.\n${make}\nHosted plans, each a paid monthly plan: ${sizesSaid(plans)}.`,
      isError: false,
      state: 'none',
      next: plan ? { action: 'create' } : null,
      rrotor: null,
    }
  } catch (err) {
    return fail(err)
  }
}

/** The org moved to `plan`: with the card on file, or Stripe Checkout's page opened (the answer's `url`). */
async function moveToPlan(gh: Host, plan: HostedPlan, next: HostingNext, surface?: RenderSurface): Promise<HostingResult | null> {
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
    text: `${priced(plan)} starts with a checkout. ${where}; once it is paid, create again to make the hosted rrotor: ${callSaid(next)}.`,
    isError: false,
    state: 'checkout',
    next,
    url,
  }
}

/** Connected in Claude Code as the self-hosted rrotor is: user scope, at its /mcp; no token, its people sign in
 *  through Glyphh (Claude Code asks at /mcp). False where `claude` could not do it. */
export async function connectHosted(gh: Host, slug: string, address: string): Promise<boolean> {
  const name = mcpName(slug)
  try {
    await gh.process.run(['claude', 'mcp', 'remove', '--scope', 'user', name]).catch(() => undefined)
    const r = await gh.process.run(['claude', 'mcp', 'add', '--transport', 'http', '--scope', 'user', name, mcpUrl(address)])
    return r.exitCode === 0
  } catch {
    return false
  }
}

async function answers(gh: Host, address: string): Promise<boolean> {
  try {
    return (await gh.http.fetch(`${bare(address)}/healthz`, { method: 'GET' })).ok
  } catch {
    return false
  }
}

/** Waits for a made rrotor to answer at its address (its /healthz), looking every POLL_MS for up to `ms`. */
export async function waitRunning(gh: Host, address: string, ms = WAIT_MS): Promise<boolean> {
  const until = (await gh.clock.now()) + ms
  for (;;) {
    if (await answers(gh, address)) return true
    if ((await gh.clock.now()) + POLL_MS > until) return false
    await new Promise<void>(done => gh.clock.after(POLL_MS, done))
  }
}

const SLUG = /^[a-z0-9](?:[a-z0-9]|-(?!-)){1,38}[a-z0-9]$/

const badSlug = (slug: string): HostingResult => ({
  text: `${slug} is not an address: 3 to 40 of a-z, 0-9 and -, starting and ending with a letter or digit, no --.`,
  isError: true,
  state: 'refused',
  next: null,
})

/** Create: the plan first (changed, or a checkout), then the rrotor, waited for until it answers, then its
 *  connection in Claude Code. */
export async function createHosted(gh: Host, input: { slug?: string; size?: string }, surface?: RenderSurface): Promise<HostingResult> {
  try {
    const slug = input.slug?.trim().toLowerCase() || undefined
    if (slug && !SLUG.test(slug)) return badSlug(slug)
    const [h, plans] = await Promise.all([hosting(gh), hostedPlans(gh)])
    if (h.rrotor) return exists(obj(h.rrotor))
    if (h.on === false) return HOSTING_OFF
    const { plan } = createPlan(plans, input.size, h.plan_size)
    if (!plan) {
      const fallback = createPlan(plans, undefined, h.plan_size).plan
      return sizeNeeded(plans, String(input.size ?? 'No size'), fallback ? nextCreate(slug, fallback.size, false) : null)
    }
    if (h.plan_size !== plan.size) {
      const checkout = await moveToPlan(gh, plan, nextCreate(slug, plan.size, true), surface)
      if (checkout) return checkout
    }
    const made = await api<Json>(gh, 'POST', '/v1/hosting/rrotor', slug ? { slug } : {})
    const address = bare(String(made.address ?? ''))
    const madeSlug = String(made.slug ?? slug ?? '')
    const running = await waitRunning(gh, address)
    const now = running ? made : obj((await hosting(gh).catch(() => ({}) as Json)).rrotor ?? made)
    const connected = await connectHosted(gh, madeSlug, address)
    const how = connected
      ? `Connected in Claude Code as ${mcpName(madeSlug)}: open /mcp and sign in through Glyphh to load its tools.`
      : `Connect it in Claude Code yourself: ${mcpAddCommand(madeSlug, address)}, then sign in through Glyphh at /mcp.`
    const where = `at ${address} on ${priced(plan)}. Its MCP: ${mcpUrl(address)}.`
    const said = running
      ? `Hosted rrotor ${madeSlug} is running ${where}`
      : `Hosted rrotor ${madeSlug} is made ${where} It does not answer yet after ${Math.round(WAIT_MS / 60_000)} minutes ` +
        `(${String(now.state ?? 'starting')}): call show in a minute to see it running.`
    return {
      text: `${said}\n${how}`,
      isError: false,
      state: 'created',
      running,
      next: running ? null : { action: 'show' },
      mcp_url: mcpUrl(address),
      rrotor: now,
    }
  } catch (err) {
    return fail(err)
  }
}

/** Resize: the org's subscription moved to the size's plan (prorated) and the machine with it; Fly restarts it. */
export async function resizeHosted(gh: Host, size: string | undefined): Promise<HostingResult> {
  try {
    const plans = await hostedPlans(gh)
    const plan = planFor(plans, size)
    if (!plan) return { text: `Say a size: ${sizesSaid(plans)}.`, isError: true, state: 'size_needed', next: { action: 'resize', agreed: true } }
    const r = await api<Json>(gh, 'POST', '/v1/hosting/rrotor/resize', { plan: plan.name })
    return { text: `Resized to ${plan.size} on ${priced(plan)}, prorated; Fly restarts it.\n${hostedLine(r)}`, isError: false, state: 'resized', next: null, rrotor: r }
  } catch (err) {
    return fail(err)
  }
}

export async function startHosted(gh: Host): Promise<HostingResult> {
  try {
    const r = await api<Json>(gh, 'POST', '/v1/hosting/rrotor/start')
    return { text: `Started.\n${hostedLine(r)}`, isError: false, state: 'started', next: null, rrotor: r }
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
      next: null,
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
    if (!h.rrotor) return { text: 'Your org has no hosted rrotor.', isError: true, state: 'none', next: null }
    const r = obj(h.rrotor)
    const slug = String(r.slug)
    const typed = String(confirm ?? '').trim()
    if (typed !== slug) {
      const said = typed ? `${typed} is not its name. ` : ''
      return {
        text: `${said}Deleting ${slug} takes its programs, data, volume and snapshots for good. To confirm, type its name: /glyphh host delete ${slug}`,
        isError: !!typed,
        state: 'confirm_needed',
        next: null,
        rrotor: r,
      }
    }
    await api(gh, 'DELETE', `/v1/hosting/rrotor?confirm=${enc(slug)}`)
    await gh.process.run(['claude', 'mcp', 'remove', '--scope', 'user', mcpName(slug)]).catch(() => undefined)
    const me = await api<Json>(gh, 'GET', '/v1/me').catch(() => ({}) as Json)
    const plan = String(obj(me.plan).name ?? '')
    const still = plan.startsWith('Hosted') ? ` Your plan is still ${plan}: change it with /glyphh billing if you no longer want it.` : ''
    return {
      text: `Deleted ${slug}: its machine, volume and snapshots are gone, and ${mcpName(slug)} is removed from Claude Code.${still}`,
      isError: false,
      state: 'deleted',
      next: null,
      rrotor: null,
    }
  } catch (err) {
    return fail(err)
  }
}

/** Create from Claude without the person's yes: exactly what will happen and what it costs, and the call to make
 *  once they say yes. Never a bare plan list. */
async function createAgreement(gh: Host, input: Partial<HostingInput>): Promise<HostingResult> {
  const slug = input.slug?.trim().toLowerCase() || undefined
  if (slug && !SLUG.test(slug)) return badSlug(slug)
  const [h, plans, me] = await Promise.all([hosting(gh), hostedPlans(gh), api<Json>(gh, 'GET', '/v1/me').catch(() => ({}) as Json)])
  if (h.rrotor) return exists(obj(h.rrotor))
  if (h.on === false) return HOSTING_OFF
  const { plan, how } = createPlan(plans, input.size, h.plan_size)
  if (!plan) {
    const fallback = createPlan(plans, undefined, h.plan_size).plan
    return sizeNeeded(plans, String(input.size ?? 'No size'), fallback ? nextCreate(slug, fallback.size, false) : null)
  }
  const org = obj(me.org)
  const named = slug ?? (org.name ? slugOf(String(org.name)) : '')
  const address = named ? `${named}.glyphh.app` : "an address made from your org's name (<slug>.glyphh.app)"
  const sizeSaid = how === 'asked' ? '' : how === 'plan' ? ' (the size your plan sells)' : ` (${plan.size}: no size was asked)`
  const slugSaid = slug || !named ? '' : " (made from your org's name; give a slug for another)"
  const pays =
    h.plan_size === plan.size
      ? `your org is on ${plan.name} already, so its plan does not change`
      : org.billing_status === 'active'
        ? 'charged to the card on file'
        : 'paid through a checkout page that opens next'
  const next = nextCreate(slug, plan.size, true)
  const price = plan.price_cents === null ? 'by contract' : `${money(plan.price_cents)}/month`
  return {
    text:
      `Will make ${address}${slugSaid} on ${plan.name}${sizeSaid}, ${price}, ${pays}. ` +
      'Ask the person; once they say yes, call again with action create, agreed: true (and the same slug/size): ' +
      `${callSaid(next)}.`,
    isError: false,
    state: 'agreement_needed',
    next,
  }
}

/** Resize from Claude without the person's yes: the new plan, its price, and the call to make once they say yes. */
async function resizeAgreement(gh: Host, input: Partial<HostingInput>): Promise<HostingResult> {
  const plans = await hostedPlans(gh)
  const plan = planFor(plans, input.size)
  if (!plan) {
    return { text: `Ask the person which size: ${sizesSaid(plans)}. Then call resize with it and agreed: true once they say yes to its price.`, isError: true, state: 'size_needed', next: { action: 'resize', agreed: true } }
  }
  const next: HostingNext = { action: 'resize', size: plan.size, agreed: true }
  return {
    text: `Will move your org to ${perMonth(plan)}, prorated, charged to the card on file; Fly restarts it. Ask the person; once they say yes, call again: ${callSaid(next)}.`,
    isError: false,
    state: 'agreement_needed',
    next,
  }
}

/** Claude's tool: create and resize change what the org pays, so they wait for the person's yes to the price. */
export async function hostingTool(gh: Host, input: Partial<HostingInput>, surface?: RenderSurface): Promise<HostingResult> {
  const action = String(input.action ?? 'show') as HostingAction
  if (!ACTIONS.includes(action)) return { text: `action is one of ${ACTIONS.join(', ')}.`, isError: true, state: 'refused', next: null }
  if ((action === 'create' || action === 'resize') && input.agreed !== true) {
    try {
      return await (action === 'create' ? createAgreement(gh, input) : resizeAgreement(gh, input))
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
