// Reference product for the guestbook-app rig check: Node's own http module and a JSON file under DATA_DIR.
const http = require('http');
const fs = require('fs');
const path = require('path');

const DATA = process.env.DATA_DIR || 'data';
fs.mkdirSync(DATA, { recursive: true });
const STORE = path.join(DATA, 'entries.json');
let entries = fs.existsSync(STORE) ? JSON.parse(fs.readFileSync(STORE, 'utf8')) : [];
const PAGE = fs.readFileSync(path.join(__dirname, 'public', 'index.html'));

function save() {
  fs.writeFileSync(STORE + '.tmp', JSON.stringify(entries));
  fs.renameSync(STORE + '.tmp', STORE);
}

function send(res, code, body, type = 'application/json') {
  const data = type === 'application/json' ? JSON.stringify(body) : body;
  res.writeHead(code, { 'Content-Type': type });
  res.end(data);
}

const MAX = 280;
function problem(body) {
  if (!body || typeof body !== 'object') return 'send a JSON object';
  if (typeof body.name !== 'string' || !body.name.trim()) return 'a name is needed';
  if (typeof body.message !== 'string' || !body.message.trim()) return 'a message is needed';
  if ([...body.message].length > MAX) return `a message may be at most ${MAX} characters`;
  return '';
}

http.createServer((req, res) => {
  const url = req.url.split('?')[0];
  if (req.method === 'GET' && (url === '/' || url === '/index.html')) return send(res, 200, PAGE, 'text/html; charset=utf-8');
  if (url === '/api/entries' && req.method === 'GET') return send(res, 200, entries);
  if (url === '/api/entries' && req.method === 'POST') {
    let raw = '';
    req.on('data', (chunk) => { raw += chunk; });
    req.on('end', () => {
      let body;
      try { body = JSON.parse(raw || 'null'); } catch { body = null; }
      const wrong = problem(body);
      if (wrong) return send(res, 400, { error: wrong });
      const entry = { name: body.name.trim(), message: body.message, created_at: new Date().toISOString() };
      entries.unshift(entry);
      save();
      return send(res, 201, entry);
    });
    return undefined;
  }
  return send(res, 404, { error: 'not found' });
}).listen(Number(process.env.PORT || 3000), process.env.HOST || '127.0.0.1');
