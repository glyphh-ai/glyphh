// What a governed repository does not let the agent run by hand, and the program to run instead
// (docs/specs/lifecycles.md, section 12, layer 1). Pure: the hook module decides whether the repository is
// governed; this reads one command line, or one file path.

import { base, commands, unwrap } from './shell'

export type Program = 'commit' | 'open-pr' | 'merge' | 'sync' | 'release' | 'glyphh-update'
export type Hit = { did: string; program: Program }

const DEFAULTS = ['main', 'master', 'origin/main', 'origin/master', 'origin/HEAD', '@{upstream}', '@{u}']
const GIT_VALUE_OPTIONS = new Set(['-C', '-c', '--git-dir', '--work-tree', '--namespace', '--exec-path'])
const COMMITS = new Set(['commit', 'commit-tree', 'cherry-pick', 'revert', 'am'])
const ENDS = new Set(['--abort', '--quit', '--skip'])
const WRITERS = new Set(['rm', 'mv', 'cp', 'tee', 'touch', 'truncate', 'ln', 'install', 'rsync', 'dd', 'chmod',
  'unlink', 'patch'])
const IN_PLACE = new Set(['sed', 'perl', 'ruby', 'gsed'])
export const DEFAULTS_DIR = /(^|[\\/])\.glyphh[\\/]glyphh([\\/]|$)/

// `git [-C dir] [-c k=v] <sub> args…` → the subcommand, its arguments and the -C directory if any.
export function gitParts(words: string[]): { sub: string; args: string[]; dir?: string } | undefined {
  if (!words.length || base(words[0]) !== 'git') return undefined
  let i = 1
  let dir: string | undefined
  while (words[i]?.startsWith('-')) {
    const opt = words[i] ?? ''
    if (opt === '-C') dir = words[i + 1]
    i += GIT_VALUE_OPTIONS.has(opt) ? 2 : 1
  }
  const sub = words[i]
  if (sub === undefined) return undefined
  return { sub, args: words.slice(i + 1), dir }
}

function ontoDefault(args: string[]): boolean {
  return args.some((a) => DEFAULTS.includes(a))
}

function gitHit(sub: string, args: string[]): Hit | undefined {
  const did = `git ${sub}`
  if (args.some((a) => ENDS.has(a))) return undefined
  if (COMMITS.has(sub)) return { did, program: 'commit' }
  if (sub === 'push') {
    const tags = args.some((a) => a === '--tags' || a.startsWith('refs/tags') || a === '--follow-tags')
    return { did, program: tags ? 'release' : 'open-pr' }
  }
  if (sub === 'merge') return { did, program: ontoDefault(args) ? 'sync' : 'merge' }
  if (sub === 'rebase' && ontoDefault(args)) return { did: 'git rebase onto the default branch', program: 'sync' }
  if (sub === 'tag') {
    const listing = args.length === 0 || args.some((a) => ['-l', '--list', '-v', '--verify', '--contains'].includes(a))
    return listing ? undefined : { did, program: 'release' }
  }
  if ((sub === 'rm' || sub === 'mv') && args.some((a) => DEFAULTS_DIR.test(a))) {
    return { did: `git ${sub} in .glyphh/glyphh/`, program: 'glyphh-update' }
  }
  return undefined
}

function ghApiHit(args: string[]): Hit | undefined {
  const method = args.find((_, i) => args[i - 1] === '-X' || args[i - 1] === '--method')?.toUpperCase()
  const fields = args.some((a) => ['-f', '-F', '--field', '--raw-field', '--input'].includes(a))
  if (!(method ? method !== 'GET' : fields)) return undefined
  const path = args.find((a) => /\/(pulls|merges|releases|git\/refs|git\/tags)\b|\/merge\b/.test(a)) ?? ''
  if (/\/merge\b|\/merges\b/.test(path)) return { did: 'gh api (a merge)', program: 'merge' }
  if (/\/pulls\b/.test(path)) return { did: 'gh api (a pull request)', program: 'open-pr' }
  if (path) return { did: 'gh api (a tag or release)', program: 'release' }
  return undefined
}

function ghHit(words: string[]): Hit | undefined {
  if (!words.length || base(words[0]) !== 'gh') return undefined
  const [group, verb] = words.slice(1)
  if (group === 'pr' && verb === 'create') return { did: 'gh pr create', program: 'open-pr' }
  if (group === 'pr' && verb === 'merge') return { did: 'gh pr merge', program: 'merge' }
  if (group === 'release' && verb !== undefined && ['create', 'edit', 'delete', 'upload'].includes(verb)) {
    return { did: `gh release ${verb}`, program: 'release' }
  }
  if (group === 'api') return ghApiHit(words.slice(2))
  return undefined
}

function writesDefaults(words: string[], writes: string[]): boolean {
  if (writes.some((w) => DEFAULTS_DIR.test(w))) return true
  if (!words.length || !words.slice(1).some((w) => DEFAULTS_DIR.test(w))) return false
  const cmd = base(words[0])
  if (WRITERS.has(cmd)) return true
  return IN_PLACE.has(cmd) && words.some((w) => /^-[a-zA-Z]*i/.test(w) || w.startsWith('--in-place'))
}

export type Found = Hit & { dir?: string }

// Every git action the line would take by hand, in order, each with the directory it names (`git -C`, `cd`).
export function check(line: string): Found[] {
  const found: Found[] = []
  let cd: string | undefined
  for (const cmd of commands(line).flatMap(unwrap)) {
    if (cmd.words[0] === 'cd' && cmd.words[1]) cd = cmd.words[1]
    const git = gitParts(cmd.words)
    const hit = (git && gitHit(git.sub, git.args)) || ghHit(cmd.words)
    if (hit) found.push({ ...hit, dir: git?.dir ?? cd })
    else if (writesDefaults(cmd.words, cmd.writes)) {
      found.push({ did: 'a write into .glyphh/glyphh/', program: 'glyphh-update', dir: cd })
    }
  }
  return found
}

const USAGE: Record<Program, string> = {
  commit: '--message "…" --files <path> …',
  'open-pr': '--summary "…"',
  merge: '--number <pull request>',
  sync: '[--push]',
  release: '[--version …]',
  'glyphh-update': '',
}

export function refusal(hit: Hit): string {
  const args = USAGE[hit.program]
  const run = `uv run .glyphh/glyphh/programs/${hit.program}/program.py ${args}`.trim()
  const elsewhere = `uvx --from glyphh-sdk glyphh-sdk run ${hit.program} ${args}`.trim()
  const why = hit.program === 'glyphh-update'
    ? "Glyphh's defaults in .glyphh/glyphh/ are read only and hash locked; they change only by the glyphh-update pull request."
    : `This repository follows its Glyphh lifecycle (.glyphh/project.json): ${hit.did} is not run by hand.`
  return `Glyphh: ${why} Run the ${hit.program} program instead: \`${run}\` (in a repository that is not the ` +
    `project's home: \`${elsewhere}\`). It asks Glyphh for a permit, so it does only what the current stage allows.`
}
