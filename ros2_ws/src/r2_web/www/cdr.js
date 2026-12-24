// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// CDR, the binary ROS 2 sends, read and written in the page. foxglove_bridge passes messages on as
// they are (no JSON on the Pi: that is what made rosbridge cost 40 % of a Pi 4 core) and gives each
// topic's definition (ros2msg: the .msg text and every type it uses). The objects come out shaped
// as rosbridge made them, because the pages were written against those: uint8[] as base64, times
// as { sec, nanosec }, 64-bit integers as Numbers, inf and nan as null. test/cdr.test.mjs holds it
// to bytes and JSON captured from both bridges on the Pi (test/fixtures/cdr).
//   decode(schemaName, schema, bytes) -> object        encode(schemaName, schema, obj) -> Uint8Array

const PRIMS = {
  bool: 1, byte: 1, char: 1, int8: 1, uint8: 1, int16: 2, uint16: 2, int32: 4, uint32: 4,
  int64: 8, uint64: 8, float32: 4, float64: 8,
};
const SEPARATOR = /^={10,}\s*$/;

/** 'nav_msgs/msg/Odometry' or 'nav_msgs/Odometry' -> 'nav_msgs/Odometry' */
const key = (name) => {
  const p = name.split('/');
  return p.length === 3 ? `${p[0]}/${p[2]}` : name;
};

function parseField(line, pkg) {
  const m = line.match(/^(\S+)\s+([A-Za-z_][A-Za-z0-9_]*)(\s+.*)?$/);
  if (!m) throw new SyntaxError(`cdr: cannot read field "${line}"`);
  const t = m[1].match(/^([A-Za-z0-9_/]+)(?:<=\d+)?(?:\[(<=)?(\d*)\])?$/);
  if (!t) throw new SyntaxError(`cdr: cannot read type "${m[1]}"`);
  let base = t[1];
  const isArray = m[1].includes('[');
  const fixed = isArray && !t[2] && t[3] !== '' ? Number(t[3]) : null;
  if (base === 'wstring') throw new SyntaxError('cdr: wstring is not supported');
  if (!(base in PRIMS) && base !== 'string') {
    if (base === 'Header') base = 'std_msgs/Header';
    else if (!base.includes('/')) base = `${pkg}/${base}`;
    base = key(base);
  }
  return { name: m[2], type: base, array: isArray, fixed };
}

