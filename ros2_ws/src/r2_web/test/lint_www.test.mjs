// A lint of www/ that only warns while STRICT is false: it counts the places that still break the
// console's conventions (colours in tokens, no inline style, one `$`, one definition of .seg/.stat/.toolbar,
// every <label> tied to its control). STRICT: any warning fails the test.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

export const STRICT = true;

const WWW = new URL('../www/', import.meta.url);
export const src = (file) => readFileSync(new URL(file, WWW), 'utf8');

const HEX_OK = ['palette.js', 'imusphere.js', 'label3d.js', 'navview3d.js', 'sensorview3d.js', 'navmap.js', 'sensormap.js'];
// allowed `style="` count per file: values computed at run time (a position, a width, a colour), which no class can hold
const STYLE_OK = { 'boardview.js': 36, 'navpage.js': 1, 'sensors.js': 1, 'system.js': 2 };
// a colour: #rrggbb, or #rgb when it ends a value (`#fff;` `#000'` `#333)`), so a 3-letter CSS id like `#add {` is not one
export const HEX_RE = /(?<![&\w#])#(?:[0-9a-fA-F]{6}(?![\w-])|[0-9a-fA-F]{3}(?=\s*[;)'"`}]))/g;
const lineOf = (text, index) => text.slice(0, index).split('\n').length;

/** Every place in `dir` (www/, not vendor/) that breaks a convention: { rule, file, line }[]. */
export function lintWww(dir) {
  const out = [];
  const files = readdirSync(dir).filter((f) => /\.(js|html)$/.test(f));
  for (const file of files) {
    const text = readFileSync(join(dir, file), 'utf8');
    const add = (rule, index) => out.push({ rule, file, line: lineOf(text, index) });
    if (!HEX_OK.includes(file)) for (const m of text.matchAll(HEX_RE)) add('hex', m.index);
    const styles = [...text.matchAll(/style="/g)];
    for (const m of styles.slice(STYLE_OK[file] || 0)) add('inline-style', m.index);
    if (file !== 'dom.js') for (const m of text.matchAll(/\bconst \$ =/g)) add('dollar', m.index);
    for (const m of text.matchAll(/^[ \t]*\.(?:seg|stat|toolbar)\b[^{\n]*\{/gm)) add('dup-css', m.index);
    for (const m of text.matchAll(/<label\b([^>]*)>([\s\S]*?)<\/label>/g)) {
      if (!/\bfor=/.test(m[1]) && !/<(?:input|select|textarea)\b/.test(m[2])) add('label', m.index);
    }
  }
  return out;
}

test('www follows the conventions', (t) => {
  const found = lintWww(fileURLToPathDir());
  const byRule = {};
  for (const w of found) byRule[w.rule] = (byRule[w.rule] || 0) + 1;
  t.diagnostic(`lint_www: ${found.length} warnings ${JSON.stringify(byRule)}`);
  if (STRICT) assert.deepEqual(found, []);
});

function fileURLToPathDir() {
  return decodeURIComponent(WWW.pathname).replace(/^\/([A-Za-z]:)/, '$1');
}

/** Every z-index in www/*.css, *.html, *.js that is not a layer token (var(--z-…)): 'file:line'[]. */
export function zIndexLiterals(dir = fileURLToPathDir()) {
  const out = [];
  for (const file of readdirSync(dir).filter((f) => /\.(css|html|js)$/.test(f))) {
    const text = readFileSync(join(dir, file), 'utf8');
    const res = [/z-index\s*:(?!\s*var\(--z-)/g, /\.zIndex\s*=(?!\s*['"`]var\(--z-)/g];
    for (const re of res) for (const m of text.matchAll(re)) {
      out.push(`${file}:${lineOf(text, m.index)}`);
    }
  }
  return out;
}

test('the hex rule counts colours, not ids', () => {
  const hits = (s) => [...s.matchAll(HEX_RE)].map((m) => m[0]);
  assert.deepEqual(hits('#add { color: red } #abc.x, #fed > p'), []);
  assert.deepEqual(hits('a { color: #fff; background: #0d1117 } b { fill: var(--x, #000) }'), ['#fff', '#0d1117', '#000']);
  assert.deepEqual(hits("ctx.fillStyle = '#000'; svg = `fill=\"#e6edf3\"`"), ['#000', '#e6edf3']);
});
test('no page injects its own <style> from JS', () => {
  // a CSS block in a template literal: a `{` that is not a `${` interpolation
  const inj = ['dialog.js', 'savekey.js', 'offline.js', 'remote.js'].filter((f) => /createElement\('style'\)|\.textContent = `[^`]*[^$`]\{/.test(src(f)));
  assert.deepEqual(inj, []);
});
test('every z-index uses a layer token', () => assert.deepEqual(zIndexLiterals(), []));   // in www/*.css, *.html, *.js
test('the hidden attribute beats every component display rule', () => {
  // a class rule with display (.badge, .seg, .toolbar …) would otherwise show an element marked hidden
  assert.match(src('console.css'), /^\[hidden\]\s*\{\s*display:\s*none\s*!important;?\s*\}/m);
});
test('no static pills left in the pages', () => {
  for (const f of ['index.html', 'nav.html']) assert.doesNotMatch(src(f), /id="(conn|status|modepill|picopill|automode|navpill|megapill|simpill)"/);
  assert.doesNotMatch(src('setup.html'), /id="picopill"/);          // its id="status" is the save line, not a pill
});
test('every page leaves its header to statusbar.js', () => {
  for (const [f, page] of [['index.html', 'console'], ['nav.html', 'nav'], ['setup.html', 'setup']]) {
    assert.match(src(f), new RegExp(`<header data-page="${page}"></header>`));
  }
});
