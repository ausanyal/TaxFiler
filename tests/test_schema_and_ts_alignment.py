"""TypeScript 5.6 Strictness, Frontend-Backend Schema Alignment & UX Rubric Tests.

Covers Tiers 1-3 for TaxFiler Multi-Country Expansion (AU, IN, US):
- Tier 1 (`test_tier1_*`): `package.json` / `tsconfig.json` strict TS 5.6 config,
  frontend source discovery, comment/string/template-aware pure-Python TS 5.6
  static strictness checks, and conditional `tsc --noEmit` execution.
- Tier 2 (`test_tier2_*`): `frontend/src/lib/api.ts` <-> `backend.main.app.routes`
  parity, `CountryCode` & `EntityType` parity, `frontend/src/types/tax.ts`
  request interfaces <-> `backend/schemas.py` declared fields, `format.ts`
  currency/locale support, and TS function/component prop typing discipline.
- Tier 3 (`test_tier3_*`): Live `TestClient(app)` response contract alignment
  against `frontend/src/types/tax.ts` across AU, IN, and US (individual &
  business) + static UX rubric checks across `frontend/src/components/`.

Zero external runtime dependencies (Python 3.9.6 `unittest` & `pytest` compatible).
"""

from __future__ import annotations

import inspect
import json
import os
import re
import shutil
import subprocess
import typing
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from backend import schemas as backend_schemas
from backend._compat import BaseModel, TestClient
from backend.main import app

ROOT_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT_DIR / "frontend"
SRC_DIR = FRONTEND_DIR / "src"

client = TestClient(app)


# ---------------------------------------------------------------------------
# Pure-Python TypeScript 5.6 Tokenizer & Structural Parsers
# ---------------------------------------------------------------------------


def _strip_jsonc_comments(raw: str) -> str:
    """Strip // and /* */ comments from JSON/tsconfig without disturbing strings."""
    out: List[str] = []
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == '"':
            out.append(ch)
            i += 1
            while i < n:
                c = raw[i]
                out.append(c)
                i += 1
                if c == "\\" and i < n:
                    out.append(raw[i])
                    i += 1
                elif c == '"':
                    break
        elif raw.startswith("//", i):
            while i < n and raw[i] != "\n":
                i += 1
        elif raw.startswith("/*", i):
            i += 2
            while i < n and not raw.startswith("*/", i):
                if raw[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _prev_non_ws_token(out: List[str]) -> str:
    """Return the last non-whitespace character or identifier tail emitted so far."""
    idx = len(out) - 1
    while idx >= 0 and out[idx].isspace():
        idx -= 1
    if idx < 0:
        return ""
    ch = out[idx]
    if ch.isalnum() or ch in ("_", "$"):
        end = idx + 1
        while idx >= 0 and (out[idx].isalnum() or out[idx] in ("_", "$")):
            idx -= 1
        return "".join(out[idx + 1 : end])
    return ch


def _can_start_regex(prev_tok: str) -> bool:
    """Heuristic for JS/TS `/` starting a regex literal rather than division."""
    if not prev_tok:
        return True
    if prev_tok in {
        "=",
        "(",
        "[",
        "{",
        ",",
        ";",
        ":",
        "!",
        "&",
        "|",
        "?",
        "~",
        "^",
        "+",
        "-",
        "*",
        "/",
        "%",
        "=>",
    }:
        return True
    return prev_tok in {
        "return",
        "case",
        "throw",
        "typeof",
        "void",
        "delete",
        "await",
        "yield",
        "in",
        "of",
        "else",
        "do",
    }


def _has_same_line_close_quote(source: str, start: int, quote: str) -> bool:
    """Return True if `quote` closes on the same logical line (handling escapes)."""
    i = start + 1
    n = len(source)
    while i < n:
        c = source[i]
        if c == "\\":
            i += 2
            continue
        if c == quote:
            return True
        if c == "\n":
            return False
        i += 1
    return False


def strip_ts_comments_and_strings(
    source: str,
    *,
    is_tsx: bool = False,
    keep_strings: bool = False,
) -> str:
    """Mask TS/TSX comments, regex literals, and string/template text while preserving lines.

    - Preserves `\\n` characters so reported line numbers match the original file.
    - Inside template literals `` `...${expr}...` ``, masks static literal text while
      keeping `${ ... }` expressions visible for delimiter and `any` checks.
    - Handles unclosed single/double quotes in JSX text (e.g. `Don't`) without
      swallowing subsequent lines.
    """
    out: List[str] = []
    i = 0
    n = len(source)
    # Stack entries: ("template_expr", brace_depth)
    template_expr_stack: List[int] = []

    def _emit_masked(ch: str) -> None:
        out.append("\n" if ch == "\n" else " ")

    def _consume_template_segment() -> None:
        nonlocal i
        while i < n:
            ch = source[i]
            if ch == "\\":
                _emit_masked(ch)
                i += 1
                if i < n:
                    _emit_masked(source[i])
                    i += 1
            elif source.startswith("${", i):
                out.append("${" if keep_strings else "  ")
                i += 2
                template_expr_stack.append(1)
                return
            elif ch == "`":
                out.append("`" if keep_strings else " ")
                i += 1
                return
            else:
                out.append(ch if keep_strings else ("\n" if ch == "\n" else " "))
                i += 1

    while i < n:
        ch = source[i]

        # Line comment
        if source.startswith("//", i):
            while i < n and source[i] != "\n":
                _emit_masked(source[i])
                i += 1
            continue

        # Block comment
        if source.startswith("/*", i):
            out.append("  ")
            i += 2
            while i < n and not source.startswith("*/", i):
                _emit_masked(source[i])
                i += 1
            if i < n:
                out.append("  ")
                i += 2
            continue

        # Regex literal (never `</tag>` in JSX)
        if ch == "/" and not (i > 0 and source[i - 1] == "<") and _can_start_regex(_prev_non_ws_token(out)):
            # Scan single-line regex literal /.../flags
            j = i + 1
            in_class = False
            closed = False
            while j < n and source[j] not in ("\n", "\r"):
                rc = source[j]
                if rc == "\\":
                    j += 2
                    continue
                if rc == "[":
                    in_class = True
                elif rc == "]" and in_class:
                    in_class = False
                elif rc == "/" and not in_class:
                    closed = True
                    j += 1
                    break
                j += 1
            if closed and j > i + 1:
                while j < n and source[j].isalpha():
                    j += 1
                out.append(" " * (j - i))
                i = j
                continue

        # Track brace depth inside ${ ... } template interpolation
        if template_expr_stack:
            if ch == "{":
                template_expr_stack[-1] += 1
                out.append(ch)
                i += 1
                continue
            if ch == "}":
                template_expr_stack[-1] -= 1
                if template_expr_stack[-1] == 0:
                    template_expr_stack.pop()
                    out.append("}" if keep_strings else " ")
                    i += 1
                    _consume_template_segment()
                    continue
                out.append(ch)
                i += 1
                continue

        # Single or double-quoted string
        if ch in ("'", '"'):
            if _has_same_line_close_quote(source, i, ch):
                out.append(ch if keep_strings else " ")
                i += 1
                while i < n:
                    sc = source[i]
                    if sc == "\\":
                        out.append(sc if keep_strings else " ")
                        i += 1
                        if i < n:
                            out.append(source[i] if keep_strings else ("\n" if source[i] == "\n" else " "))
                            i += 1
                        continue
                    if sc == ch:
                        out.append(sc if keep_strings else " ")
                        i += 1
                        break
                    out.append(sc if keep_strings else ("\n" if sc == "\n" else " "))
                    i += 1
                continue
            # Unclosed quote on same line: in TSX this is JSX prose (e.g. Don't)
            if is_tsx:
                out.append(" ")
                i += 1
                continue

        # Template literal
        if ch == "`":
            # In TSX text, inline code snippets like `143(1)` have no ${ and close on same line
            if is_tsx and not _has_same_line_close_quote(source, i, "`"):
                # Could be multi-line template literal OR stray backtick in JSX prose
                # Check if closing backtick exists later in file
                if "`" not in source[i + 1 :]:
                    out.append(" ")
                    i += 1
                    continue
            out.append("`" if keep_strings else " ")
            i += 1
            _consume_template_segment()
            continue

        out.append(ch)
        i += 1

    return "".join(out)


def iter_ts_files() -> List[Path]:
    """Return sorted list of all `.ts` and `.tsx` files under `frontend/src/`."""
    return sorted(
        p for p in SRC_DIR.rglob("*") if p.is_file() and p.suffix in {".ts", ".tsx"}
    )


_ASI_TOP_LEVEL_KW_RE = re.compile(
    r"[ \t]*(?:export|type|interface|const|let|var|function|import|class|enum|declare|async)\b"
)


def parse_ts_type_aliases(ts_text: str) -> Dict[str, List[str]]:
    """Extract `export type Name = 'A' | 'B' | ...;` string-literal unions (ASI-aware)."""
    clean = strip_ts_comments_and_strings(ts_text, keep_strings=True)
    aliases: Dict[str, List[str]] = {}
    n = len(clean)
    for m in re.finditer(
        r"\bexport\s+type\s+([A-Za-z_][A-Za-z0-9_]*)\s*=",
        clean,
        flags=re.MULTILINE,
    ):
        name = m.group(1)
        i = m.end()
        rhs_end = n
        in_quote: Optional[str] = None
        brace_depth = 0
        paren_depth = 0
        bracket_depth = 0
        while i < n:
            ch = clean[i]
            if in_quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == in_quote:
                    in_quote = None
                i += 1
                continue
            if ch in ("'", '"', "`"):
                in_quote = ch
                i += 1
                continue
            if ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth = max(0, brace_depth - 1)
            elif ch == "(":
                paren_depth += 1
            elif ch == ")":
                paren_depth = max(0, paren_depth - 1)
            elif ch == "[":
                bracket_depth += 1
            elif ch == "]":
                bracket_depth = max(0, bracket_depth - 1)
            elif brace_depth == 0 and paren_depth == 0 and bracket_depth == 0:
                if ch == ";":
                    rhs_end = i
                    break
                if ch == "\n" and _ASI_TOP_LEVEL_KW_RE.match(clean, i + 1):
                    rhs_end = i
                    break
            i += 1

        rhs = clean[m.end() : rhs_end]
        if rhs.lstrip().startswith("{"):
            continue
        literals = re.findall(r"""['"]([^'"]+)['"]""", rhs)
        if literals:
            aliases[name] = literals
    return aliases


def _extract_brace_block(text: str, open_brace_idx: int) -> Tuple[str, int]:
    """Return (inner_body, close_brace_idx) for `{ ... }` starting at `open_brace_idx`."""
    depth = 0
    i = open_brace_idx
    n = len(text)
    in_quote: Optional[str] = None
    while i < n:
        ch = text[i]
        if in_quote:
            if ch == "\\":
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_quote = ch
            i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_idx + 1 : i], i
        i += 1
    return text[open_brace_idx + 1 :], n - 1


def _extract_balanced_pair(
    text: str, open_idx: int, open_ch: str, close_ch: str, *, respect_quotes: bool = True
) -> Tuple[str, int]:
    """Return (inner_text, close_idx) for balanced `open_ch ... close_ch` starting at `open_idx`."""
    depth = 0
    i = open_idx
    n = len(text)
    in_quote: Optional[str] = None
    while i < n:
        ch = text[i]
        if respect_quotes and in_quote:
            if ch == "\\":
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if respect_quotes and ch in ("'", '"', "`"):
            in_quote = ch
            i += 1
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : i], i
        i += 1
    return text[open_idx + 1 :], n - 1


def _skip_balanced_angles(text: str, open_idx: int) -> int:
    """Return index immediately after balanced `<...>` starting at `open_idx` (ignores `=>`)."""
    angle_depth = 0
    paren_depth = 0
    brace_depth = 0
    bracket_depth = 0
    in_quote: Optional[str] = None
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if in_quote:
            if ch == "\\":
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_quote = ch
            i += 1
            continue
        if ch == "(":
            paren_depth += 1
        elif ch == ")":
            paren_depth = max(0, paren_depth - 1)
        elif ch == "{":
            brace_depth += 1
        elif ch == "}":
            brace_depth = max(0, brace_depth - 1)
        elif ch == "[":
            bracket_depth += 1
        elif ch == "]":
            bracket_depth = max(0, bracket_depth - 1)
        elif ch == "<":
            angle_depth += 1
        elif ch == ">":
            if i > 0 and text[i - 1] == "=":
                i += 1
                continue
            angle_depth -= 1
            if angle_depth == 0:
                return i + 1
        i += 1
    return n


def _extract_jsx_opening_tags(tsx_text: str, component_name: str) -> List[str]:
    """Extract full opening JSX tags `<Comp ...>` / `<Comp ... />` respecting `{...}` and quotes."""
    tags: List[str] = []
    n = len(tsx_text)
    for m in re.finditer(rf"<{re.escape(component_name)}(?=[\s/>])", tsx_text):
        i = m.end()
        brace_depth = 0
        in_quote: Optional[str] = None
        while i < n:
            ch = tsx_text[i]
            if in_quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == in_quote:
                    in_quote = None
                i += 1
                continue
            if ch in ("'", '"', "`"):
                in_quote = ch
                i += 1
                continue
            if ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth = max(0, brace_depth - 1)
            elif ch == ">" and brace_depth == 0:
                tags.append(tsx_text[m.start() : i + 1])
                break
            i += 1
    return tags


def _skip_ws(text: str, idx: int) -> int:
    n = len(text)
    while idx < n and text[idx].isspace():
        idx += 1
    return idx