const cache = new Map();
function registry(schemaName, schema) {
  const ck = schemaName + '\n' + schema;
  if (cache.has(ck)) return cache.get(ck);
  const types = {};
  let current = key(schemaName);
  let lines = [];
  const close = () => {
    const pkg = current.split('/')[0];
    types[current] = lines.map((l) => parseField(l, pkg));
    lines = [];
  };
  const all = schema.split('\n');
  for (let i = 0; i < all.length; i++) {
    const raw = all[i];
    if (SEPARATOR.test(raw)) {
      close();
      const m = (all[++i] || '').match(/^MSG:\s*(\S+)/);
      if (!m) throw new SyntaxError('cdr: a separator without MSG:');
      current = key(m[1]);
      continue;
    }
    const line = raw.replace(/#.*$/, '').trim();
    if (!line) continue;
    const parts = line.split(/\s+/);
    if (parts.slice(1).join(' ').includes('=')) continue;      // a constant
    lines.push(parts.length > 2 ? `${parts[0]} ${parts[1]}` : line);   // drop a default value
  }
  close();
  const reg = { root: key(schemaName), types };
  cache.set(ck, reg);
  return reg;
}

const finite = (v) => (Number.isFinite(v) ? v : null);
const toBase64 = (u8) => {
  if (typeof Buffer !== 'undefined') return Buffer.from(u8).toString('base64');
  let s = '';
  for (let i = 0; i < u8.length; i++) s += String.fromCharCode(u8[i]);
  return btoa(s);
};
const fromBase64 = (s) => {
  if (typeof Buffer !== 'undefined') return new Uint8Array(Buffer.from(s, 'base64'));
  const b = atob(s);
  return Uint8Array.from(b, (c) => c.charCodeAt(0));
};
const utf8in = new TextDecoder();
const utf8out = new TextEncoder();

export function decode(schemaName, schema, bytes) {
  const { root, types } = registry(schemaName, schema);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (bytes.length < 4) throw new RangeError('cdr: no header');
  if (view.getUint8(1) !== 1) throw new RangeError('cdr: only little-endian CDR is read');
  let pos = 4;
  const need = (n) => { if (pos + n > bytes.length) throw new RangeError('cdr: message cut short'); };
  const align = (n) => { pos = 4 + Math.ceil((pos - 4) / n) * n; };
  const prim = (t) => {
    const n = PRIMS[t];
    align(n); need(n);
    let v;
    switch (t) {
      case 'bool': v = view.getUint8(pos) !== 0; break;
      case 'byte': case 'char': case 'uint8': v = view.getUint8(pos); break;
      case 'int8': v = view.getInt8(pos); break;
      case 'int16': v = view.getInt16(pos, true); break;
      case 'uint16': v = view.getUint16(pos, true); break;
      case 'int32': v = view.getInt32(pos, true); break;
      case 'uint32': v = view.getUint32(pos, true); break;
      case 'int64': v = Number(view.getBigInt64(pos, true)); break;
      case 'uint64': v = Number(view.getBigUint64(pos, true)); break;
      case 'float32': v = finite(view.getFloat32(pos, true)); break;
      default: v = finite(view.getFloat64(pos, true));
    }
    pos += n;
    return v;
  };
  const str = () => {
    const n = prim('uint32');
    need(n);
    const s = utf8in.decode(bytes.subarray(pos, pos + Math.max(0, n - 1)));
    pos += n;
    return s;
  };
  const one = (t) => (t === 'string' ? str() : t in PRIMS ? prim(t) : struct(t));
  function struct(t) {
    const fields = types[t];
    if (!fields) throw new SyntaxError(`cdr: no definition for ${t}`);
    if (!fields.length) { prim('uint8'); return {}; }
    const o = {};
    for (const f of fields) {
      if (!f.array) { o[f.name] = one(f.type); continue; }
      const n = f.fixed !== null ? f.fixed : prim('uint32');
      if (f.type === 'uint8') {
        need(n);
        o[f.name] = toBase64(bytes.subarray(pos, pos + n));
        pos += n;
        continue;
      }
      const a = new Array(n);
      for (let i = 0; i < n; i++) a[i] = one(f.type);
      o[f.name] = a;
    }
    return o;
  }
  return struct(root);
}

export function encode(schemaName, schema, obj) {
  const { root, types } = registry(schemaName, schema);
  let buf = new Uint8Array(256);
  let view = new DataView(buf.buffer);
  let pos = 0;
  const room = (n) => {
    if (pos + n <= buf.length) return;
    const bigger = new Uint8Array(Math.max(buf.length * 2, pos + n));
    bigger.set(buf);
    buf = bigger;
    view = new DataView(buf.buffer);
  };
  const align = (n) => {
    const to = 4 + Math.ceil((pos - 4) / n) * n;
    room(to - pos);
    pos = to;
  };
  room(4);
  buf.set([0, 1, 0, 0]);
  pos = 4;
  const prim = (t, v) => {
    const n = PRIMS[t];
    align(n); room(n);
    switch (t) {
      case 'bool': view.setUint8(pos, v ? 1 : 0); break;
      case 'byte': case 'char': case 'uint8': view.setUint8(pos, Number(v) || 0); break;
      case 'int8': view.setInt8(pos, Number(v) || 0); break;
      case 'int16': view.setInt16(pos, Number(v) || 0, true); break;
      case 'uint16': view.setUint16(pos, Number(v) || 0, true); break;
      case 'int32': view.setInt32(pos, Number(v) || 0, true); break;
      case 'uint32': view.setUint32(pos, Number(v) || 0, true); break;
      case 'int64': view.setBigInt64(pos, BigInt(Math.trunc(Number(v) || 0)), true); break;
      case 'uint64': view.setBigUint64(pos, BigInt(Math.trunc(Number(v) || 0)), true); break;
      case 'float32': view.setFloat32(pos, v === null || v === undefined ? 0 : Number(v), true); break;
      default: view.setFloat64(pos, v === null || v === undefined ? 0 : Number(v), true);
    }
    pos += n;
  };
  const str = (s) => {
    const b = utf8out.encode(s == null ? '' : String(s));
    prim('uint32', b.length + 1);
    room(b.length + 1);
    buf.set(b, pos);
    buf[pos + b.length] = 0;
    pos += b.length + 1;
  };
  const one = (t, v) => (t === 'string' ? str(v) : t in PRIMS ? prim(t, v) : struct(t, v || {}));
  function struct(t, o) {
    const fields = types[t];
    if (!fields) throw new SyntaxError(`cdr: no definition for ${t}`);
    if (!fields.length) { prim('uint8', 0); return; }
    for (const f of fields) {
      const v = o[f.name];
      if (!f.array) { one(f.type, v); continue; }
      let a = f.type === 'uint8' && typeof v === 'string' ? fromBase64(v) : (v || []);
      if (f.fixed !== null) a = Array.from({ length: f.fixed }, (_, i) => a[i]);
      else prim('uint32', a.length);
      for (let i = 0; i < a.length; i++) one(f.type, a[i]);
    }
  }
  struct(root, obj || {});
  return buf.slice(0, pos);
}
