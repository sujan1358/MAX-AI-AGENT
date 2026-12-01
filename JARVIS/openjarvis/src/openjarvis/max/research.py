"""4. Research Engine — codebase indexing, architecture analysis, and opportunity discovery."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.memory import MemoryEngine
from openjarvis.max.security import SecurityEngine

_CODE_EXTENSIONS = {
    ".py": "python",
    ".h": "cpp_header",
    ".hpp": "cpp_header",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cs": "csharp",
    ".uproject": "unreal_project",
    ".ini": "ini",
    ".md": "markdown",
    ".sql": "sql",
    ".toml": "toml",
    ".json": "json",
}

_CPP_SYMBOL_RE = re.compile(
    r"^(?:UCLASS|USTRUCT|UENUM|class|struct|enum|void|bool|int32|FString|TArray|UFUNCTION)?\s*"
    r"(?:class|struct|enum(?:\s+class)?)\s+([A-Za-z_][A-Za-z0-9_]*)",
    re.MULTILINE,
)
_CPP_FUNC_RE = re.compile(
    r"^\s*(?:virtual\s+)?[A-Za-z_][A-Za-z0-9_<>*&\s]+\s+([A-Za-z_][A-Za-z0-9_:]*)\s*\([^;]*\)",
    re.MULTILINE,
)
_TODO_RE = re.compile(r"\b(TODO|FIXME|XXX)\b[:\s]*(.*)", re.IGNORECASE)


def _extract_python_symbols(source: str) -> list[dict[str, Any]]:
    symbols: list[dict[str, Any]] = []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return symbols
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append(
                {
                    "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                    "name": node.name,
                    "line": node.lineno,
                }
            )
    return symbols[:100]


def _extract_cpp_symbols(source: str) -> list[dict[str, Any]]:
    symbols: list[dict[str, Any]] = []
    for match in _CPP_SYMBOL_RE.finditer(source):
        symbols.append({"kind": "type", "name": match.group(1)})
    for match in _CPP_FUNC_RE.finditer(source):
        name = match.group(1)
        if name not in {"if", "for", "while", "switch"}:
            symbols.append({"kind": "function", "name": name})
    return symbols[:100]


class ResearchEngine:
    """Indexes AI Kingdom source files, analyses architecture, and discovers work."""

    def __init__(
        self,
        config: MaxConfig,
        db: MaxDatabase,
        security: SecurityEngine,
        memory: MemoryEngine,
    ) -> None:
        self.config = config
        self.db = db
        self.security = security
        self.memory = memory
        self.root = config.project_root.resolve()

    def iter_project_files(self) -> list[Path]:
        """Walk AI Kingdom source/doc files while skipping caches and sensitive files."""
        ignored = set(self.config.ignored_dir_names)
        collected: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if d not in ignored]
            rel_dir = Path(dirpath).resolve().relative_to(self.root)
            # Skip heavy Unreal binary asset folder Content/ when indexing text code
            if rel_dir.parts[:3] == ("game", "AIKingdom", "Content"):
                dirnames[:] = []
                continue
            for fname in filenames:
                path = Path(dirpath) / fname
                if path.suffix.lower() not in _CODE_EXTENSIONS:
                    continue
                try:
                    self.security.validate_path(path, allow_protected=True)
                except Exception:
                    continue
                collected.append(path)
        return sorted(collected)

    def index_codebase(self) -> dict[str, Any]:
        """Incrementally index AI Kingdom files into max.file_index."""
        files = self.iter_project_files()
        indexed_count = 0
        unchanged_count = 0
        language_counts: dict[str, int] = {}

        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT file_path, sha256 FROM {self.db.schema}.file_index"
                )
                existing = {row["file_path"]: row["sha256"] for row in cur.fetchall()}

                seen_paths: set[str] = set()
                for path in files:
                    rel = path.relative_to(self.root).as_posix()
                    seen_paths.add(rel)
                    lang = _CODE_EXTENSIONS.get(path.suffix.lower(), "other")
                    language_counts[lang] = language_counts.get(lang, 0) + 1

                    try:
                        raw = path.read_bytes()
                    except OSError:
                        continue
                    digest = hashlib.sha256(raw).hexdigest()
                    if existing.get(rel) == digest:
                        unchanged_count += 1
                        continue

                    text = raw.decode("utf-8", errors="replace")
                    if lang == "python":
                        symbols = _extract_python_symbols(text)
                    elif lang in {"cpp", "cpp_header"}:
                        symbols = _extract_cpp_symbols(text)
                    else:
                        symbols = []

                    first_lines = [
                        ln.strip() for ln in text.splitlines()[:5] if ln.strip()
                    ]
                    summary = self.security.sanitize_text(" | ".join(first_lines)[:300])

                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.file_index
                            (file_path, language, sha256, size_bytes, symbols_json, summary, indexed_at)
                        VALUES (%s, %s, %s, %s, %s::jsonb, %s, NOW())
                        ON CONFLICT (file_path)
                        DO UPDATE SET
                            language = EXCLUDED.language,
                            sha256 = EXCLUDED.sha256,
                            size_bytes = EXCLUDED.size_bytes,
                            symbols_json = EXCLUDED.symbols_json,
                            summary = EXCLUDED.summary,
                            indexed_at = NOW()
                        """,
                        (rel, lang, digest, len(raw), json.dumps(symbols), summary),
                    )
                    indexed_count += 1

                stale = set(existing) - seen_paths
                if stale:
                    cur.execute(
                        f"DELETE FROM {self.db.schema}.file_index WHERE file_path = ANY(%s)",
                        (list(stale),),
                    )

        return {
            "total_files": len(files),
            "updated": indexed_count,
            "unchanged": unchanged_count,
            "languages": language_counts,
        }

    def search_index(self, query: str, *, limit: int = 15) -> list[dict[str, Any]]:
        """Search indexed files and extracted symbols."""
        pattern = f"%{query.strip()}%"
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT file_path, language, size_bytes, symbols_json, summary
                    FROM {self.db.schema}.file_index
                    WHERE file_path ILIKE %s
                       OR summary ILIKE %s
                       OR symbols_json::text ILIKE %s
                    ORDER BY file_path ASC
                    LIMIT %s
                    """,
                    (pattern, pattern, pattern, limit),
                )
                return [dict(r) for r in cur.fetchall()]

    def analyse_architecture(self, *, save_snapshot: bool = True) -> dict[str, Any]:
        """Analyse AI Kingdom components, missing features, and structural findings."""
        index_stats = self.index_codebase()
        findings: list[dict[str, str]] = []

        backend_pkg = self.root / "backend" / "AIKingdom"
        docs_dir = self.root / "docs"
        tests_dir = self.root / "backend" / "tests"
        game_src = self.root / "game" / "AIKingdom" / "Source" / "AIKingdom"

        if not any(backend_pkg.glob("*.py")) if backend_pkg.is_dir() else True:
            findings.append(
                {
                    "kind": "missing_feature",
                    "priority": "high",
                    "title": "Build FastAPI backend service under backend/AIKingdom",
                    "description": "backend/AIKingdom currently has no Python modules; add modular FastAPI app, DB config, and health/agent endpoints.",
                }
            )
        if not tests_dir.is_dir() or not any(tests_dir.glob("test_*.py")):
            findings.append(
                {
                    "kind": "missing_tests",
                    "priority": "high",
                    "title": "Create automated backend test suite under backend/tests",
                    "description": "No automated pytest suite exists in backend/tests yet.",
                }
            )
        if not (docs_dir.is_dir() and any(docs_dir.glob("*.md"))):
            findings.append(
                {
                    "kind": "missing_docs",
                    "priority": "medium",
                    "title": "Document AI Kingdom architecture in docs/",
                    "description": "docs/ currently has no architecture or API documentation markdown files.",
                }
            )
        test_db = self.root / "backend" / "test_db.py"
        if test_db.is_file():
            db_text = test_db.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"""password\s*=\s*["'][^"']+["']""", db_text):
                findings.append(
                    {
                        "kind": "security",
                        "priority": "high",
                        "title": "Move hardcoded database credentials in backend/test_db.py to .env",
                        "description": "backend/test_db.py contains an inline password literal; replace with environment variable lookup (requires KING approval as security-sensitive).",
                    }
                )

        # Scan for TODO/FIXME comments across indexed source files
        for path in self.iter_project_files():
            if path.suffix.lower() not in {".py", ".cpp", ".h", ".hpp"}:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for idx, line in enumerate(text.splitlines(), start=1):
                match = _TODO_RE.search(line)
                if match:
                    rel = path.relative_to(self.root).as_posix()
                    findings.append(
                        {
                            "kind": "todo",
                            "priority": "medium",
                            "title": f"Resolve {match.group(1).upper()} in {rel}:{idx}",
                            "description": match.group(2).strip() or line.strip(),
                        }
                    )

        components = {
            "game_cpp_files": [p.name for p in game_src.glob("*")]
            if game_src.is_dir()
            else [],
            "backend_files": [
                p.relative_to(self.root).as_posix()
                for p in (self.root / "backend").rglob("*.py")
                if ".venv" not in p.parts and "__pycache__" not in p.parts
            ]
            if (self.root / "backend").is_dir()
            else [],
            "index_stats": index_stats,
            "findings": findings,
        }
        summary = (
            f"AI Kingdom has {index_stats['total_files']} indexed files "
            f"({len(components['game_cpp_files'])} C++/Build files, "
            f"{len(components['backend_files'])} backend Python files) "
            f"and {len(findings)} identified development opportunities."
        )
        if save_snapshot:
            self.memory.save_architecture_snapshot(summary, components)
        return {"summary": summary, "components": components, "findings": findings}
