/* مساعد المؤمن: خادم الحسابات وغرفة التسميع (دالة واحدة، بلا مكتبات) */
const crypto = require('crypto');
const E = process.env, PID = 'musaed-almumin';
const FS = `https://firestore.googleapis.com/v1/projects/${PID}/databases/(default)/documents`;
const IDT = 'https://identitytoolkit.googleapis.com/v1';
const QUOTA = 30, MAXP = 3, DUR = [10, 15, 20, 25, 30];
const b64u = b => Buffer.from(b).toString('base64').replace(/=/g, '').replace(/\+/g, '-').replace(/\//g, '_');
const out = (code, o) => ({ statusCode: code, headers: { 'Content-Type': 'application/json' }, body: o });
const bad = (m, c) => { const e = new Error(m); e.code = c || 400; return e; };
let SA = null, GT = null, GTX = 0;
async function gtok() {
  if (GT && Date.now() < GTX) return GT;
  if (!SA) SA = JSON.parse(Buffer.from(E.FIREBASE_SA_B64 || '', 'base64').toString('utf8'));
  const now = Math.floor(Date.now() / 1000);
  const h = b64u(JSON.stringify({ alg: 'RS256', typ: 'JWT' })), p = b64u(JSON.stringify({ iss: SA.client_email, scope: 'https://www.googleapis.com/auth/cloud-platform', aud: 'https://oauth2.googleapis.com/token', iat: now, exp: now + 3600 }));
  const sig = b64u(crypto.createSign('RSA-SHA256').update(h + '.' + p).sign(SA.private_key));
  const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: 'grant_type=' + encodeURIComponent('urn:ietf:params:oauth:grant-type:jwt-bearer') + '&assertion=' + h + '.' + p + '.' + sig });
  const j = await r.json(); if (!j.access_token) throw bad('SERVER_AUTH', 500);
  GT = j.access_token; GTX = Date.now() + 3300000; return GT;
}
const enc = v => v === null ? { nullValue: null } : Array.isArray(v) ? { arrayValue: { values: v.map(enc) } } : typeof v === 'boolean' ? { booleanValue: v } : typeof v === 'number' ? { integerValue: String(Math.round(v)) } : typeof v === 'object' ? { mapValue: { fields: Object.fromEntries(Object.entries(v).map(([k, x]) => [k, enc(x)])) } } : { stringValue: String(v) };
const dec = v => !v ? null : 'stringValue' in v ? v.stringValue : 'integerValue' in v ? +v.integerValue : 'booleanValue' in v ? v.booleanValue : 'arrayValue' in v ? (v.arrayValue.values || []).map(dec) : 'mapValue' in v ? Object.fromEntries(Object.entries(v.mapValue.fields || {}).map(([k, x]) => [k, dec(x)])) : null;
const docOf = j => { const o = {}; for (const k in (j.fields || {})) o[k] = dec(j.fields[k]); return o; };
async function fs(method, path, body) {
  const r = await fetch(FS + path, { method, headers: { Authorization: 'Bearer ' + await gtok(), 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  if (r.status === 404) return null; const j = await r.json().catch(() => ({})); if (!r.ok) throw bad('DB', 500); return j;
}
const fsGet = async p => { const j = await fs('GET', '/' + p); return j ? docOf(j) : null; };
const fsSet = (p, o) => fs('PATCH', '/' + p + '?' + Object.keys(o).map(k => 'updateMask.fieldPaths=' + encodeURIComponent(k)).join('&'), { fields: Object.fromEntries(Object.entries(o).map(([k, v]) => [k, enc(v)])) });
/* تحقق من هوية المتصل برمز Firebase */
async function who(idToken) {
  if (!idToken) throw bad('AUTH', 401);
  const r = await fetch(`${IDT}/accounts:lookup?key=${E.FB_KEY}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ idToken }) });
  const j = await r.json().catch(() => ({})), u = j.users && j.users[0];
  if (!u) throw bad('AUTH', 401); if (!u.emailVerified) throw bad('UNVERIFIED', 403);
  return { uid: u.localId, email: (u.email || '').toLowerCase(), name: (u.displayName || '').slice(0, 40) || 'مستخدم' };
}
/* LiveKit */
function lkJwt(grant, sub, name, ttl) {
  const now = Math.floor(Date.now() / 1000), h = b64u(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const p = b64u(JSON.stringify(Object.assign({ iss: E.LIVEKIT_API_KEY, nbf: now - 5, exp: now + (ttl || 600), video: grant }, sub ? { sub, name } : {})));
  return h + '.' + p + '.' + b64u(crypto.createHmac('sha256', E.LIVEKIT_API_SECRET).update(h + '.' + p).digest());
}
async function lk(method, body, room) {
  const r = await fetch(`https://${E.LIVEKIT_HOST}/twirp/livekit.RoomService/${method}`, { method: 'POST', headers: { Authorization: 'Bearer ' + lkJwt({ roomCreate: true, roomList: true, roomAdmin: true, room }), 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({})); if (!r.ok) { const e = bad('LK', 502); e.lk = j; throw e; } return j;
}
const mkey = () => new Date().toISOString().slice(0, 7);
const usedOf = (u, now) => { const q = (u && u.rq) || {}; let used = q.m === mkey() ? (q.used || 0) : 0; return used; };
/* تسوية غرفة سابقة: يُحسب فقط الوقت منذ دخول أول مشارك، وغرفة لم يدخلها أحد لا تُحسب */
async function settle(uid, u) {
  const q = (u && u.rq) || {}; if (!q.open) return usedOf(u);
  let add = 0; const r = await fsGet('rooms/' + q.open.code);
  if (r && r.t0) { if (!r.closed && r.ends > Date.now()) return { busy: q.open.code, used: usedOf(u) }; add = Math.max(1, Math.min(r.mins, Math.ceil((Math.min(Date.now(), r.ends) - r.t0) / 60000))); }
  else if (r && !r.closed && r.wait > Date.now()) return { busy: q.open.code, used: usedOf(u) };
  const used = usedOf(u) + add; await fsSet('quota/' + uid, { rq: { m: mkey(), used } }); return used;
}
const WAIT = 10 * 60000;
const SECS = ['mushaf', 'listen', 'tsm', 'taj', 'taf', 'room', 'acc'], STS = ['ok', 'issue', 'maint', 'off'];
const isAdmin = me => (E.ADMINS || '').toLowerCase().split(',').map(x => x.trim()).filter(Boolean).includes(me.email);
async function gate(k) { const c = await fsGet('config/status'); const x = c && c[k]; if (x && (x.st === 'maint' || x.st === 'off')) { const e = bad('MAINT', 503); e.extra = { msg: x.msg || '' }; throw e; } }
const pgN = x => Math.max(1, Math.min(604, Math.floor(+x) || 1));
function cleanSetup(x) { if (!x || typeof x !== 'object') return null; const a = pgN(x.a), b = Math.max(a, Math.min(a + 29, pgN(x.b))), rec = String(x.rec || '').slice(0, 60), riw = String(x.riw || '').slice(0, 24); if (!/^[\w:.\-]*$/.test(rec) || !/^[\w\-]*$/.test(riw)) return null; return { a, b, rec, riw }; }
const OPS = {
  /* حالة الأقسام: يقرؤها الجميع، ويغيّرها المشرف فقط */
  async status(a) { const c = (await fsGet('config/status')) || {}, s = {}; for (const k of SECS) if (c[k] && c[k].st && c[k].st !== 'ok') s[k] = { st: c[k].st, msg: String(c[k].msg || '').slice(0, 200) }; let admin = false; if (a.idToken) { try { admin = isAdmin(await who(a.idToken)); } catch (e) { } } return { s, admin, t: Date.now() }; },
  async status_set(a) { const me = await who(a.idToken); if (!isAdmin(me)) throw bad('FORBIDDEN', 403); if (!SECS.includes(a.key) || !STS.includes(a.st)) throw bad('BAD'); await fsSet('config/status', { [a.key]: { st: a.st, msg: String(a.msg || '').slice(0, 200), at: Date.now(), by: me.email } }); return OPS.status({}); },
  async health() { let l = false, d = false; try { await lk('ListRooms', {}); l = true; } catch (e) { } try { await fsGet('rooms/000000'); d = true; } catch (e) { } return { lk: l, db: d }; },
  async login_phone(a) {
    const phone = String(a.phone || '').replace(/[^\d+]/g, ''), pass = String(a.password || '');
    if (!/^\+\d{8,15}$/.test(phone) || pass.length < 6) throw bad('INVALID_LOGIN_CREDENTIALS');
    const q = await fs('POST', ':runQuery', { structuredQuery: { from: [{ collectionId: 'users' }], where: { fieldFilter: { field: { fieldPath: 'phone' }, op: 'EQUAL', value: { stringValue: phone } } }, limit: 2 } });
    const hit = (q || []).filter(x => x.document); if (hit.length !== 1) throw bad('INVALID_LOGIN_CREDENTIALS');
    const uid = hit[0].document.name.split('/').pop();
    const lr = await fetch(`${IDT}/projects/${PID}/accounts:lookup`, { method: 'POST', headers: { Authorization: 'Bearer ' + await gtok(), 'Content-Type': 'application/json' }, body: JSON.stringify({ localId: [uid] }) });
    const lu = ((await lr.json().catch(() => ({}))).users || [])[0]; if (!lu || !lu.email) throw bad('INVALID_LOGIN_CREDENTIALS');
    const r = await fetch(`${IDT}/accounts:signInWithPassword?key=${E.FB_KEY}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: lu.email, password: pass, returnSecureToken: true }) });
    const j = await r.json().catch(() => ({})); if (!r.ok) throw bad(/TOO_MANY/.test((j.error || {}).message || '') ? 'TOO_MANY_ATTEMPTS_TRY_LATER' : 'INVALID_LOGIN_CREDENTIALS');
    return { localId: j.localId, email: j.email, displayName: j.displayName || '', idToken: j.idToken, refreshToken: j.refreshToken, expiresIn: j.expiresIn, emailVerified: !!lu.emailVerified };
  },
  async quota(a) { const me = await who(a.idToken), u = await fsGet('quota/' + me.uid); let x = await settle(me.uid, u); const busy = x && x.busy; if (busy) x = x.used; return { quota: QUOTA, used: x, open: busy || null }; },
  async room_create(a) {
    await gate('room'); const me = await who(a.idToken), mins = +a.mins; if (!DUR.includes(mins)) throw bad('BAD_MINS');
    const u = await fsGet('quota/' + me.uid); let used = await settle(me.uid, u);
    if (used && used.busy) { try { await OPS.room_end({ idToken: a.idToken, code: used.busy, _me: me }); } catch (e) { } used = await settle(me.uid, await fsGet('quota/' + me.uid)); if (used && used.busy) used = used.used; }
    if (used + mins > QUOTA) { const e = bad('QUOTA', 402); e.extra = { left: Math.max(0, QUOTA - used) }; throw e; }
    let code = ''; for (let i = 0; i < 6; i++) { code = String(crypto.randomInt(100000, 1000000)); const ex = await fsGet('rooms/' + code); if (!ex || ex.closed || (ex.t0 ? ex.ends < Date.now() : ex.wait < Date.now())) break; code = ''; }
    if (!code) throw bad('BUSY', 503);
    const now = Date.now();
    await fsSet('rooms/' + code, { owner: me.uid, ownerName: me.name, mins, created: now, wait: now + WAIT, t0: 0, ends: 0, page: Math.max(1, Math.min(604, +a.page || 1)), mic: '', closed: false, setup: cleanSetup(a.setup) || { a: 0, b: 0, rec: '', riw: '' } });
    await fsSet('quota/' + me.uid, { rq: { m: mkey(), used, open: { code } } });
    return { code, mins, owner: true, wait: now + WAIT, left: QUOTA - used, setup: cleanSetup(a.setup) };
  },
  /* صاحب الغرفة ينتظر بلا اتصال صوتي وبلا احتساب وقت حتى يدخل أول مشارك */
  async room_state(a) { const me = await who(a.idToken), code = String(a.code || ''), r = await fsGet('rooms/' + code); if (!r || r.owner !== me.uid) throw bad('NO_ROOM', 404); return { t0: r.t0 || 0, ends: r.ends || 0, closed: !!r.closed || (!r.t0 && r.wait < Date.now()) }; },
  /* نظرة على الغرفة قبل دخولها: لا تبدأ الوقت ولا تفتح اتصالاً، ليجهّز المشارك التلاوة أولاً */
  async room_peek(a) {
    await gate('room'); const me = await who(a.idToken), code = String(a.code || '').replace(/\D/g, ''), r = code.length === 6 ? await fsGet('rooms/' + code) : null, now = Date.now();
    if (!r || r.closed || (r.t0 ? r.ends < now + 5000 : r.wait < now)) throw bad('NO_ROOM', 404);
    return { code, started: !!r.t0, owner: r.owner === me.uid, ownerName: r.ownerName, mins: r.mins, setup: r.setup && r.setup.a ? r.setup : null };
  },
  async room_join(a) {
    await gate('room'); const me = await who(a.idToken), code = String(a.code || '').replace(/\D/g, ''); let r = code.length === 6 ? await fsGet('rooms/' + code) : null;
    if (!r || r.closed) throw bad('NO_ROOM', 404);
    const owner = r.owner === me.uid, now = Date.now();
    if (!r.t0) {
      if (r.wait < now) throw bad('NO_ROOM', 404); if (owner) throw bad('WAITING', 409);
      await lk('CreateRoom', { name: code, emptyTimeout: 180, departureTimeout: 180, maxParticipants: MAXP }, code);
      r.t0 = now; r.ends = now + r.mins * 60000; await fsSet('rooms/' + code, { t0: r.t0, ends: r.ends });
    }
    if (r.ends < now + 5000) throw bad('NO_ROOM', 404);
    if (!owner) { const ps = (await lk('ListParticipants', { room: code }, code)).participants || []; if (!ps.some(p => p.identity === me.uid) && ps.filter(p => p.identity !== r.owner).length >= MAXP - 1) throw bad('FULL', 409); }
    return { code, ends: r.ends, mins: r.mins, owner, ownerId: r.owner, ownerName: r.ownerName, page: r.page, mic: r.mic || '', setup: r.setup && r.setup.a ? r.setup : null, url: 'wss://' + E.LIVEKIT_HOST, token: lkJwt({ room: code, roomJoin: true, canPublish: owner || r.mic === me.uid, canSubscribe: true, canPublishData: true }, me.uid, me.name, Math.ceil((r.ends - now) / 1000) + 120) };
  },
  /* صاحب الغرفة يفتح ميكروفون قارئ واحد ويغلق غيره. target فارغ = إغلاق الجميع */
  async room_mic(a) {
    const me = await who(a.idToken), code = String(a.code || ''), r = await fsGet('rooms/' + code); if (!r || r.owner !== me.uid) throw bad('FORBIDDEN', 403);
    const ps = (await lk('ListParticipants', { room: code }, code)).participants || [], target = String(a.target || '');
    for (const p of ps) { if (p.identity === r.owner) continue; await lk('UpdateParticipant', { room: code, identity: p.identity, permission: { canSubscribe: true, canPublishData: true, canPublish: p.identity === target } }, code); }
    await fsSet('rooms/' + code, { mic: target }); return { mic: target };
  },
  async room_page(a) { const me = await who(a.idToken), code = String(a.code || ''), r = await fsGet('rooms/' + code); if (!r || r.owner !== me.uid) throw bad('FORBIDDEN', 403); await fsSet('rooms/' + code, { page: Math.max(1, Math.min(604, +a.page || 1)) }); return {}; },
  /* أي مشارك يُنهي الغرفة إذا غاب صاحبها عنها (يتحقق الخادم من غيابه فعلاً) */
  async room_abandon(a) {
    const me = await who(a.idToken), code = String(a.code || ''), r = await fsGet('rooms/' + code); if (!r || !r.t0) throw bad('NO_ROOM', 404); if (r.closed) return { closed: true };
    const ps = (await lk('ListParticipants', { room: code }, code)).participants || [];
    if (ps.some(p => p.identity === r.owner)) throw bad('OWNER_PRESENT', 409);
    if (r.owner !== me.uid && !ps.some(p => p.identity === me.uid)) throw bad('FORBIDDEN', 403);
    try { await lk('DeleteRoom', { room: code }, code); } catch (e) { }
    await fsSet('rooms/' + code, { closed: true, ends: Math.min(r.ends, Date.now()) });
    try { await settle(r.owner, await fsGet('quota/' + r.owner)); } catch (e) { }
    return { closed: true };
  },
  /* صاحب الغرفة يمدّد الجلسة من رصيده الشهري */
  async room_extend(a) {
    const me = await who(a.idToken), code = String(a.code || ''), add = +a.add, r = await fsGet('rooms/' + code);
    if (!r || r.owner !== me.uid) throw bad('FORBIDDEN', 403); if (![5, 10, 15].includes(add)) throw bad('BAD');
    if (!r.t0 || r.closed || r.ends < Date.now()) throw bad('NO_ROOM', 404);
    const used = usedOf(await fsGet('quota/' + me.uid));
    if (used + r.mins + add > QUOTA) { const e = bad('QUOTA', 402); e.extra = { left: Math.max(0, QUOTA - used - r.mins) }; throw e; }
    const mins = r.mins + add, ends = r.ends + add * 60000; await fsSet('rooms/' + code, { mins, ends });
    return { mins, ends, left: QUOTA - used - mins };
  },
  async room_end(a) {
    const me = a._me || await who(a.idToken), code = String(a.code || ''), r = await fsGet('rooms/' + code); if (!r || r.owner !== me.uid) throw bad('FORBIDDEN', 403);
    if (r.t0) { try { await lk('DeleteRoom', { room: code }, code); } catch (e) { } }
    await fsSet('rooms/' + code, { closed: true, ends: r.t0 ? Math.min(r.ends, Date.now()) : 0 });
    const used = await settle(me.uid, await fsGet('quota/' + me.uid)); const n = typeof used === 'number' ? used : used.used; return { used: n, left: Math.max(0, QUOTA - n) };
  }
};
exports.main = async args => {
  try {
    if ((args.__ow_method || '').toLowerCase() === 'options') return out(204, {});
    const f = OPS[args.op]; if (!f) return out(200, { ok: true, v: 1 });
    return out(200, await f(args));
  } catch (e) { if (!e.code || e.code >= 500) console.error(e.message, e.lk || '', e.stack); return out(e.code || 500, Object.assign({ error: e.code ? e.message : 'SERVER' }, e.extra || {})); }
};
