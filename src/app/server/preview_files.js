// A preview's file server (plan WS.4), for a product that is a page and nothing more: no server of its own and no
// start of its own. Its user opens its files, so this serves them as they are, from the folder it is started in,
// on HOST:PORT, beside the port forwarder (`preview_forwarder.js`) as any product is:
//   node preview_files.js
// It serves GET and HEAD only, nothing outside its folder (a link included) and no hidden file or folder.
'use strict';
const fs = require('fs');
const http = require('http');
const path = require('path');

const root = fs.realpathSync(process.cwd());
const port = Number(process.env.PORT);
const host = process.env.HOST || '0.0.0.0';
const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.htm': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.cjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.map': 'application/json; charset=utf-8',
  '.webmanifest': 'application/manifest+json',
  '.txt': 'text/plain; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.webp': 'image/webp',
  '.avif': 'image/avif',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.wasm': 'application/wasm',
  '.mp3': 'audio/mpeg',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
};

function answer(response, status, text) {
  response.writeHead(status, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
  response.end(text);
}

function inside(file) {
  return file === root || file.startsWith(root + path.sep);
}

http.createServer((request, response) => {
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    response.setHeader('Allow', 'GET, HEAD');
    answer(response, 405, 'Method not allowed');
    return;
  }
  let wanted;
  try {
    wanted = decodeURIComponent(new URL(request.url, 'http://localhost').pathname);
  } catch {
    answer(response, 400, 'Bad request');
    return;
  }
  if (wanted.split('/').some((part) => part.startsWith('.') && part !== '')) {
    answer(response, 404, 'Not found');
    return;
  }
  let file = path.resolve(root, '.' + path.posix.normalize('/' + wanted));
  if (!inside(file)) {
    answer(response, 404, 'Not found');
    return;
  }
  fs.stat(file, (statError, found) => {
    if (!statError && found.isDirectory()) file = path.join(file, 'index.html');
    fs.realpath(file, (error, real) => {
      if (error || !inside(real)) {
        answer(response, 404, 'Not found');
        return;
      }
      fs.stat(real, (sizeError, kept) => {
        if (sizeError || !kept.isFile()) {
          answer(response, 404, 'Not found');
          return;
        }
        response.writeHead(200, {
          'Content-Type': TYPES[path.extname(real).toLowerCase()] || 'application/octet-stream',
          'Content-Length': kept.size,
          'Cache-Control': 'no-store',
        });
        if (request.method === 'HEAD') {
          response.end();
          return;
        }
        fs.createReadStream(real).on('error', () => response.destroy()).pipe(response);
      });
    });
  });
}).listen(port, host, () => {
  console.log(`preview: serving the page's files from ${root} at http://${host}:${port}/`);
});
