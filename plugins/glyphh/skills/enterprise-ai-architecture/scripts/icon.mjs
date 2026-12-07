// Turns a logo file into the entry icons.json holds for it. Shared by add-icon.mjs and the repo's tools/build-icons.mjs.
import { readFileSync } from 'node:fs';

// An SVG the page can draw on a canvas in every browser: no prolog, a real width and height, a known shape.
export function clean(svg) {
  svg = svg.replace(/<\?xml[^>]*\?>/g, '').replace(/<!DOCTYPE[^>]*>/gi, '').replace(/<!--[\s\S]*?-->/g, '').replace(/<title>[\s\S]*?<\/title>/g, '').trim();
  const found = svg.match(/<svg[^>]*>/);
  if (!found) throw new Error('not an SVG file');
  const root = found[0];
  let w, h;
  const vb = root.match(/viewBox="([^"]+)"/);
  if (vb) [, , w, h] = vb[1].trim().split(/[\s,]+/).map(Number);
  else { w = parseFloat(root.match(/\swidth="([\d.]+)/)?.[1] || 24); h = parseFloat(root.match(/\sheight="([\d.]+)/)?.[1] || 24); }
  const k = 128 / Math.max(w, h);
  let next = root.replace(/\s(width|height|style|class|id)="[^"]*"/g, '');
  if (!vb) next = next.replace('<svg', `<svg viewBox="0 0 ${w} ${h}"`);
  if (!/xmlns=/.test(next)) next = next.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"');
  next = next.replace('<svg', `<svg width="${Math.round(w * k)}" height="${Math.round(h * k)}"`);
  return { svg: svg.replace(root, next).replace(/\s+/g, ' '), ratio: +(w / h).toFixed(3) };
}

// mono: the logo is one colour drawn with currentColor, so the page tints it with the product's colour.
export function fromFile(path) {
  if (/\.png$/i.test(path)) {
    const b64 = readFileSync(path).toString('base64');
    return { svg: `<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128"><image width="128" height="128" href="data:image/png;base64,${b64}"/></svg>`, mono: false, ratio: 1 };
  }
  const raw = readFileSync(path, 'utf8');
  return { ...clean(raw), mono: /currentColor/.test(raw) };
}
