"""The web API and the React front end's files.

The React app in frontend/ calls these JSON endpoints. They are a front end
for the same WikiService the AI tools use, so the same role checks and rules
apply. A person is identified by their server-side session (see web_auth.py),
and every request that changes something must carry the session's CSRF token.
"""

from __future__ import annotations

import difflib
import json
import os
import secrets
from typing import Any, Awaitable, Callable

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .auth import ADMIN, APPROVER, Caller, PermissionDenied
from .service import LINT_SCHEDULES, REVIEW_LEVELS, NotAllowed, WikiService
from .state import DEFAULT_SETTINGS
from .web_auth import COOKIE, Session

# Paths the React app must never be served for, so a typo there gives a clear 404.
_NOT_THE_APP = ("api/", "mcp", ".well-known/", "assets/")


def _diff_lines(before: str, after: str) -> list[dict[str, str]]:
    """A line-by-line before-and-after for the changes view."""
    lines = []
    for line in difflib.ndiff(before.splitlines(), after.splitlines()):
        tag, text = line[:2], line[2:]
        if tag == "? ":
            continue
        kind = {"+ ": "added", "- ": "removed"}.get(tag, "same")
        lines.append({"kind": kind, "text": text})
    return lines


class WebAPI:
    def __init__(self, service: WikiService, auth: Any, dist_dir: str,
                 team_name: str = "Support", connection_name: str = "support-expert",
                 sample: str = ""):
        self.service = service
        self.auth = auth
        self.dist_dir = dist_dir
        self.team_name = team_name
        self.connection_name = connection_name
        # The sample pack this expert was filled from, or "" for a real one.
        self.sample = sample

    # -- plumbing ------------------------------------------------------

    def routes(self) -> list[Any]:
        read, write = self._read, self._write
        routes: list[Any] = [
            Route("/login", self.login),
            Route("/auth/callback", self.callback),
            Route("/api/me", read(self.me)),
            Route("/api/logout", write(self.logout), methods=["POST"]),
            Route("/api/home", read(self.home)),
            Route("/api/pages", read(self.pages)),
            Route("/api/page", read(self.page)),
            Route("/api/proposals/mine", read(self.mine)),
            Route("/api/proposals/{proposal_id:int}/withdraw", write(self.withdraw), methods=["POST"]),
            Route("/api/approvals", read(self.approvals)),
            Route("/api/approvals/{proposal_id:int}", read(self.approval)),
            Route("/api/approvals/{proposal_id:int}/publish", write(self.publish), methods=["POST"]),
            Route("/api/approvals/{proposal_id:int}/reject", write(self.reject), methods=["POST"]),
            Route("/api/unverified", read(self.unverified)),
            Route("/api/verify", write(self.verify), methods=["POST"]),
            Route("/api/settings", read(self.settings)),
            Route("/api/settings", write(self.settings_save), methods=["PUT"]),
            Route("/api/audit", read(self.audit)),
            Route("/api/runs", read(self.runs)),
            Route("/api/report", read(self.report)),
            Route("/api/lint", read(self.lint)),
            Route("/api/lint/run", write(self.lint_run), methods=["POST"]),
            Route("/api/lint/{finding_id:int}/dismiss", write(self.lint_dismiss), methods=["POST"]),
        ]
        assets = os.path.join(self.dist_dir, "assets")
        if os.path.isdir(assets):
            routes.append(Mount("/assets", StaticFiles(directory=assets), name="assets"))
        routes.append(Route("/{path:path}", self.app_shell))
        return routes

    def _read(self, handler: Callable[..., Awaitable[Any]]):
        """Wrap a handler: require a session and turn refusals into JSON errors."""
        async def wrapped(request: Request) -> Response:
            signed_in = await self.auth.caller(request.cookies.get(COOKIE))
            if signed_in is None:
                return JSONResponse({"error": "signed_out"}, status_code=401)
            caller, session = signed_in
            try:
                result = await handler(request, caller, session)
            except (PermissionDenied, NotAllowed) as refusal:
                return JSONResponse({"error": "refused", "reason": str(refusal)}, status_code=403)
            except (ValueError, KeyError, json.JSONDecodeError):
                return JSONResponse({"error": "bad_request", "reason": "The request was not valid."},
                                    status_code=400)
            return result if isinstance(result, Response) else JSONResponse(result)
        return wrapped

    def _write(self, handler: Callable[..., Awaitable[Any]]):
        """Like _read, for requests that change something: also checks the CSRF token."""
        async def checked(request: Request, caller: Caller, session: Session) -> Any:
            sent = request.headers.get("x-csrf-token", "")
            if not secrets.compare_digest(sent, session.csrf):
                raise NotAllowed("Your session has expired. Reload the page and try again.")
            raw = await request.body()
            body = json.loads(raw) if raw else {}
            if not isinstance(body, dict):
                raise ValueError("body must be an object")
            return await handler(request, caller, session, body)
        return self._read(checked)

    async def _run(self, function, *args, **kwargs):
        """Service calls can be slow (they may call the model), so keep them off the event loop."""
        return await run_in_threadpool(function, *args, **kwargs)

    # -- sign in and out, and the app itself ---------------------------

    async def login(self, request: Request) -> Response:
        return RedirectResponse(self.auth.start_login(), status_code=303)

    async def callback(self, request: Request) -> Response:
        code = request.query_params.get("code", "")
        state = request.query_params.get("state", "")
        session_id = await self.auth.finish_login(code, state) if code and state else None
        if session_id is None:
            return RedirectResponse("/?signin=failed", status_code=303)
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(COOKIE, session_id, httponly=True, samesite="lax",
                            secure=self.auth.secure_cookie, path="/")
        return response

    async def logout(self, request, caller, session, body) -> Response:
        response = JSONResponse({"redirect": self.auth.end_session(request.cookies.get(COOKIE))})
        response.delete_cookie(COOKIE, path="/")
        return response

    async def app_shell(self, request: Request) -> Response:
        """Serve the React app for any page address; it works out which page to show."""
        path = request.path_params.get("path", "")
        if path.startswith(_NOT_THE_APP):
            return PlainTextResponse("Not found", status_code=404)
        index = os.path.join(self.dist_dir, "index.html")
        if not os.path.isfile(index):
            return PlainTextResponse(
                "The web pages have not been built. Run `npm install && npm run build` in "
                "frontend/, or start everything with `docker compose up --build`.", status_code=503)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    # -- reading -------------------------------------------------------

    async def me(self, request, caller: Caller, session: Session) -> dict[str, Any]:
        return {**self.service.whoami(caller), "csrf": session.csrf,
                "team": self.team_name, "connection": self.connection_name,
                "sample": self.sample}

    async def home(self, request, caller: Caller, session) -> dict[str, Any]:
        index = await self._run(self.service.wiki_index, caller)
        summary: dict[str, Any] = {"total_pages": index["total_pages"]}
        if caller.has(APPROVER):
            summary["waiting"] = len(await self._run(self.service.approval_list, caller))
            summary["unverified_pages"] = len(await self._run(self.service.unverified_list, caller))
        if caller.has(ADMIN):
            settings = await self._run(self.service.get_settings, caller)
            summary["review_before_publishing"] = settings["review_before_publishing"]
            summary["review_level"] = settings["review_level"]
        return summary

    async def pages(self, request: Request, caller, session) -> dict[str, Any]:
        pages = await self._run(self.service.list_pages, caller)
        return {"pages": pages, "page_types": list(self.service.repo.page_types)}

    async def page(self, request: Request, caller, session) -> dict[str, Any]:
        return await self._run(self.service.read_page, caller, request.query_params.get("path", ""))

    async def mine(self, request, caller, session) -> dict[str, Any]:
        return {"proposals": await self._run(self.service.my_proposals, caller)}

    async def approvals(self, request, caller, session) -> dict[str, Any]:
        return {"proposals": await self._run(self.service.approval_list, caller)}

    async def approval(self, request: Request, caller: Caller, session) -> dict[str, Any]:
        view = await self._run(self.service.review, caller, request.path_params["proposal_id"])
        view["is_your_own"] = view["proposed_by"] == caller.name
        for change in view["changes"]:
            change["lines"] = _diff_lines(change.pop("before"), change.pop("after"))
        return view

    async def unverified(self, request, caller, session) -> dict[str, Any]:
        return {"pages": await self._run(self.service.unverified_list, caller)}

    async def settings(self, request, caller, session) -> dict[str, Any]:
        return {
            "settings": await self._run(self.service.get_settings, caller),
            "defaults": dict(DEFAULT_SETTINGS),
            "review_levels": list(REVIEW_LEVELS),
            "lint_schedules": list(LINT_SCHEDULES),
            "page_types": list(self.service.repo.page_types),
        }

    async def lint(self, request, caller, session) -> dict[str, Any]:
        return await self._run(self.service.lint_report, caller)

    async def lint_run(self, request, caller, session, body) -> dict[str, Any]:
        await self._run(self.service.run_lint, caller)
        return await self.lint(request, caller, session)

    async def lint_dismiss(self, request, caller, session, body) -> dict[str, Any]:
        await self._run(self.service.dismiss_finding, caller, request.path_params["finding_id"],
                        str(body.get("reason", "")))
        return await self.lint(request, caller, session)

    async def report(self, request, caller, session) -> dict[str, Any]:
        return await self._run(self.service.report, caller)

    async def runs(self, request, caller, session) -> dict[str, Any]:
        return await self._run(self.service.run_log, caller)

    async def audit(self, request, caller, session) -> dict[str, Any]:
        return {"entries": await self._run(self.service.audit_trail, caller, 100)}

    # -- changing things -----------------------------------------------

    async def withdraw(self, request: Request, caller, session, body) -> dict[str, Any]:
        return await self._run(self.service.withdraw, caller, request.path_params["proposal_id"])

    async def publish(self, request: Request, caller, session, body) -> dict[str, Any]:
        return await self._run(self.service.publish, caller, request.path_params["proposal_id"])

    async def reject(self, request: Request, caller, session, body) -> dict[str, Any]:
        return await self._run(self.service.reject, caller, request.path_params["proposal_id"],
                               str(body.get("reason", "")))

    async def verify(self, request, caller, session, body) -> dict[str, Any]:
        return await self._run(self.service.verify, caller, str(body.get("path", "")))

    async def settings_save(self, request, caller, session, body) -> dict[str, Any]:
        current = await self._run(self.service.get_settings, caller)
        for key, value in body.items():
            if key not in current:
                raise ValueError(f"unknown setting {key}")
            if value != current[key]:
                await self._run(self.service.update_setting, caller, key, value)
        return await self.settings(request, caller, session)
