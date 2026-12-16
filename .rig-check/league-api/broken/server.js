// Broken product (a draw is worth nothing; level teams by name Z to A) for the league-api rig check: Node's own http module, a JSON file under DATA_DIR.
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');

const dataDir = process.env.DATA_DIR || 'data';
fs.mkdirSync(dataDir, { recursive: true });
const store = path.join(dataDir, 'league.json');
const db = fs.existsSync(store) ? JSON.parse(fs.readFileSync(store, 'utf8')) : { teams: [], matches: [] };

function save() {
  fs.writeFileSync(store + '.tmp', JSON.stringify(db));
  fs.renameSync(store + '.tmp', store);
}

const key = (name) => name.trim().toLowerCase();
const goals = (n) => Number.isInteger(n) && n >= 0;

function table() {
  const rows = new Map(db.teams.map((t) => [t.name, {
    team: t.name, played: 0, won: 0, drawn: 0, lost: 0, goals_for: 0, goals_against: 0, goal_difference: 0, points: 0,
  }]));
  for (const m of db.matches) {
    for (const [side, us, them] of [[m.home, m.home_goals, m.away_goals], [m.away, m.away_goals, m.home_goals]]) {
      const row = rows.get(side);
      row.played += 1;
      row.goals_for += us;
      row.goals_against += them;
      if (us > them) { row.won += 1; row.points += 3; } else if (us === them) { row.drawn += 1; } else row.lost += 1;
      row.goal_difference = row.goals_for - row.goals_against;
    }
  }
  return [...rows.values()].sort((a, b) => b.points - a.points || b.goal_difference - a.goal_difference
    || b.goals_for - a.goals_for || (a.team < b.team ? 1 : a.team > b.team ? -1 : 0));
}

function send(res, code, body) {
  const data = body === undefined ? '' : JSON.stringify(body);
  res.writeHead(code, { 'Content-Type': 'application/json' });
  res.end(data);
}

http.createServer((req, res) => {
  let raw = '';
  req.on('data', (chunk) => { raw += chunk; });
  req.on('end', () => {
    let body = {};
    try { body = raw ? JSON.parse(raw) : {}; } catch { return send(res, 400, { error: 'not JSON' }); }
    if (!body || typeof body !== 'object') body = {};
    const url = req.url.split('?')[0];
    if (req.method === 'GET' && url === '/teams') return send(res, 200, db.teams);
    if (req.method === 'GET' && url === '/matches') return send(res, 200, db.matches);
    if (req.method === 'GET' && url === '/table') return send(res, 200, table());
    if (req.method === 'POST' && url === '/teams') {
      if (typeof body.name !== 'string' || !body.name.trim()) return send(res, 400, { error: 'a team needs a name' });
      if (db.teams.some((t) => key(t.name) === key(body.name))) return send(res, 409, { error: 'name taken' });
      const team = { name: body.name };
      db.teams.push(team);
      save();
      return send(res, 201, team);
    }
    if (req.method === 'POST' && url === '/matches') {
      const { home, away, home_goals: hg, away_goals: ag } = body;
      const known = (n) => db.teams.some((t) => t.name === n);
      if (!known(home) || !known(away) || home === away || !goals(hg) || !goals(ag)) {
        return send(res, 400, { error: 'not a match we can record' });
      }
      const match = { id: db.matches.length + 1, home, away, home_goals: hg, away_goals: ag };
      db.matches.push(match);
      save();
      return send(res, 201, match);
    }
    return send(res, 404, { error: 'not found' });
  });
}).listen(Number(process.env.PORT || 8000), process.env.HOST || '127.0.0.1');
