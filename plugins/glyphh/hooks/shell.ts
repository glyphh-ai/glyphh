// A command line cut into simple commands, enough to see what each one runs: quotes and escapes are honoured,
// `&&`, `||`, `;`, `|`, `&`, newlines, `( )`, `$( )` and backticks end a command, and `>`/`>>` targets are kept
// as the files a command writes. It is not a shell: it reads the line, it never runs it.

export type Simple = { words: string[]; writes: string[] }

const BREAKS = new Set([';', '|', '&', '\n', '(', ')', '`'])

type State = { out: Simple[]; words: string[]; writes: string[]; word: string; quoted: boolean; redirect: boolean }

function endWord(s: State): void {
  if (s.word === '' && !s.quoted) return
  if (s.redirect) s.writes.push(s.word)
  else s.words.push(s.word)
  s.word = ''
  s.quoted = false
  s.redirect = false
}

function endCommand(s: State): void {
  endWord(s)
  if (s.words.length || s.writes.length) s.out.push({ words: s.words, writes: s.writes })
  s.words = []
  s.writes = []
}

// Reads a quoted run starting after its opening quote; returns the index after the closing one.
function quoted(line: string, i: number, quote: string, s: State): number {
  while (i < line.length && line[i] !== quote) {
    if (quote === '"' && line[i] === '\\' && i + 1 < line.length) i += 1
    s.word += line[i]
    i += 1
  }
  s.quoted = true
  return i + 1
}

function redirect(line: string, i: number, s: State): number {
  endWord(s)
  if (line[i + 1] === '>') i += 1
  if (line[i + 1] === '&' || line[i + 1] === '|') i += 1
  s.redirect = true
  return i + 1
}

export function commands(line: string): Simple[] {
  const s: State = { out: [], words: [], writes: [], word: '', quoted: false, redirect: false }
  let i = 0
  while (i < line.length) {
    const c = line[i] ?? ''
    if (c === "'" || c === '"') i = quoted(line, i + 1, c, s)
    else if (c === '\\' && i + 1 < line.length) {
      if (line[i + 1] !== '\n') s.word += line[i + 1]
      i += 2
    } else if (c === '>') i = redirect(line, i, s)
    else if (c === '$' && line[i + 1] === '(') {
      endCommand(s)
      i += 2
    } else if (BREAKS.has(c)) {
      endCommand(s)
      i += 1
    } else if (c === ' ' || c === '\t' || c === '\r') {
      endWord(s)
      i += 1
    } else {
      s.word += c
      i += 1
    }
  }
  endCommand(s)
  return s.out
}

// The words a command runs, with what only wraps it taken off: `FOO=1`, `sudo`, `env`, `command`, `exec`, `time`,
// `nohup`, and a `bash -c "…"` / `sh -c "…"` read as the commands inside it.
const WRAPPERS = new Set(['sudo', 'env', 'command', 'exec', 'time', 'nohup', 'builtin'])
const SHELLS = new Set(['sh', 'bash', 'zsh', 'dash', 'ksh'])

export function unwrap(cmd: Simple): Simple[] {
  let words = cmd.words
  while (words.length && (WRAPPERS.has(base(words[0])) || /^[A-Za-z_][A-Za-z0-9_]*=/.test(words[0] ?? ''))) {
    words = words.slice(1)
    while (words[0]?.startsWith('-') && !SHELLS.has(base(words[0]))) words = words.slice(1)
  }
  const c = words.indexOf('-c')
  const inner = words[c + 1]
  if (SHELLS.has(base(words[0])) && c > 0 && inner !== undefined) {
    return commands(inner).flatMap(unwrap)
  }
  return [{ words, writes: cmd.writes }]
}

export function base(word: string | undefined): string {
  const parts = (word ?? '').split(/[\\/]/)
  return (parts[parts.length - 1] ?? '').replace(/\.exe$/i, '')
}
