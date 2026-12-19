"""The `console` container: the judges' screen, the human team's screen, the customer's phone, and the operator switches.

It is a thin proxy. Everything it shows comes from the `voice` container's internal control API, behind a code the
operator types into the page. It has no database login and no route to the bank.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, StreamingResponse

STATIC = Path(__file__).parent / "static"
PAGES = {"": "judges.html", "judges": "judges.html", "team": "team.html", "phone": "phone.html", "stage": "stage.html"}
STATIC_FILES = {"common.css": "text/css"}


def create_app(control_url: str | None = None) -> FastAPI:
    base = (control_url or os.environ.get("VOICE_CONTROL_URL", "http://voice:8001")).rstrip("/")
    app = FastAPI(title="AUreka console", docs_url=None, redoc_url=None)

    @app.get("/", response_class=HTMLResponse)
    @app.get("/{page}", response_class=HTMLResponse)
    def page(page: str = ""):
        if page in STATIC_FILES:
            return Response((STATIC / page).read_text(encoding="utf-8"), media_type=STATIC_FILES[page])
        name = PAGES.get(page)
        if name is None:
            return HTMLResponse("not found", status_code=404)
        return (STATIC / name).read_text(encoding="utf-8")

    @app.api_route("/api/{path:path}", methods=["GET", "POST"])
    async def proxy(path: str, request: Request):
        code = request.headers.get("x-control-code", "") or request.query_params.get("code", "")
        url = f"{base}/control/{path}"
        headers = {"X-Control-Code": code}
        if path == "events":
            client = httpx.AsyncClient(timeout=None)

            async def gen():
                try:
                    async with client.stream("GET", url, headers=headers) as r:
                        async for chunk in r.aiter_raw():
                            yield chunk
                finally:
                    await client.aclose()

            return StreamingResponse(gen(), media_type="text/event-stream")
        async with httpx.AsyncClient(timeout=15) as client:
            body = await request.body()
            r = await client.request(request.method, url, content=body or None, headers={**headers, "content-type": "application/json"})
        return Response(r.content, status_code=r.status_code, media_type=r.headers.get("content-type", "application/json"))

    return app


app = create_app() if os.environ.get("CONSOLE_SERVICE") == "1" else None
