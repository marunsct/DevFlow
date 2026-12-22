# Product previews through the sandbox broker (2026-12-22)

Owner: "fix the preview option when deploying this, as currently preview is not working".

## What was wrong
- **Refused outright.** A preview needed the worker in container mode. The live worker runs commands in itself and had
  no route to Docker. The only earlier success (12-08) used a socket proxy that was removed today.
- **After the broker deploy (20:28 JST, 4667f630)**, previews started but failed on real products:
  - a static page was started with `node app.js` (browser code; it exited at once);
  - a full-stack start script ran in a bare Debian image with no Node (exit 127);
  - the port forwarder broke under a product whose `package.json` declares ES modules;
  - "No sprint has been accepted yet" for runs whose sprint was accepted at an escalation (never tagged).

## What changed
- **LF.2357:** the worker serves previews when Docker answers through the body-checking broker, whatever the command
  mode. The broker passes preview-shaped containers on the preview network only.
- **LF.2360-2363:**
  - a page with no server is served as files by the harness's own file server;
  - the preview image comes from the language table;
  - the forwarder runs as CommonJS;
  - an escalation's acceptance tags the sprint.
- Deployed 21:09 JST at 3f2d3336, after both suites passed (20,008).

## Checked end to end (21:20 JST, operator login, one at a time)

| Product | Source | Started as | State | Page |
|---|---|---|---|---|
| web-todo (static page) | live | its files, served as they are | ready | 200, "To-Do List" |
| fullstack-bookmarks (service + page) | live | `sh start.sh` | ready | 200, "Bookmarks" |
| web-todo (own start script) | accepted, sprint 1 | `npm start` | ready | 200, "Simple To-Do List App" |

Each preview was stopped (`DELETE`), and no preview container was left. The broker refused nothing in that window.

## Not yet checked
- Point-and-say in the browser frame.
- A dev server's hot reload over WebSocket.
- A Python service's `.venv` inside the preview image.
