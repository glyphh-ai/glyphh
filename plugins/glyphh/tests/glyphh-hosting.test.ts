// The org's Glyphh-hosted rrotor (hooks/glyphh/hosting.ts): shown plainly (whether there is one, its state and
// address, the next step); made on a hosted plan (changed first with the card on file, or a checkout opened), with
// the size and slug defaulted, waited for until it answers, then connected in Claude Code at its /mcp; resized,
// started, stopped, and deleted only with its slug typed again. `/glyphh host ...` and Claude's tool, whose every
// answer that is not the end names the exact call to make next.
import { expect, test } from 'claude-code/testing'

import { signedIn } from '../hooks/glyphh/account'
import { glyphhCommand } from '../hooks/glyphh/command'
import * as H from '../hooks/glyphh/hosting'
import { fakeHost, settle } from './fake-host'

async function signedInHost(opts: { surface?: 'desktop' | 'terminal' } = {}) {
  const w = fakeHost(opts)
  await signedIn(w.gh, 'i1', w.server.TOKEN)
  w.s.hosting = true
  return w
}

const host = async (w: ReturnType<typeof fakeHost>, args: string) => (await glyphhCommand(w.gh, `host ${args}`)).text
const mcpRuns = (w: ReturnType<typeof fakeHost>) => w.argvs.filter(a => a[0] === 'claude').map(a => a.join(' '))
const posts = (w: ReturnType<typeof fakeHost>) => w.s.calls.filter(c => c.method === 'POST').map(c => `${c.path} ${JSON.stringify(c.body)}`)

/** Runs `p` while moving the clock a poll at a time, as the minutes pass. */
async function withClock<T>(w: ReturnType<typeof fakeHost>, p: Promise<T>): Promise<T> {
  let done = false
  void p.finally(() => (done = true))
  for (let i = 0; i < 100 && !done; i++) {
    await settle()
    if (!done) await w.advance(H.POLL_MS)
  }
  return p
}

test('hosting: show says plainly there is none, the one-line next step, and the plans with their prices', async () => {
  const w = await signedInHost()
  expect(await host(w, '')).toBe(
    'Your org has no hosted rrotor.\n' +
      "To make one: create. It is Hosted Micro, $29.99/month unless another size is asked, at an address made from your org's name unless a slug is (/glyphh host create [<slug>] [<size>]).\n" +
      'Hosted plans, each a paid monthly plan: micro: Hosted Micro ($29.99 a month); small: Hosted Small ($99 a month); ' +
      'standard: Hosted Standard ($199 a month); performance: Hosted Performance ($399 a month).',
  )
  expect(await H.hostingTool(w.gh, { action: 'show' })).toMatchObject({ state: 'none', isError: false, next: { action: 'create' } })
  w.s.billingStatus = 'active'
  w.s.plan = 'Hosted Small'
  expect(await host(w, 'show')).toStartWith('Your org has no hosted rrotor.\nTo make one: create. It is Hosted Small, $99/month unless')
  w.s.hosting = false
  expect(await host(w, 'show')).toBe('Your org has no hosted rrotor.\nGlyphh hosting is off on this server now: a hosted rrotor cannot be made, resized or started.')
})

test('hosting: show with one says it has one, its state, address and MCP', async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  w.s.plan = 'Hosted Micro'
  await host(w, 'create acme')
  const shown = await H.hostingTool(w.gh, { action: 'show' })
  expect(shown).toMatchObject({ state: 'hosted', isError: false, next: null, mcp_url: 'https://acme.glyphh.app/mcp' })
  expect(shown.text).toStartWith(
    'Your org has a hosted rrotor: acme at https://acme.glyphh.app, started. Its MCP: https://acme.glyphh.app/mcp.\n' +
      'Hosted rrotor acme at https://acme.glyphh.app: started, micro (1 shared CPU, 1 GB, 5 GB volume, stops when idle)',
  )
})