def _eval_switch_stmt_terminates(block: str, idx: int) -> Tuple[bool, int]:
    """Evaluate whether the masked TS statement starting at `idx` unconditionally terminates."""
    n = len(block)
    idx = _skip_ws(block, idx)
    if idx >= n:
        return (False, idx)

    if block[idx] == "{":
        inner, end_idx = _extract_brace_block(block, idx)
        return (_case_block_terminates(inner), end_idx + 1)

    if re.match(r"if\b\s*\(", block[idx:]):
        open_p = block.find("(", idx)
        _, close_p = _extract_balanced_pair(block, open_p, "(", ")", respect_quotes=False)
        then_term, after_then = _eval_switch_stmt_terminates(block, close_p + 1)
        after_ws = _skip_ws(block, after_then)
        if re.match(r"else\b", block[after_ws:]):
            else_term, after_else = _eval_switch_stmt_terminates(block, after_ws + 4)
            return (then_term and else_term, after_else)
        return (False, after_then)

    if re.match(r"try\b\s*\{", block[idx:]):
        open_try = block.find("{", idx)
        try_inner, close_try = _extract_brace_block(block, open_try)
        cur = _skip_ws(block, close_try + 1)
        try_term = _case_block_terminates(try_inner)
        combined = try_term
        if re.match(r"catch\b", block[cur:]):
            next_p = _skip_ws(block, cur + 5)
            if next_p < n and block[next_p] == "(":
                _, close_cp = _extract_balanced_pair(block, next_p, "(", ")", respect_quotes=False)
                cur = _skip_ws(block, close_cp + 1)
            else:
                cur = next_p
            if cur < n and block[cur] == "{":
                catch_inner, close_catch = _extract_brace_block(block, cur)
                combined = try_term and _case_block_terminates(catch_inner)
                cur = _skip_ws(block, close_catch + 1)
        if re.match(r"finally\b\s*\{", block[cur:]):
            open_fin = block.find("{", cur)
            fin_inner, close_fin = _extract_brace_block(block, open_fin)
            if _case_block_terminates(fin_inner):
                combined = True
            cur = close_fin + 1
        return (combined, cur)

    if re.match(r"(?:for|while)\b\s*\(", block[idx:]):
        open_p = block.find("(", idx)
        _, close_p = _extract_balanced_pair(block, open_p, "(", ")", respect_quotes=False)
        _, after_body = _eval_switch_stmt_terminates(block, close_p + 1)
        return (False, after_body)

    if re.match(r"do\b", block[idx:]):
        _, after_body = _eval_switch_stmt_terminates(block, idx + 2)
        cur = _skip_ws(block, after_body)
        if re.match(r"while\b\s*\(", block[cur:]):
            open_p = block.find("(", cur)
            _, close_p = _extract_balanced_pair(block, open_p, "(", ")", respect_quotes=False)
            cur = _skip_ws(block, close_p + 1)
            if cur < n and block[cur] == ";":
                cur += 1
        return (False, cur)

    # Regular statement: scan to ';' or ASI newline at depth 0
    i = idx
    p_depth = 0
    b_depth = 0
    k_depth = 0
    while i < n:
        ch = block[i]
        if ch == "(":
            p_depth += 1
        elif ch == ")":
            p_depth = max(0, p_depth - 1)
        elif ch == "{":
            b_depth += 1
        elif ch == "}":
            b_depth = max(0, b_depth - 1)
        elif ch == "[":
            k_depth += 1
        elif ch == "]":
            k_depth = max(0, k_depth - 1)
        elif p_depth == 0 and b_depth == 0 and k_depth == 0:
            if ch == ";":
                i += 1
                break
            if ch == "\n":
                prev_tok = block[idx:i].rstrip()
                if prev_tok and not prev_tok.endswith(("=", "+", "-", "*", "/", "?", ":", "|", "&", ".", ",", "=>")):
                    i += 1
                    break
        i += 1

    stmt = block[idx:i].strip()
    if re.match(r"^(?:break|return|throw|continue)\b", stmt):
        return (True, i)
    return (False, i)


def _case_block_terminates(block: str) -> bool:
    """Return True iff masked switch case block unconditionally terminates (no fallthrough)."""
    i = 0
    n = len(block)
    while i < n:
        i = _skip_ws(block, i)
        if i >= n:
            break
        if block[i] == ";":
            i += 1
            continue
        terminates, next_i = _eval_switch_stmt_terminates(block, i)
        if terminates:
            return True
        i = max(next_i, i + 1)
    return False


def _parse_interface_body_fields(body: str) -> Dict[str, Tuple[str, bool]]:
    """Parse top-level fields of an interface/object body at brace depth 0."""
    fields: Dict[str, Tuple[str, bool]] = {}
    i = 0
    n = len(body)
    depth_brace = 0
    depth_paren = 0
    depth_bracket = 0
    stmt_start = 0

    statements: List[str] = []
    while i < n:
        ch = body[i]
        if ch == "{":
            depth_brace += 1
        elif ch == "}":
            depth_brace = max(0, depth_brace - 1)
        elif ch == "(":
            depth_paren += 1
        elif ch == ")":
            depth_paren = max(0, depth_paren - 1)
        elif ch == "[":
            depth_bracket += 1
        elif ch == "]":
            depth_bracket = max(0, depth_bracket - 1)
        elif ch == ";" and depth_brace == 0 and depth_paren == 0 and depth_bracket == 0:
            statements.append(body[stmt_start:i])
            stmt_start = i + 1
        i += 1
    if stmt_start < n:
        tail = body[stmt_start:].strip()
        if tail:
            statements.append(tail)

    for stmt in statements:
        s = stmt.strip()
        if not s:
            continue
        m = re.match(
            r"^(?:readonly\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*(\??)\s*:\s*(.+)$",
            s,
            flags=re.DOTALL,
        )
        if m:
            fname = m.group(1)
            is_opt = m.group(2) == "?"
            ftype = re.sub(r"\s+", " ", m.group(3)).strip()
            fields[fname] = (ftype, is_opt)
    return fields


def parse_ts_interfaces(ts_text: str) -> Dict[str, Dict[str, Tuple[str, bool]]]:
    """Parse all `export interface Name { ... }` definitions from TS text (handles nested generics)."""
    clean = strip_ts_comments_and_strings(ts_text, keep_strings=True)
    interfaces: Dict[str, Dict[str, Tuple[str, bool]]] = {}
    n = len(clean)
    for m in re.finditer(r"\bexport\s+interface\s+([A-Za-z_][A-Za-z0-9_]*)", clean):
        name = m.group(1)
        idx = _skip_ws(clean, m.end())
        if idx < n and clean[idx] == "<":
            idx = _skip_ws(clean, _skip_balanced_angles(clean, idx))
        if idx < n and re.match(r"extends\b", clean[idx:]):
            idx += len("extends")
            angle_d = 0
            paren_d = 0
            bracket_d = 0
            in_q: Optional[str] = None
            while idx < n:
                ch = clean[idx]
                if in_q:
                    if ch == "\\":
                        idx += 2
                        continue
                    if ch == in_q:
                        in_q = None
                    idx += 1
                    continue
                if ch in ("'", '"', "`"):
                    in_q = ch
                    idx += 1
                    continue
                if ch == "(":
                    paren_d += 1
                elif ch == ")":
                    paren_d = max(0, paren_d - 1)
                elif ch == "[":
                    bracket_d += 1
                elif ch == "]":
                    bracket_d = max(0, bracket_d - 1)
                elif ch == "<":
                    angle_d += 1
                elif ch == ">":
                    if not (idx > 0 and clean[idx - 1] == "="):
                        angle_d = max(0, angle_d - 1)
                elif ch == "{" and angle_d == 0 and paren_d == 0 and bracket_d == 0:
                    break
                idx += 1
        if idx < n and clean[idx] == "{":
            body, _ = _extract_brace_block(clean, idx)
            interfaces[name] = _parse_interface_body_fields(body)
    return interfaces


def parse_ts_inline_object_fields(type_expr: str) -> Dict[str, Tuple[str, bool]]:
    """Parse fields from an inline object type `{ a: number; b?: string }`."""
    idx = type_expr.find("{")
    if idx < 0:
        return {}
    body, _ = _extract_brace_block(type_expr, idx)
    return _parse_interface_body_fields(body)


def get_pydantic_fields(model_cls: type) -> Dict[str, Any]:
    """Return declared fields for Pydantic v2 BaseModel OR `backend._compat.BaseModel`."""
    mf = getattr(model_cls, "model_fields", None)
    if isinstance(mf, dict):
        return {k: v for k, v in mf.items() if k != "model_config"}
    try:
        hints = typing.get_type_hints(model_cls)
    except Exception:
        hints = getattr(model_cls, "__annotations__", {}) or {}
    return {k: v for k, v in hints.items() if k != "model_config"}


def normalize_route_path(path: str) -> str:
    """Normalize parameter placeholders `{persona_id}` / `${...}` -> `{}`."""
    return re.sub(r"\{[^}]+\}", "{}", path).rstrip("/") or "/"


def get_app_routes(app_obj: Any) -> Set[Tuple[str, str]]:
    """Collect normalized `(METHOD, /path)` pairs from compat or real FastAPI app."""
    routes: Set[Tuple[str, str]] = set()
    for r in getattr(app_obj, "routes", []):
        if hasattr(r, "method") and hasattr(r, "path_template"):
            routes.add((str(r.method).upper(), normalize_route_path(str(r.path_template))))
        elif hasattr(r, "methods") and hasattr(r, "path"):
            for m in r.methods or []:
                routes.add((str(m).upper(), normalize_route_path(str(r.path))))
    return routes


def extract_api_calls_from_ts(api_ts_text: str) -> List[Tuple[str, str, int]]:
    """Extract `(HTTP_METHOD, normalized_path, line_no)` from `fetchJson` calls in `api.ts`."""
    clean = strip_ts_comments_and_strings(api_ts_text, keep_strings=True)
    calls: List[Tuple[str, str, int]] = []
    for m in re.finditer(r"\bfetchJson\s*(?:<[\s\S]*?>)?\s*\(", clean):
        open_idx = m.end() - 1
        # Extract balanced (...) argument list
        depth = 0
        i = open_idx
        n = len(clean)
        while i < n:
            if clean[i] == "(":
                depth += 1
            elif clean[i] == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        args_text = clean[open_idx + 1 : i]
        path_m = re.match(r"\s*([`'\"])(/api/[^`'\"]+)\1", args_text)
        if not path_m:
            continue
        raw_path = path_m.group(2)
        base_path = raw_path.split("?", 1)[0]
        norm_path = re.sub(r"\$\{[^}]+\}", "{}", base_path)
        norm_path = normalize_route_path(norm_path)
        method_m = re.search(r"method\s*:\s*['\"]([A-Za-z]+)['\"]", args_text)
        method = method_m.group(1).upper() if method_m else "GET"
        line_no = clean[: m.start()].count("\n") + 1
        calls.append((method, norm_path, line_no))
    return calls


def check_json_type(val: Any, ts_type: str, aliases: Dict[str, List[str]]) -> bool:
    """Validate a Python JSON-decoded value against a TypeScript type annotation."""
    t = ts_type.strip()
    if t in {"unknown", "any"}:
        return True

    # Expand top-level union parts (outside <...>, {...}, (...))
    parts: List[str] = []
    depth = 0
    start = 0
    for idx, ch in enumerate(t):
        if ch in "<{(":
            depth += 1
        elif ch in ">})":
            depth = max(0, depth - 1)
        elif ch == "|" and depth == 0:
            part = t[start:idx].strip()
            if part:
                parts.append(part)
            start = idx + 1
    tail = t[start:].strip()
    if tail:
        parts.append(tail)

    if len(parts) > 1:
        return any(check_json_type(val, p, aliases) for p in parts)

    # Parenthesized union e.g. ('a' | 'b')[]
    if t.endswith("[]"):
        return isinstance(val, list)
    if t.startswith("Array<") and t.endswith(">"):
        return isinstance(val, list)
    if t.startswith("Record<"):
        return isinstance(val, dict)
    if t.startswith("{") and t.endswith("}"):
        return isinstance(val, dict)
    if t == "null":
        return val is None
    if t == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    if t == "string":
        return isinstance(val, str)
    if t == "boolean":
        return isinstance(val, bool)
    if (t.startswith("'") and t.endswith("'")) or (t.startswith('"') and t.endswith('"')):
        return val == t[1:-1]
    if t in aliases:
        return isinstance(val, str)
    # Named interface reference
    if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", t):
        return isinstance(val, (dict, str))
    return True


def _assert_response_matches_interface(
    test_case: unittest.TestCase,
    payload: Dict[str, Any],
    interface_name: str,
    interfaces: Dict[str, Dict[str, Tuple[str, bool]]],
    aliases: Dict[str, List[str]],
    context: str,
) -> None:
    """Assert `payload` contains every required field of `interface_name` with valid type."""
    test_case.assertIn(
        interface_name,
        interfaces,
        f"{context}: interface '{interface_name}' missing from frontend/src/types/tax.ts",
    )
    fields = interfaces[interface_name]
    for fname, (ftype, is_opt) in fields.items():
        if is_opt and fname not in payload:
            continue
        test_case.assertIn(
            fname,
            payload,
            f"{context}: response missing required TS field '{interface_name}.{fname}' (expected type `{ftype}`)",
        )
        val = payload[fname]
        if ftype in interfaces and isinstance(val, dict):
            _assert_response_matches_interface(
                test_case, val, ftype, interfaces, aliases, f"{context}.{fname}"
            )
        else:
            test_case.assertTrue(
                check_json_type(val, ftype, aliases),
                f"{context}: field '{interface_name}.{fname}' has value {val!r} ({type(val).__name__}), "
                f"incompatible with TS type `{ftype}`",
            )


# ---------------------------------------------------------------------------
# Tier 1: Config, Discovery & Baseline TypeScript 5.6 Strictness
# ---------------------------------------------------------------------------


