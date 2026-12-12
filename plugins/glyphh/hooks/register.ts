// The glyphh plugin's hook: in a repository that follows a Glyphh lifecycle (a `.glyphh/project.json` in it or
// above it), raw `git commit`, `git push`, `git merge`, `git tag`, `git rebase` onto the default branch,
// `gh pr create|merge`, `gh release create` and their equivalents are refused with the program to run instead,
// and nothing writes into `.glyphh/glyphh/` (docs/specs/lifecycles.md, section 12, layer 1). It reads the
// command line only: a program's own git, run from Python, is not seen here. Anywhere else it does nothing.
// It also notes each `glyphh/stage-<kind>` run, and refuses Glyphh's `stage_advance` until a full, passing run is
// noted at the head commit (./stage.ts); Glyphh's gate stays the authority.

import type { Register } from 'claude-code'
import { check, DEFAULTS_DIR, refusal } from './guard'
import { isAdvance, outputs, refusal as stageRefusal, stageRun, type StageRun } from './stage'

type Fs = { exists: (path: string) => Promise<boolean> }

const ABSOLUTE = /^([\\/]|[A-Za-z]:[\\/])/

export function resolve(cwd: string, dir?: string): string {
  if (!dir) return cwd
  if (ABSOLUTE.test(dir)) return dir
  const sep = cwd.includes('\\') && !cwd.includes('/') ? '\\' : '/'
  const parts = cwd.split(/[\\/]/)
  for (const part of dir.split(/[\\/]/)) {
    if (part === '..') parts.pop()
    else if (part && part !== '.') parts.push(part)
  }
  return parts.join(sep) || sep
}

// Whether a `.glyphh/project.json` is in `dir` or any folder above it.
export async function governed(fs: Fs, dir: string): Promise<boolean> {
  const sep = dir.includes('\\') && !dir.includes('/') ? '\\' : '/'
  const parts = dir.split(/[\\/]/)
  while (parts.length) {
    const here = parts.join(sep) || sep
    if (await fs.exists(`${here}${here.endsWith(sep) ? '' : sep}.glyphh${sep}project.json`)) return true
    parts.pop()
  }
  return false
}

type Git = (args: string[]) => Promise<string>

// The repository's root and head commit, or nothing outside a repository.
export async function where(git: Git): Promise<{ root: string; head: string } | null> {
  const root = (await git(['rev-parse', '--show-toplevel'])).trim()
  const head = (await git(['rev-parse', 'HEAD'])).trim()
  return root && head ? { root, head } : null
}

export const register: Register = (on) => {
  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const stage = stageRun(e.command)
    if (!stage) return next(e)
    const ran = await next(e)
    try {
      const said = ran.deny === undefined ? outputs(ran.text ?? '') : null
      const cwd = await $.session.cwd()
      const git: Git = async (args) => (await $.process.run(['git', '-C', cwd, ...args])).stdout
      const at = said ? await where(git) : null
      if (said && at) {
        const noted: StageRun = { ...stage, ...said, head: at.head }
        await $.store.set(`stage-run:${at.root}`, noted)
      }
    } catch {
      // noting the run is a convenience; the run's own result stands
    }
    return ran
  }).catch(($, e, next) => (next.called ? { deny: 'Glyphh: the stage program run could not be noted.' } : next(e)))

  on('tool.call', async ($, e, next) => {
    if (!isAdvance(e.tool)) return next(e)
    const cwd = await $.session.cwd()
    if (!(await governed({ exists: (path: string) => $.fs.exists(path) }, cwd))) return next(e)
    const git: Git = async (args) => (await $.process.run(['git', '-C', cwd, ...args])).stdout
    const at = await where(git)
    if (!at) return next(e)
    const last = (await $.store.get(`stage-run:${at.root}`)) as StageRun | undefined
    const why = stageRefusal(last, at.head)
    return why ? { deny: `Glyphh: ${why}` } : next(e)
  }).catch(($, e, next) => next(e))

  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const hits = check(e.command)
    if (!hits.length) return next(e)
    const cwd = await $.session.cwd()
    for (const hit of hits) {
      const exists = (path: string) => $.fs.exists(path)
      if (hit.program === 'glyphh-update' || (await governed({ exists }, resolve(cwd, hit.dir)))) {
        return { deny: refusal(hit) }
      }
    }
    return next(e)
  }).catch(($, e, next) => next(e))

  on('tool.call', { tool: ['Edit', 'Write'] }, ($, e, next) => {
    const path = String((e as { file_path?: unknown }).file_path ?? '')
    return DEFAULTS_DIR.test(path) ? { deny: refusal({ did: 'a write', program: 'glyphh-update' }) } : next(e)
  }).catch(($, e, next) => next(e))

  on('tool.call', { tool: 'NotebookEdit' }, ($, e, next) =>
    DEFAULTS_DIR.test(e.notebook_path) ? { deny: refusal({ did: 'a write', program: 'glyphh-update' }) } : next(e),
  ).catch(($, e, next) => next(e))
}