test('hosting: the phone: create with no size and no yes answers the price and the next call, which creates', async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  w.s.plan = 'Pro'
  const first = await H.hostingTool(w.gh, { action: 'create' })
  expect(first).toEqual({
    text:
      "Will make glyphh.glyphh.app (made from your org's name; give a slug for another) on Hosted Micro (micro: no size was asked), " +
      '$29.99/month, charged to the card on file. Ask the person; once they say yes, call again with action create, agreed: true ' +
      '(and the same slug/size): {"action":"create","size":"micro","agreed":true}.',
    isError: false,
    state: 'agreement_needed',
    next: { action: 'create', size: 'micro', agreed: true },
  })
  expect(posts(w)).toEqual([])
  const made = await H.hostingTool(w.gh, first.next!)
  expect(made).toMatchObject({ state: 'created', isError: false, running: true, next: null, mcp_url: 'https://glyphh.glyphh.app/mcp' })
  expect(made.text).toBe(
    'Hosted rrotor glyphh is running at https://glyphh.glyphh.app on Hosted Micro ($29.99 a month). Its MCP: https://glyphh.glyphh.app/mcp.\n' +
      'Connected in Claude Code as rrotor-glyphh: open /mcp and sign in through Glyphh to load its tools.',
  )
  expect(posts(w)).toEqual(['/v1/billing/plan {"plan":"Hosted Micro"}', '/v1/hosting/rrotor {}'])
  expect(w.s.calls.some(c => c.path === '/healthz')).toBe(true)
})

test("hosting: create's yes names the slug and size asked, the plan's own size, and an org on that plan already", async () => {
  const w = await signedInHost()
  const asked = await H.hostingTool(w.gh, { action: 'create', slug: 'acme', size: 'standard' })
  expect(asked.text).toStartWith('Will make acme.glyphh.app on Hosted Standard, $199/month, paid through a checkout page that opens next. Ask the person;')
  expect(asked.next).toEqual({ action: 'create', slug: 'acme', size: 'standard', agreed: true })
  w.s.billingStatus = 'active'
  w.s.plan = 'Hosted Small'
  const onPlan = await H.hostingTool(w.gh, { action: 'create' })
  expect(onPlan.text).toStartWith(
    "Will make glyphh.glyphh.app (made from your org's name; give a slug for another) on Hosted Small (the size your plan sells), $99/month, your org is on Hosted Small already, so its plan does not change.",
  )
  expect(onPlan.next).toEqual({ action: 'create', size: 'small', agreed: true })
})

test('hosting: create with the card on file changes the plan first, makes it, and connects it in Claude Code', async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  w.s.plan = 'Pro'
  expect(await host(w, 'create acme micro')).toBe(
    'Hosted rrotor acme is running at https://acme.glyphh.app on Hosted Micro ($29.99 a month). Its MCP: https://acme.glyphh.app/mcp.\n' +
      'Connected in Claude Code as rrotor-acme: open /mcp and sign in through Glyphh to load its tools.',
  )
  expect(posts(w)).toEqual(['/v1/billing/plan {"plan":"Hosted Micro"}', '/v1/hosting/rrotor {"slug":"acme"}'])
  expect(w.s.plan).toBe('Hosted Micro')
  expect(mcpRuns(w)).toEqual([
    'claude mcp remove --scope user rrotor-acme',
    'claude mcp add --transport http --scope user rrotor-acme https://acme.glyphh.app/mcp',
  ])
  // No token in the connection: its people sign in through Glyphh.
  expect(mcpRuns(w).join(' ')).not.toContain('Authorization')
  const again = await H.hostingTool(w.gh, { action: 'create', size: 'small', agreed: true })
  expect(again).toMatchObject({ state: 'exists', isError: false, next: { action: 'show' }, mcp_url: 'https://acme.glyphh.app/mcp' })
  expect(again.text).toStartWith('Your org has its hosted rrotor already (one an org), so there is nothing to make: acme at https://acme.glyphh.app, started.')
  expect((await H.hostingTool(w.gh, { action: 'create' })).state).toBe('exists')
})

test('hosting: an org already on the hosted plan is not moved again; size and slug can be left out', async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  w.s.plan = 'Hosted Small'
  expect(await host(w, 'create')).toStartWith('Hosted rrotor glyphh is running at https://glyphh.glyphh.app on Hosted Small ($99 a month).')
  expect(w.s.calls.some(c => c.path === '/v1/billing/plan')).toBe(false)
})

test('hosting: create waits for it to answer, and says so when it has not after two minutes', async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  w.s.hostedBooting = 3
  const r = await withClock(w, H.hostingTool(w.gh, { action: 'create', slug: 'acme', agreed: true }))
  expect(r).toMatchObject({ state: 'created', running: true, next: null })
  expect(w.s.calls.filter(c => c.path === '/healthz')).toHaveLength(4)

  const slow = await signedInHost()
  slow.s.billingStatus = 'active'
  slow.s.hostedBooting = 1000
  const late = await withClock(slow, H.hostingTool(slow.gh, { action: 'create', slug: 'acme', agreed: true }))
  expect(late).toMatchObject({ state: 'created', running: false, isError: false, next: { action: 'show' }, mcp_url: 'https://acme.glyphh.app/mcp' })
  expect(late.text).toStartWith(
    'Hosted rrotor acme is made at https://acme.glyphh.app on Hosted Micro ($29.99 a month). Its MCP: https://acme.glyphh.app/mcp. ' +
      'It does not answer yet after 2 minutes (started): call show in a minute to see it running.\nConnected in Claude Code as rrotor-acme',
  )
  expect(slow.s.calls.filter(c => c.path === '/healthz').length).toBe(H.WAIT_MS / H.POLL_MS + 1)
})

