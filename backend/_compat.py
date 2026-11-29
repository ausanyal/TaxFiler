"""Zero-dependency stdlib compatibility layer when FastAPI/Pydantic/Uvicorn are not installed.

In Docker / Cloud Run / full virtualenvs (`pip install -r backend/requirements.txt`),
this module transparently re-exports real `fastapi`, `pydantic`, and `fastapi.testclient`.
In bare stdlib Python environments, it provides spec-compatible drop-in classes and a
multi-threaded HTTP server (`ThreadingHTTPServer`) so `backend.main:app` and `TestClient`
run 100% identically offline.
"""

from __future__ import annotations

import asyncio
import email.parser
import email.policy
import inspect
import json
import mimetypes
import re
import typing
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    from pydantic import BaseModel, ConfigDict, Field  # type: ignore

    HAS_PYDANTIC = True
except ImportError:
    HAS_PYDANTIC = False

    def ConfigDict(**kwargs: Any) -> Dict[str, Any]:  # type: ignore[misc]
        return dict(kwargs)

    class _FieldInfo:
        def __init__(
            self,
            default: Any = ...,
            default_factory: Optional[Callable[[], Any]] = None,
            min_length: Optional[int] = None,
            ge: Optional[float] = None,
            le: Optional[float] = None,
            **kwargs: Any,
        ) -> None:
            self.default = default
            self.default_factory = default_factory
            self.min_length = min_length
            self.ge = ge
            self.le = le
            self.extra = kwargs

    def Field(  # type: ignore[misc]
        default: Any = ...,
        *,
        default_factory: Optional[Callable[[], Any]] = None,
        min_length: Optional[int] = None,
        ge: Optional[float] = None,
        le: Optional[float] = None,
        **kwargs: Any,
    ) -> Any:
        return _FieldInfo(
            default=default,
            default_factory=default_factory,
            min_length=min_length,
            ge=ge,
            le=le,
            **kwargs,
        )

    class BaseModel:  # type: ignore[no-redef]
        model_config: Dict[str, Any] = {}

        def __init__(self, **data: Any) -> None:
            cls = self.__class__
            try:
                hints = typing.get_type_hints(cls)
            except Exception:
                hints = getattr(cls, "__annotations__", {}) or {}

            known_fields = set(hints.keys()) - {"model_config"}
            for name in known_fields:
                attr_default = getattr(cls, name, ...)
                if name in data:
                    raw_val = data[name]
                elif isinstance(attr_default, _FieldInfo):
                    if attr_default.default_factory is not None:
                        raw_val = attr_default.default_factory()
                    elif attr_default.default is not ...:
                        raw_val = attr_default.default
                    else:
                        raise ValueError(f"Missing required field '{name}'")
                elif attr_default is not ...:
                    raw_val = attr_default
                else:
                    raw_val = None

                if isinstance(attr_default, _FieldInfo) and raw_val is not None:
                    if attr_default.min_length is not None and len(str(raw_val)) < attr_default.min_length:
                        raise ValueError(f"Field '{name}' shorter than min_length={attr_default.min_length}")
                    if attr_default.ge is not None and float(raw_val) < attr_default.ge:
                        raise ValueError(f"Field '{name}' must be >= {attr_default.ge}")
                    if attr_default.le is not None and float(raw_val) > attr_default.le:
                        raise ValueError(f"Field '{name}' must be <= {attr_default.le}")

                coerced = self._coerce_type(hints.get(name), raw_val)
                setattr(self, name, coerced)

            # Extra fields (extra="allow")
            for k, v in data.items():
                if k not in known_fields:
                    setattr(self, k, v)

            post_init = getattr(self, "model_post_init", None)
            if callable(post_init):
                post_init(None)

        @classmethod
        def _coerce_type(cls, annotation: Any, val: Any) -> Any:
            if val is None or annotation is None:
                return val
            origin = getattr(annotation, "__origin__", None)
            args = getattr(annotation, "__args__", ())
            if origin is typing.Union and args:
                for sub in args:
                    if sub is type(None):
                        continue
                    return cls._coerce_type(sub, val)
            if isinstance(annotation, type) and issubclass(annotation, BaseModel):
                if isinstance(val, annotation):
                    return val
                if isinstance(val, dict):
                    return annotation(**val)
            if origin in (list, List) and args and isinstance(val, list):
                return [cls._coerce_type(args[0], item) for item in val]
            return val

        def model_dump(self) -> Dict[str, Any]:
            out: Dict[str, Any] = {}
            for k, v in self.__dict__.items():
                if k.startswith("_"):
                    continue
                out[k] = self._dump_val(v)
            return out

        def dict(self) -> Dict[str, Any]:
            return self.model_dump()

        @classmethod
        def _dump_val(cls, v: Any) -> Any:
            if isinstance(v, BaseModel):
                return v.model_dump()
            if isinstance(v, list):
                return [cls._dump_val(x) for x in v]
            if isinstance(v, dict):
                return {dk: cls._dump_val(dv) for dk, dv in v.items()}
            return v