class Tier1SchemaConfigTests(unittest.TestCase):
    """Tier 1: `package.json`, `tsconfig.json`, file discovery, TS 5.6 strictness & conditional `tsc`."""

    def test_tier1_package_json_typescript_56_and_build_script(self) -> None:
        pkg_path = FRONTEND_DIR / "package.json"
        self.assertTrue(pkg_path.is_file(), f"Missing {pkg_path}")
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))

        dev_deps = pkg.get("devDependencies") or {}
        ts_spec = str(dev_deps.get("typescript") or "")
        self.assertRegex(
            ts_spec,
            r"^[~^]?5\.6(\.\d+)?$",
            f"frontend/package.json devDependencies.typescript must target TypeScript 5.6, got {ts_spec!r}",
        )

        build_script = str((pkg.get("scripts") or {}).get("build") or "")
        self.assertIn(
            "tsc --noEmit",
            build_script,
            f"frontend/package.json scripts.build must run `tsc --noEmit`, got {build_script!r}",
        )

    def test_tier1_tsconfig_strict_ts56_flags(self) -> None:
        tsconfig_path = FRONTEND_DIR / "tsconfig.json"
        self.assertTrue(tsconfig_path.is_file(), f"Missing {tsconfig_path}")
        cfg = json.loads(_strip_jsonc_comments(tsconfig_path.read_text(encoding="utf-8")))

        opts = cfg.get("compilerOptions") or {}
        self.assertIs(opts.get("strict"), True, "tsconfig.json compilerOptions.strict must be true")
        self.assertIs(opts.get("noEmit"), True, "tsconfig.json compilerOptions.noEmit must be true")
        self.assertIs(
            opts.get("isolatedModules"),
            True,
            "tsconfig.json compilerOptions.isolatedModules must be true",
        )
        self.assertIs(
            opts.get("noFallthroughCasesInSwitch"),
            True,
            "tsconfig.json compilerOptions.noFallthroughCasesInSwitch must be true",
        )
        self.assertEqual(
            opts.get("jsx"),
            "react-jsx",
            f"tsconfig.json compilerOptions.jsx must be 'react-jsx', got {opts.get('jsx')!r}",
        )
        self.assertIn(
            opts.get("moduleResolution"),
            {"bundler", "node", "nodenext", "node16"},
            f"Unexpected moduleResolution in tsconfig.json: {opts.get('moduleResolution')!r}",
        )
        self.assertIn(
            "src",
            cfg.get("include") or [],
            "tsconfig.json include must contain 'src'",
        )

    def test_tier1_frontend_core_files_discovered(self) -> None:
        required_files = [
            SRC_DIR / "main.tsx",
            SRC_DIR / "App.tsx",
            SRC_DIR / "types" / "tax.ts",
            SRC_DIR / "lib" / "api.ts",
            SRC_DIR / "lib" / "format.ts",
            SRC_DIR / "lib" / "fallbacks.ts",
            SRC_DIR / "components" / "TopNavBar.tsx",
            SRC_DIR / "components" / "GuidedWizard.tsx",
            SRC_DIR / "components" / "PastTaxAuditor.tsx",
            SRC_DIR / "components" / "TaxOptimizerStudio.tsx",
            SRC_DIR / "components" / "CurrencyInput.tsx",
            SRC_DIR / "components" / "Eli5Tooltip.tsx",
            SRC_DIR / "components" / "PortalConcierge.tsx",
            SRC_DIR / "components" / "NoticeDecoder.tsx",
            SRC_DIR / "components" / "LiveTaxCopilot.tsx",
            SRC_DIR / "components" / "DocumentKnowHowDrawer.tsx",
        ]
        missing = [str(p.relative_to(ROOT_DIR)) for p in required_files if not p.is_file()]
        self.assertEqual(missing, [], f"Missing core frontend files: {missing}")

        ts_files = iter_ts_files()
        self.assertGreaterEqual(
            len(ts_files),
            14,
            f"Expected at least 14 TS/TSX files under frontend/src/, found {len(ts_files)}",
        )

    def test_tier1_ts_balanced_delimiters_and_relative_imports(self) -> None:
        ts_files = iter_ts_files()
        pairs = {"{": "}", "(": ")", "[": "]"}
        closing = {"}": "{", ")": "(", "]": "["}
        import_re = re.compile(
            r"""\b(?:import|export)\s+(?:type\s+)?(?:[\s\S]*?\s+from\s+)?['"](\.[^'"]+)['"]""",
            flags=re.MULTILINE,
        )

        for path in ts_files:
            raw = path.read_text(encoding="utf-8")
            masked = strip_ts_comments_and_strings(raw, is_tsx=(path.suffix == ".tsx"), keep_strings=False)

            stack: List[Tuple[str, int]] = []
            for idx, ch in enumerate(masked):
                if ch in pairs:
                    line_no = masked[:idx].count("\n") + 1
                    stack.append((ch, line_no))
                elif ch in closing:
                    line_no = masked[:idx].count("\n") + 1
                    self.assertTrue(
                        stack and stack[-1][0] == closing[ch],
                        f"{path.relative_to(ROOT_DIR)}:{line_no}: unmatched closing '{ch}' "
                        f"(stack tail: {stack[-3:]})",
                    )
                    stack.pop()
            self.assertEqual(
                stack,
                [],
                f"{path.relative_to(ROOT_DIR)}: unclosed delimiter(s) {stack}",
            )

            # Relative import resolution
            with_strings = strip_ts_comments_and_strings(
                raw, is_tsx=(path.suffix == ".tsx"), keep_strings=True
            )
            for m in import_re.finditer(with_strings):
                rel = m.group(1)
                base = (path.parent / rel).resolve()
                candidates = [
                    base,
                    Path(f"{base}.ts"),
                    Path(f"{base}.tsx"),
                    base / "index.ts",
                    base / "index.tsx",
                ]
                resolved = any(c.is_file() for c in candidates)
                self.assertTrue(
                    resolved,
                    f"{path.relative_to(ROOT_DIR)}: unresolved relative import {rel!r}",
                )

    def test_tier1_ts_strict_bans_any_var_ts_ignore_switch_isolated_modules(self) -> None:
        any_patterns = [
            re.compile(r":\s*any\b"),
            re.compile(r"\bas\s+any\b"),
            re.compile(r"=\s*any\b"),
            re.compile(r"=>\s*any\b"),
            re.compile(r"\bany\s*\[\s*\]"),
            re.compile(r"<\s*[^>;]*\bany\b[^>]*>"),
            re.compile(r"\|\s*any\b"),
            re.compile(r"\bany\s*\|"),
            re.compile(r"&\s*any\b"),
            re.compile(r"\bany\s*&"),
            re.compile(r"\bextends\s+any\b"),
            re.compile(r",\s*any\s*(?=[>,|&\[\]\)])"),
        ]
        var_re = re.compile(r"\bvar\s+[A-Za-z_$]")
        type_reexport_re = re.compile(
            r"""\bexport\s+\{([^}]+)\}\s+from\s+['"](\.[^'"]+)['"]"""
        )

        # Build map of type-only exported symbols per module for isolatedModules check
        exported_types_by_file: Dict[Path, Set[str]] = {}
        exported_values_by_file: Dict[Path, Set[str]] = {}
        for path in iter_ts_files():
            txt = strip_ts_comments_and_strings(path.read_text(encoding="utf-8"), is_tsx=(path.suffix == ".tsx"), keep_strings=True)
            t_names = set(re.findall(r"\bexport\s+(?:interface|type)\s+([A-Za-z_][A-Za-z0-9_]*)", txt))
            v_names = set(
                re.findall(
                    r"\bexport\s+(?:async\s+)?(?:const|let|function|class|enum)\s+([A-Za-z_][A-Za-z0-9_]*)",
                    txt,
                )
            )
            exported_types_by_file[path.resolve()] = t_names
            exported_values_by_file[path.resolve()] = v_names

        for path in iter_ts_files():
            raw = path.read_text(encoding="utf-8")
            rel_path = path.relative_to(ROOT_DIR)

            # 1. Zero @ts-ignore / @ts-nocheck
            self.assertIsNone(
                re.search(r"@ts-ignore\b|@ts-nocheck\b", raw),
                f"{rel_path}: forbidden @ts-ignore or @ts-nocheck directive found",
            )

            masked = strip_ts_comments_and_strings(raw, is_tsx=(path.suffix == ".tsx"), keep_strings=False)

            # 2. Zero explicit `any`
            for pat in any_patterns:
                m = pat.search(masked)
                if m:
                    line_no = masked[: m.start()].count("\n") + 1
                    self.fail(f"{rel_path}:{line_no}: explicit `any` type forbidden under strict TS 5.6: {m.group(0)!r}")

            # 3. Zero `var` declarations
            vm = var_re.search(masked)
            if vm:
                line_no = masked[: vm.start()].count("\n") + 1
                self.fail(f"{rel_path}:{line_no}: legacy `var` declaration forbidden")

            # 4. noFallthroughCasesInSwitch check
            for sm in re.finditer(r"\bswitch\s*\(", masked):
                brace_idx = masked.find("{", sm.end())
                if brace_idx < 0:
                    continue
                sw_body, _ = _extract_brace_block(masked, brace_idx)
                # Inspect top-level case/default labels in switch body
                case_positions: List[Tuple[int, str]] = []
                depth = 0
                idx = 0
                while idx < len(sw_body):
                    c = sw_body[idx]
                    if c in "{([":
                        depth += 1
                    elif c in "})]":
                        depth = max(0, depth - 1)
                    elif depth == 0:
                        cm = re.match(r"\b(case\b[^:]*:|default\s*:)", sw_body[idx:])
                        if cm:
                            case_positions.append((idx, cm.group(1)))
                            idx += len(cm.group(1))
                            continue
                    idx += 1

                for ci, (pos, label) in enumerate(case_positions):
                    body_start = pos + len(label)
                    body_end = case_positions[ci + 1][0] if ci + 1 < len(case_positions) else len(sw_body)
                    case_block = sw_body[body_start:body_end].strip()
                    if not case_block:
                        # Intentional empty stacked case (`case 'A': case 'B':`) is allowed
                        continue
                    has_terminator = _case_block_terminates(case_block)
                    self.assertTrue(
                        has_terminator,
                        f"{rel_path}: non-empty `{label}` in switch statement may fall through "
                        f"(violates `noFallthroughCasesInSwitch: true`)",
                    )

            # 5. isolatedModules type-only re-export check
            with_strings = strip_ts_comments_and_strings(raw, is_tsx=(path.suffix == ".tsx"), keep_strings=True)
            for rm in type_reexport_re.finditer(with_strings):
                syms = [s.strip().split(" as ")[0].strip() for s in rm.group(1).split(",") if s.strip()]
                target = (path.parent / rm.group(2)).resolve()
                resolved_target: Optional[Path] = None
                for cand in (target, Path(f"{target}.ts"), Path(f"{target}.tsx"), target / "index.ts"):
                    if cand.is_file():
                        resolved_target = cand.resolve()
                        break
                if resolved_target and resolved_target in exported_types_by_file:
                    t_set = exported_types_by_file[resolved_target]
                    v_set = exported_values_by_file[resolved_target]
                    for sym in syms:
                        if sym.startswith("type "):
                            continue
                        if sym in t_set and sym not in v_set:
                            self.fail(
                                f"{rel_path}: re-exporting type `{sym}` without `export type` "
                                f"violates `isolatedModules: true`"
                            )

    def test_tier1_conditional_tsc_no_emit(self) -> None:
        local_tsc = FRONTEND_DIR / "node_modules" / ".bin" / "tsc"
        path_tsc = shutil.which("tsc")
        npx_bin = shutil.which("npx")
        has_local_ts = (FRONTEND_DIR / "node_modules" / "typescript").is_dir()

        cmd: Optional[List[str]] = None
        if local_tsc.is_file():
            cmd = [str(local_tsc), "--noEmit", "-p", str(FRONTEND_DIR / "tsconfig.json")]
        elif path_tsc:
            cmd = [path_tsc, "--noEmit", "-p", str(FRONTEND_DIR / "tsconfig.json")]
        elif npx_bin and has_local_ts:
            cmd = [npx_bin, "tsc", "--noEmit", "-p", str(FRONTEND_DIR / "tsconfig.json")]

        if cmd is not None:
            proc = subprocess.run(
                cmd,
                cwd=str(FRONTEND_DIR),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"`{' '.join(cmd)}` failed (exit {proc.returncode}):\n{proc.stdout}\n{proc.stderr}",
            )
        else:
            self.assertNotEqual(
                os.environ.get("TAXFILER_REQUIRE_TSC"),
                "1",
                "TAXFILER_REQUIRE_TSC=1 is set, but neither `tsc` nor `frontend/node_modules/.bin/tsc` was found.",
            )
            dist_index = FRONTEND_DIR / "dist" / "index.html"
            if (FRONTEND_DIR / "dist").is_dir():
                self.assertTrue(
                    dist_index.is_file(),
                    f"frontend/dist exists without {dist_index}",
                )


# ---------------------------------------------------------------------------
# Tier 2: Endpoint Routes, Request/Response Schema & Type-Check Depth
# ---------------------------------------------------------------------------


