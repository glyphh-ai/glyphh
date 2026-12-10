import { expect, test } from 'claude-code/testing'
import { check } from './guard'
import { governed, resolve } from './register'

const programs = (line: string) => check(line).map((h) => h.program)

test('raw git actions name their program', () => {
  expect(programs('git commit -m "x"')).toEqual(['commit'])
  expect(programs('git add . && git commit -am x && git push -u origin feat/x')).toEqual(['commit', 'open-pr'])
  expect(programs('git -C ../web -c core.x=1 push')).toEqual(['open-pr'])
  expect(programs('git push --tags')).toEqual(['release'])
  expect(programs('git merge feat/x')).toEqual(['merge'])
  expect(programs('git merge origin/main')).toEqual(['sync'])
  expect(programs('git rebase -i origin/main')).toEqual(['sync'])
  expect(programs('git tag v1.0.0')).toEqual(['release'])
  expect(programs('git cherry-pick abc123; git revert HEAD')).toEqual(['commit', 'commit'])
  expect(programs('FOO=1 sudo git commit')).toEqual(['commit'])
  expect(programs('bash -c "cd x && git push"')).toEqual(['open-pr'])
  expect(programs('echo $(git commit -m x)')).toEqual(['commit'])
  expect(programs('/usr/bin/git.exe commit')).toEqual(['commit'])
})

test('gh pull requests, merges and releases name their program', () => {
  expect(programs('gh pr create --fill')).toEqual(['open-pr'])
  expect(programs('gh pr merge 7 --squash')).toEqual(['merge'])
  expect(programs('gh release create v1')).toEqual(['release'])
  expect(programs('gh api -X PUT repos/a/b/pulls/7/merge')).toEqual(['merge'])
  expect(programs('gh api repos/a/b/pulls -f title=x')).toEqual(['open-pr'])
  expect(programs('gh api repos/a/b/git/refs -f ref=refs/tags/v1')).toEqual(['release'])
})

test('reads and the programs themselves pass', () => {
  for (const line of [
    'git status', 'git log --oneline', 'git diff main', 'git tag', 'git tag -l', 'git rebase feat/y',
    'git merge --abort', 'git rebase --abort', 'git fetch origin main', 'git switch -c feat/x', 'gh pr view 7',
    'gh api repos/a/b/pulls', 'gh release list', 'echo "git commit"', "grep 'git push' notes.md",
    'uv run .glyphh/glyphh/programs/commit/program.py --message x --files a.py',
    'cat .glyphh/glyphh/programs/commit/program.json', 'git', 'git --no-pager',
  ]) {
    expect(check(line)).toEqual([])
  }
})

test('writes into .glyphh/glyphh/ are refused', () => {
  expect(programs('echo x > .glyphh/glyphh/glyphh.lock')).toEqual(['glyphh-update'])
  expect(programs('sed -i "" s/a/b/ .glyphh/glyphh/programs/commit/program.py')).toEqual(['glyphh-update'])
  expect(programs('rm -rf .glyphh/glyphh')).toEqual(['glyphh-update'])
  expect(programs('git rm .glyphh/glyphh/x')).toEqual(['glyphh-update'])
  expect(programs('sed s/a/b/ .glyphh/glyphh/x')).toEqual([])
})

test('the directory a command names is kept', () => {
  expect(check('cd ../web && git push')[0]?.dir).toBe('../web')
  expect(check('git -C /srv/api commit')[0]?.dir).toBe('/srv/api')
  expect(resolve('/a/b', '../c')).toBe('/a/c')
  expect(resolve('/a/b', '/x')).toBe('/x')
  expect(resolve('/a/b')).toBe('/a/b')
  expect(resolve('C:\\a\\b', '..\\c')).toBe('C:\\a\\c')
})

test('governed means a .glyphh/project.json here or above', async () => {
  const fs = (have: string) => ({ exists: async (p: string) => p === have })
  expect(await governed(fs('/r/.glyphh/project.json'), '/r/src/deep')).toBe(true)
  expect(await governed(fs('/elsewhere/.glyphh/project.json'), '/r/src')).toBe(false)
  expect(await governed(fs('C:\\r\\.glyphh\\project.json'), 'C:\\r\\src')).toBe(true)
})

test('the hook refuses in a governed repository and passes elsewhere', async ($, on) => {
  let home = '/repo'
  on('session.cwd', () => ({ value: '/repo/src' }))
  on('fs.exists', (_, e) => ({ value: e.path === `${home}/.glyphh/project.json` }))
  on('tool.call', () => ({ result: {} }))

  const refused = await $.tool.call({ tool: 'Bash', command: 'git commit -m x' })
  const said = (r: { deny?: string; text?: unknown }) => String(r.deny ?? r.text ?? '')
  expect(said(refused)).toContain('programs/commit/program.py')

  const passed = await $.tool.call({ tool: 'Bash', command: 'git status' })
  expect(said(passed)).toBe('')

  home = '/other'
  const free = await $.tool.call({ tool: 'Bash', command: 'git push' })
  expect(said(free)).toBe('')

  const edit = await $.tool.call({ tool: 'Write', file_path: '/x/.glyphh/glyphh/glyphh.lock', content: '' })
  expect(said(edit)).toContain('glyphh-update')
})
