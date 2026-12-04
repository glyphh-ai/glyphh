// Glyphh's account, wired to the engine: the one file that holds `$` and the
// state atoms (the engine's scan reads them only here), handing the rest of
// hooks/glyphh a Host. Hooks: /glyphh, its panel and the session start
// (~/.glyphh).
import { atom, read, update } from 'claude-code'
import type { EngineInterface, On, RenderSurface } from 'claude-code'

import type { AppsView, AuthState, GlyphhNote, GlyphhSection, Json } from '../../types'
import { FIRST_VIEW } from './apps'
import { initAccount } from './account'
import { glyphhCommand, startGlyphh } from './command'
import { hostingTool, type HostingInput } from './hosting'
import { rrotorShown } from './shelved'
import type { Host } from './host'
import { InlineSignIn } from './inline'
import { Panel } from './panel'
import { beginSignIn } from './sections/signin'
import { userOf } from './shape'
import type { Ui } from './ui'

const auth = atom({ plugin: 'glyphh', key: 'auth' } as const, { status: 'out' } as AuthState)
const section = atom({ plugin: 'glyphh', key: 'section' } as const, 'account' as GlyphhSection)
const me = atom({ plugin: 'glyphh', key: 'me' } as const, null as Json | null)
const lists = atom({ plugin: 'glyphh', key: 'lists' } as const, {} as Record<string, Json[]>)
const note = atom({ plugin: 'glyphh', key: 'note' } as const, null as GlyphhNote | null)
const inviteLink = atom({ plugin: 'glyphh', key: 'inviteLink' } as const, null as string | null)
const apps = atom({ plugin: 'glyphh', key: 'apps' } as const, FIRST_VIEW as AppsView)

function hostState($: EngineInterface): Host['state'] {
  return {
    auth: { get: () => read($, auth), set: async fn => void (await update($, auth, fn)) },
    section: { get: () => read($, section), set: async fn => void (await update($, section, fn)) },
    me: { get: () => read($, me), set: async fn => void (await update($, me, fn)) },
    lists: { get: () => read($, lists), set: async fn => void (await update($, lists, fn)) },
    note: { get: () => read($, note), set: async fn => void (await update($, note, fn)) },
    inviteLink: { get: () => read($, inviteLink), set: async fn => void (await update($, inviteLink, fn)) },
    apps: { get: () => read($, apps), set: async fn => void (await update($, apps, fn)) },
  }
}

function host($: EngineInterface): Host {
  return {
    env: { home: () => $.env.get('HOME'), server: () => $.env.get('GLYPHH_SERVER_URL'), rrotor: () => $.env.get('GLYPHH_RROTOR') },
    http: { fetch: (url, init) => $.http.fetch(url, init) },
    fs: {
      read: async path => String(await $.fs.read(path)),
      readBytes: async path => (await $.fs.read(path, { as: 'bytes' })).base64,
      write: (path, text) => $.fs.write(path, text),
      exists: path => $.fs.exists(path),
      list: path => $.fs.list(path),
    },
    process: { run: (argv, init) => $.process.run(argv, init) },
    clock: { now: () => $.clock.now(), after: (ms, fn) => $.clock.after(ms, fn) },
    store: { get: key => $.store.get(key), set: (key, value) => $.store.set(key, value as never) },
    mcp: { call: (server, tool, args) => $.mcp.call(server, tool, args) },
    // Which surfaces this session draws on (session.surface is deprecated): the
    // desktop app's first; with none attached yet, no terminal program in the
    // environment means the desktop app.
    surface: async () => {
      const all = await $.session.surfaces().catch(() => [] as RenderSurface[])
      if (all.includes('desktop')) return 'desktop'
      if (all.length) return all[0] ?? null
      return (await $.env.get('TERM_PROGRAM').catch(() => 'x')) ? null : 'desktop'
    },
    copy: async (text, surface) => (await $.ui.copy({ text, surface })).isCopied,
    openPanel: async () => (await $.ui.open({ id: 'glyphh', title: 'Glyphh' })).isPlaced,
    // `void $.prompt.submit(...)`, not awaited: the prompt starts its own turn
    // once the session is idle.
    // Sent just after the hook that asks has finished: from inside a command.run
    // hook prompt.submit is refused (it would wait on the turn that hook holds).
    ask: async text => {
      $.clock.after(100, () => void $.prompt.submit({ text }).catch(async (err: unknown) => {
        const home = await $.env.get('HOME').catch(() => undefined)
        if (home) await $.fs.write(`${home}/.glyphh/ask-log.txt`, `${new Date().toISOString()} ${String(err).slice(0, 300)}\n`).catch(() => undefined)
      }))
    },
    pluginRoot: $.plugin.root,
    state: hostState($),
  }
}