test('hosting: an org not subscribed gets the checkout opened, with the call to make once it is paid', async () => {
  const w = await signedInHost()
  expect(await host(w, 'create acme standard')).toBe(
    'Hosted Standard ($199 a month) starts with a checkout. Checkout is open in the browser pane; once it is paid, create again to make ' +
      'the hosted rrotor: {"action":"create","slug":"acme","size":"standard","agreed":true}.',
  )
  expect(w.opened).toEqual(['https://checkout.stripe.test/c1'])
  expect(w.s.calls.find(c => c.path === '/v1/billing/checkout')?.body).toEqual({ plan: 'Hosted Standard' })
  expect(w.s.hosted).toBeNull()
  const t = await signedInHost({ surface: 'terminal' })
  const r = await H.hostingTool(t.gh, { action: 'create', agreed: true })
  expect(r).toMatchObject({ state: 'checkout', url: 'https://checkout.stripe.test/c1', next: { action: 'create', size: 'micro', agreed: true } })
  expect(r.text).toStartWith('Hosted Micro ($29.99 a month) starts with a checkout. Open the checkout: https://checkout.stripe.test/c1; once it is paid')
  // Paid: the org is on the plan, and the same call makes it.
  t.s.billingStatus = 'active'
  t.s.plan = 'Hosted Micro'
  expect(await H.hostingTool(t.gh, r.next!)).toMatchObject({ state: 'created', running: true })
})

test("hosting: a bad size names the sizes and the call with the default; hosting off and the server's refusals are said plainly", async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  const bad = await H.hostingTool(w.gh, { action: 'create', slug: 'acme', size: 'huge' })
  expect(bad).toMatchObject({ state: 'size_needed', isError: true, next: { action: 'create', slug: 'acme', size: 'micro' } })
  expect(bad.text).toStartWith('huge is not a size. Sizes: micro: Hosted Micro ($29.99 a month);')
  expect(bad.text).toEndWith('Call again with one of them, or leave size out for micro: {"action":"create","slug":"acme","size":"micro"}.')
  expect((await H.hostingTool(w.gh, bad.next!)).state).toBe('agreement_needed')
  expect(await host(w, 'create -bad- micro')).toBe('-bad- is not an address: 3 to 40 of a-z, 0-9 and -, starting and ending with a letter or digit, no --.')
  expect((await H.hostingTool(w.gh, { action: 'create', slug: '-bad-' })).state).toBe('refused')
  expect(await host(w, 'create taken micro')).toBe('taken.glyphh.app is taken. (trace tr-1)')
  expect(await host(w, 'resize huge')).toStartWith('Say a size:')
  w.s.hosting = false
  expect(await host(w, 'create acme micro')).toBe(
    'Glyphh hosting is off on this server now: a hosted rrotor cannot be made. Nothing to do now; call show later to see whether it is back.',
  )
  expect(await H.hostingTool(w.gh, { action: 'create' })).toMatchObject({ state: 'hosting_off', next: { action: 'show' } })
  expect(await host(w, 'start')).toBe('Your org has no hosted rrotor. (trace tr-1)')
  expect(await host(w, 'nonsense')).toBe(`Usage: ${H.USAGE_HOST}`)
  expect((await glyphhCommand(fakeHost().gh, 'host show')).text).toStartWith('Sign in to Glyphh first: /glyphh signin')
  w.s.role = 'member'
  expect(await host(w, 'stop')).toBe("Only your org's admin can do that. (trace tr-1)")
})

test('hosting: resize moves the plan and the machine; start and stop say what they did', async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  w.s.plan = 'Hosted Micro'
  await host(w, 'create acme micro')
  expect(await host(w, 'resize hosted performance')).toStartWith(
    'Resized to performance on Hosted Performance ($399 a month), prorated; Fly restarts it.\nHosted rrotor acme at https://acme.glyphh.app: started, performance',
  )
  expect(w.s.calls.find(c => c.path === '/v1/hosting/rrotor/resize')?.body).toEqual({ plan: 'Hosted Performance' })
  expect(await host(w, 'stop')).toStartWith('Stopped: its running time stops counting, its volume is still charged')
  expect(w.s.hosted?.state).toBe('stopped')
  expect(await host(w, 'start')).toStartWith('Started.\nHosted rrotor acme at https://acme.glyphh.app: started')
})

