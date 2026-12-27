// Runs the six workflows in a real n8n and compares the results. Start it with the command in the README.
const { execFile, spawn } = require('child_process'); const fs = require('fs'); const http = require('http');
const { promisify } = require('util'); const { DatabaseSync } = require('node:sqlite'); const run = promisify(execFile);
const HOME = '/tmp/n8n-test', URL_ = 'http://127.0.0.1:5678', sleep = ms => new Promise(r => setTimeout(r, ms));
const env = { ...process.env, N8N_USER_FOLDER: HOME, N8N_DIAGNOSTICS_ENABLED: 'false', N8N_VERSION_NOTIFICATIONS_ENABLED: 'false',
  N8N_CONCURRENCY_PRODUCTION_LIMIT: '1' }; // one web request at a time; without it, equal requests in the same moment all get through
const n8n = args => run('n8n', args, { env: { ...env, N8N_RUNNERS_BROKER_PORT: '5690' }, maxBuffer: 5e7 });

// A model that answers two questions well, invents a fact for the third and admits it does not know the fourth.
const reply = q => /refund/.test(q) ? { found: true, answer: '14 days', noteId: 'POL-004', proof: 'A customer in the EU gets a full refund within 14 days after the purchase.' }
  : /outage/.test(q) ? { found: true, answer: 'Page the person on call', noteId: 'HOW-052', proof: 'First page the person on call, then post in #incidents with the time and the affected region.' }
  : /people work/.test(q) ? { found: true, answer: '120 people', noteId: 'POL-011', proof: 'The company has 120 people in four offices.' }
  : { found: false, answer: '', noteId: '', proof: '' };
// For the safety walk it gives two good points (one rests on a sentence of two words), one invented sentence, one that quotes a law and one with an urgency that does not exist.
const visit = { punten: [['Ladder niet vastgemaakt', 'Ladder vastzetten', 'nu', 'Ladder staat los tegen stelling nr. 4 en is niet vastgemaakt.'], ['Leuning los', 'Vastzetten en 24 uur laten uitharden', 'nu', 'Leuning los.'], ['Heftruck rijdt te snel', 'Snelheid beperken', 'nu', 'Heftruck reed met 20 km per uur door de loods.'],
  ['Label verlopen', 'Laten keuren volgens artikel III.3-20 van de codex', 'deze week', 'Brandblusser bij deur 2 heeft een keuringslabel van maart 2024.'], ['Vluchtweg versmald', 'Pallets weghalen', 'ooit', 'Vluchtweg achter de laadkade is half dicht door pallets.']]
  .map(([waarneming, maatregel, urgentie, bewijs]) => ({ waarneming, risico: 'letsel', maatregel, urgentie, bewijs })) };
const model = http.createServer((req, res) => { let b = ''; req.on('data', d => b += d).on('end', () => {
  const q = /Question: (.*?)\\n/.exec(b)?.[1] ?? ''; res.setHeader('content-type', 'application/json');
  res.end(JSON.stringify({ id: 'x', object: 'chat.completion', created: 1, model: 'test', choices: [{ index: 0, finish_reason: 'stop', message: { role: 'assistant', content: JSON.stringify({ output: /Genummerde notities/.test(b) ? visit : reply(q) }) } }], usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 } })); }); });

// n8n stores a run as a flat list with references; this puts it back together.
function unpack(text) { const a = JSON.parse(text); const at = i => { const v = a[i]; return Array.isArray(v) ? v.map(one) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, one(x)])) : v; };
  const one = v => typeof v === 'string' ? at(+v) : v; return at(0); }
const last = id => { const db = new DatabaseSync(HOME + '/.n8n/database.sqlite', { readOnly: true });
  const r = db.prepare('select e.status, d.data from execution_entity e join execution_data d on d.executionId = e.id where e.workflowId = ? order by e.id desc limit 1').get(id); db.close(); return r && { status: r.status, get runs() { return unpack(r.data).resultData.runData; } }; };
const out = (e, node) => e.runs[node][0].data.main[0].map(i => i.json);

const PW = 'Demo-' + Math.random().toString(36).slice(2) + '9A';
let bad = 0;
const check = (name, got, want) => { const ok = JSON.stringify(got) === JSON.stringify(want); if (!ok) bad++; console.log(ok ? 'ok  ' : 'FAIL', name, ok ? '' : `\n     got  ${JSON.stringify(got)}\n     want ${JSON.stringify(want)}`); };

