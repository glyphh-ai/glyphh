#!/usr/bin/env node
// The glyphh plugin's own checks, beside `claude plugin validate`: what a validator cannot know about this plugin.
//
//   node plugins/glyphh/tests/check.mjs
//
// 1. plugin.json and the marketplace agree on the plugin's name and version, and the marketplace holds nothing else.
// 2. .mcp.json holds one server, `glyphh`, over HTTP at the connector's address.
// 3. The glyphh skill names only tools the connector has. TOOLS below is the list, taken from the server
//    (glyphh-ai/server, src/glyphh_server/mcp/tools: search.py, projects.py, account.py, billing.py, people.py).
//    Every `backticked` word in the skill that could be a tool's name must be in TOOLS or in WORDS (the fields
//    and values the skill speaks of); a word in neither is a tool somebody invented or a list gone stale. Every
//    tool in TOOLS must be told of in the skill.
// 4. The skill points at the reference skill, which is in the plugin whole.
//
// Exits 0 when sound, 1 with one line per problem. No network: nothing here calls the connector.
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const plugin = join(dirname(fileURLToPath(import.meta.url)), '..');
const repo = join(plugin, '..', '..');
const CONNECTOR = 'https://api.glyphh.ai/mcp';

export const TOOLS = [
  'search', 'projects', 'project', 'project_create', 'project_update', 'project_delete', 'architecture_format',
  'architecture_view', 'architecture_layers', 'architecture_sequence',
  'catalogue', 'catalogue_entry', 'standards', 'standard', 'build_checkin', 'plan_step', 'build_note', 'build_events',
  'repo_connect', 'repo_access', 'repo_commits', 'repo_tree', 'repo_file', 'audit_start', 'audit_finding', 'audit_finish', 'audit', 'findings',
  'finding_update', 'verification_request', 'verification', 'project_view', 'plan_view', 'audit_view',
  'workplan_view',
  'blueprint_format', 'blueprint', 'artifacts', 'artifact', 'components_view', 'infrastructure_view',
  'data_model_view', 'sequences_view', 'security_view', 'payments_view', 'resilience_view', 'artifacts_view',
  'ux_patterns', 'ux_pattern', 'ux_patterns_view', 'ux_kit', 'ux_format', 'ux_decide', 'ux_check', 'ux_view',
  'ux_screen', 'ux_probe', 'ux_verify', 'ux_screens', 'design_systems', 'design_system', 'design_system_create',
  'design_system_update', 'design_system_delete', 'project_design_system', 'design_system_view', 'stack_format', 'stack', 'code_check', 'pipeline_scan',
  'pipeline', 'dependencies', 'pipeline_risk_update', 'pipeline_view', 'dependencies_view', 'verified_check',
  'whoami', 'plan', 'usage', 'plans', 'upgrade', 'billing_portal', 'members', 'invite',
  // lifecycles and programs (docs/specs/lifecycles.md, section 16)
  'stage', 'stage_advance', 'lifecycles', 'lifecycle', 'lifecycle_view', 'programs', 'program', 'program_view',
  'revisions', 'revision', 'git_history', 'project_repos', 'project_repo_add', 'releases', 'release',
  // stage standards, patterns and the stage programs (docs/specs/stage-standards.md, section 12)
  'patterns', 'pattern', 'stage_standard', 'stage_program', 'stage_judge', 'stage_judge_done',
];
// Arguments, fields of an answer, values, and names that are not tools. `plan` and `invite` are tools too.
const WORDS = [
  'query', 'limit', 'slug', 'confirm', 'name', 'summary', 'requirements', 'architecture', 'status', 'draft', 'ready',
  'url', 'email', 'views', 'layers', 'zones', 'zone', 'items', 'trace', 'title', 'say', 'about', 'id', 'in', 'split',
  'problems', 'reason', 'used', 'max', 'bytes', 'glyphh',
  // the governed build's
  'area', 'doing', 'step', 'note', 'hold', 'next', 'detail', 'path', 'commit', 'areas', 'verdict', 'severity',
  'evidence', 'pass', 'partial', 'fail', 'not_applicable', 'open', 'accepted', 'fixed', 'done', 'skipped', 'todo',
  'from_catalogue', 'design', 'phases', 'steps', 'repo', 'section', 'after',
  // connecting the repository, and watching the build
  'connect-repo', 'can_read', 'install_url', 'repo_unreadable', 'repo_not_reachable', 'watch.dashboard',
  // the UX design, the code and the pipeline
  'group', 'pattern', 'option', 'choice', 'catalogue', 'screen', 'screens', 'outline', 'viewport', 'ux', 'blueprint',
  'files', 'risk', 'accepted', 'unverified', 'watermark', 'genuine', 'revoked', 'forged',
  // design systems
  'from_design_system', 'tokens', 'decisions', 'patterns', 'remove_patterns',
  // lifecycles and programs
  'type', 'number', 'version', 'held', 'uv', 'branch', 'lock',
  // stage standards
  'kind', 'rule', 'run', 'output',
];

