#!/usr/bin/env node
// Adds one logo to a site's icons.json, so an item with "icon": "<slug>" shows it on its tile.
//
//   node add-icon.mjs <site-folder> <slug> <logo.svg | logo.png>
//
// A square mark works best. An SVG that draws with currentColor is tinted with the item's colour.
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fromFile } from './icon.mjs';

const [site, slug, file] = process.argv.slice(2);
if (!site || !slug || !file) {
  console.error('usage: node add-icon.mjs <site-folder> <slug> <logo.svg | logo.png>');
  process.exit(2);
}
if (!/^[a-z0-9-]+$/.test(slug)) {
  console.error('the slug must be lower-case letters, digits and dashes');
  process.exit(2);
}
const path = join(site, 'icons.json');
const icons = JSON.parse(readFileSync(path, 'utf8'));
const had = slug in icons;
icons[slug] = fromFile(file);
writeFileSync(path, JSON.stringify(icons) + '\n');
console.log(`${had ? 'replaced' : 'added'} "${slug}" in ${path}`);
