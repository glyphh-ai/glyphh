// The stage program before `stage_advance` (docs/specs/stage-standards.md in glyphh-ai/server, sections 5.1 and 12):
// each run of a `glyphh/stage-<kind>` program is noted with the commit it ran at, and Glyphh's `stage_advance` is
// refused unless the last run noted for the repository was a full one (no `--only`), at the head commit, that
// passed. A cheap local check only: Glyphh's `stage_standard` gate is the authority, and answers the same.

export const KINDS = ['requirements', 'architecture', 'components', 'prd', 'ux', 'plan', 'build', 'judge', 'approval', 'release']

export type StageRun = { kind: string; full: boolean; head: string; decision: string; run: string }

const PROGRAM = new RegExp(`(?:programs[\\\\/]stage-|glyphh run (?:glyphh/)?stage-)(${KINDS.join('|')})\\b`)

// The stage program a command line runs, and whether it runs every rule.
export function stageRun(command: string): { kind: string; full: boolean } | null {
  const found = PROGRAM.exec(command)
  return found ? { kind: found[1] ?? '', full: !/(^|\s)--only(\s|=|$)/.test(command) } : null
}

// The program's outputs: the last line of what it printed that is its JSON.
export function outputs(text: string): { run: string; decision: string } | null {
  for (const line of text.trim().split('\n').reverse()) {
    try {
      const doc = JSON.parse(line)
      if (doc && typeof doc.decision === 'string') return { run: String(doc.run ?? ''), decision: doc.decision }
    } catch {
      // not the outputs line
    }
  }
  return null
}

export function isAdvance(tool: string): boolean {
  return /^mcp__.+__stage_advance$/.test(tool)
}

// Why `stage_advance` is refused at this head, or nothing when the last run noted lets it through.
export function refusal(last: StageRun | undefined, head: string): string | undefined {
  const fix = (kind: string) =>
    `run \`uvx glyphh run stage-${kind}\` in full (no --only) at this commit, fix every failure and run each judge it names, then advance`
  if (!last) {
    return `No stage program run is noted for this repository: ${fix('<kind>')}. The start stage, which has none, advances with \`uvx glyphh run stage-advance\`.`
  }
  if (last.head !== head) return `The last glyphh/stage-${last.kind} run was at ${last.head.slice(0, 7)}, not the head ${head.slice(0, 7)}: ${fix(last.kind)}.`
  if (!last.full) return `The last glyphh/stage-${last.kind} run was a re-run of named rules (--only), which never passes the gate: ${fix(last.kind)}.`
  if (last.decision !== 'pass') return `The last glyphh/stage-${last.kind} run (${last.run}) decided ${last.decision}: ${fix(last.kind)}.`
  return undefined
}
