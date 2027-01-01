const KIND = {
  ai: 'Written by AI from the documents below. Check important details.',
  passages: 'Found by searching the documents.',
};

const $ = (id) => document.getElementById(id);
const make = (tag, text = '', name = '') => {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (name) el.className = name;
  return el;
};
let last = '';
let busy = false;

/** Answers are plain text with "**bold**" and "- points". Everything is added as text, never as HTML. */
function inline(el, text) {
  text.split(/\*\*(.+?)\*\*/).forEach((part, i) => part && el.append(i % 2 ? make('strong', part) : part));
  return el;
}

const FEE = /^• (Group-\w): tuition fee (\d+), other dues (\d+), 1st semester total (\d+), 2nd and other semesters total (\d+)$/;

function feeTable(rows) {
  const table = make('table');
  const head = make('thead');
  const top = make('tr');
  top.append(make('td'), ...rows.map((r) => make('th', r[1].replace('-', ' '))));
  head.append(top);
  const body = make('tbody');
  ['Tuition fee', 'Other dues', 'First semester', 'Later semesters'].forEach((label, i) => {
    const tr = make('tr');
    tr.append(make('th', label), ...rows.map((r) => make('td', `Rs ${Number(r[i + 2]).toLocaleString('en')}`)));
    body.append(tr);
  });
  table.append(head, body);
  const box = make('div', '', 'scroll');
  box.append(table);
  return box;
}

function answerParts(text) {
  const parts = [];
  let list = null;
  let fees = [];
  const flush = () => { if (fees.length) parts.push(feeTable(fees)); fees = []; };
  for (const raw of text.split('\n')) {
    const line = raw.trim();
    const fee = line.match(FEE);
    if (fee) { fees.push(fee); list = null; continue; }
    flush();
    if (!line) { list = null; continue; }
    if (/^[-•*] /.test(line)) {
      if (!list) { list = make('ul'); parts.push(list); }
      list.append(inline(make('li'), line.slice(2)));
    } else {
      list = null;
      parts.push(inline(make('p'), line.replace(/^#+ /, '')));
    }
  }
  flush();
  return parts;
}

function add(name, ...parts) {
  const el = make('div', '', name);
  el.append(...parts);
  $('messages').append(el);
  $('messages').scrollTop = $('messages').scrollHeight;
  return el;
}

/** File names as a person would write them. */
const NAMES = { Admissions_Criteria_Paragraphsupdated: 'Admission criteria', 'Revised fee': 'Fee structure' };
const title = (name) => NAMES[name] || name[0].toUpperCase() + name.slice(1).replace(/_/g, ' ');

function sourceLine(sources) {
  if (sources.length > 3) return `Source: ${sources.length} university documents`;
  return `Source: ${sources.map((s) => title(s.source)).join(', ')}`;
}

function showAnswer(el, result) {
  const parts = answerParts(result.answer);
  if (result.kind === 'ai' || result.kind === 'passages') parts.push(make('p', KIND[result.kind], 'note'));
  if (result.kind === 'fact' && result.sources.length) parts.push(make('p', sourceLine(result.sources), 'note'));
  else {
    for (const s of result.sources.slice(0, result.kind === 'ai' ? 3 : 2)) {
      const item = make('p', '', 'source');
      item.append(make('b', title(s.source)));
      if (s.text && result.kind === 'passages') item.append(`\n${s.text.replace(/^[.\s]+/, '').slice(0, 420)}…`);
      parts.push(item);
    }
  }
  el.replaceChildren(...parts);
}

async function ask(text) {
  const question = text.trim();
  if (!question || busy) return;
  busy = true;
  chat(true);
  const send = $('form').querySelector('button');
  send.disabled = true;
  $('question').value = '';
  $('messages').querySelector('.choices')?.remove();
  const asked = add('me', question);
  const reply = add('bot', make('p', 'Looking in the documents…', 'note'));
  try {
    const response = await fetch(new URL('chat', document.baseURI), {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question, last }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail);
    showAnswer(reply, result);
    last = result.asked;
  } catch {
    reply.replaceChildren(make('p', 'The assistant could not answer just now. Wait a moment and try again.'));
    $('question').value = question;
  }
  $('messages').scrollTop += asked.getBoundingClientRect().top - $('messages').getBoundingClientRect().top - 20;     // the question at the top, the answer below it
  busy = false;
  send.disabled = false;
}

function chat(open) {
  $('chat').hidden = !open;
  $('open').hidden = open;
  $('open').setAttribute('aria-expanded', open);
  if (open && matchMedia('(min-width: 521px)').matches) $('question').focus({ preventScroll: true });
}

const asking = (text, question, name = '') => {
  const b = make('button', text, name);
  b.addEventListener('click', () => ask(question));
  return b;
};

// ---- Fees ----
function showFee(programme) {
  const rows = programme.groups.map((g) => ['', g.group, g.tuition, g.other, g.first, g.later]);
  $('fee').replaceChildren(feeTable(rows), asking('Can I get in? See the admission criteria', `What is the admission criteria for ${programme.name}?`, 'ask'));
}

async function start() {
  try {
    const facts = await (await fetch(new URL('facts', document.baseURI))).json();
    const select = $('programme');
    select.replaceChildren(...facts.programmes.map((p) => make('option', p.name)));
    select.addEventListener('change', () => showFee(facts.programmes[select.selectedIndex]));
    select.selectedIndex = Math.max(0, facts.programmes.findIndex((p) => p.name === 'BS Computer Science'));
    showFee(facts.programmes[select.selectedIndex]);
    $('scholarship-list').append(...facts.scholarships.map((name) => {
      const li = make('li');
      li.append(asking(name, `Tell me about the ${name}`));
      return li;
    }));
  } catch {
    $('fee').replaceChildren(make('p', 'The fees could not be loaded. Reload the page to try again.'));
  }
}

const CAMPUSES = [
  ['Baghdad-ul-Jadeed Campus', 'Main campus, Hasilpur Road, Bahawalpur'],
  ['Abbasia Campus', 'University Chowk, Bahawalpur'],
  ['Khawaja Fareed Campus', 'Railway Road, Bahawalpur'],
  ['Bahawalnagar Sub-Campus', 'Minchanabad Road, Bahawalnagar'],
  ['Rahim Yar Khan Sub-Campus', 'Abu Dhabi Road, Rahim Yar Khan'],
  ['Liaquatpur Sub-Campus', 'Liaquatpur'],
];
$('campus-list').append(...CAMPUSES.map(([name, place]) => {
  const li = make('li');
  const b = asking('', `Tell me about the ${name}`);
  b.append(make('strong', name), make('span', place));
  li.append(b);
  return li;
}));

for (const b of document.querySelectorAll('[data-ask]')) b.addEventListener('click', () => ask(b.dataset.ask));
$('open').addEventListener('click', () => chat(true));
$('close').addEventListener('click', () => { chat(false); $('open').focus(); });
addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('chat').hidden) chat(false); });
$('form').addEventListener('submit', (e) => { e.preventDefault(); ask($('question').value); });

add('bot', make('p', "Assalam-o-Alaikum! I'm the Student Assistant. Ask me about admission, fees, scholarships, hostels or campuses at IUB."));
add('choices', ...['What is the admission criteria for BS Computer Science?', 'What hostel facilities are available?', 'What are the bus timings?', 'How can I contact the admission office?'].map((q) => asking(q, q)));
start();