test('hosting: delete only with its name typed again, then it leaves Claude Code and the plan is said', async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  w.s.plan = 'Hosted Micro'
  await host(w, 'create acme micro')
  expect(await host(w, 'delete')).toBe('Deleting acme takes its programs, data, volume and snapshots for good. To confirm, type its name: /glyphh host delete acme')
  expect(await host(w, 'delete acne')).toStartWith('acne is not its name. Deleting acme')
  expect(w.s.calls.some(c => c.method === 'DELETE')).toBe(false)
  expect(await host(w, 'delete acme')).toBe(
    'Deleted acme: its machine, volume and snapshots are gone, and rrotor-acme is removed from Claude Code. ' +
      'Your plan is still Hosted Micro: change it with /glyphh billing if you no longer want it.',
  )
  expect(w.s.calls.find(c => c.method === 'DELETE')?.query).toEqual({ confirm: 'acme' })
  expect(mcpRuns(w).pop()).toBe('claude mcp remove --scope user rrotor-acme')
  expect(w.s.hosted).toBeNull()
})

test("hosting: Claude's tool asks for the person's yes to the price before create or resize, and the typed name to delete", async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  const first = await H.hostingTool(w.gh, { action: 'create', slug: 'acme', size: 'micro' })
  expect(first).toMatchObject({ state: 'agreement_needed', isError: false, next: { action: 'create', slug: 'acme', size: 'micro', agreed: true } })
  expect(first.text).toStartWith('Will make acme.glyphh.app on Hosted Micro, $29.99/month, charged to the card on file.')
  expect(w.s.calls.some(c => c.method === 'POST')).toBe(false)
  expect(await H.hostingTool(w.gh, first.next!)).toMatchObject({ state: 'created', isError: false })
  const resize = await H.hostingTool(w.gh, { action: 'resize', size: 'small' })
  expect(resize).toMatchObject({ state: 'agreement_needed', next: { action: 'resize', size: 'small', agreed: true } })
  expect(resize.text).toStartWith('Will move your org to Hosted Small, $99/month, prorated, charged to the card on file;')
  expect(await H.hostingTool(w.gh, { action: 'resize' })).toMatchObject({ state: 'size_needed', next: { action: 'resize', agreed: true } })
  expect(await H.hostingTool(w.gh, resize.next!)).toMatchObject({ state: 'resized' })
  expect((await H.hostingTool(w.gh, { action: 'delete' })).state).toBe('confirm_needed')
  expect((await H.hostingTool(w.gh, { action: 'show' })).rrotor).toMatchObject({ slug: 'acme', address: 'https://acme.glyphh.app' })
  expect((await H.hostingTool(w.gh, { action: 'reboot' as never })).text).toBe('action is one of show, create, resize, start, stop, delete.')
  expect((await H.hostingTool(w.gh, { action: 'delete', confirm: 'acme' })).state).toBe('deleted')
})

test('hosting: the plan a size names, the size create uses, the slug from the org name, and a few words parsed', () => {
  const plans = [
    { name: 'Hosted Micro', size: 'micro', price_cents: 2999 },
    { name: 'Hosted Small', size: 'small', price_cents: 9900 },
  ]
  expect(H.planFor(plans, 'Hosted Micro')?.size).toBe('micro')
  expect(H.planFor(plans, 'hosted-micro')?.size).toBe('micro')
  expect(H.planFor(plans, 'MICRO')?.size).toBe('micro')
  expect(H.planFor(plans, 'large')).toBeUndefined()
  expect(H.createPlan(plans, undefined, null)).toEqual({ plan: plans[0], how: 'default' })
  expect(H.createPlan(plans, undefined, 'small')).toEqual({ plan: plans[1], how: 'plan' })
  expect(H.createPlan(plans, 'small', null)).toEqual({ plan: plans[1], how: 'asked' })
  expect(H.createPlan(plans, 'huge', null).plan).toBeUndefined()
  expect(H.slugOf('Acme, Inc.')).toBe('acme-inc')
  expect(H.money(2999)).toBe('$29.99')
  expect(H.money(9900)).toBe('$99')
  expect(H.parseHostCommand('create micro acme')).toEqual({ action: 'create', size: 'micro', slug: 'acme' })
  expect(H.parseHostCommand('create')).toEqual({ action: 'create', size: undefined, slug: undefined })
  expect(H.parseHostCommand('delete acme')).toEqual({ action: 'delete', confirm: 'acme' })
  expect(H.parseHostCommand('')).toEqual({ action: 'show' })
  expect(H.parseHostCommand('explode')).toBeNull()
})