(async () => {
  fs.mkdirSync(HOME + '/wf', { recursive: true }); model.listen(8099);
  for (const f of fs.readdirSync(__dirname + '/../workflows').filter(f => f.endsWith('.json'))) {
    const w = JSON.parse(fs.readFileSync(`${__dirname}/../workflows/${f}`)); w.id = 'suite' + f[9];
    for (const n of w.nodes) if (n.name === 'Chat model') { n.credentials = { openAiApi: { id: 'test', name: 'test' } }; if (process.env.MODEL_NAME) n.parameters.model.value = process.env.MODEL_NAME; }
    fs.writeFileSync(`${HOME}/wf/${f}`, JSON.stringify(w)); }
  const url = process.env.MODEL_URL || 'http://127.0.0.1:8099/v1';
  fs.writeFileSync(HOME + '/cred.json', JSON.stringify([{ id: 'test', name: 'test', type: 'openAiApi', data: { apiKey: process.env.MODEL_KEY || 'none', url } }]));
  const server = spawn('n8n', ['start'], { env, stdio: 'ignore' });
  const post = (path, data, headers = {}) => fetch(URL_ + '/rest' + path, { method: 'POST', headers: { 'content-type': 'application/json', 'browser-id': 'test', ...headers }, body: JSON.stringify(data) });
  let cookie; // while it starts, n8n answers every request with 200, so wait for a real login
  for (let i = 0; i < 150 && !cookie; i++) { const r = await post('/owner/setup', { email: 'demo@example.com', firstName: 'Demo', lastName: 'User', password: PW }).catch(() => null); cookie = r?.ok && r.headers.get('set-cookie')?.split(';')[0]; if (!cookie) await sleep(1500); }
  if (!cookie) throw new Error('n8n did not accept the first account');
  await n8n(['import:credentials', '--input=' + HOME + '/cred.json']); await n8n(['import:workflow', '--separate', '--input=' + HOME + '/wf']);
  const b = (await (await fetch(URL_ + '/rest/workflows/suiteb', { headers: { cookie, 'browser-id': 'test' } })).json()).data;
  check('B goes live', (await post('/workflows/suiteb/activate', { versionId: b.versionId }, { cookie })).status, 200);
  await Promise.all(['a', 'b', 'c', 'd', 'e', 'f'].map(async x => { const r = await post(`/workflows/suite${x}/run`, { triggerToStartFrom: { name: x === 'd' ? 'Run now' : 'Run with sample data' } }, { cookie }); if (!r.ok) console.log(x, r.status, (await r.text()).slice(0, 300)); }));
  for (let i = 0; i < 60 && ['a', 'b', 'c', 'd', 'e', 'f'].some(x => ['new', 'running'].includes(last('suite' + x)?.status ?? 'new')); i++) await sleep(500);

  let a = last('suitea'); check('A waits for a person', a.status, 'waiting');
  const form = out(a, 'Ask for approval')[0].form.replace(/^https?:\/\/[^/]+/, URL_);
  await fetch(form); await sleep(800); check('A opening the link approves nothing', last('suitea').status, 'waiting');
  const body = new FormData(); body.set('field-0', 'Approve only these numbers'); body.set('field-1', 'INV-1003');
  const sent = await fetch(form, { method: 'POST', body }); for (let i = 0; i < 20 && ['waiting', 'running'].includes(last('suitea').status); i++) await sleep(500);
  a = last('suitea'); check('A form is accepted', sent.status, 200);
  const ra = out(a, 'Result')[0]; delete ra.failedItems; check('A result', ra, { received: 10, booked: 5, bookedAfterApproval: 1, rejected: 1, failed: 3 });

  const rb = out(last('suiteb'), 'Result')[0]; delete rb.list; check('B result', rb, { received: 10, priority: 3, qualified: 2, nurture: 3, failed: 2 });
  const lead = message => fetch(URL_ + '/webhook/lead-intake', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name: 'Test', email: 'test@firm.example', company: 'Firm', employees: '25', budget: '€ 8.000,00', message }) }).then(r => r.json()).then(r => (Array.isArray(r) ? r[0] : r).list[0]);
  check('B web form, first time', (await lead('Automate our orders this month')).slice(0, 13), '100 priority:'); await sleep(1500);
  check('B web form, same message again', await lead('Automate our orders this month'), '100 failed: Not contacted: already received'); await sleep(1500);
  const atOnce = await Promise.all(Array.from({ length: 20 }, () => lead('Twenty times at the same moment')));
  check('B web form, the same lead 20 times at once', [atOnce.filter(x => x.startsWith('65 qualified:')).length, atOnce.filter(x => x.endsWith('already received')).length], [1, 19]);
  check('B web form, new question', (await lead('One more thing about our mailbox')).slice(0, 13), '65 qualified:');

  check('C odd days', out(last('suitec'), 'Write the report')[0].oddDays, 2);
  const d = out(last('suited'), 'Freshness report')[0]; check('D result', [d.checked, d.fresh, d.needsOwner, d.blocked], [9, 4, 4, 1]);
  const e = out(last('suitee'), 'Look up the proof'); if (process.env.MODEL_URL) console.log(JSON.stringify(e, null, 1));
  else check('E result, the invented answer is stopped', e.map(x => x.source ?? x.reason), ['POL-004', 'HOW-052', 'the proof is not in the note', 'the notes do not say']);
  const f = out(last('suitef'), 'Controleer elk punt')[0]; if (process.env.MODEL_URL) console.log(JSON.stringify(f, null, 1));
  else { check('F keeps the two points that quote the notes', f.punten.map(p => [p.waarneming, p.zin]), [['Ladder niet vastgemaakt', 1], ['Leuning los', 6]]);
    check('F stops the rest and says why', f.gestopt.map(g => g.reden), ['de bewijszin staat niet in de notities', 'noemt een wet of norm, die vul jij in', 'onbekende urgentie']);
    check('F shows every sentence that is not in the report', f.nietVerwerkt.length, 6);
    const step = JSON.parse(fs.readFileSync(__dirname + '/../workflows/workflow_f_veiligheidsrondgang.n8n.json')).nodes.find(n => n.name === 'Controleer elk punt').parameters.jsCode;
    const broken = new Function('$input', '$', step)({ all: () => [{ json: { output: {} } }] }, () => ({ itemMatching: () => ({ json: { zinnen: ['Gaslek.'] } }) }))[0].json;
    const kept = maatregel => new Function('$input', '$', step)({ all: () => [{ json: { output: { punten: [{ waarneming: 'Gaslek', risico: 'brand', maatregel, urgentie: 'nu', bewijs: 'Gaslek.' }] } } }] }, () => ({ itemMatching: () => ({ json: { zinnen: ['Gaslek.'] } }) }))[0].json.punten.length;
    const laws = ['de Arbowet', 'Arbeidsomstandighedenwet', 'het Bouwbesluit', 'PGS 15', 'Europese regelgeving', 'NEN 3140', 'artikel 3.5', 'richtlijn 2009/104/EG', 'wettelijk verplicht', 'het KB van 1998', 'de Welzijnswet', 'het ARAB', 'NBN EN 3-7', 'de normen', 'NEN3140', 'nen 3140', 'PGS15', 'ISO45001', 'EN 397', 'atex zone 2', 'kb van 1998', 'de bouwverordening', 'de veiligheidsnormen', 'het Besluit bouwwerken leefomgeving', 'het Bbl', 'het veiligheidsreglement', 'de Arbeidsomstandighedenregeling', 'de ministeriële regeling'];
    check('F stops a law or standard under its common names', laws.filter(l => kept('Herstellen volgens ' + l)), []);
    const plain = ['Leuning vastzetten', 'Enorm gat dichten', 'Normaal slot plaatsen', 'Laten weten aan de ploeg', 'Natte vloer drogen', 'Besluit nemen over de trap', 'Kabel in een goot leggen', 'Regelaar vervangen', 'Isolatie herstellen', 'Trap EN leuning schoonmaken', 'Mensen op afstand houden', 'Klimaatregeling nakijken'];
    check('F leaves plain measures alone', plain.filter(m => !kept(m)), []);
    check('F says so when the model gives no usable answer', [broken.fout.slice(0, 41), broken.nietVerwerkt], ['het model gaf geen bruikbaar antwoord, we', ['Gaslek.']]); }
  server.kill(); console.log(bad ? `${bad} failed` : 'all passed'); process.exit(bad ? 1 : 0);
})().catch(e => { console.error(String(e.message).slice(0, 300), String(e.stdout ?? '').slice(-500)); process.exit(1); });
