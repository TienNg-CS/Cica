"""Vietnamese / English text for API responses.

Each request's language comes from `?lang=vi|en`, else the `Accept-Language` header,
else Vietnamese. `LanguageMiddleware` stores it in a context variable, so code anywhere
below an endpoint (the scorer included) can call `T(vi, en)` without passing it around.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal
from urllib.parse import parse_qs

Lang = Literal["vi", "en"]
LANGS: tuple[Lang, ...] = ("vi", "en")
DEFAULT: Lang = "vi"

_current: ContextVar[Lang] = ContextVar("lang", default=DEFAULT)


def get_lang() -> Lang:
    return _current.get()


def T(vi: str, en: str) -> str:
    """The text in the current request's language."""
    return en if _current.get() == "en" else vi


@contextmanager
def use_lang(lang: Lang) -> Iterator[None]:
    token = _current.set(lang)
    try:
        yield
    finally:
        _current.reset(token)


class Labels(dict):
    """{key: (vi, en)}; indexing returns the text in the current language."""

    def __getitem__(self, key):
        vi, en = super().__getitem__(key)
        return T(vi, en)

    def options(self) -> list[dict[str, str]]:
        return [{"value": getattr(k, "value", k), "label": self[k]} for k in self.keys()]


def parse(query_lang: str | None, accept_language: str | None) -> Lang:
    if query_lang in LANGS:
        return query_lang  # type: ignore[return-value]
    # Accept-Language: "en-US,en;q=0.9,vi;q=0.8" -> first language we support, by quality.
    ranked = []
    for i, part in enumerate((accept_language or "").split(",")):
        tag, _, params = part.strip().partition(";")
        q = 1.0
        if params.strip().startswith("q="):
            try:
                q = float(params.strip()[2:])
            except ValueError:
                q = 0.0
        ranked.append((-q, i, tag.split("-")[0].lower()))
    for _, _, tag in sorted(ranked):
        if tag in LANGS:
            return tag  # type: ignore[return-value]
    return DEFAULT


class LanguageMiddleware:
    """Pure ASGI middleware, so the context variable reaches sync endpoints and background tasks."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        query = parse_qs(scope.get("query_string", b"").decode("latin-1")).get("lang", [None])[0]
        headers = dict(scope.get("headers") or [])
        accept = headers.get(b"accept-language", b"").decode("latin-1")
        lang = parse(query, accept)

        async def send_with_language(message):
            if message["type"] == "http.response.start":
                extra = [(b"content-language", lang.encode()), (b"vary", b"Accept-Language")]
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        token = _current.set(lang)
        try:
            await self.app(scope, receive, send_with_language)
        finally:
            _current.reset(token)