try:
    from fastapi import APIRouter, FastAPI, HTTPException, Request  # type: ignore
    from fastapi.middleware.cors import CORSMiddleware  # type: ignore
    from fastapi.responses import FileResponse, JSONResponse  # type: ignore
    from fastapi.testclient import TestClient  # type: ignore

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

    class HTTPException(Exception):  # type: ignore[no-redef]
        def __init__(self, status_code: int, detail: Any = "") -> None:
            super().__init__(str(detail))
            self.status_code = status_code
            self.detail = detail

    class CORSMiddleware:  # type: ignore[no-redef]
        pass

    class JSONResponse:  # type: ignore[no-redef]
        def __init__(self, content: Any, status_code: int = 200, headers: Optional[Dict[str, str]] = None) -> None:
            self.content = content
            self.status_code = status_code
            self.headers = headers or {}

    class FileResponse:  # type: ignore[no-redef]
        def __init__(
            self,
            path: Any,
            status_code: int = 200,
            media_type: Optional[str] = None,
            headers: Optional[Dict[str, str]] = None,
        ) -> None:
            self.path = Path(path)
            self.status_code = status_code
            self.headers = headers or {}
            ext = self.path.suffix.lower()
            explicit = {
                ".html": "text/html; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".mjs": "application/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".json": "application/json; charset=utf-8",
                ".svg": "image/svg+xml",
                ".png": "image/png",
                ".ico": "image/x-icon",
            }
            guessed, _ = mimetypes.guess_type(str(self.path))
            self.media_type = media_type or explicit.get(ext) or guessed or "application/octet-stream"

    class UploadFileCompat:
        def __init__(self, filename: str, content_type: str, data: bytes) -> None:
            self.filename = filename
            self.content_type = content_type
            self._data = data

        async def read(self) -> bytes:
            return self._data

    class Request:  # type: ignore[no-redef]
        def __init__(
            self,
            method: str,
            path: str,
            headers: Optional[Dict[str, str]] = None,
            body: bytes = b"",
            query_params: Optional[Dict[str, str]] = None,
        ) -> None:
            self.method = method.upper()
            self.path = path
            self.headers = {k.lower(): v for k, v in (headers or {}).items()}
            self._body = body
            self.query_params = query_params or {}

        async def body(self) -> bytes:
            return self._body

        async def json(self) -> Any:
            return json.loads(self._body.decode("utf-8"))

        async def form(self) -> Dict[str, Any]:
            ctype = self.headers.get("content-type", "")
            if "multipart/form-data" in ctype:
                raw_msg = (
                    f"Content-Type: {ctype}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
                    + self._body
                )
                msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(raw_msg)
                fields: Dict[str, Any] = {}
                for part in msg.iter_parts():
                    cd = part.get("Content-Disposition", "")
                    name_m = re.search(r'name="([^"]+)"', cd)
                    if not name_m:
                        continue
                    field_name = name_m.group(1)
                    fname = part.get_filename()
                    payload = part.get_payload(decode=True) or b""
                    if fname is not None:
                        fields[field_name] = UploadFileCompat(
                            filename=fname,
                            content_type=part.get_content_type() or "application/octet-stream",
                            data=payload,
                        )
                    else:
                        fields[field_name] = payload.decode("utf-8", errors="replace")
                return fields

            if "application/x-www-form-urlencoded" in ctype:
                parsed = urllib.parse.parse_qs(self._body.decode("utf-8", errors="replace"))
                return {k: v[0] for k, v in parsed.items() if v}
            return {}

    class _Route:
        def __init__(self, method: str, path_template: str, handler: Callable[..., Any]) -> None:
            self.method = method.upper()
            self.path_template = path_template
            self.handler = handler
            self.regex = self._compile_template(path_template)

        @staticmethod
        def _compile_template(tmpl: str) -> re.Pattern[str]:
            if tmpl == "" or tmpl == "/":
                return re.compile(r"^/$")
            pattern = "^"
            pos = 0
            for m in re.finditer(r"\{([a-zA-Z0-9_]+)(:path)?\}", tmpl):
                pattern += re.escape(tmpl[pos : m.start()])
                param_name = m.group(1)
                is_path = bool(m.group(2))
                if is_path:
                    pattern += f"(?P<{param_name}>.*)"
                else:
                    pattern += f"(?P<{param_name}>[^/]+)"
                pos = m.end()
            pattern += re.escape(tmpl[pos:]) + "$"
            return re.compile(pattern)

        def match(self, method: str, path: str) -> Optional[Dict[str, str]]:
            if self.method != method.upper():
                return None
            # Special handling for root "/" matching "/{full_path:path}"
            if self.path_template == "/{full_path:path}" and path == "/":
                return {"full_path": ""}
            m = self.regex.match(path)
            return m.groupdict() if m else None

    class APIRouter:  # type: ignore[no-redef]
        def __init__(self, prefix: str = "", tags: Optional[List[str]] = None, **kwargs: Any) -> None:
            self.prefix = prefix.rstrip("/")
            self.tags = tags or []
            self.routes: List[_Route] = []

        def get(self, path: str, **kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
            def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
                full = f"{self.prefix}/{path.lstrip('/')}" if path != "/" else (self.prefix or "/")
                self.routes.append(_Route("GET", full, fn))
                return fn

            return decorator

        def post(self, path: str, **kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
            def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
                full = f"{self.prefix}/{path.lstrip('/')}" if path != "/" else (self.prefix or "/")
                self.routes.append(_Route("POST", full, fn))
                return fn

            return decorator

    class FastAPI(APIRouter):  # type: ignore[no-redef]
        def __init__(self, title: str = "FastAPI", description: str = "", version: str = "1.0.0", **kwargs: Any) -> None:
            super().__init__(prefix="")
            self.title = title
            self.description = description
            self.version = version

        def add_middleware(self, middleware_cls: Any, **kwargs: Any) -> None:
            pass

        def include_router(self, router: APIRouter, prefix: str = "", **kwargs: Any) -> None:
            for r in router.routes:
                full = f"{prefix.rstrip('/')}{r.path_template}" if prefix else r.path_template
                self.routes.append(_Route(r.method, full, r.handler))

        async def dispatch(self, request: Request) -> Tuple[int, Dict[str, str], bytes]:
            cors_headers = {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "*",
            }
            if request.method == "OPTIONS":
                return 204, cors_headers, b""

            for route in self.routes:
                path_params = route.match(request.method, request.path)
                if path_params is None:
                    continue
                try:
                    kwargs = await self._build_handler_kwargs(route.handler, request, path_params)
                    result = route.handler(**kwargs)
                    if inspect.isawaitable(result):
                        result = await result

                    if isinstance(result, FileResponse):
                        data = result.path.read_bytes()
                        return (
                            result.status_code,
                            {**cors_headers, "Content-Type": result.media_type, **result.headers},
                            data,
                        )
                    if isinstance(result, JSONResponse):
                        body_bytes = json.dumps(result.content).encode("utf-8")
                        return (
                            result.status_code,
                            {**cors_headers, "Content-Type": "application/json", **result.headers},
                            body_bytes,
                        )
                    body_bytes = json.dumps(result).encode("utf-8")
                    return 200, {**cors_headers, "Content-Type": "application/json"}, body_bytes
                except HTTPException as he:
                    err_bytes = json.dumps({"detail": he.detail}).encode("utf-8")
                    return he.status_code, {**cors_headers, "Content-Type": "application/json"}, err_bytes
                except ValueError as ve:
                    err_bytes = json.dumps({"detail": str(ve)}).encode("utf-8")
                    return 422, {**cors_headers, "Content-Type": "application/json"}, err_bytes

            not_found = json.dumps({"detail": "Not Found"}).encode("utf-8")
            return 404, {**cors_headers, "Content-Type": "application/json"}, not_found

        @staticmethod
        async def _build_handler_kwargs(
            handler: Callable[..., Any], request: Request, path_params: Dict[str, str]
        ) -> Dict[str, Any]:
            sig = inspect.signature(handler)
            try:
                hints = typing.get_type_hints(handler)
            except Exception:
                hints = {}

            kwargs: Dict[str, Any] = {}
            for name, param in sig.parameters.items():
                ann = hints.get(name, param.annotation)
                if name in path_params:
                    kwargs[name] = path_params[name]
                elif ann is Request or name == "request":
                    kwargs[name] = request
                elif isinstance(ann, type) and issubclass(ann, BaseModel):
                    raw_body = await request.body()
                    parsed = json.loads(raw_body.decode("utf-8")) if raw_body else {}
                    if not isinstance(parsed, dict):
                        raise ValueError("JSON body must be an object")
                    kwargs[name] = ann(**parsed)
                elif name in request.query_params:
                    kwargs[name] = request.query_params[name]
            return kwargs

    class _CompatResponse:
        def __init__(self, status_code: int, headers: Dict[str, str], content: bytes) -> None:
            self.status_code = status_code
            self.headers = headers
            self.content = content

        @property
        def text(self) -> str:
            return self.content.decode("utf-8", errors="replace")

        def json(self) -> Any:
            return json.loads(self.content.decode("utf-8"))

    def _encode_multipart(
        files: Optional[Dict[str, Any]] = None, data: Optional[Dict[str, Any]] = None
    ) -> Tuple[bytes, str]:
        boundary = f"----TaxFilerBoundary{uuid.uuid4().hex}"
        chunks: List[bytes] = []
        for k, v in (data or {}).items():
            chunks.append(f"--{boundary}\r\n".encode("ascii"))
            chunks.append(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode("utf-8"))
            chunks.append(f"{v}\r\n".encode("utf-8"))
        for field_name, spec in (files or {}).items():
            if isinstance(spec, tuple):
                fname = spec[0]
                fbytes = spec[1] if isinstance(spec[1], (bytes, bytearray)) else str(spec[1]).encode("utf-8")
                mtype = spec[2] if len(spec) >= 3 else "application/octet-stream"
            else:
                fname = field_name
                fbytes = spec if isinstance(spec, (bytes, bytearray)) else str(spec).encode("utf-8")
                mtype = "application/octet-stream"
            chunks.append(f"--{boundary}\r\n".encode("ascii"))
            chunks.append(
                f'Content-Disposition: form-data; name="{field_name}"; filename="{fname}"\r\n'.encode("utf-8")
            )
            chunks.append(f"Content-Type: {mtype}\r\n\r\n".encode("ascii"))
            chunks.append(bytes(fbytes) + b"\r\n")
        chunks.append(f"--{boundary}--\r\n".encode("ascii"))
        return b"".join(chunks), f"multipart/form-data; boundary={boundary}"

    class TestClient:  # type: ignore[no-redef]
        def __init__(self, app: FastAPI) -> None:
            self.app = app

        def _request(
            self,
            method: str,
            url: str,
            json_body: Any = None,
            data: Optional[Dict[str, Any]] = None,
            files: Optional[Dict[str, Any]] = None,
            headers: Optional[Dict[str, str]] = None,
        ) -> _CompatResponse:
            parsed_url = urllib.parse.urlsplit(url)
            path = parsed_url.path or "/"
            q_params = {k: v[0] for k, v in urllib.parse.parse_qs(parsed_url.query).items() if v}
            hdrs = dict(headers or {})
            body_bytes = b""

            if files is not None:
                body_bytes, ctype = _encode_multipart(files=files, data=data)
                hdrs["Content-Type"] = ctype
            elif json_body is not None:
                body_bytes = json.dumps(json_body).encode("utf-8")
                hdrs.setdefault("Content-Type", "application/json")
            elif data is not None:
                body_bytes = urllib.parse.urlencode(data).encode("utf-8")
                hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")

            req = Request(method=method, path=path, headers=hdrs, body=body_bytes, query_params=q_params)
            status, resp_headers, resp_bytes = asyncio.run(self.app.dispatch(req))
            return _CompatResponse(status_code=status, headers=resp_headers, content=resp_bytes)

        def get(self, url: str, headers: Optional[Dict[str, str]] = None) -> _CompatResponse:
            return self._request("GET", url, headers=headers)

        def post(
            self,
            url: str,
            json: Any = None,
            data: Optional[Dict[str, Any]] = None,
            files: Optional[Dict[str, Any]] = None,
            headers: Optional[Dict[str, str]] = None,
        ) -> _CompatResponse:
            return self._request("POST", url, json_body=json, data=data, files=files, headers=headers)


def serve_stdlib_http(app: Any, host: str = "0.0.0.0", port: int = 8080) -> None:
    """Serve `app` over stdlib ThreadingHTTPServer when `uvicorn` is not installed."""

    class _Handler(BaseHTTPRequestHandler):
        def _handle_any(self, method: str) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            q_params = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items() if v}
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(length) if length > 0 else b""
            hdrs = {k.lower(): v for k, v in self.headers.items()}
            req = Request(method=method, path=parsed.path or "/", headers=hdrs, body=body, query_params=q_params)
            status, resp_headers, resp_bytes = asyncio.run(app.dispatch(req))
            self.send_response(status)
            for hk, hv in resp_headers.items():
                self.send_header(hk, hv)
            self.send_header("Content-Length", str(len(resp_bytes)))
            self.end_headers()
            if resp_bytes:
                self.wfile.write(resp_bytes)

        def do_GET(self) -> None:  # noqa: N802
            self._handle_any("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._handle_any("POST")

        def do_OPTIONS(self) -> None:  # noqa: N802
            self._handle_any("OPTIONS")

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer((host, port), _Handler)
    print(f"TaxFiler HTTP server listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
