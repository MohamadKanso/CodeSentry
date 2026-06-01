"""FastAPI server for the local CodeSentry web UI."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.analyzer import CodeAnalyzer
from src.autofix import AutoFixer
from src.cache import ReviewCache
from src.config import ReviewConfig
from src.llm_interface import OllamaReviewer


app = FastAPI(title="CodeSentry API", version="1.0.0")
PROJECT_ROOT = Path.cwd().resolve()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    path: str
    recursive: bool = False
    model: str = "llama3.2"


class FixRequest(BaseModel):
    path: str
    review: str


class ApplyRequest(BaseModel):
    path: str
    content: str


def resolve_project_path(path: str) -> Path:
    """Resolve a UI path while keeping server file access inside the project."""
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate

    resolved = candidate.resolve()
    if resolved != PROJECT_ROOT and PROJECT_ROOT not in resolved.parents:
        raise HTTPException(status_code=403, detail="Path is outside the CodeSentry project")
    return resolved


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "CodeSentry"}


@app.get("/files")
async def list_files(path: str = "./"):
    """List visible files under the project directory."""
    target = resolve_project_path(path)
    if not target.exists():
        raise HTTPException(status_code=404, detail=f"Path not found: {path}")
    if not target.is_dir():
        raise HTTPException(status_code=400, detail="Path is not a directory")

    items = []
    for item in sorted(target.iterdir(), key=lambda entry: (not entry.is_dir(), entry.name.lower())):
        if item.name.startswith("."):
            continue
        items.append(
            {
                "name": item.name,
                "path": str(item.resolve()),
                "is_dir": item.is_dir(),
                "size": item.stat().st_size if not item.is_dir() else None,
            }
        )

    return {"current_path": str(target), "items": items}


@app.post("/analyze")
async def analyze_code(request: AnalyzeRequest):
    """Run CodeSentry analysis on one Python file."""
    target_path = resolve_project_path(request.path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    if target_path.is_dir():
        raise HTTPException(status_code=400, detail="Batch analysis is available in the CLI")
    if target_path.suffix != ".py":
        raise HTTPException(status_code=400, detail="Only Python files can be analyzed")

    cfg = ReviewConfig()
    if request.model:
        cfg.model = request.model

    analyzer = CodeAnalyzer(exclude_patterns=cfg.exclude_patterns)
    reviewer = OllamaReviewer(model=cfg.model)
    cache = ReviewCache() if cfg.cache_enabled else None

    if not reviewer.test_connection():
        models = reviewer.get_available_models()
        detail = "Cannot connect to Ollama. Is 'ollama serve' running?"
        if models:
            detail += f" Available models: {', '.join(models)}"
        raise HTTPException(status_code=503, detail=detail)

    cfg.model = reviewer.model
    code_info = analyzer.read_file(target_path)

    if not code_info.is_valid_syntax:
        _, heuristic_issues = analyzer.heuristic_fix_syntax(code_info.content)
        if heuristic_issues:
            error_details = "\n".join(f"- [CRITICAL] {issue}" for issue in heuristic_issues)
            error_details += f"\n\n**Parser message:**\n- {code_info.syntax_error}"
        else:
            error_details = f"- **{code_info.syntax_error}**"

        return {
            "status": "error",
            "file": str(target_path),
            "review": (
                "## Critical Syntax Errors\n\n"
                "The file could not be parsed. CodeSentry found issues before "
                "calling the LLM:\n\n"
                f"{error_details}\n\n"
                "Fix syntax first, then run deep analysis."
            ),
            "source": "parser",
            "code_info": {
                "sloc": code_info.line_count,
                "issues": len(heuristic_issues) + 1,
            },
        }

    content = target_path.read_text(encoding="utf-8", errors="ignore")
    cached_review = cache.get_cached_result(target_path, content, cfg, cfg.model) if cache else None

    if cached_review:
        review_text = cached_review
        source = "cache"
    else:
        review_text = reviewer.review_code(analyzer.prepare_for_review(code_info))
        if review_text and cache:
            cache.cache_result(target_path, content, cfg, cfg.model, review_text)
        source = "llm"

    return {
        "status": "success",
        "file": str(target_path),
        "review": review_text,
        "source": source,
        "code_info": {
            "sloc": code_info.line_count,
            "issues": 0,
        },
    }


@app.post("/fix")
def generate_fix(request: FixRequest):
    """Generate fixed code using the hybrid syntax and LLM repair loop."""
    target_path = resolve_project_path(request.path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    if target_path.suffix != ".py":
        raise HTTPException(status_code=400, detail="Only Python files can be fixed")

    cfg = ReviewConfig()
    reviewer = OllamaReviewer(model=cfg.model)
    fixer = AutoFixer(reviewer)
    analyzer = CodeAnalyzer()
    code_info = analyzer.read_file(target_path)
    result = fixer.generate_safe_batch_fix(code_info, request.review)

    return {
        "status": "success",
        "original_code": code_info.content,
        "fixed_code": result["fixed_code"],
        "fixes_applied": result["fixes_applied"],
        "parse_status": result["status"],
    }


@app.post("/apply")
def apply_changes(request: ApplyRequest):
    """Write fixed Python content to disk after creating a sibling backup."""
    target_path = resolve_project_path(request.path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    if target_path.suffix != ".py":
        raise HTTPException(status_code=400, detail="Only Python files can be updated")

    backup_path = target_path.with_suffix(target_path.suffix + ".bak")
    backup_path.write_text(target_path.read_text(encoding="utf-8"), encoding="utf-8")
    target_path.write_text(request.content, encoding="utf-8")

    return {
        "status": "success",
        "message": "File updated successfully",
        "backup": str(backup_path),
    }


@app.get("/config")
async def get_config():
    """Get the active default review configuration."""
    return ReviewConfig().to_dict()