class Tier2TsStaticStrictnessTests(unittest.TestCase):
    """Tier 2: API route parity, CountryCode/EntityType parity, request schemas & formatting."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tax_ts_text = (SRC_DIR / "types" / "tax.ts").read_text(encoding="utf-8")
        cls.api_ts_text = (SRC_DIR / "lib" / "api.ts").read_text(encoding="utf-8")
        cls.format_ts_text = (SRC_DIR / "lib" / "format.ts").read_text(encoding="utf-8")
        cls.ts_aliases = parse_ts_type_aliases(cls.tax_ts_text)
        cls.ts_interfaces = parse_ts_interfaces(cls.tax_ts_text)

    def test_tier2_api_routes_match_backend_app_routes(self) -> None:
        frontend_calls = extract_api_calls_from_ts(self.api_ts_text)
        self.assertGreaterEqual(
            len(frontend_calls),
            12,
            f"Expected >= 12 API calls in frontend/src/lib/api.ts, found {len(frontend_calls)}",
        )

        app_routes = get_app_routes(app)
        missing = [
            f"{method} {path} (api.ts:{line_no})"
            for method, path, line_no in frontend_calls
            if (method, path) not in app_routes
        ]
        self.assertEqual(
            missing,
            [],
            f"Frontend API call(s) missing from backend.main.app.routes: {missing}. "
            f"Registered routes: {sorted(app_routes)}",
        )

    def test_tier2_country_code_and_years_align_with_backend(self) -> None:
        cc_values = set(self.ts_aliases.get("CountryCode") or [])
        self.assertEqual(
            cc_values,
            {"AU", "IN", "US"},
            f"ORIGINAL_REQUEST.md R1/R2/AC2: frontend/src/types/tax.ts `CountryCode` must be "
            f"{{'AU', 'IN', 'US'}}, got {sorted(cc_values)}",
        )

        r_countries = client.get("/api/countries")
        self.assertEqual(r_countries.status_code, 200)
        backend_country_codes = {
            c.get("code") for c in (r_countries.json().get("countries") or []) if isinstance(c, dict)
        }
        self.assertEqual(
            backend_country_codes,
            cc_values,
            f"ORIGINAL_REQUEST.md R1/R4: GET /api/countries codes {sorted(backend_country_codes)} "
            f"must match TS CountryCode {sorted(cc_values)}",
        )

        r_health = client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)
        health_codes = {
            c.get("code")
            for c in (r_health.json().get("supported_countries") or [])
            if isinstance(c, dict)
        }
        self.assertEqual(
            health_codes,
            cc_values,
            f"ORIGINAL_REQUEST.md R1/R4: GET /api/health supported_countries {sorted(health_codes)} "
            f"must match TS CountryCode {sorted(cc_values)}",
        )

        ay_values = set(self.ts_aliases.get("AssessmentYear") or [])
        self.assertTrue(
            {"2025-26", "2026-27"}.issubset(ay_values),
            f"TS AssessmentYear missing core AU/IN FY years: {sorted(ay_values)}",
        )
        self.assertTrue(
            {"2025", "2026"}.issubset(ay_values),
            f"ORIGINAL_REQUEST.md R3/AC2: TS AssessmentYear {sorted(ay_values)} must cover US tax years '2025' and '2026'",
        )

    def test_tier2_entity_type_aligns_with_schemas_and_countries(self) -> None:
        entity_alias = self.ts_aliases.get("EntityType") or self.ts_aliases.get("TaxpayerEntityType") or []
        self.assertTrue(
            len(entity_alias) >= 2,
            "ORIGINAL_REQUEST.md R1/R3/AC1-AC2: frontend/src/types/tax.ts must declare `EntityType` "
            "covering individual and business entities across AU, IN, and US",
        )
        lowered_entities = {e.lower() for e in entity_alias}
        self.assertIn(
            "individual",
            lowered_entities,
            f"EntityType {entity_alias} must include 'individual'",
        )
        has_business_entity = any(
            kw in e
            for e in lowered_entities
            for kw in ("sole_trader", "company", "business", "s_corp", "llc", "presumptive", "proprietor")
        )
        self.assertTrue(
            has_business_entity,
            f"EntityType {entity_alias} must include business entity variants (e.g. sole_trader, company, s_corp)",
        )

        profile_fields = self.ts_interfaces.get("TaxpayerProfile") or {}
        payload_fields = self.ts_interfaces.get("TaxPayload") or {}
        self.assertTrue(
            "entity_type" in profile_fields or "entity_type" in payload_fields,
            "ORIGINAL_REQUEST.md R1/R3/AC2: TS `TaxpayerProfile` or `TaxPayload` must declare `entity_type`",
        )

        schema_profile_fields = get_pydantic_fields(backend_schemas.TaxpayerProfile)
        schema_payload_fields = get_pydantic_fields(backend_schemas.TaxPayload)
        self.assertTrue(
            "entity_type" in schema_profile_fields or "entity_type" in schema_payload_fields,
            "ORIGINAL_REQUEST.md R1/R3/AC2: backend/schemas.py `TaxpayerProfile` or `TaxPayload` must declare `entity_type`",
        )

    def test_tier2_request_interfaces_match_backend_schemas(self) -> None:
        pairs: List[Tuple[str, type]] = [
            ("TaxpayerProfile", backend_schemas.TaxpayerProfile),
            ("SalaryInput", backend_schemas.SalaryInput),
            ("HousePropertyInput", backend_schemas.HousePropertyInput),
            ("BusinessProfessionInput", backend_schemas.BusinessProfessionInput),
            ("CapitalGainsInput", backend_schemas.CapitalGainsInput),
            ("OtherIncomeInput", backend_schemas.OtherIncomeInput),
            ("DeductionsInput", backend_schemas.DeductionsInput),
            ("TaxesPaidInput", backend_schemas.TaxesPaidInput),
            ("TaxPayload", backend_schemas.TaxPayload),
            ("WhatIfSliders", backend_schemas.WhatIfInput),
            ("AuditPayload", backend_schemas.AuditRequest),
            ("ResidencyCheckPayload", backend_schemas.ResidencyCheckRequest),
        ]

        drift_errors: List[str] = []
        for ts_name, py_cls in pairs:
            if ts_name not in self.ts_interfaces:
                drift_errors.append(f"TS interface `{ts_name}` missing from frontend/src/types/tax.ts")
                continue
            ts_fields = self.ts_interfaces[ts_name]
            py_fields = get_pydantic_fields(py_cls)
            for fname in ts_fields:
                if fname not in py_fields:
                    drift_errors.append(
                        f"{ts_name}.{fname} exists in TS but is NOT a declared field on "
                        f"backend/schemas.py:{py_cls.__name__} (would only pass via extra='allow')"
                    )

        # Nested AuditPayload sub-schema parity (catches sec_80d vs sec_80d_self/sec_80d_parents drift)
        audit_iface = self.ts_interfaces.get("AuditPayload") or {}
        filed_itr_type = (audit_iface.get("filed_itr") or ("", False))[0]
        filed_itr_fields = (
            self.ts_interfaces.get(filed_itr_type)
            if filed_itr_type in self.ts_interfaces
            else parse_ts_inline_object_fields(filed_itr_type)
        )
        py_filed_fields = get_pydantic_fields(backend_schemas.FiledItrInput)
        for fname in filed_itr_fields:
            if fname not in py_filed_fields:
                drift_errors.append(
                    f"AuditPayload.filed_itr.{fname} missing from backend/schemas.py:FiledItrInput"
                )

        claimed_ded_type = (filed_itr_fields.get("claimed_deductions") or ("", False))[0]
        claimed_ded_fields = (
            self.ts_interfaces.get(claimed_ded_type)
            if claimed_ded_type in self.ts_interfaces
            else parse_ts_inline_object_fields(claimed_ded_type)
        )
        if "sec_80d" in claimed_ded_fields and "sec_80d_self" not in claimed_ded_fields:
            drift_errors.append(
                "AuditPayload.filed_itr.claimed_deductions uses `sec_80d` instead of backend's "
                "`sec_80d_self` / `sec_80d_parents` (causes missed deduction mismatch in engine_adapter.run_audit)"
            )

        truth_type = (audit_iface.get("actual_truth_or_ais") or ("", False))[0]
        truth_fields = (
            self.ts_interfaces.get(truth_type)
            if truth_type in self.ts_interfaces
            else parse_ts_inline_object_fields(truth_type)
        )
        py_truth_fields = get_pydantic_fields(backend_schemas.ActualTruthOrAisInput)
        for fname in truth_fields:
            if fname not in py_truth_fields:
                drift_errors.append(
                    f"AuditPayload.actual_truth_or_ais.{fname} missing from backend/schemas.py:ActualTruthOrAisInput"
                )

        self.assertEqual(
            drift_errors,
            [],
            "Frontend/Backend request schema drift detected (ORIGINAL_REQUEST.md R4 / AC2):\n- "
            + "\n- ".join(drift_errors),
        )

    def test_tier2_format_ts_and_components_support_au_in_us(self) -> None:
        clean_fmt = strip_ts_comments_and_strings(self.format_ts_text, keep_strings=True)

        self.assertIsNotNone(
            re.search(r"['\"]AU['\"]", clean_fmt),
            "ORIGINAL_REQUEST.md R2/AC2: frontend/src/lib/format.ts must explicitly handle country === 'AU'",
        )
        self.assertIn(
            "AUD",
            clean_fmt,
            "ORIGINAL_REQUEST.md R2/AC2: frontend/src/lib/format.ts must configure AUD currency formatting",
        )
        self.assertIn(
            "en-AU",
            clean_fmt,
            "ORIGINAL_REQUEST.md R2/AC2: frontend/src/lib/format.ts must configure 'en-AU' Intl.NumberFormat",
        )
        self.assertIn("INR", clean_fmt)
        self.assertIn("en-IN", clean_fmt)
        self.assertIn("USD", clean_fmt)
        self.assertIn("en-US", clean_fmt)
        self.assertIn("A$", clean_fmt, "format.ts currencySymbol/formatCompact must include 'A$' for AU")

        # Verify PastTaxAuditor, TaxOptimizerStudio, and NoticeDecoder pass `country` to every `formatMoney` call
        for comp_name in ("TaxOptimizerStudio.tsx", "PastTaxAuditor.tsx", "NoticeDecoder.tsx"):
            comp_path = SRC_DIR / "components" / comp_name
            comp_text = strip_ts_comments_and_strings(
                comp_path.read_text(encoding="utf-8"), is_tsx=True, keep_strings=True
            )
            calls_without_country: List[int] = []
            for m in re.finditer(r"\bformatMoney\s*\(", comp_text):
                start = m.end() - 1
                depth = 0
                i = start
                comma_at_depth1 = False
                while i < len(comp_text):
                    ch = comp_text[i]
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    elif ch == "," and depth == 1:
                        comma_at_depth1 = True
                    i += 1
                if not comma_at_depth1:
                    calls_without_country.append(comp_text[: m.start()].count("\n") + 1)
            self.assertEqual(
                calls_without_country,
                [],
                f"ORIGINAL_REQUEST.md R2/R3: {comp_name} has formatMoney(...) calls missing `country` argument "
                f"at line(s) {calls_without_country} (would render ₹ on AU/US tabs!)",
            )

    def test_tier2_ts_function_and_component_prop_type_discipline(self) -> None:
        untyped_params: List[str] = []
        missing_prop_types: List[str] = []

        def _split_ts_params(params_raw: str) -> List[str]:
            params: List[str] = []
            cur: List[str] = []
            depth_p = 0
            depth_b = 0
            depth_k = 0
            depth_a = 0
            in_q: Optional[str] = None
            idx = 0
            length = len(params_raw)
            while idx < length:
                ch = params_raw[idx]
                if in_q:
                    cur.append(ch)
                    if ch == "\\" and idx + 1 < length:
                        cur.append(params_raw[idx + 1])
                        idx += 2
                        continue
                    if ch == in_q:
                        in_q = None
                    idx += 1
                    continue
                if ch in ("'", '"', "`"):
                    in_q = ch
                    cur.append(ch)
                    idx += 1
                    continue
                if ch == "(":
                    depth_p += 1
                elif ch == ")":
                    depth_p = max(0, depth_p - 1)
                elif ch == "{":
                    depth_b += 1
                elif ch == "}":
                    depth_b = max(0, depth_b - 1)
                elif ch == "[":
                    depth_k += 1
                elif ch == "]":
                    depth_k = max(0, depth_k - 1)
                elif ch == "<":
                    depth_a += 1
                elif ch == ">":
                    if not (idx > 0 and params_raw[idx - 1] == "="):
                        depth_a = max(0, depth_a - 1)
                elif (
                    ch == ","
                    and depth_p == 0
                    and depth_b == 0
                    and depth_k == 0
                    and depth_a == 0
                ):
                    params.append("".join(cur).strip())
                    cur = []
                    idx += 1
                    continue
                cur.append(ch)
                idx += 1
            if cur:
                params.append("".join(cur).strip())
            return params

        for path in iter_ts_files():
            rel = path.relative_to(ROOT_DIR)
            text = strip_ts_comments_and_strings(
                path.read_text(encoding="utf-8"), is_tsx=(path.suffix == ".tsx"), keep_strings=True
            )

            # Check exported functions have typed parameters (balanced `(...)` & `<...>`)
            for m in re.finditer(
                r"\bexport\s+(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)",
                text,
            ):
                fn_name = m.group(1)
                idx = _skip_ws(text, m.end())
                if idx < len(text) and text[idx] == "<":
                    idx = _skip_ws(text, _skip_balanced_angles(text, idx))
                if idx >= len(text) or text[idx] != "(":
                    continue
                params_raw, _ = _extract_balanced_pair(text, idx, "(", ")")
                params_raw = params_raw.strip()
                if not params_raw:
                    continue
                for p in _split_ts_params(params_raw):
                    if p and ":" not in p and "=" not in p:
                        untyped_params.append(f"{rel}:{fn_name}({p})")

            # Check React.FC<Props> declarations reference an existing interface/type
            for m in re.finditer(r"React\.FC<\s*([A-Za-z_][A-Za-z0-9_]*)\s*>", text):
                prop_type = m.group(1)
                if not re.search(rf"\b(?:interface|type)\s+{re.escape(prop_type)}\b", text):
                    missing_prop_types.append(f"{rel}: React.FC<{prop_type}>")

        self.assertEqual(untyped_params, [], f"Untyped exported TS function parameters: {untyped_params}")
        self.assertEqual(missing_prop_types, [], f"Missing React.FC prop type definitions: {missing_prop_types}")


# ---------------------------------------------------------------------------
# Tier 3: Live Response Contract Alignment & Static UX Rubric Verification
# ---------------------------------------------------------------------------


def _sample_tax_payload(country: str, entity_type: str = "individual") -> Dict[str, Any]:
    """Build valid canonical TaxPayload dictionaries for AU, IN, and US (individual & business)."""
    if country == "AU":
        is_biz = entity_type != "individual"
        return {
            "country": "AU",
            "assessment_year": "2025-26",
            "tax_year": "2025-26",
            "entity_type": entity_type,
            "taxpayer_profile": {
                "name": "Liam Taylor",
                "pan": "123456789",
                "age": 34,
                "age_category": "below_60",
                "residential_status": "resident",
                "employer_type": "private",
                "filing_status": "single",
                "entity_type": entity_type,
            },
            "salary": {
                "gross_salary": 0 if is_biz else 110000,
                "basic_plus_da": 0,
                "hra_received": 0,
                "rent_paid": 0,
                "is_metro": False,
                "professional_tax": 0,
                "employer_nps_80ccd2": 0,
                "other_exempt_allowances": 0,
            },
            "house_property": {
                "type": "self_occupied",
                "gross_rent_received": 0,
                "municipal_taxes_paid": 0,
                "home_loan_interest": 0,
            },
            "business_profession": {
                "sec_44ada_gross_receipts": 240000 if is_biz else 0,
                "sec_44ada_declared_profit_pct": 50,
                "sec_44ad_digital_turnover": 0,
                "sec_44ad_cash_turnover": 0,
                "regular_business_net_profit": 160000 if is_biz else 0,
                "turnover": 240000 if is_biz else 0,
                "business_income": 160000 if is_biz else 0,
            },
            "capital_gains": {
                "stcg_111a_pre_jul23": 0,
                "stcg_111a_post_jul23": 0,
                "ltcg_112a_pre_jul23": 0,
                "ltcg_112a_post_jul23": 0,
                "property_sale_consideration": 0,
                "property_purchase_cost": 0,
                "property_purchase_fy": "2020-21",
                "property_sale_post_jul23": True,
                "debt_mf_gains": 0,
                "vda_crypto_gains": 0,
                "vda_crypto_losses": 0,
            },
            "other_income": {
                "savings_interest": 1200,
                "fd_interest": 0,
                "dividends": 2000,
                "family_pension": 0,
                "other_taxable_income": 0,
                "foreign_income_inr": 0,
                "foreign_tax_paid_inr": 0,
            },
            "deductions": {
                "sec_80c": 0,
                "sec_80ccd_1b": 0,
                "sec_80ccd_2": 0,
                "sec_80d_self": 0,
                "sec_80d_parents": 0,
                "parents_senior_citizen": False,
                "sec_80e": 0,
                "sec_80g": 0,
                "sec_80tta_ttb": 0,
                "us_itemized_deductions": 0,
            },
            "taxes_paid": {
                "tds_salary": 20000,
                "tds_other": 0,
                "tcs": 0,
                "advance_tax": 0,
                "self_assessment_tax": 0,
            },
        }
    if country == "US":
        is_biz = entity_type != "individual"
        return {
            "country": "US",
            "assessment_year": "2025",
            "tax_year": "2025",
            "entity_type": entity_type,
            "taxpayer_profile": {
                "name": "Alex Morgan",
                "pan": "901-23-4567",
                "age": 35,
                "age_category": "below_60",
                "residential_status": "resident",
                "employer_type": "private",
                "filing_status": "mfj" if is_biz else "single",
                "entity_type": entity_type,
            },
            "salary": {
                "gross_salary": 95000 if not is_biz else 80000,
                "basic_plus_da": 0,
                "hra_received": 0,
                "rent_paid": 0,
                "is_metro": False,
                "professional_tax": 0,
                "employer_nps_80ccd2": 0,
                "other_exempt_allowances": 0,
            },
            "house_property": {
                "type": "self_occupied",
                "gross_rent_received": 0,
                "municipal_taxes_paid": 0,
                "home_loan_interest": 0,
            },
            "business_profession": {
                "sec_44ada_gross_receipts": 60000 if is_biz else 0,
                "sec_44ada_declared_profit_pct": 100,
                "sec_44ad_digital_turnover": 0,
                "sec_44ad_cash_turnover": 0,
                "regular_business_net_profit": 60000 if is_biz else 0,
            },
            "capital_gains": {
                "stcg_111a_pre_jul23": 0,
                "stcg_111a_post_jul23": 0,
                "ltcg_112a_pre_jul23": 0,
                "ltcg_112a_post_jul23": 0,
                "property_sale_consideration": 0,
                "property_purchase_cost": 0,
                "property_purchase_fy": "2020-21",
                "property_sale_post_jul23": True,
                "debt_mf_gains": 0,
                "vda_crypto_gains": 0,
                "vda_crypto_losses": 0,
                "us_long_term_gains": 10000,
                "us_short_term_gains": 0,
            },
            "other_income": {
                "savings_interest": 2000,
                "fd_interest": 0,
                "dividends": 1000,
                "family_pension": 0,
                "other_taxable_income": 0,
                "foreign_income_inr": 0,
                "foreign_tax_paid_inr": 0,
            },
            "deductions": {
                "sec_80c": 10000,
                "sec_80ccd_1b": 0,
                "sec_80ccd_2": 0,
                "sec_80d_self": 0,
                "sec_80d_parents": 0,
                "parents_senior_citizen": False,
                "sec_80e": 0,
                "sec_80g": 0,
                "sec_80tta_ttb": 0,
                "us_itemized_deductions": 18000,
            },
            "taxes_paid": {
                "tds_salary": 18000,
                "tds_other": 0,
                "tcs": 0,
                "advance_tax": 0,
                "self_assessment_tax": 0,
            },
        }
    # India (IN)
    is_biz = entity_type != "individual"
    return {
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": entity_type,
        "taxpayer_profile": {
            "name": "Riya Sharma",
            "pan": "ABCDE1234F",
            "age": 30,
            "age_category": "below_60",
            "residential_status": "ROR",
            "employer_type": "private",
            "filing_status": "single",
            "entity_type": entity_type,
        },
        "salary": {
            "gross_salary": 0 if is_biz else 1800000,
            "basic_plus_da": 0 if is_biz else 900000,
            "hra_received": 0,
            "rent_paid": 0,
            "is_metro": True,
            "professional_tax": 2400 if not is_biz else 0,
            "employer_nps_80ccd2": 90000 if not is_biz else 0,
            "other_exempt_allowances": 0,
        },
        "house_property": {
            "type": "self_occupied",
            "gross_rent_received": 0,
            "municipal_taxes_paid": 0,
            "home_loan_interest": 0,
        },
        "business_profession": {
            "sec_44ada_gross_receipts": 2400000 if is_biz else 0,
            "sec_44ada_declared_profit_pct": 50,
            "sec_44ad_digital_turnover": 0,
            "sec_44ad_cash_turnover": 0,
            "regular_business_net_profit": 0,
        },
        "capital_gains": {
            "stcg_111a_pre_jul23": 0,
            "stcg_111a_post_jul23": 50000,
            "ltcg_112a_pre_jul23": 0,
            "ltcg_112a_post_jul23": 150000,
            "property_sale_consideration": 0,
            "property_purchase_cost": 0,
            "property_purchase_fy": "2018-19",
            "property_sale_post_jul23": True,
            "debt_mf_gains": 0,
            "vda_crypto_gains": 0,
            "vda_crypto_losses": 0,
        },
        "other_income": {
            "savings_interest": 12000,
            "fd_interest": 25000,
            "dividends": 0,
            "family_pension": 0,
            "other_taxable_income": 0,
            "foreign_income_inr": 0,
            "foreign_tax_paid_inr": 0,
        },
        "deductions": {
            "sec_80c": 150000,
            "sec_80ccd_1b": 50000,
            "sec_80ccd_2": 90000 if not is_biz else 0,
            "sec_80d_self": 25000,
            "sec_80d_parents": 0,
            "parents_senior_citizen": False,
            "sec_80e": 0,
            "sec_80g": 0,
            "sec_80tta_ttb": 10000,
            "us_itemized_deductions": 0,
        },
        "taxes_paid": {
            "tds_salary": 120000 if not is_biz else 0,
            "tds_other": 0,
            "tcs": 0,
            "advance_tax": 50000 if is_biz else 0,
            "self_assessment_tax": 0,
        },
    }


def _sample_audit_payload(country: str) -> Dict[str, Any]:
    if country == "AU":
        return {
            "country": "AU",
            "assessment_year": "2025-26",
            "filed_itr": {
                "itr_form": "Individual Tax Return",
                "regime_chosen": "new",
                "reported_gross_salary": 100000,
                "reported_other_income": 0,
                "reported_capital_gains": 0,
                "claimed_deductions": {"sec_80c": 0, "sec_80d_self": 0},
                "tax_paid_claimed": 18000,
                "tax_liability_filed": 22000,
                "refund_claimed": 0,
            },
            "actual_truth_or_ais": {
                "form16_gross_salary": 100000,
                "basic_plus_da": 100000,
                "employer_nps_80ccd2_eligible": 0,
                "eligible_80c": 0,
                "eligible_80d_self": 0,
                "eligible_80d_senior_parents": 0,
                "ais_savings_interest": 3500,
                "ais_fd_interest": 0,
                "ais_dividends": 2000,
                "ais_capital_gains": 0,
                "form26as_total_tds": 21000,
            },
        }
    if country == "US":
        return {
            "country": "US",
            "assessment_year": "2025",
            "filed_itr": {
                "itr_form": "Form 1040",
                "regime_chosen": "new",
                "reported_gross_salary": 95000,
                "reported_other_income": 0,
                "reported_capital_gains": 0,
                "claimed_deductions": {"sec_80c": 0},
                "tax_paid_claimed": 15000,
                "tax_liability_filed": 16000,
                "refund_claimed": 0,
            },
            "actual_truth_or_ais": {
                "form16_gross_salary": 95000,
                "basic_plus_da": 95000,
                "employer_nps_80ccd2_eligible": 0,
                "eligible_80c": 0,
                "eligible_80d_self": 0,
                "eligible_80d_senior_parents": 0,
                "ais_savings_interest": 2500,
                "ais_fd_interest": 0,
                "ais_dividends": 1500,
                "ais_capital_gains": 0,
                "form26as_total_tds": 17500,
            },
        }
    return {
        "country": "IN",
        "assessment_year": "2025-26",
        "filed_itr": {
            "itr_form": "ITR-1",
            "regime_chosen": "old",
            "reported_gross_salary": 1400000,
            "reported_other_income": 0,
            "reported_capital_gains": 0,
            "claimed_deductions": {"sec_80c": 150000, "sec_80d_self": 0, "sec_80d_parents": 0},
            "tax_paid_claimed": 140000,
            "tax_liability_filed": 145000,
            "refund_claimed": 0,
        },
        "actual_truth_or_ais": {
            "form16_gross_salary": 1400000,
            "basic_plus_da": 700000,
            "employer_nps_80ccd2_eligible": 70000,
            "eligible_80c": 150000,
            "eligible_80d_self": 25000,
            "eligible_80d_senior_parents": 50000,
            "ais_savings_interest": 12000,
            "ais_fd_interest": 42000,
            "ais_dividends": 5000,
            "ais_capital_gains": 0,
            "form26as_total_tds": 155000,
        },
    }


class Tier3SchemaAndUxAlignmentTests(unittest.TestCase):
    """Tier 3: Live response contract validation (AU/IN/US) & static UX rubric checks."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tax_ts_text = (SRC_DIR / "types" / "tax.ts").read_text(encoding="utf-8")
        cls.ts_aliases = parse_ts_type_aliases(cls.tax_ts_text)
        cls.ts_interfaces = parse_ts_interfaces(cls.tax_ts_text)

    def test_tier3_live_calculate_response_contract_au_in_us(self) -> None:
        scenarios = [
            ("IN", "individual"),
            ("IN", "presumptive_44ada"),
            ("US", "individual"),
            ("US", "s_corp"),
            ("AU", "individual"),
            ("AU", "sole_trader"),
        ]
        for cc, ent in scenarios:
            payload = _sample_tax_payload(cc, ent)
            resp = client.post("/api/calculate", json=payload)
            self.assertEqual(
                resp.status_code,
                200,
                f"ORIGINAL_REQUEST.md R1/R3/R4/AC2: POST /api/calculate failed for country={cc}, "
                f"entity={ent}: HTTP {resp.status_code} {resp.text}",
            )
            body = resp.json()
            self.assertEqual(
                str(body.get("country") or "").upper(),
                cc,
                f"POST /api/calculate for {cc}/{ent} returned wrong country {body.get('country')!r}",
            )
            _assert_response_matches_interface(
                self,
                body,
                "CalculateResponse",
                self.ts_interfaces,
                self.ts_aliases,
                f"POST /api/calculate ({cc}/{ent})",
            )
            for reg_key in ("new_regime", "old_regime"):
                reg = body.get(reg_key)
                self.assertIsInstance(reg, dict, f"{cc}/{ent} {reg_key} must be an object")
                for idx, slab in enumerate(reg.get("slab_breakdown") or []):
                    _assert_response_matches_interface(
                        self,
                        slab,
                        "SlabItem",
                        self.ts_interfaces,
                        self.ts_aliases,
                        f"POST /api/calculate ({cc}/{ent}).{reg_key}.slab_breakdown[{idx}]",
                    )
            for idx, exp in enumerate(body.get("line_item_explanations") or []):
                _assert_response_matches_interface(
                    self,
                    exp,
                    "LineItemExplanation",
                    self.ts_interfaces,
                    self.ts_aliases,
                    f"POST /api/calculate ({cc}/{ent}).line_item_explanations[{idx}]",
                )

    def test_tier3_live_optimize_response_contract_au_in_us(self) -> None:
        for cc, ent in [("IN", "individual"), ("US", "individual"), ("AU", "individual"), ("AU", "sole_trader")]:
            payload = _sample_tax_payload(cc, ent)
            payload["what_if"] = {"extra_80c": 25000, "extra_80d": 10000}
            resp = client.post("/api/optimize", json=payload)
            self.assertEqual(
                resp.status_code,
                200,
                f"ORIGINAL_REQUEST.md R1/R3/AC2: POST /api/optimize failed for {cc}/{ent}: "
                f"HTTP {resp.status_code} {resp.text}",
            )
            body = resp.json()
            _assert_response_matches_interface(
                self,
                body,
                "OptimizeResponse",
                self.ts_interfaces,
                self.ts_aliases,
                f"POST /api/optimize ({cc}/{ent})",
            )
            recs = body.get("recommendations") or []
            self.assertGreaterEqual(
                len(recs),
                1,
                f"ORIGINAL_REQUEST.md R1/R3/AC3: POST /api/optimize ({cc}/{ent}) must return >= 1 recommendation",
            )
            for idx, rec in enumerate(recs):
                _assert_response_matches_interface(
                    self,
                    rec,
                    "OptimizeRecommendation",
                    self.ts_interfaces,
                    self.ts_aliases,
                    f"POST /api/optimize ({cc}/{ent}).recommendations[{idx}]",
                )

    def test_tier3_live_audit_response_contract_au_in_us(self) -> None:
        for cc in ("IN", "US", "AU"):
            resp = client.post("/api/audit", json=_sample_audit_payload(cc))
            self.assertEqual(
                resp.status_code,
                200,
                f"ORIGINAL_REQUEST.md R1/R3/AC2: POST /api/audit failed for country={cc}: "
                f"HTTP {resp.status_code} {resp.text}",
            )
            body = resp.json()
            _assert_response_matches_interface(
                self,
                body,
                "AuditResponse",
                self.ts_interfaces,
                self.ts_aliases,
                f"POST /api/audit ({cc})",
            )
            for idx, disc in enumerate(body.get("discrepancies") or []):
                _assert_response_matches_interface(
                    self,
                    disc,
                    "AuditDiscrepancy",
                    self.ts_interfaces,
                    self.ts_aliases,
                    f"POST /api/audit ({cc}).discrepancies[{idx}]",
                )
            for idx, row in enumerate(body.get("reconciliation_matrix") or []):
                _assert_response_matches_interface(
                    self,
                    row,
                    "ReconciliationRow",
                    self.ts_interfaces,
                    self.ts_aliases,
                    f"POST /api/audit ({cc}).reconciliation_matrix[{idx}]",
                )

    def test_tier3_live_meta_residency_notices_copilot_contracts(self) -> None:
        # 1. Personas
        r_pers = client.get("/api/personas")
        self.assertEqual(r_pers.status_code, 200)
        personas = r_pers.json().get("personas") or []
        self.assertGreaterEqual(len(personas), 1)
        persona_countries = {str(p.get("country") or "").upper() for p in personas if isinstance(p, dict)}
        self.assertTrue(
            {"AU", "IN", "US"}.issubset(persona_countries),
            f"ORIGINAL_REQUEST.md R1/R3/R4: GET /api/personas must include AU, IN, US worked examples, "
            f"got countries {sorted(persona_countries)}",
        )
        for idx, p in enumerate(personas):
            _assert_response_matches_interface(
                self, p, "DemoPersona", self.ts_interfaces, self.ts_aliases, f"GET /api/personas[{idx}]"
            )

        # 2. Portal guides
        r_guides = client.get("/api/portal-guides")
        self.assertEqual(r_guides.status_code, 200)
        guides = r_guides.json().get("guides") or []
        self.assertGreaterEqual(len(guides), 1)
        for idx, g in enumerate(guides):
            _assert_response_matches_interface(
                self, g, "PortalGuide", self.ts_interfaces, self.ts_aliases, f"GET /api/portal-guides[{idx}]"
            )

        # 3. Notices decode
        r_not = client.post(
            "/api/notices/decode",
            json={"notice_text": "INTIMATION U/S 143(1) mismatch Rs 14820", "section_hint": "143(1)"},
        )
        self.assertEqual(r_not.status_code, 200)
        _assert_response_matches_interface(
            self, r_not.json(), "NoticeDecodeResponse", self.ts_interfaces, self.ts_aliases, "POST /api/notices/decode"
        )

        # 4. Assistant ask (offline corpus mode)
        for cc, ay, q in [
            ("IN", "2026-27", "Explain Section 87A rebate"),
            ("US", "2025", "Explain Form 1040 QBI deduction"),
            ("AU", "2025-26", "Explain Australian Stage 3 tax brackets and Medicare levy"),
        ]:
            r_ask = client.post(
                "/api/assistant/ask",
                json={"question": q, "assessment_year": ay, "country": cc, "include_live_web": False},
            )
            self.assertEqual(r_ask.status_code, 200)
            _assert_response_matches_interface(
                self,
                r_ask.json(),
                "AssistantAskResponse",
                self.ts_interfaces,
                self.ts_aliases,
                f"POST /api/assistant/ask ({cc})",
            )

        # 5. Live tax-law updates
        r_upd = client.get("/api/tax-laws/live-updates")
        self.assertEqual(r_upd.status_code, 200)
        updates = r_upd.json().get("updates") or []
        self.assertGreaterEqual(len(updates), 1)
        for idx, u in enumerate(updates):
            _assert_response_matches_interface(
                self, u, "TaxLawUpdate", self.ts_interfaces, self.ts_aliases, f"GET /api/tax-laws/live-updates[{idx}]"
            )

        # 6. Residency check across IN, AU, US
        for cc, ay in [("IN", "2026-27"), ("AU", "2025-26"), ("US", "2025")]:
            r_res = client.post(
                "/api/residency/check",
                json={
                    "country": cc,
                    "assessment_year": ay,
                    "days_in_india_current_fy": 200,
                    "days_in_australia_current_fy": 200,
                    "days_in_us_current_year": 200,
                },
            )
            self.assertEqual(r_res.status_code, 200)
            body = r_res.json()
            self.assertEqual(
                str(body.get("country") or "").upper(),
                cc,
                f"ORIGINAL_REQUEST.md R1/R3: POST /api/residency/check for country={cc} "
                f"returned country={body.get('country')!r}",
            )
            _assert_response_matches_interface(
                self,
                body,
                "ResidencyCheckResponse",
                self.ts_interfaces,
                self.ts_aliases,
                f"POST /api/residency/check ({cc})",
            )

    def test_tier3_ux_rubric_one_click_country_tabs(self) -> None:
        """UX Rubric (1): AU, IN, and US tabs are each reachable in one click."""
        top_nav = strip_ts_comments_and_strings(
            (SRC_DIR / "components" / "TopNavBar.tsx").read_text(encoding="utf-8"),
            is_tsx=True,
            keep_strings=True,
        )
        app_tsx = strip_ts_comments_and_strings(
            (SRC_DIR / "App.tsx").read_text(encoding="utf-8"),
            is_tsx=True,
            keep_strings=True,
        )

        # TopNavBar.tsx: verify `'AU'`, `'IN'`, `'US'` appear and `onChangeCountry(` is wired
        # inside `<button onClick={...}>` handlers (supports literal buttons AND `.map()` loops).
        button_tags = _extract_jsx_opening_tags(top_nav, "button")
        literal_countries: Set[str] = set()
        has_dynamic_country_button = False
        for tag in button_tags:
            on_click_m = re.search(r"\bonClick\s*=\s*\{", tag)
            if not on_click_m:
                continue
            handler_body, _ = _extract_brace_block(tag, on_click_m.end() - 1)
            for call_m in re.finditer(r"\bonChangeCountry\s*\(", handler_body):
                arg_raw, _ = _extract_balanced_pair(handler_body, call_m.end() - 1, "(", ")")
                arg = arg_raw.strip()
                lit_m = re.fullmatch(r"""['"]([A-Za-z]+)['"]""", arg)
                if lit_m:
                    literal_countries.add(lit_m.group(1))
                elif arg:
                    has_dynamic_country_button = True

        self.assertTrue(
            has_dynamic_country_button or bool(literal_countries),
            "ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #1): TopNavBar.tsx must wire `onChangeCountry(...)` "
            "inside `<button onClick={...}>` handlers",
        )
        if has_dynamic_country_button:
            for cc in ("AU", "IN", "US"):
                self.assertIsNotNone(
                    re.search(rf"""['"]{cc}['"]""", top_nav),
                    f"ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #1): TopNavBar.tsx missing country '{cc}' in switcher",
                )
        else:
            for cc in ("AU", "IN", "US"):
                self.assertIn(
                    cc,
                    literal_countries,
                    f"ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #1): TopNavBar.tsx missing 1-click button for country '{cc}'",
                )

        # App.tsx: verify `handleChangeCountry` handles AU, IN, US via branches OR lookup map/helper
        fn_body = ""
        fn_m = re.search(r"\b(?:const|let|function)\s+handleChangeCountry\b", app_tsx)
        if fn_m:
            paren_idx = app_tsx.find("(", fn_m.end())
            if paren_idx >= 0:
                _, close_p = _extract_balanced_pair(app_tsx, paren_idx, "(", ")")
                rest_idx = close_p + 1
                arrow_m = re.search(r"=>", app_tsx[rest_idx : rest_idx + 120])
                if arrow_m and "{" not in app_tsx[rest_idx : rest_idx + arrow_m.start()]:
                    rest_idx += arrow_m.end()
                brace_idx = app_tsx.find("{", rest_idx)
                if brace_idx >= 0:
                    fn_body, _ = _extract_brace_block(app_tsx, brace_idx)

        self.assertTrue(
            bool(fn_body.strip()),
            "ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #1): App.tsx must define `handleChangeCountry`",
        )
        uses_lookup_or_helper = bool(
            re.search(r"\b[A-Za-z_][A-Za-z0-9_]*\s*\[\s*(?:country|cc|code)\s*\]", fn_body)
            or re.search(r"\bcreateDefaultTaxPayload\s*\(\s*(?:country|cc|code)\b", fn_body)
            or re.search(r"\.country\s*===\s*(?:country|cc|code)\b", fn_body)
        )
        if uses_lookup_or_helper:
            fallbacks_ts = strip_ts_comments_and_strings(
                (SRC_DIR / "lib" / "fallbacks.ts").read_text(encoding="utf-8"),
                is_tsx=False,
                keep_strings=True,
            )
            lookup_ctx = f"{app_tsx}\n{fallbacks_ts}"
            for cc in ("AU", "IN", "US"):
                self.assertIsNotNone(
                    re.search(rf"""['"]{cc}['"]|\b{cc}\s*:""", lookup_ctx),
                    f"ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #1): App.tsx handleChangeCountry lookup must cover '{cc}'",
                )
        else:
            has_au = bool(re.search(r"""['"]AU['"]|\bAU\s*:""", fn_body))
            has_us = bool(re.search(r"""['"]US['"]|\bUS\s*:""", fn_body))
            has_in = bool(
                re.search(r"""['"]IN['"]|\bIN\s*:""", fn_body)
                or (has_au and has_us and re.search(r"\b(?:else|default)\b", fn_body))
            )
            for cc, ok in (("AU", has_au), ("IN", has_in), ("US", has_us)):
                self.assertTrue(
                    ok,
                    f"ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #1): App.tsx handleChangeCountry must handle '{cc}'",
                )

    def test_tier3_ux_rubric_plain_labels_audit_citations_and_suggestions(self) -> None:
        """UX Rubric (2)-(4): plain-language guidance, audit citations/figures, quantified suggestions."""
        wizard = strip_ts_comments_and_strings(
            (SRC_DIR / "components" / "GuidedWizard.tsx").read_text(encoding="utf-8"),
            is_tsx=True,
            keep_strings=True,
        )
        auditor = strip_ts_comments_and_strings(
            (SRC_DIR / "components" / "PastTaxAuditor.tsx").read_text(encoding="utf-8"),
            is_tsx=True,
            keep_strings=True,
        )
        optimizer = strip_ts_comments_and_strings(
            (SRC_DIR / "components" / "TaxOptimizerStudio.tsx").read_text(encoding="utf-8"),
            is_tsx=True,
            keep_strings=True,
        )
        app_tsx = strip_ts_comments_and_strings(
            (SRC_DIR / "App.tsx").read_text(encoding="utf-8"),
            is_tsx=True,
            keep_strings=True,
        )

        # Rubric #2: Plain-language labels/guidance & no unconditional India-only Aadhaar/eportal leak
        self.assertIn("CurrencyInput", wizard)
        self.assertIn("Eli5Tooltip", wizard)
        self.assertIn("eli5=", wizard)
        self.assertIn("hint=", wizard)
        self.assertIsNotNone(
            re.search(r"['\"]AU['\"]", wizard),
            "ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #2): GuidedWizard.tsx must provide AU-specific labels/guidance",
        )
        # Ensure India-only Aadhaar checklist isn't shown unconditionally when country is AU or US
        aadhaar_idx = wizard.find("Aadhaar OTP e-Verification")
        if aadhaar_idx != -1:
            preceding = wizard[max(0, aadhaar_idx - 1200) : aadhaar_idx]
            self.assertIsNotNone(
                re.search(r"payload\.country\s*===\s*['\"]IN['\"]", preceding),
                "ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #2): GuidedWizard.tsx renders India-only "
                "'Aadhaar OTP e-Verification' checklist unconditionally on AU/US tabs",
            )

        # App.tsx should pass country (or payload carrying country) using balanced JSX tag parsing
        for comp in ("PastTaxAuditor", "PortalConcierge", "NoticeDecoder"):
            tags = _extract_jsx_opening_tags(app_tsx, comp)
            self.assertTrue(
                any(re.search(r"\bcountry\s*=", t) for t in tags),
                f"ORIGINAL_REQUEST.md R2/R3/AC2: App.tsx must pass `country` prop to `<{comp} />`",
            )
        for comp in ("GuidedWizard", "TaxOptimizerStudio"):
            tags = _extract_jsx_opening_tags(app_tsx, comp)
            self.assertTrue(
                any(re.search(r"\b(?:country|payload)\s*=", t) for t in tags),
                f"ORIGINAL_REQUEST.md R2/R3/AC2: App.tsx must pass `country` or `payload` prop to `<{comp} />`",
            )

        # Rubric #3: Audit findings cite specific input figures & statutory rules
        self.assertIn("reconciliation_matrix", auditor)
        self.assertIn("recommended_section", auditor)
        self.assertTrue(
            all(tok in auditor for tok in ("filed_amount", "difference"))
            and ("ais_or_26as_amount" in auditor or "actual_amount" in auditor),
            "ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #3): PastTaxAuditor.tsx discrepancy cards must render "
            "concrete comparison figures (`filed_amount`, `ais_or_26as_amount`/`actual_amount`, `difference`)",
        )
        self.assertTrue(
            "section" in auditor.lower() and "recommended_section" in auditor,
            "ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #3): PastTaxAuditor.tsx must display statutory rule citations",
        )

        # Rubric #4: Suggestions present quantified impact & eligibility conditions
        self.assertIn("annual_tax_saved", optimizer)
        self.assertIn("rec.section", optimizer)
        self.assertIn("rec.regime_applicable", optimizer)
        self.assertIn(
            "additional_investment_needed",
            optimizer,
            "ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #4): TaxOptimizerStudio.tsx must display quantified "
            "investment/action amount (`additional_investment_needed`) alongside `annual_tax_saved`",
        )
        has_eligibility_ui = (
            "eligibility" in optimizer.lower()
            or "condition" in optimizer.lower()
            or "regime_applicable" in optimizer
        )
        self.assertTrue(
            has_eligibility_ui,
            "ORIGINAL_REQUEST.md R2/AC2 (UX Rubric #4): TaxOptimizerStudio.tsx must present eligibility conditions",
        )

    def test_tier5_jxa_runtime_parity_and_ui_sync(self) -> None:
        """Tier-5 adversarial JXA runtime parity + PastTaxAuditor/GuidedWizard sync checks (Defects 5, 7, 10)."""
        dist_js = (FRONTEND_DIR / "dist" / "assets" / "index.js").read_text(encoding="utf-8")
        auditor_src = (SRC_DIR / "components" / "PastTaxAuditor.tsx").read_text(encoding="utf-8")
        wizard_src = (SRC_DIR / "components" / "GuidedWizard.tsx").read_text(encoding="utf-8")

        # Defect 7: PastTaxAuditor src & dist accept both 'match'/'matched'/'optimal'
        for blob_name, blob in (("PastTaxAuditor.tsx", auditor_src), ("dist/assets/index.js", dist_js)):
            self.assertIn("row.status === 'match' || row.status === 'matched' || row.status === 'optimal'", blob, blob_name)

        # Defect 10: GuidedWizard src & dist expose AU net_rental_income and undistributed_trust_income
        for blob_name, blob in (("GuidedWizard.tsx", wizard_src), ("dist/assets/index.js", dist_js)):
            self.assertIn("net_rental_income", blob, blob_name)
            self.assertIn("undistributed_trust_income", blob, blob_name)

        osascript = shutil.which("osascript")
        if osascript is None:
            self.skipTest("osascript not available on non-macOS host")

        mount_idx = dist_js.rindex("ReactDOM.createRoot(")
        patched_js = (
            "var window = globalThis; var self = globalThis;\n"
            "var document = { documentElement: { classList: { add: ()=>{}, remove: ()=>{} } }, getElementById: ()=>({}) };\n"
            "var localStorage = { getItem: ()=>null, setItem: ()=>{} };\n"
            "var matchMedia = ()=>({ matches: false });\n"
            "var React = { createElement: ()=>({}), Fragment: 'F', StrictMode: 'S', useState: (x)=>[x, ()=>{}], useEffect: ()=>{}, useMemo: (f)=>f(), useCallback: (f)=>f, useRef: (x)=>({current:x}) };\n"
            "var ReactDOM = { createRoot: ()=>({ render: ()=>{} }) };\n"
            + dist_js[:mount_idx]
            + "\nglobalThis.__TF__ = { createDefaultTaxPayload, fallbackCalculateTaxes, fallbackOptimizeTaxes, fallbackAuditPastReturn, fallbackResidencyCheck };\n})();\n"
        )

        def run_jxa(fn_name: str, *args: Any) -> Dict[str, Any]:
            script = patched_js + f"\nJSON.stringify(globalThis.__TF__.{fn_name}.apply(null, {json.dumps(args)}));"
            proc = subprocess.run(
                [osascript, "-l", "JavaScript", "-"],
                input=script,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"JXA error for {fn_name}: {proc.stderr}")
            return json.loads(proc.stdout.strip())

        # Defect 5 Calculate parity across AU/US/IN adversarial edge scenarios
        calc_cases = [
            ("AU non-resident franking", {"country": "AU", "financial_year": "2025-26", "taxpayer_profile": {"residential_status": "non_resident"}, "salary": {"gross_salary": 60000}, "other_income": {"franked_dividends": 7000, "franking_credits": 3000}}),
            ("AU resident franking refund", {"country": "AU", "financial_year": "2025-26", "taxpayer_profile": {"residential_status": "resident"}, "salary": {"gross_salary": 15000}, "other_income": {"franked_dividends": 7000, "franking_credits": 3000}}),
            ("AU partnership_trust s99A", {"country": "AU", "financial_year": "2025-26", "entity_type": "partnership_trust", "business_profession": {"entity_type": "partnership_trust", "abn_turnover": 120000, "operating_expenses": 40000, "undistributed_trust_income": 20000}}),
            ("AU neg gearing MLS/HELP/Div293", {"country": "AU", "financial_year": "2025-26", "taxpayer_profile": {"residential_status": "resident", "has_private_hospital_cover": False, "has_help_debt": True}, "salary": {"gross_salary": 160000}, "other_income": {"net_rental_income": -20000, "net_investment_loss": 20000}}),
            ("AU FY24-25 MLS/HELP", {"country": "AU", "financial_year": "2024-25", "taxpayer_profile": {"residential_status": "resident", "has_private_hospital_cover": False, "has_help_debt": True}, "salary": {"gross_salary": 98000}}),
            ("US OBBBA senior phaseout", {"country": "US", "tax_year": "2025", "filing_status": "single", "taxpayer_profile": {"age": 68, "filing_status": "single"}, "salary": {"gross_salary": 125000}}),
            ("US HoH CTC + LTCG", {"country": "US", "tax_year": "2025", "filing_status": "hoh", "taxpayer_profile": {"filing_status": "hoh", "qualifying_children_under_17": 2}, "salary": {"gross_salary": 85000}, "capital_gains": {"ltcg_112a_post_jul23": 30000}}),
            ("US MFS spouse itemizes", {"country": "US", "tax_year": "2025", "filing_status": "mfs", "taxpayer_profile": {"filing_status": "mfs", "spouse_itemizes": True}, "salary": {"gross_salary": 90000}, "deductions": {"us_itemized_deductions": 5000}}),
            ("US High Income NIIT + SSTB", {"country": "US", "tax_year": "2025", "filing_status": "single", "entity_type": "sole_proprietor", "business_profession": {"entity_type": "sole_proprietor", "is_sstb": True, "gross_revenue": 280000}, "other_income": {"savings_interest": 30000}}),
            ("US Partnership 707c", {"country": "US", "tax_year": "2025", "entity_type": "partnership", "business_profession": {"entity_type": "partnership", "k1_ordinary_income": 100000, "guaranteed_payments_707c": 50000}}),
        ]
        for label, payload in calc_cases:
            live = client.post("/api/calculate", json=payload).json()
            fb = run_jxa("fallbackCalculateTaxes", payload)
            self.assertAlmostEqual(
                live["selected_regime_result"]["total_tax_liability"],
                fb["selected_regime_result"]["total_tax_liability"],
                places=2,
                msg=f"Tax parity mismatch for {label}",
            )
            self.assertEqual(
                live["itr_form_recommendation"]["recommended"],
                fb["itr_form"]["recommended"],
                f"Form parity mismatch for {label}",
            )

        # IN Sec 44AD >2Cr >5% cash -> ITR-3 parity
        in_44ad = {"country": "IN", "assessment_year": "2026-27", "business_profession": {"sec_44ad_digital_turnover": 18000000, "sec_44ad_cash_turnover": 7000000}}
        self.assertEqual(client.post("/api/calculate", json=in_44ad).json()["itr_form_recommendation"]["recommended"], "ITR-3")
        self.assertEqual(run_jxa("fallbackCalculateTaxes", in_44ad)["itr_form"]["recommended"], "ITR-3")

        # Audit parity: clean AU return, AU sole trader omission, US underclaimed HSA
        au_clean = {"country": "AU", "financial_year": "2025-26", "lodged_return": {"reported_salary": 95000, "payg_withheld_claimed": 21000}, "ato_prefill_and_records": {"stp_salary": 95000, "payg_withheld": 21000}}
        self.assertEqual(run_jxa("fallbackAuditPastReturn", au_clean)["discrepancies"], [])
        self.assertEqual(client.post("/api/audit", json=au_clean).json()["discrepancies"], [])

        au_sole = {"country": "AU", "financial_year": "2025-26", "entity_type": "sole_trader", "lodged_return": {"entity_type": "sole_trader", "abn_turnover": 80000}, "ato_prefill_and_records": {"entity_type": "sole_trader", "abn_turnover": 120000}}
        self.assertAlmostEqual(
            client.post("/api/audit", json=au_sole).json()["financial_impact"]["underpaid_tax_due"],
            run_jxa("fallbackAuditPastReturn", au_sole)["financial_impact"]["underpaid_tax_due"],
            places=2,
        )

        us_hsa = {"country": "US", "tax_year": "2025", "filed_return": {"reported_w2_wages": 85000, "hsa_contribution": 1000}, "irs_transcript_and_records": {"w2_wages": 85000, "form_5498_sa_hsa": 4300}}
        self.assertAlmostEqual(
            client.post("/api/audit", json=us_hsa).json()["financial_impact"]["overpaid_refund_recoverable"],
            run_jxa("fallbackAuditPastReturn", us_hsa)["financial_impact"]["overpaid_refund_recoverable"],
            places=2,
        )

        # Optimize parity: AU company vs US age-55+ HSA catch-up
        au_co = {"country": "AU", "financial_year": "2025-26", "entity_type": "company", "company_income": {"trading_revenue": 500000, "deductible_expenses": 300000}}
        self.assertEqual(
            [r["id"] for r in client.post("/api/optimize", json=au_co).json()["recommendations"]],
            [r["id"] for r in run_jxa("fallbackOptimizeTaxes", au_co)["recommendations"]],
        )
        us_56 = {"country": "US", "tax_year": "2025", "taxpayer_profile": {"age": 56}, "salary": {"gross_salary": 120000}, "deductions": {"hsa_contribution": 4300}}
        self.assertIn("us_max_hsa", [r["id"] for r in run_jxa("fallbackOptimizeTaxes", us_56)["recommendations"]])

        # Residency parity with canonical days_in_country=45 (not defaulting to 200)
        res_au = {"country": "AU", "days_in_country": 45, "domicile_in_country": False, "resides_ordinarily": False}
        res_us = {"country": "US", "days_in_country": 45}
        self.assertEqual(client.post("/api/residency/check", json=res_au).json()["status"], "FOREIGN_RESIDENT")
        self.assertEqual(run_jxa("fallbackResidencyCheck", res_au)["status"], "FOREIGN_RESIDENT")
        self.assertEqual(client.post("/api/residency/check", json=res_us).json()["status"], "NONRESIDENT_ALIEN")
        self.assertEqual(run_jxa("fallbackResidencyCheck", res_us)["status"], "NONRESIDENT_ALIEN")

        # Gap 2: fallbackOptimizeTaxes with top-level US w2_wages, hsa_contribution, k401_contribution, ira_contribution
        opt_top = {
            "country": "US",
            "tax_year": "2025",
            "taxpayer_profile": {"age": 57},
            "w2_wages": 140000,
            "hsa_contribution": 1000,
            "k401_contribution": 23500,
            "ira_contribution": 8000,
        }
        live_opt_top = client.post("/api/optimize", json=opt_top).json()
        jxa_opt_top = run_jxa("fallbackOptimizeTaxes", opt_top)
        self.assertEqual(
            [(r["id"], r["additional_investment_needed"], r["annual_tax_saved"]) for r in jxa_opt_top["recommendations"]],
            [(r["id"], r["additional_investment_needed"], r["annual_tax_saved"]) for r in live_opt_top["recommendations"]],
        )
        self.assertAlmostEqual(jxa_opt_top["max_potential_savings"], live_opt_top["max_potential_savings"], places=2)

        # Gap 3: fallbackAuditPastReturn US TY 2026 preservation + IN mismatch net_overpaid_or_refundable & discrepancies
        us_aud_2026 = {
            "country": "US",
            "tax_year": "2026",
            "filed_return": {"reported_w2_wages": 50000},
            "irs_transcript_and_records": {"w2_wages": 50000},
        }
        live_us26 = client.post("/api/audit", json=us_aud_2026).json()
        jxa_us26 = run_jxa("fallbackAuditPastReturn", us_aud_2026)
        self.assertEqual(str(jxa_us26["assessment_year"]), "2026")
        self.assertEqual(str(live_us26["assessment_year"]), "2026")
        self.assertAlmostEqual(jxa_us26["financial_impact"]["correct_optimal_tax"], 3820.0, places=2)
        self.assertAlmostEqual(
            jxa_us26["financial_impact"]["correct_optimal_tax"],
            live_us26["financial_impact"]["correct_optimal_tax"],
            places=2,
        )

        in_mismatch = {
            "country": "IN",
            "assessment_year": "2025-26",
            "filed_itr": {
                "regime_chosen": "old",
                "reported_gross_salary": 1200000,
                "reported_other_income": 0,
                "tax_paid_claimed": 192000,
                "tax_liability_filed": 250000,
            },
            "actual_truth_or_ais": {
                "form16_gross_salary": 1200000,
                "basic_plus_da": 600000,
                "employer_nps_80ccd2_eligible": 60000,
                "eligible_80c": 150000,
                "eligible_80d_self": 25000,
                "eligible_80d_senior_parents": 50000,
                "ais_fd_interest": 42000,
                "form26as_total_tds": 196200,
            },
        }
        live_in_mm = client.post("/api/audit", json=in_mismatch).json()
        jxa_in_mm = run_jxa("fallbackAuditPastReturn", in_mismatch)
        self.assertEqual(
            jxa_in_mm["financial_impact"]["net_overpaid_or_refundable"],
            live_in_mm["financial_impact"]["net_overpaid_or_refundable"],
        )
        self.assertEqual(
            jxa_in_mm["financial_impact"]["correct_optimal_tax"],
            live_in_mm["financial_impact"]["correct_optimal_tax"],
        )
        self.assertEqual(
            [d["id"] for d in jxa_in_mm["discrepancies"]],
            [d["id"] for d in live_in_mm["discrepancies"]],
        )

        # Gap 4: fallbackResidencyCheck US fractional SPT (150, 98, 2) and 200d with closer_connection_exception=True
        for res_payload, exp_status in (
            ({"country": "US", "days_in_country": 150, "days_prev_year_1": 98, "days_prev_year_2": 2}, "RESIDENT_ALIEN"),
            ({"country": "US", "days_in_country": 200, "closer_connection_exception": True}, "RESIDENT_ALIEN"),
            (
                {"country": "US", "days_in_country": 150, "days_prev_year_1": 98, "days_prev_year_2": 2, "closer_connection_exception": True},
                "NONRESIDENT_ALIEN",
            ),
        ):
            self.assertEqual(client.post("/api/residency/check", json=res_payload).json()["status"], exp_status)
            self.assertEqual(run_jxa("fallbackResidencyCheck", res_payload)["status"], exp_status)

        # Tier-5 Iter 3 Gaps A & D: Live TestClient vs JXA parity for profile-forwarded audits & IN ais_stcg_111a
        iter3_audit_cases = [
            (
                "US TY 2026 age=56 HSA catch-up",
                {
                    "country": "US",
                    "tax_year": "2026",
                    "taxpayer_profile": {"age": 56},
                    "filed_return": {"reported_w2_wages": 85000, "hsa_contribution": 1000, "tax_paid_withheld": 11000},
                    "irs_transcript_and_records": {"w2_wages": 95000, "hsa_contribution": 5400, "federal_withheld": 13000},
                },
                10882.0,
                768.0,
                0.0,
            ),
            (
                "US TY 2026 age=67 OBBBA senior",
                {
                    "country": "US",
                    "tax_year": "2026",
                    "taxpayer_profile": {"age": 67, "filing_status": "single"},
                    "filed_return": {"reported_w2_wages": 70000},
                    "irs_transcript_and_records": {"w2_wages": 70000},
                },
                5254.0,
                0.0,
                0.0,
            ),
            (
                "US TY 2026 qualifying_children_under_17=2 CTC",
                {
                    "country": "US",
                    "tax_year": "2026",
                    "taxpayer_profile": {"age": 35, "filing_status": "single", "qualifying_children_under_17": 2},
                    "filed_return": {"reported_w2_wages": 70000},
                    "irs_transcript_and_records": {"w2_wages": 70000},
                },
                2170.0,
                0.0,
                0.0,
            ),
            (
                "AU FY 2025-26 age=68 sapto_eligible=True",
                {
                    "country": "AU",
                    "financial_year": "2025-26",
                    "taxpayer_profile": {"age": 68, "sapto_eligible": True},
                    "lodged_return": {"reported_salary": 35000},
                    "ato_prefill_and_records": {"stp_salary": 35000},
                },
                0.0,
                0.0,
                0.0,
            ),
            (
                "IN AY 2027-28 ais_stcg_111a + ais_ltcg_112a",
                {
                    "country": "IN",
                    "assessment_year": "2027-28",
                    "filed_itr": {"regime_chosen": "new", "reported_gross_salary": 1400000, "reported_capital_gains": 0, "tax_paid_claimed": 80000},
                    "actual_truth_or_ais": {"form16_gross_salary": 1400000, "ais_stcg_111a": 200000, "ais_ltcg_112a": 300000, "form26as_total_tds": 80000},
                },
                146250.0,
                0.0,
                64350.0,
            ),
        ]
        for label, payload, exp_opt, exp_over, exp_under in iter3_audit_cases:
            live_aud = client.post("/api/audit", json=payload).json()
            jxa_aud = run_jxa("fallbackAuditPastReturn", payload)
            for src_name, res_obj in (("live", live_aud), ("jxa", jxa_aud)):
                fi = res_obj["financial_impact"]
                self.assertAlmostEqual(fi["correct_optimal_tax"], exp_opt, places=2, msg=f"{label} {src_name} optimal")
                self.assertAlmostEqual(fi["net_overpaid_or_refundable"], exp_over, places=2, msg=f"{label} {src_name} overpaid")
                self.assertAlmostEqual(fi["additional_tax_due"], exp_under, places=2, msg=f"{label} {src_name} underpaid")

        # Gap B: Live TestClient US C-Corp net-loss meals_deducted_100pct=True -> underpaid_tax_due == 0.0
        cc_loss_resp = client.post(
            "/api/audit",
            json={
                "country": "US",
                "tax_year": "2026",
                "entity_type": "c_corp",
                "filed_return": {"gross_revenue": 40000, "operating_expenses": 180000, "meals_expense": 10000, "meals_deducted_100pct": True},
                "irs_transcript_and_records": {"gross_revenue": 40000, "operating_expenses": 180000},
            },
        ).json()
        self.assertEqual(cc_loss_resp["financial_impact"]["underpaid_tax_due"], 0.0)

        # Tier-5 Iter4 Gap 1 & Gap 2: JXA vs live parity across all 5 US/IN business scenarios + C-Corp meals 100%
        business_audit_cases = [
            (
                "US_CCORP_OMIT_REV",
                {
                    "country": "US",
                    "tax_year": "2026",
                    "entity_type": "c_corp",
                    "filed_return": {
                        "entity_type": "c_corp",
                        "gross_revenue": 300000,
                        "operating_expenses": 100000,
                        "meals_expense": 10000,
                        "meals_deducted_100pct": False,
                        "tax_liability_filed": 40950,
                    },
                    "irs_transcript_and_records": {
                        "gross_revenue": 380000,
                        "operating_expenses": 80000,
                    },
                },
            ),
            (
                "US_CCORP_MEALS_100PCT",
                {
                    "country": "US",
                    "tax_year": "2026",
                    "entity_type": "c_corp",
                    "filed_return": {
                        "entity_type": "c_corp",
                        "gross_revenue": 200000,
                        "operating_expenses": 100000,
                        "meals_expense": 10000,
                        "meals_deducted_100pct": True,
                        "tax_liability_filed": 18900,
                    },
                    "irs_transcript_and_records": {
                        "gross_revenue": 200000,
                        "operating_expenses": 100000,
                    },
                },
            ),
            (
                "US_SCORP_ZERO_W2",
                {
                    "country": "US",
                    "tax_year": "2026",
                    "entity_type": "s_corp",
                    "filed_return": {
                        "entity_type": "s_corp",
                        "filing_status": "single",
                        "w2_wages": 0,
                        "officer_w2_salary": 0,
                        "k1_ordinary_income": 180000,
                        "regular_business_profit": 180000,
                    },
                    "irs_transcript_and_records": {
                        "w2_wages": 0,
                        "officer_w2_salary": 0,
                        "k1_ordinary_income": 200000,
                        "regular_business_profit": 200000,
                    },
                },
            ),
            (
                "US_PARTNERSHIP_OMIT_K1",
                {
                    "country": "US",
                    "tax_year": "2026",
                    "entity_type": "partnership",
                    "filed_return": {
                        "entity_type": "partnership",
                        "filing_status": "single",
                        "k1_ordinary_income": 80000,
                        "guaranteed_payments_707c": 20000,
                    },
                    "irs_transcript_and_records": {
                        "k1_ordinary_income": 120000,
                        "guaranteed_payments_707c": 50000,
                    },
                },
            ),
            (
                "IN_FIRM_AUDIT",
                {
                    "country": "IN",
                    "assessment_year": "2027-28",
                    "entity_type": "partnership_firm",
                    "filed_itr": {
                        "entity_type": "partnership_firm",
                        "reported_business_income": 1200000,
                        "partner_remuneration": 600000,
                        "partner_interest": 100000,
                        "msme_overdue_43bh": 0,
                        "tax_paid_claimed": 300000,
                    },
                    "actual_truth_or_ais": {
                        "regular_business_profit": 1500000,
                        "turnover": 15000000,
                        "form_3cd_filed": False,
                        "partner_remuneration": 600000,
                        "partner_interest": 100000,
                        "msme_overdue_43bh": 200000,
                        "form26as_total_tds": 300000,
                        "tds_194t_deducted": False,
                    },
                },
            ),
            (
                "IN_COMPANY_AUDIT",
                {
                    "country": "IN",
                    "assessment_year": "2027-28",
                    "entity_type": "domestic_company",
                    "filed_itr": {
                        "entity_type": "domestic_company",
                        "corporate_regime": "115baa",
                        "reported_business_income": 4000000,
                        "msme_overdue_43bh": 0,
                        "tax_paid_claimed": 800000,
                    },
                    "actual_truth_or_ais": {
                        "regular_business_profit": 4500000,
                        "msme_overdue_43bh": 300000,
                        "form_10ic_filed": False,
                        "form26as_total_tds": 800000,
                    },
                },
            ),
            (
                "IN_SOLE_PROP_ITR4_PRESUMPTIVE",
                {
                    "country": "IN",
                    "assessment_year": "2026-27",
                    "entity_type": "sole_proprietor_presumptive",
                    "filed_itr": {
                        "entity_type": "sole_proprietor_presumptive",
                        "itr_form_filed": "ITR-4",
                        "regime_chosen": "old",
                        "reported_business_income": 1000000,
                        "business_profession": {"sec_44ada_gross_receipts": 2000000},
                    },
                    "actual_truth_or_ais": {
                        "entity_type": "sole_proprietor_presumptive",
                        "ais_194j_receipts": 3000000,
                    },
                },
            ),
            (
                "IN_SOLE_PROP_NO_BP",
                {
                    "country": "IN",
                    "assessment_year": "2026-27",
                    "entity_type": "sole_proprietor_presumptive",
                    "filed_itr": {
                        "entity_type": "sole_proprietor_presumptive",
                        "itr_form_filed": "ITR-4",
                        "regime_chosen": "old",
                        "reported_business_income": 1000000,
                    },
                    "actual_truth_or_ais": {
                        "entity_type": "sole_proprietor_presumptive",
                        "ais_194j_receipts": 3000000,
                    },
                },
            ),
            (
                "IN_AIS_CG_DICT",
                {
                    "country": "IN",
                    "assessment_year": "2026-27",
                    "filed_itr": {
                        "regime_chosen": "new",
                        "reported_gross_salary": 1200000,
                    },
                    "actual_truth_or_ais": {
                        "form16_gross_salary": 1200000,
                        "ais_capital_gains": {"stcg_111a": 200000, "ltcg_112a": 300000},
                    },
                },
            ),
            (
                "US_SALT_CAP_EXCEEDED",
                {
                    "country": "US",
                    "tax_year": "2026",
                    "filing_status": "single",
                    "filed_return": {
                        "reported_w2_wages": 250000,
                        "salt_paid": 60000,
                        "itemized_deductions": 65000,
                    },
                    "irs_transcript_and_records": {
                        "w2_wages": 250000,
                    },
                },
            ),
        ]
        for label, payload in business_audit_cases:
            live_aud = client.post("/api/audit", json=payload).json()
            jxa_aud = run_jxa("fallbackAuditPastReturn", payload)
            live_fi = live_aud["financial_impact"]
            jxa_fi = jxa_aud["financial_impact"]
            fi_keys = ["tax_as_filed", "correct_optimal_tax", "additional_tax_due", "net_overpaid_or_refundable"]
            if payload["country"] == "US":
                fi_keys.append("underpaid_tax_due")
            for key in fi_keys:
                self.assertAlmostEqual(
                    jxa_fi[key],
                    live_fi[key],
                    places=2,
                    msg=f"{label} financial_impact.{key}: jxa={jxa_fi[key]} live={live_fi[key]}",
                )
            live_ids = {d["id"] for d in live_aud["discrepancies"]}
            jxa_ids = {d["id"] for d in jxa_aud["discrepancies"]}
            self.assertEqual(jxa_ids, live_ids, f"{label} discrepancy IDs mismatch: jxa={jxa_ids} live={live_ids}")
            if label == "US_CCORP_MEALS_100PCT":
                self.assertAlmostEqual(live_fi["underpaid_tax_due"], 1050.0, places=2)
                self.assertIn("us_ccorp_meals_274n_overclaim", live_ids)
                self.assertNotIn("us_ccorp_1120_tax_shortfall", live_ids)
            elif label in ("IN_SOLE_PROP_ITR4_PRESUMPTIVE", "IN_SOLE_PROP_NO_BP"):
                self.assertAlmostEqual(jxa_fi["tax_as_filed"], 117000.0, places=2)
                self.assertAlmostEqual(jxa_fi["correct_optimal_tax"], 109200.0, places=2)
                self.assertAlmostEqual(jxa_fi["net_overpaid_or_refundable"], 7800.0, places=2)
            elif label == "IN_AIS_CG_DICT":
                self.assertAlmostEqual(jxa_fi["correct_optimal_tax"], 64350.0, places=2)
                self.assertAlmostEqual(jxa_fi["additional_tax_due"], 64350.0, places=2)
                self.assertEqual(jxa_ids, {"omitted_ais_capital_gains"})
            elif label == "US_SALT_CAP_EXCEEDED":
                self.assertAlmostEqual(jxa_fi["tax_as_filed"], 37448.0, places=2)
                self.assertAlmostEqual(jxa_fi["correct_optimal_tax"], 42378.0, places=2)
                self.assertAlmostEqual(jxa_fi["underpaid_tax_due"], 4930.0, places=2)
                self.assertEqual(jxa_ids, {"us_salt_cap_exceeded"})

        # Tier-5 Iter5 Gap 1 & Gap 3 Calculate parity: createDefaultTaxPayload('IN') zero-default shadowing + US non-SALT itemized balance
        in_def = run_jxa("createDefaultTaxPayload", "IN", "2026-27")
        in_def_reg = json.loads(json.dumps(in_def))
        in_def_reg["entity_type"] = "sole_proprietor_presumptive"
        in_def_reg["taxpayer_profile"]["entity_type"] = "sole_proprietor_presumptive"
        in_def_reg["business_profession"]["entity_type"] = "sole_proprietor_presumptive"
        in_def_reg["business_profession"]["regular_business_profit"] = 1500000
        live_def_reg = client.post("/api/calculate", json=in_def_reg).json()
        jxa_def_reg = run_jxa("fallbackCalculateTaxes", in_def_reg)
        self.assertAlmostEqual(jxa_def_reg["new_regime"]["total_tax_liability"], 109200.0, places=2)
        self.assertAlmostEqual(jxa_def_reg["old_regime"]["total_tax_liability"], 273000.0, places=2)
        self.assertAlmostEqual(jxa_def_reg["new_regime"]["total_tax_liability"], live_def_reg["new_regime"]["total_tax_liability"], places=2)
        self.assertAlmostEqual(jxa_def_reg["old_regime"]["total_tax_liability"], live_def_reg["old_regime"]["total_tax_liability"], places=2)

        in_def_cg = json.loads(json.dumps(in_def))
        in_def_cg["salary"]["gross_salary"] = 1200000
        in_def_cg["capital_gains"]["stcg_111a"] = 200000
        in_def_cg["capital_gains"]["ltcg_112a"] = 300000
        live_def_cg = client.post("/api/calculate", json=in_def_cg).json()
        jxa_def_cg = run_jxa("fallbackCalculateTaxes", in_def_cg)
        self.assertAlmostEqual(jxa_def_cg["new_regime"]["total_tax_liability"], 64350.0, places=2)
        self.assertAlmostEqual(jxa_def_cg["old_regime"]["total_tax_liability"], 228150.0, places=2)
        self.assertAlmostEqual(jxa_def_cg["new_regime"]["total_tax_liability"], live_def_cg["new_regime"]["total_tax_liability"], places=2)
        self.assertAlmostEqual(jxa_def_cg["old_regime"]["total_tax_liability"], live_def_cg["old_regime"]["total_tax_liability"], places=2)

        in_def_sal = json.loads(json.dumps(in_def))
        in_def_sal["salary"]["gross_salary"] = 1800000
        in_def_sal["salary"]["basic_salary"] = 900000
        in_def_sal["salary"]["hra_received"] = 360000
        in_def_sal["salary"]["rent_paid"] = 360000
        in_def_sal["salary"]["is_metro"] = True
        live_def_sal = client.post("/api/calculate", json=in_def_sal).json()
        jxa_def_sal = run_jxa("fallbackCalculateTaxes", in_def_sal)
        self.assertAlmostEqual(jxa_def_sal["old_regime"]["total_tax_liability"], 266760.0, places=2)
        self.assertAlmostEqual(jxa_def_sal["old_regime"]["total_tax_liability"], live_def_sal["old_regime"]["total_tax_liability"], places=2)

        us_salt_calc = {
            "country": "US",
            "tax_year": "2026",
            "filing_status": "single",
            "salary": {"gross_salary": 250000},
            "deductions": {"salt_paid": 60000, "us_itemized_deductions": 65000},
        }
        live_us_salt_calc = client.post("/api/calculate", json=us_salt_calc).json()
        jxa_us_salt_calc = run_jxa("fallbackCalculateTaxes", us_salt_calc)
        self.assertAlmostEqual(jxa_us_salt_calc["old_regime"]["chapter_via_deductions"], 45400.0, places=2)
        self.assertAlmostEqual(jxa_us_salt_calc["selected_regime_result"]["total_tax_liability"], 42378.0, places=2)
        self.assertAlmostEqual(
            jxa_us_salt_calc["selected_regime_result"]["total_tax_liability"],
            live_us_salt_calc["selected_regime_result"]["total_tax_liability"],
            places=2,
        )

        # Tier-5 Iter6 parity regressions (Gaps 1-5 Live TestClient(app) == JXA dist/assets/index.js)
        us_def = run_jxa("createDefaultTaxPayload", "US", "2026")
        us_sp_payload = json.loads(json.dumps(us_def))
        us_sp_payload["entity_type"] = "sole_proprietor"
        us_sp_payload["taxpayer_profile"]["entity_type"] = "sole_proprietor"
        us_sp_payload["business_profession"]["entity_type"] = "sole_proprietor"
        us_sp_payload["business_profession"]["regular_business_profit"] = 80000
        live_us_sp = client.post("/api/calculate", json=us_sp_payload).json()
        jxa_us_sp = run_jxa("fallbackCalculateTaxes", us_sp_payload)
        self.assertAlmostEqual(live_us_sp["new_regime"]["total_tax_liability"], 16647.46, places=2)
        self.assertAlmostEqual(live_us_sp["old_regime"]["total_tax_liability"], 19100.92, places=2)
        self.assertAlmostEqual(jxa_us_sp["new_regime"]["total_tax_liability"], live_us_sp["new_regime"]["total_tax_liability"], places=2)
        self.assertAlmostEqual(jxa_us_sp["old_regime"]["total_tax_liability"], live_us_sp["old_regime"]["total_tax_liability"], places=2)

        us_wh_payload = json.loads(json.dumps(us_def))
        us_wh_payload["salary"]["gross_salary"] = 100000
        us_wh_payload["taxes_paid"]["tds_salary"] = 15000
        live_us_wh = client.post("/api/calculate", json=us_wh_payload).json()
        jxa_us_wh = run_jxa("fallbackCalculateTaxes", us_wh_payload)
        self.assertAlmostEqual(live_us_wh["selected_regime_result"]["net_tax_payable"], 0.0, places=2)
        self.assertAlmostEqual(jxa_us_wh["selected_regime_result"]["net_tax_payable"], 0.0, places=2)

        in_opt_cg = json.loads(json.dumps(in_def))
        in_opt_cg["salary"]["gross_salary"] = 1800000
        in_opt_cg["salary"]["basic_salary"] = 900000
        in_opt_cg["capital_gains"]["stcg_111a"] = 200000
        in_opt_cg["capital_gains"]["ltcg_112a"] = 100000
        in_opt_cg_wi = {"extra_80c": 150000, "unrealized_stcg_loss": 50000}
        live_opt_cg = client.post("/api/optimize", json={**in_opt_cg, "what_if": in_opt_cg_wi}).json()
        jxa_opt_cg = run_jxa("fallbackOptimizeTaxes", in_opt_cg, in_opt_cg_wi)
        self.assertAlmostEqual(live_opt_cg["what_if_result"]["delta_saved"], 10400.0, places=2)
        self.assertAlmostEqual(jxa_opt_cg["what_if_result"]["delta_saved"], 10400.0, places=2)

        in_opt_hra = json.loads(json.dumps(in_def))
        in_opt_hra["salary"]["gross_salary"] = 1800000
        in_opt_hra["salary"]["hra_received"] = 360000
        in_opt_hra["salary"]["rent_paid"] = 200000
        in_opt_hra["salary"]["is_metro"] = True
        in_opt_hra_wi = {"extra_hra_rent_paid": 160000, "extra_80c": 150000}
        live_opt_hra = client.post("/api/optimize", json={**in_opt_hra, "what_if": in_opt_hra_wi}).json()
        jxa_opt_hra = run_jxa("fallbackOptimizeTaxes", in_opt_hra, in_opt_hra_wi)
        self.assertAlmostEqual(live_opt_hra["what_if_result"]["scenario_tax_old"], 219960.0, places=2)
        self.assertAlmostEqual(jxa_opt_hra["what_if_result"]["scenario_tax_old"], 219960.0, places=2)

        iter6_audit_cases = [
            (
                "IN_AIS_CG_DICT_POST_JUL23_KEYS",
                {
                    "country": "IN",
                    "assessment_year": "2026-27",
                    "filed_itr": {"regime_chosen": "new", "reported_gross_salary": 1200000},
                    "actual_truth_or_ais": {
                        "form16_gross_salary": 1200000,
                        "ais_capital_gains": {"stcg_111a_post_jul23": 200000, "ltcg_112a_post_jul23": 300000},
                    },
                },
                64350.0,
                {"omitted_ais_capital_gains"},
            ),
            (
                "IN_AIS_CG_EMPTY_DICT_FALLBACK",
                {
                    "country": "IN",
                    "assessment_year": "2026-27",
                    "filed_itr": {"regime_chosen": "new", "reported_gross_salary": 1200000},
                    "actual_truth_or_ais": {
                        "form16_gross_salary": 1200000,
                        "ais_capital_gains": {},
                        "ais_stcg_111a": 200000,
                        "ais_ltcg_112a": 300000,
                    },
                },
                64350.0,
                {"omitted_ais_capital_gains"},
            ),
            (
                "US_SALT_WITH_VERIFIED_ITEMIZED",
                {
                    "country": "US",
                    "tax_year": "2026",
                    "filing_status": "single",
                    "filed_return": {"reported_w2_wages": 250000, "salt_paid": 60000, "itemized_deductions": 65000},
                    "irs_transcript_and_records": {"w2_wages": 250000, "verified_itemized_deductions": 30000},
                },
                47306.0,
                {"us_salt_cap_exceeded"},
            ),
        ]
        for label, payload, exp_opt_tax, exp_ids in iter6_audit_cases:
            live_a = client.post("/api/audit", json=payload).json()
            jxa_a = run_jxa("fallbackAuditPastReturn", payload)
            self.assertAlmostEqual(live_a["financial_impact"]["correct_optimal_tax"], exp_opt_tax, places=2, msg=label)
            self.assertAlmostEqual(jxa_a["financial_impact"]["correct_optimal_tax"], live_a["financial_impact"]["correct_optimal_tax"], places=2, msg=label)
            self.assertAlmostEqual(jxa_a["financial_impact"]["additional_tax_due"], live_a["financial_impact"]["additional_tax_due"], places=2, msg=label)
            if payload["country"] == "US":
                self.assertAlmostEqual(jxa_a["financial_impact"]["underpaid_tax_due"], live_a["financial_impact"]["underpaid_tax_due"], places=2, msg=label)
            self.assertEqual({d["id"] for d in live_a["discrepancies"]}, exp_ids, msg=label)
            self.assertEqual({d["id"] for d in jxa_a["discrepancies"]}, exp_ids, msg=label)

    def test_tier1_fallbacks_no_unguarded_selected_regime_or_excess_props(self) -> None:
        """Gap C static TS 5.6 strictness: zero unguarded .selected_regime_result. accesses or undeclared properties."""
        unguarded_pattern = re.compile(r"\b[A-Za-z0-9_)\]]+\.selected_regime_result\.")
        for ts_path in iter_ts_files():
            text = strip_ts_comments_and_strings(ts_path.read_text(encoding="utf-8"), is_tsx=ts_path.suffix == ".tsx")
            self.assertIsNone(
                unguarded_pattern.search(text),
                f"Unguarded optional `.selected_regime_result.` access in {ts_path.relative_to(ROOT_DIR)}",
            )
            self.assertNotIn(
                "ltcg_other_with_indexation",
                text,
                f"Undeclared `ltcg_other_with_indexation` property in {ts_path.relative_to(ROOT_DIR)}",
            )
            self.assertIsNone(
                re.search(r"\bgross_receipts\b", text),
                f"Undeclared `gross_receipts` property in {ts_path.relative_to(ROOT_DIR)}",
            )
