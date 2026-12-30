"""FastAPI application factory for the web control plane.

Step 6 of the workflow plan.  This is the entry point for the web server.
It mounts the upload, runs, progress, and review routers, and manages
the shared state (event bus, workflow runner, upload directory).

Usage:
    uvicorn app.server.api:app --reload

Or programmatically:
    from app.server.api import create_app
    app = create_app()
"""

from __future__ import annotations

import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.server.events import EventBus
from app.server.progress import create_progress_router
from app.server.runner import WorkflowRunner
from app.server.models import ServerHealth
from app.server.runs import create_runs_router
from app.server.context import set_correlation_id
from app.server.uploads import ensure_upload_dir

#: A product preview's own paths (plan WS.4): its page has an opaque origin, so its requests are cross-origin and
#: carry no credentials; the preview answers their CORS itself, and the app's origin list does not apply to them.
_A_PREVIEW_PATH = re.compile(r"^/api/runs/[^/]+/preview/app/")


class _CORSExceptPreviews(CORSMiddleware):
    """The app's CORS rules for everything but a product preview's paths, which pass through untouched."""

    async def __call__(self, scope, receive, send) -> None:  # type: ignore[override]
        if scope.get("type") == "http" and _A_PREVIEW_PATH.match(str(scope.get("path") or "")):
            await self.app(scope, receive, send)
            return
        await super().__call__(scope, receive, send)