const problems = [];
const bad = (m) => problems.push(m);
const json = (path) => {
  try {
    return JSON.parse(readFileSync(path, 'utf8'));
  } catch (err) {
    bad(`${path}: ${err.message}`);
    return null;
  }
};

// 1. the manifests
const manifest = json(join(plugin, '.claude-plugin', 'plugin.json'));
const market = json(join(repo, '.claude-plugin', 'marketplace.json'));
if (manifest && market) {
  if (manifest.name !== 'glyphh') bad(`plugin.json: the name is "${manifest.name}", not "glyphh"`);
  if (!/^\d+\.\d+\.\d+$/.test(manifest.version ?? '')) bad(`plugin.json: "${manifest.version}" is not a version`);
  if (market.name !== 'glyphh') bad(`marketplace.json: the marketplace is "${market.name}", not "glyphh"`);
  const listed = market.plugins ?? [];
  if (listed.length !== 1) bad(`marketplace.json: ${listed.length} plugins, where only glyphh belongs`);
  const entry = listed.find((p) => p.name === manifest.name);
  if (!entry) bad(`marketplace.json: no plugin named "${manifest.name}"`);
  else {
    if (entry.version !== manifest.version) bad(`marketplace.json says ${entry.version}, plugin.json ${manifest.version}`);
    if (entry.source !== './plugins/glyphh') bad(`marketplace.json: the source is "${entry.source}"`);
  }
  for (const file of ['README.md', 'CHANGELOG.md']) {
    if (!readFileSync(join(plugin, file), 'utf8').includes(manifest.version)) bad(`${file}: does not say ${manifest.version}`);
  }
}

// 2. the connector
const mcp = json(join(plugin, '.mcp.json'));
if (mcp) {
  const servers = Object.keys(mcp.mcpServers ?? {});
  if (servers.join() !== 'glyphh') bad(`.mcp.json: the servers are [${servers}], where one named glyphh belongs`);
  const server = mcp.mcpServers?.glyphh ?? {};
  if (server.type !== 'http') bad(`.mcp.json: glyphh is "${server.type}", not http`);
  if (server.url !== CONNECTOR) bad(`.mcp.json: glyphh is at "${server.url}", not ${CONNECTOR}`);
}

// 3. the skill's tools
const skillPath = join(plugin, 'skills', 'glyphh', 'SKILL.md');
const skill = readFileSync(skillPath, 'utf8');
if (!/^---\nname: glyphh\n/.test(skill)) bad('skills/glyphh/SKILL.md: the skill is not named glyphh');
if (!skill.includes(CONNECTOR)) bad(`skills/glyphh/SKILL.md: does not give the connector's address, ${CONNECTOR}`);
const told = new Set([...skill.matchAll(/`([a-z][a-z0-9_]*)`/g)].map((m) => m[1]));
for (const word of told) {
  if (!TOOLS.includes(word) && !WORDS.includes(word)) {
    bad(`skills/glyphh/SKILL.md: \`${word}\` is not a tool of the connector (TOOLS) nor a known field (WORDS)`);
  }
}
for (const tool of TOOLS) {
  if (!told.has(tool)) bad(`skills/glyphh/SKILL.md: the tool \`${tool}\` is not told of`);
}
// in the frontmatter, where nothing is backticked: anything shaped like one of the project tools
for (const [word] of skill.split('\n---\n')[0].matchAll(/\b(?:project|architecture)_[a-z_]+\b/g)) {
  if (!TOOLS.includes(word)) bad(`skills/glyphh/SKILL.md: the description names ${word}, which is not a tool`);
}

// 4. the reference skill
if (!skill.includes('`enterprise-ai-architecture`')) bad('skills/glyphh/SKILL.md: does not point at the reference skill');
const reference = join(plugin, 'skills', 'enterprise-ai-architecture');
for (const part of ['SKILL.md', 'references/architecture.md', 'references/schema.md', 'scripts/check.mjs', 'site/architecture.json', 'site/index.html']) {
  if (!existsSync(join(reference, part))) bad(`skills/enterprise-ai-architecture/${part}: missing`);
}

if (problems.length) {
  for (const p of problems) console.error(p);
  process.exit(1);
}
console.log(`ok: glyphh ${manifest.version}, the connector at ${CONNECTOR}, ${TOOLS.length} tools told of and none invented`);
