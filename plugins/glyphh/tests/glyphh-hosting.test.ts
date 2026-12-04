// The org's Glyphh-hosted rrotor (hooks/glyphh/hosting.ts): shown with the hosted plans' prices; made on a hosted
// plan (changed first with the card on file, or a checkout opened), then connected in Claude Code at its /mcp;
// resized, started, stopped, and deleted only with its slug typed again. `/glyphh host ...` and Claude's tool.
import { expect, test } from 'claude-code/testing'

import { signedIn } from '../hooks/glyphh/account'
import { glyphhCommand } from '../hooks/glyphh/command'
import * as H from '../hooks/glyphh/hosting'
import { fakeHost } from './fake-host'

async function signedInHost(opts: { surface?: 'desktop' | 'terminal' } = {}) {
  const w = fakeHost(opts)
  await signedIn(w.gh, 'i1', w.server.TOKEN)
  w.s.hosting = true
  return w
}

const host = async (w: ReturnType<typeof fakeHost>, args: string) => (await glyphhCommand(w.gh, `host ${args}`)).text
const mcpRuns = (w: ReturnType<typeof fakeHost>) => w.argvs.filter(a => a[0] === 'claude').map(a => a.join(' '))

test('hosting: show says there is none and lists the hosted plans with their monthly prices', async () => {
  const w = await signedInHost()
  expect(await host(w, '')).toBe(
    'No hosted rrotor in your org yet.\n' +
      'Hosted plans, each a paid monthly plan: micro: Hosted Micro ($29.99 a month); small: Hosted Small ($99 a month); ' +
      'standard: Hosted Standard ($199 a month); performance: Hosted Performance ($399 a month).\n' +
      'Make one: /glyphh host create [<slug>] <size> (its address is <slug>.glyphh.app).',
  )
  expect(await host(w, 'show')).toStartWith('No hosted rrotor in your org yet.')
  w.s.hosting = false
  expect(await host(w, 'show')).toBe('No hosted rrotor in your org yet.\nGlyphh hosting is off on this server now: a hosted rrotor cannot be made, resized or started.')
})

test('hosting: create with the card on file changes the plan first, makes it, and connects it in Claude Code', async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  w.s.plan = 'Pro'
  expect(await host(w, 'create acme micro')).toBe(
    'Hosted rrotor acme made at https://acme.glyphh.app on Hosted Micro ($29.99 a month).\n' +
      'Connected in Claude Code as rrotor-acme: open /mcp and sign in through Glyphh to load its tools.',
  )
  const paths = w.s.calls.filter(c => c.method === 'POST').map(c => `${c.path} ${JSON.stringify(c.body)}`)
  expect(paths).toEqual(['/v1/billing/plan {"plan":"Hosted Micro"}', '/v1/hosting/rrotor {"slug":"acme"}'])
  expect(w.s.plan).toBe('Hosted Micro')
  expect(mcpRuns(w)).toEqual([
    'claude mcp remove --scope user rrotor-acme',
    'claude mcp add --transport http --scope user rrotor-acme https://acme.glyphh.app/mcp',
  ])
  // No token in the connection: its people sign in through Glyphh.
  expect(mcpRuns(w).join(' ')).not.toContain('Authorization')
  expect(await host(w, 'show')).toStartWith('Hosted rrotor acme at https://acme.glyphh.app: started, micro (1 shared CPU, 1 GB, 5 GB volume, stops when idle)')
  expect(await host(w, 'create other small')).toStartWith('Your org has its hosted rrotor already (one an org).')
})

test('hosting: an org already on the hosted plan is not moved again; the slug can be left to the server', async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  w.s.plan = 'Hosted Small'
  expect(await host(w, 'create')).toStartWith('Hosted rrotor glyphh made at https://glyphh.glyphh.app on Hosted Small ($99 a month).')
  expect(w.s.calls.some(c => c.path === '/v1/billing/plan')).toBe(false)
})

test('hosting: an org not subscribed gets the checkout opened, and nothing is made until it is paid', async () => {
  const w = await signedInHost()
  expect(await host(w, 'create acme standard')).toBe(
    'Hosted Standard ($199 a month) starts with a checkout. Checkout is open in the browser pane; once it is paid, ask again to make the hosted rrotor.',
  )
  expect(w.opened).toEqual(['https://checkout.stripe.test/c1'])
  expect(w.s.calls.find(c => c.path === '/v1/billing/checkout')?.body).toEqual({ plan: 'Hosted Standard' })
  expect(w.s.hosted).toBeNull()
  const t = await signedInHost({ surface: 'terminal' })
  expect(await host(t, 'create acme micro')).toBe(
    'Hosted Micro ($29.99 a month) starts with a checkout. Open the checkout: https://checkout.stripe.test/c1; once it is paid, ask again to make the hosted rrotor.',
  )
})

test("hosting: a bad size or address, hosting off, and the server's refusals are said plainly", async () => {
  const w = await signedInHost()
  w.s.billingStatus = 'active'
  expect(await host(w, 'create acme')).toStartWith('Say a size: micro: Hosted Micro ($29.99 a month);')
  expect(await host(w, 'create -bad- micro')).toBe('-bad- is not an address: 3 to 40 of a-z, 0-9 and -, starting and ending with a letter or digit, no --.')
  expect(await host(w, 'create taken micro')).toBe('taken.glyphh.app is taken. (trace tr-1)')
  expect(await host(w, 'resize huge')).toStartWith('Say a size:')
  w.s.hosting = false
  expect(await host(w, 'create acme micro')).toBe('Glyphh hosting is off on this server now: a hosted rrotor cannot be made.')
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
  expect(first).toMatchObject({ state: 'agreement_needed', isError: false })
  expect(first.text).toStartWith('This costs money: it moves your org to Hosted Micro ($29.99 a month), a paid monthly plan')
  expect(w.s.calls.some(c => c.method === 'POST')).toBe(false)
  expect(await H.hostingTool(w.gh, { action: 'create', slug: 'acme', size: 'micro', agreed: true })).toMatchObject({ state: 'created', isError: false })
  expect((await H.hostingTool(w.gh, { action: 'resize', size: 'small' })).state).toBe('agreement_needed')
  expect((await H.hostingTool(w.gh, { action: 'delete' })).state).toBe('confirm_needed')
  expect((await H.hostingTool(w.gh, { action: 'show' })).rrotor).toMatchObject({ slug: 'acme', address: 'https://acme.glyphh.app' })
  expect((await H.hostingTool(w.gh, { action: 'reboot' as never })).text).toBe('action is one of show, create, resize, start, stop, delete.')
  expect((await H.hostingTool(w.gh, { action: 'delete', confirm: 'acme' })).state).toBe('deleted')
})

test('hosting: the plan a size names, and a few words parsed', () => {
  const plans = [{ name: 'Hosted Micro', size: 'micro', price_cents: 2999 }]
  expect(H.planFor(plans, 'Hosted Micro')?.size).toBe('micro')
  expect(H.planFor(plans, 'hosted-micro')?.size).toBe('micro')
  expect(H.planFor(plans, 'MICRO')?.size).toBe('micro')
  expect(H.planFor(plans, 'small')).toBeUndefined()
  expect(H.money(2999)).toBe('$29.99')
  expect(H.money(9900)).toBe('$99')
  expect(H.parseHostCommand('create micro acme')).toEqual({ action: 'create', size: 'micro', slug: 'acme' })
  expect(H.parseHostCommand('delete acme')).toEqual({ action: 'delete', confirm: 'acme' })
  expect(H.parseHostCommand('')).toEqual({ action: 'show' })
  expect(H.parseHostCommand('explode')).toBeNull()
})