def create_app(
    *,
    model: str | None = None,
    repo_root: str | None = None,
    upload_dir: str | None = None,
) -> FastAPI:
    """Build the FastAPI application with every router mounted."""
    effective_repo_root = repo_root or os.environ.get(
        "WORKFLOW_REPO_ROOT", str(Path(__file__).resolve().parents[3])
    )
    effective_upload_dir = upload_dir or os.environ.get(
        "WORKFLOW_UPLOAD_DIR", str(Path(effective_repo_root) / "uploads")
    )

    from app.server.logging_config import configure_logging

    configure_logging()

    # app.config.load_settings, not the settings *route handler* of the same
    # name: importing the handler here passed an un-awaited coroutine into
    # configure_tracing, which then silently fell back to environment variables.
    from app.config import load_settings
    from app.tracing import configure_tracing

    configure_tracing(load_settings())

    from app.server.events import EventBus
    from app.server.run_store import RunStore
    from app.server.runner import WorkflowRunner

    run_store = RunStore.shared()
    event_bus = EventBus()
    runner = WorkflowRunner(
        event_bus, model=model, repo_root=effective_repo_root, run_store=run_store
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Open shared resources on startup and close them on shutdown."""
        from app.server.auth import close_db_pool, init_db, init_db_pool

        # Names a proxy origin timeout in the log rather than leaving a bare
        # status code. See `app.observability.proxy_timeouts`.
        from app.observability.proxy_timeouts import install as _install_proxy_diagnostics

        _install_proxy_diagnostics()

        ensure_upload_dir(effective_upload_dir)
        # Built here rather than at import so the URL is read after the
        # environment is fully assembled, and so a failure stops startup.
        init_db_pool()
        init_db()
        # At start, not on the start path's reads (plan item 64): the saved model profiles' table brought up to date.
        from app.server.model_profiles import ensure_profiles_schema

        ensure_profiles_schema()
        # Gates that approve themselves after the run's timeout
        # (`app.server.approval_timeouts`).
        import asyncio

        from app.server.approval_timeouts import sweep_for_ever

        sweeper = asyncio.create_task(sweep_for_ever(runner))
        try:
            yield
        finally:
            sweeper.cancel()
            close_db_pool()
            RunStore.reset_shared()
            from app.server.redis_client import close_async_redis, close_redis_pool

            close_redis_pool()
            await close_async_redis()

    application = FastAPI(
        title="Product Development Workflow",
        description=(
            "Control plane for the agentic product-development workflow: upload product "
            "documents, start runs, observe progress, and record review and approval decisions."
        ),
        version="0.2.0",
        lifespan=lifespan,
        # The interactive API pages describe every route to anyone who can reach the server: development only (LR.11).
        docs_url="/docs" if _development() else None,
        redoc_url="/redoc" if _development() else None,
        openapi_url="/openapi.json" if _development() else None,
    )

    @application.middleware("http")
    async def correlation_id_middleware(request: Request, call_next):
        """Attach a correlation id to every request and its log lines."""
        import re
        import uuid

        incoming = request.headers.get("X-Correlation-ID", "")
        # Only accept a well-formed id: an arbitrary client string ends up in
        # structured logs and in the response header.
        correlation_id = incoming if re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", incoming or "") else str(uuid.uuid4())
        set_correlation_id(correlation_id)
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = correlation_id
        return response

    @application.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        """Per-caller request budget, evaluated without blocking the loop."""
        from app.server.rate_limit import enforce_request_budget

        if not await enforce_request_budget(request):
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Slow down and try again shortly."},
                headers={"Retry-After": "60"},
            )
        return await call_next(request)

    # CORS: same-origin by default. Credentials are only enabled alongside an
    # explicit origin list, never with a wildcard.
    allowed_origins_env = os.environ.get("ALLOWED_ORIGINS", "").strip()
    allowed_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()]
    application.add_middleware(
        _CORSExceptPreviews,
        allow_origins=allowed_origins,
        allow_credentials=bool(allowed_origins),
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Correlation-ID"],
    )

    @application.middleware("http")
    async def security_headers(request: Request, call_next):
        from app.server.preview import separate_origin

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        # A preview served from its own origin is framed by the app (plan UX.9): its CSP `frame-ancestors` names the
        # app's origin, and a DENY here would forbid the framing in a browser that reads this header beside it.
        if not (separate_origin() and _A_PREVIEW_PATH.match(request.url.path)):
            response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        return response

    # Outermost (added last): a separate preview origin answers a preview's paths only (plan UX.9).
    from app.server.preview import PreviewOriginServesPreviewsOnly

    application.add_middleware(PreviewOriginServesPreviewsOnly)

    from fastapi import Depends

    from app.server.auth import auth_router, get_current_active_user, require_admin, require_operator
    from app.server.settings import settings_router
    from app.server.lessons_api import lessons_router

    runs_router = create_runs_router(runner, event_bus, effective_upload_dir, effective_repo_root)
    progress_router = create_progress_router(runner, event_bus)

    application.include_router(auth_router)
    application.include_router(runs_router)
    application.include_router(progress_router, prefix="/api/runs", tags=["progress"])
    application.include_router(settings_router)
    application.include_router(lessons_router)
    from app.server.users_api import users_router

    application.include_router(users_router)

    _mount_metrics(application)

    @application.get("/api/health", tags=["health"])
    async def health() -> dict[str, str]:
        """Liveness: the process is up. Cheap enough for a frequent probe."""
        return {"status": "ok"}

    @application.get("/api/health/ready", tags=["health"])
    async def readiness() -> dict[str, Any]:
        """Readiness: every dependency this app needs is reachable.

        Split from liveness so a transient database blip restarts nothing; each
        check runs off the event loop, because psycopg2 and Celery control calls
        are both blocking.
        """
        from starlette.concurrency import run_in_threadpool

        status: dict[str, Any] = {"status": "ok", "db": "ok", "redis": "ok", "celery": "ok"}

        def _check_db() -> None:
            from app.server.auth import get_db_connection

            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")

        try:
            await run_in_threadpool(_check_db)
        except Exception:  # noqa: BLE001
            status["db"] = "error"

        try:
            from app.server.redis_client import get_async_redis_client

            await get_async_redis_client().ping()
        except Exception:  # noqa: BLE001
            status["redis"] = "error"

        def _check_celery() -> bool:
            from app.server.tasks import celery_app

            # ping() returns [] when no worker replies and does not raise, so the
            # previous `try/except` could never report Celery as down.
            return bool(celery_app.control.ping(timeout=1.0))

        try:
            if not await run_in_threadpool(_check_celery):
                status["celery"] = "error"
        except Exception:  # noqa: BLE001
            status["celery"] = "error"

        # How many slots are taken, and how many there are. A full worker is
        # the difference between "queued" and "broken" and nothing here
        # distinguished them: an operator watching a run that had not started
        # could not tell whether it was waiting or wedged. Reported rather
        # than judged - a full pool is a healthy pool doing its job, so this
        # never makes readiness fail.
        def _slots() -> dict[str, Any]:
            from app.server.run_store import RunStore
            from app.server.runner import _max_concurrent_runs

            return {
                "in_flight": RunStore.shared().count_in_flight(),
                "limit": _max_concurrent_runs() or None,
            }

        try:
            status["runs"] = await run_in_threadpool(_slots)
        except Exception:  # noqa: BLE001 - never fail readiness over a count
            pass

        if any(
            v == "error" for k, v in status.items() if k not in ("status", "runs")
        ):
            status["status"] = "error"
            raise HTTPException(status_code=503, detail=status)
        return status

    @application.get("/api/health/server", tags=["health"], response_model=ServerHealth)
    async def health_server(user: Any = Depends(get_current_active_user)) -> ServerHealth:
        """The build model's server as it describes itself, and the runs on it. Never a model call."""
        from starlette.concurrency import run_in_threadpool

        from app.server.server_health import read_server_health

        tenant = None if getattr(user, "role", "") == "admin" else getattr(user, "tenant_id", None)
        records = runner.run_store.list_all(tenant_id=tenant, limit=200, offset=0)
        busy = [record.run_id for record in records if record.status == "running"]
        return await run_in_threadpool(read_server_health, busy)

    @application.get("/api/health/commands", tags=["health"])
    async def health_commands(_: Any = Depends(get_current_active_user)) -> dict[str, Any]:
        """Whether the workers can run the agents' commands, and why not (LR.32): the start form says it before a run
        is refused for it. Unknown reads as able, as the start does."""
        from app.server.execution_readiness import READINESS_KEY, why_commands_cannot_run
        from app.server.redis_client import get_async_redis_client

        try:
            reason = why_commands_cannot_run(await get_async_redis_client().get(READINESS_KEY))
        except Exception:  # noqa: BLE001 - the start decides as before
            reason = None
        return {"ready": reason is None, "reason": reason or ""}

    @application.get("/api/health/operator", tags=["health"])
    async def health_operator(user: Any = Depends(require_operator)) -> dict[str, Any]:
        """The host at a glance (deep review F5): disk, database, runs running and waiting, the model server, the newest
        backup, the version. Read-only; never a model call."""
        from datetime import datetime, timezone

        from starlette.concurrency import run_in_threadpool

        from app.observability.provenance import harness_commit
        from app.server import operator_health as oh
        from app.server.stall_notices import last_activity

        now = datetime.now(timezone.utc)
        parts: dict[str, dict[str, Any]] = {}
        parts["disk"] = await run_in_threadpool(oh.disk, oh.data_directory())

        def _check_db() -> None:
            from app.server.auth import get_db_connection

            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")

        try:
            await run_in_threadpool(_check_db)
            parts["database"] = {"status": oh.OK, "said": "The database answers."}
        except Exception as error:  # noqa: BLE001
            parts["database"] = {"status": oh.FAIL, "said": f"The database does not answer ({type(error).__name__})."}

        records: list[Any] = []
        try:
            tenant = None if getattr(user, "role", "") == "admin" else getattr(user, "tenant_id", None)
            records = await run_in_threadpool(runner.run_store.list_all, tenant_id=tenant, limit=200, offset=0)
        except Exception:  # noqa: BLE001 - the runs part says it could not read them
            parts["runs"] = {"status": oh.UNKNOWN, "said": "The runs could not be read."}
        if "runs" not in parts:
            from app.server.runner import _max_concurrent_runs

            waiting = await run_in_threadpool(oh.waiting_runs, records, last_activity, now)
            running = [r.run_id for r in records if r.status == "running" and r.run_id not in {w["run_id"] for w in waiting}]
            broker = None
            try:
                from app.server.redis_client import get_async_redis_client

                broker = int(await get_async_redis_client().llen("celery"))
            except Exception:  # noqa: BLE001 - the count without the broker's queue
                broker = None
            limit = _max_concurrent_runs() or None
            parts["runs"] = {"status": oh.OK, "running": running, "waiting": waiting, "limit": limit,
                             "broker_queue": broker,
                             "said": f"{len(running)} running" + (f" of {limit} slots" if limit else "")
                             + (f", {len(waiting)} waiting for a worker." if waiting else ".")}

        try:
            from app.server.server_health import read_server_health

            server = await run_in_threadpool(read_server_health, parts["runs"].get("running", []))
            parts["model"] = ({"status": oh.OK, "said": "The model is a hosted API: no server of its own to check."}
                              if server.hosted else
                              {"status": oh.OK if server.answered else oh.FAIL, "model": server.model,
                               "said": f"The model server answers ({server.model})." if server.answered
                               else "The model server does not answer its status request."})
        except Exception:  # noqa: BLE001
            parts["model"] = {"status": oh.UNKNOWN, "said": "The model server's status could not be read."}

        parts["backup"] = await run_in_threadpool(oh.newest_backup, os.environ.get("BACKUP_DIR", "").strip(), now)
        return {"status": oh.overall(parts), "checked_at": now.isoformat(), "version": harness_commit(), **parts}

    @application.get("/api/support-matrix", tags=["health"])
    async def support_matrix_table(_: Any = Depends(get_current_active_user)) -> dict[str, Any]:
        """Each stack pack by model tier: supported or experimental, with the scored-run evidence (deep review F1)."""
        from starlette.concurrency import run_in_threadpool

        from app.stacks import support_matrix

        model, tier = await run_in_threadpool(support_matrix.the_model_and_its_tier)
        return {"as_of": support_matrix.EVIDENCE_AS_OF, "tiers": list(support_matrix.TIERS), "model": model,
                "model_tier": tier, "rows": support_matrix.matrix()}

    @application.get("/api/health/models", tags=["health"])
    async def health_models(_: Any = Depends(require_admin)) -> dict[str, Any]:
        """Provider health. Admin-only: it triggers billable model calls."""
        from starlette.concurrency import run_in_threadpool

        from app.models.router import get_router_status

        return await run_in_threadpool(get_router_status)

    _mount_frontend(application)
    return application


def _development() -> bool:
    from app.server.auth import _is_development

    return _is_development()


def _mount_metrics(application: FastAPI) -> None:
    """Expose Prometheus metrics.

    Guarded by a scrape token rather than a user JWT: a Prometheus server cannot
    complete an interactive login, so the previous configuration made the
    endpoint unscrapeable. With no token configured the endpoint binds
    unauthenticated, which is the normal posture for a metrics port that is not
    routed publicly.
    """
    # Before the instrumentator, which creates its own metrics: importing this
    # is what names this process's mmap files uniquely, and a metric created
    # ahead of it keeps the `os.getpid()` name that collides across container
    # restarts. See `app.observability.metrics`.
    import app.observability.metrics  # noqa: F401 - imported for its side effect
    from prometheus_fastapi_instrumentator import Instrumentator

    scrape_token = os.environ.get("METRICS_SCRAPE_TOKEN", "").strip()
    dependencies = []
    if scrape_token:
        from fastapi import Depends, Header

        async def _verify(authorization: str = Header("")) -> None:
            import secrets as _secrets

            expected = f"Bearer {scrape_token}"
            if not _secrets.compare_digest(authorization, expected):
                raise HTTPException(status_code=401, detail="Invalid metrics credentials")

        dependencies = [Depends(_verify)]
    elif not _development():
        # No token outside development: the metrics (run counts, routes, timings) are not served to anyone (LR.11).
        return

    Instrumentator().instrument(application).expose(application, dependencies=dependencies)


def _mount_frontend(application: FastAPI) -> None:
    """Serve the built SPA, if present.

    A catch-all is used rather than an enumerated route list so that any
    client-side route resolves; the previous version listed five paths by hand
    and 404'd on anything else.
    """
    frontend_dist = Path(__file__).resolve().parents[3] / "langchain-ui" / "dist"
    if not frontend_dist.is_dir():
        return

    from fastapi.responses import FileResponse

    assets = frontend_dist / "assets"
    if assets.is_dir():
        application.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    index = frontend_dist / "index.html"

    @application.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith(("api/", "metrics")):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = frontend_dist / full_path
        if full_path and candidate.is_file() and frontend_dist in candidate.resolve().parents:
            return FileResponse(candidate)
        return FileResponse(index)


__all__ = ["create_app"]
