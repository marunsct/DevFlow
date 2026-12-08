# Product preview trial in container mode (2026-12-08)

Owner: "turn on the preview app at the next gap", then "do it between measured batches". No measured run was live from 23:21 to 23:25 JST.

## What was found first
- `PRODUCT_PREVIEW` was `off` (the compose default), so the Preview tab answered 403 "Previews are off on this deployment". It had never been on in this deployment: the 2026-11-20 trials (`2026-11-20-preview-real-docker-trial.md`) switched it on only inside the process that started each preview, with the worker in container mode through `docker-compose.sandbox.yml`.
- With the switch on, a start still failed: a preview needs `SANDBOX_EXECUTION_MODE=container`, and `.env` has `in-container` (since the first setup; every measured run used it).

## Trial (23:21-23:25 JST, no measured run live)
1. `PRODUCT_PREVIEW=on` in the git-ignored `.env`, applied at 21:53 JST by a same-image `ship-live` on 0e1af37.
2. `COMPOSE_FILE=docker-compose.yml:docker-compose.override.yml:docker-compose.sandbox.yml docker compose up -d --no-build worker docker-proxy`: the worker came up healthy in container mode with `DOCKER_HOST=tcp://docker-proxy:2375`, same image, same data volume.
3. `POST /api/runs/run-642ade17-.../preview` (a finished web-todo-react run): `starting`, then `ready` in about 20 s (`npm start`, sprint 1, commit 9752824dafb3); one container on the `devflow-preview` network.
4. The page through the app's proxy answered 403 from the product itself: Vite's dev server said `Blocked request. This host ("devflow-preview-...") is not allowed. ... add it to server.allowedHosts`.
5. `DELETE .../preview`: `stopped`, no preview container left.
6. The worker was recreated without the overlay: `SANDBOX_EXECUTION_MODE=in-container`, `DOCKER_HOST` empty, same mounts; the hold on new runs was lifted and two runs started (23:25 JST).

## Finding
The preview machinery works in container mode (start, ready, proxy reaches the product, stop). The first real product it met, a Vite page, refused the request because the app's proxy sends the preview container's own name as `Host`, and Vite (and webpack-dev-server, Angular's dev server) accept only `localhost`, loopback addresses and configured names. A general fault, not a stack one: the product should see the host it would see at home. Fixed in LF.2098 (the proxy asks the product with `Host: localhost:<port>`).

## Still to do before the preview is on for real
- Container mode for the worker (a deployment choice: it changes where every product command runs; the measured batches ran `in-container`). The trial was a preview-only switch of the mode; `docker-compose.sandbox.yml` is the way.
- The browser frame end to end (the run page, point and say), WebSocket traffic through the proxy (a dev server's hot reload), and a service product's request console were not exercised.
