// The glyphh plugin's hook: in a repository that follows a Glyphh lifecycle (a `.glyphh/project.json` in it or
// above it), raw `git commit`, `git push`, `git merge`, `git tag`, `git rebase` onto the default branch,
// `gh pr create|merge`, `gh release create` and their equivalents are refused with the program to run instead,
// and nothing writes into `.glyphh/glyphh/` (docs/specs/lifecycles.md, section 12, layer 1). It reads the
// command line only: a program's own git, run from Python, is not seen here. Anywhere else it does nothing.

import type { Register } from 'claude-code'
import { check, DEFAULTS_DIR, refusal } from './guard'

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

export const register: Register = (on) => {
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

  on('tool.call', { tool: ['Edit', 'Write', 'MultiEdit'] }, ($, e, next) => {
    const path = String((e as { file_path?: unknown }).file_path ?? '')
    return DEFAULTS_DIR.test(path) ? { deny: refusal({ did: 'a write', program: 'glyphh-update' }) } : next(e)
  }).catch(($, e, next) => next(e))

  on('tool.call', { tool: 'NotebookEdit' }, ($, e, next) =>
    DEFAULTS_DIR.test(e.notebook_path) ? { deny: refusal({ did: 'a write', program: 'glyphh-update' }) } : next(e),
  ).catch(($, e, next) => next(e))
}
