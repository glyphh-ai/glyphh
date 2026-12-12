import { expect, test } from 'claude-code/testing'
import { where } from './register'
import { isAdvance, outputs, refusal, stageRun } from './stage'

const HEAD = 'a'.repeat(40)
const run = { kind: 'architecture', full: true, head: HEAD, decision: 'pass', run: 'spr-1' }

test('stage program runs are recognised, with --only marked', () => {
  expect(stageRun('uv run .glyphh/glyphh/programs/stage-architecture/program.py')).toEqual({ kind: 'architecture', full: true })
  expect(stageRun('uvx glyphh run stage-build --only qa-set')).toEqual({ kind: 'build', full: false })
  expect(stageRun('uvx glyphh run glyphh/stage-ux --only=x')).toEqual({ kind: 'ux', full: false })
  expect(stageRun('uvx glyphh run stage-advance')).toBe(null)
  expect(stageRun('git status')).toBe(null)
})

test('the outputs are the last JSON line', () => {
  expect(outputs('Run stage_judge for x\n{"run": "spr-1", "decision": "fail", "rules": 3, "failed": []}\n')).toEqual({ run: 'spr-1', decision: 'fail' })
  expect(outputs('no json here\n{"a": 1}')).toBe(null)
})

test('stage_advance is refused without a full passing run at the head', () => {
  expect(isAdvance('mcp__plugin_glyphh_glyphh__stage_advance')).toBe(true)
  expect(isAdvance('mcp__claude_ai_Glyphh__stage_advance')).toBe(true)
  expect(isAdvance('mcp__glyphh__stage')).toBe(false)
  expect(refusal(run, HEAD)).toBe(undefined)
  expect(refusal(undefined, HEAD)).toContain('No stage program run is noted')
  expect(refusal({ ...run, head: 'b'.repeat(40) }, HEAD)).toContain('not the head aaaaaaa')
  expect(refusal({ ...run, full: false }, HEAD)).toContain('--only')
  expect(refusal({ ...run, decision: 'fail' }, HEAD)).toContain('decided fail')
})

test('where reads the root and head, or nothing outside a repository', async () => {
  const answers: Record<string, string> = { '--show-toplevel': '/r\n', HEAD: `${HEAD}\n` }
  expect(await where(async (args) => answers[args[1] ?? ''] ?? '')).toEqual({ root: '/r', head: HEAD })
  expect(await where(async () => '')).toBe(null)
})
