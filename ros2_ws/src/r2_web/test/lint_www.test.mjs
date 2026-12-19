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
const STYLE_OK = { 'boardview.js': 36, 'navpage.js': 1, 'navreadings.js': 1, 'sensors.js': 1, 'system.js': 2 };
const HEX_RE = /(?<![&\w#])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![\w-])/g;
// a quoted `#abc` is an id when it is an href/for/aria-* value or the argument of querySelector and the like
const ID_BEFORE_QUOTE = /(?:\b(?:href|for|data-target|aria-[\w-]+)\s*=\s*|\b(?:querySelector(?:All)?|closest|matches|getElementById)\(\s*|url\(\s*)$/;

/** The index of every hex colour used as a value (3, 4, 6 or 8 digits) in `text`; ids (`#add {`, `'#add'`, `href="#add"`) are not colours. */
export function hexColours(text) {
  const out = [];
  for (const m of text.matchAll(HEX_RE)) {
    const i = m.index, end = i + m[0].length;
    const lineStart = text.lastIndexOf('\n', i - 1) + 1;
    const before = text.slice(lineStart, i);
    const q = before.slice(-1);
    if (q === "'" || q === '"' || q === '`') {
      if (ID_BEFORE_QUOTE.test(before.slice(0, -1))) continue;
    } else {
      if (before.trim() === '' || /url\(\s*$/.test(before)) continue;           // a selector at the start of a line, url(#id)
      if (!/[:(,\s]$/.test(before)) continue;                                    // `.a#add`, `>#add`, `[#add` ...
      const rest = text.slice(end, text.indexOf('\n', end) < 0 ? text.length : text.indexOf('\n', end));
      if (/^[^;{}]*\{/.test(rest)) continue;                                     // a selector: `#add {` `#add, .x {`
    }
    out.push(i);
  }
  return out;
}
const lineOf = (text, index) => text.slice(0, index).split('\n').length;

/** Every place in `dir` (www/, not vendor/) that breaks a convention: { rule, file, line }[]. */
export function lintWww(dir) {
  const out = [];
  const files = readdirSync(dir).filter((f) => /\.(js|html)$/.test(f));
  for (const file of files) {
    const text = readFileSync(join(dir, file), 'utf8');
    const add = (rule, index) => out.push({ rule, file, line: lineOf(text, index) });
    if (!HEX_OK.includes(file)) for (const i of hexColours(text)) add('hex', i);
    const styles = [...text.matchAll(/style="/g)];
    for (const m of styles.slice(STYLE_OK[file] || 0)) add('inline-style', m.index);
    if (file !== 'dom.js' && file !== 'domecard.js') for (const m of text.matchAll(/\bconst \$ =/g)) add('dollar', m.index);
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
  const hits = (s) => hexColours(s).map((i) => s.slice(i).match(/#\w+/)[0]);
  // ids and references: never colours
  assert.deepEqual(hits('#add { color: red }\n#abc, .x > #fed { top: 0 }\n#add,\n.y { top: 0 }'), []);
  assert.deepEqual(hits("a.querySelector('#add'); document.querySelectorAll(\"#abc\"); el.closest(`#fed`)"), []);
  assert.deepEqual(hits('<a href="#add">x</a> <label for="#abc"> <path fill="url(#fed)"/> a { fill: url(#add) }'), []);
  // colours: 3, 4, 6 and 8 digits, in CSS, in JS strings and in attributes
  assert.deepEqual(hits('a { color: #fff !important; box-shadow: 0 4px 12px #0008; b: (#000, #fff); }'), ['#fff', '#0008', '#000', '#fff']);
  assert.deepEqual(hits("x = '#000'; y = { c: \"#0d1117\" }; `<circle fill=\"#e6edf3\"/>` setColor('#add')"), ['#000', '#0d1117', '#e6edf3', '#add']);
  assert.deepEqual(hits('a { background: #12345678 } .b { color:#abc }'), ['#12345678', '#abc']);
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
  for (const [f, page] of [['index.html', 'live'], ['setup.html', 'setup']]) {
    assert.match(src(f), new RegExp(`<header data-page="${page}"></header>`));
  }
});