async function start($: EngineInterface) {
  await startGlyphh(host($))
  // Apps and publish only while rrotor is shown (./shelved; it is unless GLYPHH_RROTOR=0).
  const shown = await rrotorShown(host($))
  const description = shown ? 'Glyphh: sign in, account, org, plan, billing, apps, publish, hosted rrotor' : 'Glyphh: sign in, account, org, plan, billing'
  const argumentHint = shown ? '[section | signin | signout | publish <file> | host ...]' : '[section | signin | signout]'
  await $.command
    .register({ name: 'glyphh', description, argumentHint })
    .catch(() => $.command.register({ name: 'glyphh-account', description }))
  // Claude's way in to the same sign-in: a tool of this mod's own; its result
  // draws the inline sign-in.
  await $.tool.register({
    name: 'glyphh_login',
    description:
      'Sign this device in to Glyphh: shows the sign-in inline in the chat (the code). Use when the user asks to sign in ' +
      'or log in to Glyphh. When it answers state "pending", open its url in the browser pane right away (Claude_Browser ' +
      'preview_start) and tell the user in one line to approve the code there. Says who is signed in already.',
    inputSchema: { type: 'object', properties: {} },
    isDeferred: false,
  })
  // The org's Glyphh-hosted rrotor (./hosting), while rrotor is shown.
  if (shown) {
    await $.tool.register({
      name: 'glyphh_hosting',
      description:
        "The org's Glyphh-hosted rrotor, run by Glyphh at https://<slug>.glyphh.app (one an org, on a paid monthly hosted " +
        'plan: Hosted Micro, Small, Standard or Performance). action show: it and the hosted plans with their prices. ' +
        "create {slug?, size}: moves the org to the size's plan (the card on file, or a checkout page it opens: then ask " +
        'again once paid), makes it, and connects it in Claude Code as rrotor-<slug> (signed in through Glyphh at /mcp). ' +
        'resize {size}: another hosted plan, prorated; Fly restarts it. start, stop. delete {confirm}: only with its slug ' +
        'typed by the person, never filled in by you. create and resize cost money: say the plan and its monthly price ' +
        'and get a yes first, then pass agreed: true. Use when the person asks to host a rrotor, make a rrotor on Glyphh, ' +
        'or show, resize, start, stop or delete their hosted rrotor.',
      inputSchema: {
        type: 'object',
        properties: {
          action: { type: 'string', enum: ['show', 'create', 'resize', 'start', 'stop', 'delete'] },
          slug: { type: 'string', description: 'create: its address, <slug>.glyphh.app; left out, made from the org name' },
          size: { type: 'string', enum: ['micro', 'small', 'standard', 'performance'], description: 'create and resize' },
          confirm: { type: 'string', description: 'delete: its slug, exactly as the person typed it' },
          agreed: { type: 'boolean', description: 'create and resize: the person said yes to the plan and its monthly price' },
        },
        required: ['action'],
      },
      isDeferred: false,
    })
  }
}

export function registerGlyphh(on: On) {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await start($)
    return started
  })

  // glyphh_login: start the sign-in (the login page opens in the browser pane,
  // inside the person's request, which auto mode accepts) and answer its state.
  on('tool.call', { tool: 'mcp__glyphh__glyphh_login' }, async $ => {
    const gh = host($)
    if ((await read($, auth)).status !== 'in') await beginSignIn(gh)
    const a = await read($, auth)
    const m = await read($, me)
    if (a.status === 'in') return { result: JSON.stringify({ state: 'signed_in', email: m ? userOf(m).email : undefined }) }
    if (a.status === 'pending') return { result: JSON.stringify({ state: 'pending', user_code: a.user_code, url: a.verification_uri_complete }) }
    return { result: JSON.stringify({ state: 'signed_out', error: a.error }) }
  })
  // glyphh_hosting: the org's hosted rrotor (./hosting), answered as JSON: {text, isError, state, url?, rrotor?}.
  on('tool.call', { tool: 'mcp__glyphh__glyphh_hosting' }, async ($, e) => {
    const gh = host($)
    if ((await read($, auth)).status !== 'in') await initAccount(gh, true).catch(() => undefined)
    if ((await read($, auth)).status !== 'in') {
      return { result: JSON.stringify({ state: 'signed_out', isError: true, text: 'Sign in to Glyphh first (the glyphh_login tool).' }) }
    }
    const r = await hostingTool(gh, (e.input ?? {}) as Partial<HostingInput>, (await gh.surface()) ?? undefined)
    return { result: JSON.stringify(r) }
  })
  // The inline sign-in, in place of the tool's result row and of
  // /glyphh login's reply row.
  on('ui.render', { component: 'ToolResult' }, async ($, e, next) => {
    if (e.props.tool !== 'mcp__glyphh__glyphh_login' || e.surface === 'mobile') return next(e)
    const ui: Ui = $.ui.resolve(e as typeof e & { surface: 'desktop' })
    return InlineSignIn(ui, await read($, auth), await read($, me))
  })
  on('ui.render', { component: 'CommandOutput' }, async ($, e, next) => {
    const login = ['login', 'signin', 'sign-in'].includes(e.props.args.trim().toLowerCase())
    if (e.props.command !== 'glyphh' || !login || e.surface === 'mobile') return next(e)
    const ui: Ui = $.ui.resolve(e as typeof e & { surface: 'desktop' })
    return InlineSignIn(ui, await read($, auth), await read($, me))
  })
  on('command.run', { command: 'glyphh' }, ($, e) => glyphhCommand(host($), e.args))
  on('command.run', { command: 'glyphh-account' }, ($, e) => glyphhCommand(host($), e.args))

  on('ui.render', { component: 'Pane', requestId: 'glyphh' }, async ($, e) => {
    if (e.surface === 'mobile') {
      const { Text } = $.ui.resolve(e as typeof e & { surface: 'mobile' })
      return <Text dimColor>Glyphh's panels draw on the desktop or in a terminal.</Text>
    }
    const ui: Ui = $.ui.resolve(e as typeof e & { surface: 'desktop' })
    const gh = host($)
    const ctx = { gh, ui, surface: e.surface, me: await read($, me), lists: await read($, lists), apps: await read($, apps), rrotor: await rrotorShown(gh) }
    return Panel(ctx, await read($, auth), await read($, section), await read($, note))
  })
}
