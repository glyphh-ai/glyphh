#!/usr/bin/env node
// Checks an architecture.json before the page is opened: every mistake the page would otherwise show as a blank
// layer, a missing tile or a trace that skips a step.
//
//   node check.mjs <site-folder>
//
// Exits 0 when the file is sound, 1 with one line per problem when it is not.
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

export function check(arch, icons = {}) {
  const problems = [], notes = [];
  const bad = (m) => problems.push(m);
  if (!Array.isArray(arch.views) || !arch.views.length) bad('views: at least one view is needed');
  if (!Array.isArray(arch.layers) || !arch.layers.length) bad('layers: at least one layer is needed');
  if (problems.length) return { problems, notes };

  const views = new Set();
  for (const v of arch.views) {
    if (!v.id || !v.name) bad(`views: every view needs an id and a name (${JSON.stringify(v)})`);
    if (views.has(v.id)) bad(`views: "${v.id}" is used twice`);
    views.add(v.id);
  }
  const first = arch.views[0].id;
  const ids = new Set(), layerIds = new Set(), seen = Object.fromEntries([...views].map((v) => [v, 0]));
  const zonesOf = {}, itemsOf = {};
  for (const L of arch.layers) {
    const at = `layer "${L.id}"`;
    if (!L.id || !L.name) bad(`layers: every layer needs an id and a name (${JSON.stringify(L).slice(0, 60)})`);
    if (layerIds.has(L.id)) bad(`${at}: this id is used twice`);
    layerIds.add(L.id);
    if (!Array.isArray(L.zones) || !L.zones.length) { bad(`${at}: needs at least one zone`); continue; }
    if (L.split && L.zones.length !== 2) bad(`${at}: "split" draws two slabs side by side, so it needs exactly two zones`);
    zonesOf[L.id] = new Set();
    itemsOf[L.id] = new Set();
    for (const z of L.zones) {
      if (!z.id || !z.name) bad(`${at}: every zone needs an id and a name`);
      if (zonesOf[L.id].has(z.id)) bad(`${at}: zone "${z.id}" is used twice`);
      zonesOf[L.id].add(z.id);
      if (!Array.isArray(z.items) || !z.items.length) { bad(`${at}, zone "${z.id}": needs at least one item`); continue; }
      for (const it of z.items) {
        const where = `item "${it.id}" (${at})`;
        if (!it.id || !it.name) { bad(`${at}, zone "${z.id}": every item needs an id and a name`); continue; }
        if (ids.has(it.id)) bad(`${where}: this id is used twice`);
        ids.add(it.id);
        itemsOf[L.id].add(it.id);
        if (it.name.length > 28) notes.push(`${where}: the name is long and will be small on its tile`);
        for (const v of it.in || [first]) {
          if (!views.has(v)) bad(`${where}: "in" names a view that does not exist: "${v}"`); else seen[v]++;
        }
        if (it.url && !/^https?:\/\//.test(it.url)) bad(`${where}: url must start with http:// or https://`);
        if (it.color && !/^#[0-9a-fA-F]{6}$/.test(it.color)) bad(`${where}: color must look like #1a2b3c`);
        if (it.icon && !icons[it.icon]) notes.push(`${where}: no logo "${it.icon}" in icons.json, its initials are drawn instead`);
      }
    }
  }
  for (const v of views) if (!seen[v]) bad(`view "${v}": no item is in it, so it would be empty`);
  (arch.trace || []).forEach((s, i) => {
    const at = `trace step ${i + 1}`;
    if (!s.title || !s.say) bad(`${at}: needs a title and a say`);
    if (!layerIds.has(s.layer)) { bad(`${at}: layer "${s.layer}" does not exist`); return; }
    if (s.zone && !zonesOf[s.layer].has(s.zone)) bad(`${at}: zone "${s.zone}" is not in layer "${s.layer}"`);
    for (const id of s.items || []) if (!itemsOf[s.layer].has(id)) bad(`${at}: item "${id}" is not in layer "${s.layer}"`);
  });
  return { problems, notes, count: ids.size };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const site = process.argv[2];
  if (!site || !existsSync(join(site, 'architecture.json'))) {
    console.error('usage: node check.mjs <site-folder>   (the folder that holds architecture.json)');
    process.exit(2);
  }
  let arch;
  try {
    arch = JSON.parse(readFileSync(join(site, 'architecture.json'), 'utf8'));
  } catch (err) {
    console.error('architecture.json is not valid JSON: ' + err.message);
    process.exit(1);
  }
  const iconsPath = join(site, 'icons.json');
  const icons = existsSync(iconsPath) ? JSON.parse(readFileSync(iconsPath, 'utf8')) : {};
  const { problems, notes, count } = check(arch, icons);
  for (const n of notes) console.log('note: ' + n);
  for (const p of problems) console.error('problem: ' + p);
  if (problems.length) process.exit(1);
  console.log(`ok: ${arch.layers.length} layers, ${count} items, ${arch.views.length} views, ${(arch.trace || []).length} trace steps`);
}
