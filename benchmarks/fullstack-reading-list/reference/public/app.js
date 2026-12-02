// The reading-list page: the list lives on the server; this page shows it and sends each change.
const STATUSES = [['want', 'Want to read'], ['reading', 'Reading'], ['finished', 'Finished']];
const list = document.getElementById('books');
const filter = document.getElementById('filter');
const error = document.getElementById('error');
let books = [];

async function call(method, url, body) {
  const answer = await fetch(url, {
    method, headers: { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!answer.ok) throw new Error((await answer.json().catch(() => ({}))).error || `the server answered ${answer.status}`);
  return answer.status === 204 ? null : answer.json();
}

async function refresh() {
  books = await call('GET', '/api/books');
  render();
}

function render() {
  const finished = books.filter((book) => book.status === 'finished').length;
  document.getElementById('count').textContent = `Books finished: ${finished}`;
  list.replaceChildren(...books.filter((book) => filter.value === 'all' || book.status === filter.value).map(row));
}

function row(book) {
  const item = document.createElement('li');
  item.className = 'book';
  const text = document.createElement('span');
  text.className = 'text';
  const title = document.createElement('strong');
  title.textContent = book.title;
  text.append(title);
  if (book.author) {
    const author = document.createElement('span');
    author.className = 'author';
    author.textContent = ` by ${book.author}`;
    text.append(author);
  }
  const status = document.createElement('select');
  status.setAttribute('aria-label', 'Status');
  for (const [value, label] of STATUSES) status.add(new Option(label, value, false, value === book.status));
  status.addEventListener('change', () => change(() => call('PATCH', `/api/books/${book.id}`, { status: status.value })));
  const remove = document.createElement('button');
  remove.type = 'button';
  remove.textContent = 'Remove';
  remove.addEventListener('click', () => change(() => call('DELETE', `/api/books/${book.id}`)));
  item.append(text, status, remove);
  return item;
}

async function change(send) {
  try {
    await send();
    error.textContent = '';
  } catch (failed) {
    error.textContent = failed.message;
  }
  await refresh();
}

document.getElementById('add').addEventListener('submit', (event) => {
  event.preventDefault();
  const title = document.getElementById('title');
  const author = document.getElementById('author');
  if (!title.value.trim()) {
    error.textContent = 'A book needs a title.';
    return;
  }
  change(async () => {
    await call('POST', '/api/books', { title: title.value, author: author.value });
    title.value = '';
    author.value = '';
  });
});
filter.addEventListener('change', render);
refresh().catch((failed) => { error.textContent = failed.message; });
