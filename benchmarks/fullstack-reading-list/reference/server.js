// Reference implementation of the fullstack-reading-list benchmark (Node, no dependencies).
// GET/POST /api/books, PATCH/DELETE /api/books/<id>; the page is public/. Data: DATA_DIR/books.json.
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const STATUSES = ['want', 'reading', 'finished'];
const dataDir = process.env.DATA_DIR || 'data';
const file = path.join(dataDir, 'books.json');
const load = () => (fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : { next: 1, books: [] });
const store = (db) => {
  fs.mkdirSync(dataDir, { recursive: true });
  fs.writeFileSync(`${file}.tmp`, JSON.stringify(db));
  fs.renameSync(`${file}.tmp`, file);
};
const send = (res, code, body) => {
  res.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(body === undefined ? '' : JSON.stringify(body));
};
const PAGES = { '/': 'index.html', '/index.html': 'index.html', '/app.js': 'app.js' };

function readBody(req, done) {
  let raw = '';
  req.setEncoding('utf8');
  req.on('data', (chunk) => { raw += chunk; });
  req.on('end', () => {
    try {
      const body = JSON.parse(raw || 'null');
      done(body && typeof body === 'object' && !Array.isArray(body) ? body : null);
    } catch {
      done(null);
    }
  });
}

http.createServer((req, res) => {
  const url = req.url.split('?')[0];
  if (req.method === 'GET' && PAGES[url]) {
    const name = PAGES[url];
    res.writeHead(200, { 'Content-Type': name.endsWith('.js') ? 'text/javascript; charset=utf-8' : 'text/html; charset=utf-8' });
    return res.end(fs.readFileSync(path.join(__dirname, 'public', name)));
  }
  if (url === '/api/books' && req.method === 'GET') return send(res, 200, load().books);
  if (url === '/api/books' && req.method === 'POST') {
    return readBody(req, (body) => {
      if (!body) return send(res, 400, { error: 'the body must be a JSON object' });
      const title = typeof body.title === 'string' ? body.title.trim() : '';
      const author = typeof body.author === 'string' ? body.author.trim() : '';
      if (!title) return send(res, 422, { error: 'a book needs a title' });
      const db = load();
      const book = { id: db.next++, title, author, status: 'want' };
      db.books.push(book);
      store(db);
      return send(res, 201, book);
    });
  }
  const match = url.match(/^\/api\/books\/(\d+)$/);
  if (match && (req.method === 'PATCH' || req.method === 'PUT')) {
    return readBody(req, (body) => {
      const db = load();
      const book = db.books.find((b) => b.id === Number(match[1]));
      if (!book) return send(res, 404, { error: 'no such book' });
      if (!body || !STATUSES.includes(body.status)) return send(res, 422, { error: `status must be one of ${STATUSES}` });
      book.status = body.status;
      store(db);
      return send(res, 200, book);
    });
  }
  if (match && req.method === 'DELETE') {
    const db = load();
    const kept = db.books.filter((b) => b.id !== Number(match[1]));
    if (kept.length === db.books.length) return send(res, 404, { error: 'no such book' });
    db.books = kept;
    store(db);
    return send(res, 204);
  }
  return send(res, 404, { error: 'not found' });
}).listen(Number(process.env.PORT || 3000), process.env.HOST || '127.0.0.1');
