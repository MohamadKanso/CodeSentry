from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
import os
from typing import List, Optional

# Import core modules - updated imports based on project structure
from src.analyzer import CodeAnalyzer
from src.config import ReviewConfig

app = FastAPI(title="CodeSentry API", version="1.0.0")

# Enable CORS for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:5174", "http://127.0.0.1:5174",
        "http://localhost:5175", "http://127.0.0.1:5175"
    ], # Vite default ports
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AnalyzeRequest(BaseModel):
    path: str
    recursive: bool = False
    model: str = "llama3.2"

@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "CodeSentry"}

@app.get("/files")
async def list_files(path: str = "./"):
    """List files in the specified directory."""
    try:
        p = Path(path).resolve()
        if not p.exists():
             # If relative path fails, try relative to current working directory
            p = (Path.cwd() / path).resolve()
            
        if not p.exists():
            raise HTTPException(status_code=404, detail=f"Path not found: {path}")
        
        items = []
        # Sort: directories first, then files
        for item in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
            # Skip hidden files/dirs
            if item.name.startswith('.'):
                continue
                
            items.append({
                "name": item.name,
                "path": str(item.absolute()),
                "is_dir": item.is_dir(),
                "size": item.stat().st_size if not item.is_dir() else None
            })
            
        return {"current_path": str(p), "items": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Import additional modules
from src.llm_interface import OllamaReviewer
from src.cache import ReviewCache
from src.reporter import ReviewResult

# ... (AnalyzeRequest model is fine)

@app.post("/analyze")
async def analyze_code(request: AnalyzeRequest):
    """
    Run analysis on a file.
    """
    target_path = Path(request.path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    if target_path.is_dir():
         # TODO: Implement batch analysis for API
         raise HTTPException(status_code=400, detail="Batch analysis not yet supported via API")

    try:
        # Load configuration
        cfg = ReviewConfig() 
        # API override
        if request.model:
            cfg.model = request.model
            
        # Initialize components
        analyzer = CodeAnalyzer(exclude_patterns=cfg.exclude_patterns)
        reviewer = OllamaReviewer(model=cfg.model)
        cache = ReviewCache() if cfg.cache_enabled else None
        
        # Check connection with auto-fallback
        if not reviewer.test_connection():
             # Try to get list of models to show user what IS available
             try:
                 models = reviewer.get_available_models()
                 msg = f"Cannot connect to Ollama. Ensure it is running. Available models: {models}"
             except:
                 msg = "Cannot connect to Ollama. Is 'ollama serve' running?"
             raise HTTPException(status_code=503, detail=msg)
             
        # Update config with whatever model was actually found/selected
        cfg.model = reviewer.model

        # 1. Analyze Structure
        code_info = analyzer.read_file(target_path)
        
        # --- STAGE 1: SYNTAX GATE ---
        if not code_info.is_valid_syntax:
            print(f"Syntax Error detected in {target_path}")
            
            # Run Stage 0 Heuristics to find ALL obvious errors
            _, heuristic_issues = analyzer.heuristic_fix_syntax(code_info.content)
            
            error_details = ""
            if heuristic_issues:
                error_details = "\n".join([f"- [CRITICAL] {issue}" for issue in heuristic_issues])
                error_details += "\n\n**Also detected by parser:**\n- " + str(code_info.syntax_error)
            else:
                 error_details = f"- **{code_info.syntax_error}**"

            # Fail fast - do not call LLM
            return {
                "status": "error",
                "file": str(target_path),
                "review": f"## Critical Syntax Errors\n\nThe file could not be parsed. Found multiple issues:\n\n{error_details}\n\nPlease fix syntax errors before running deep analysis.",
                "source": "parser",
                "code_info": {
                    "sloc": code_info.line_count,
                    "issues": len(heuristic_issues) + 1
                }
            }
        
        # 2. Check Cache
        cached_review = None
        if cache:
            content = target_path.read_text(encoding='utf-8', errors='ignore')
            cached_review = cache.get_cached_result(target_path, content, cfg, cfg.model)
            
        # 3. Review (Stage 2+)
        if cached_review:
            review_text = cached_review
            source = "cache"
        else:
            # FIX: Pass content string, not the object
            review_text = reviewer.review_code(code_info.content)
            if review_text and cache:
                content = target_path.read_text(encoding='utf-8', errors='ignore')
                cache.cache_result(target_path, content, cfg, cfg.model, review_text)
            source = "llm"

        return {
            "status": "success",
            "file": str(target_path),
            "review": review_text,
            "source": source,
            "code_info": {
                "sloc": code_info.line_count,
                "issues": 1 if code_info.syntax_error else 0
            }
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

from src.autofix import AutoFixer

class FixRequest(BaseModel):
    path: str
    review: str

@app.post("/fix")
def apply_fix(request: FixRequest):
    """
    Generate and return fixed code using the Safe Batch Loop.
    Note: This is a synchronous function to run in a threadpool and avoid blocking.
    """
    target_path = Path(request.path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
        
    try:
        cfg = ReviewConfig()
        reviewer = OllamaReviewer(model=cfg.model)
        fixer = AutoFixer(reviewer)
        analyzer = CodeAnalyzer()
        
        # We need the code content
        code_info = analyzer.read_file(target_path)
        
        # Run the Safe Batch Fix Loop (Hybrid)
        # Pass request.review so it can do logic fixes if syntax is valid
        result = fixer.generate_safe_batch_fix(code_info, request.review)
        
        return {
            "status": "success",
            "original_code": code_info.content,
            "fixed_code": result["fixed_code"],
            "fixes_applied": result["fixes_applied"],
            "parse_status": result["status"]
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

class ApplyRequest(BaseModel):
    path: str
    content: str

@app.post("/apply")
def apply_changes(request: ApplyRequest):
    """
    Write the fixed content to the file.
    """
    target_path = Path(request.path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
        
    try:
        # Write new content directly (No backup)
        target_path.write_text(request.content)
        
        return {"status": "success", "message": "File updated successfully"}
    except Exception as e:
         raise HTTPException(status_code=500, detail=str(e))

def apply_fix(request: FixRequest):
    """
    Generate and return fixed code using the Safe Batch Loop.
    Note: This is a synchronous function to run in a threadpool and avoid blocking.
    """
    target_path = Path(request.path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
        
    try:
        cfg = ReviewConfig()
        reviewer = OllamaReviewer(model=cfg.model)
        fixer = AutoFixer(reviewer)
        analyzer = CodeAnalyzer()
        
        # We need the code content
        code_info = analyzer.read_file(target_path)
        
        # Run the Safe Batch Fix Loop
        # This iterates: Heuristics -> Check Syntax -> Repeat
        result = fixer.generate_safe_batch_fix(code_info)
        
        return {
            "status": "success",
            "original_code": code_info.content,
            "fixed_code": result["fixed_code"],
            "fixes_applied": result["fixes_applied"],
            "parse_status": result["status"]
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/config")
async def get_config():
    """Get current configuration."""
    cfg = ReviewConfig() 
    # Return as dict
    return {
        "model": cfg.model,
        "base_url": cfg.base_url,
        "recursive": cfg.recursive,
        "min_severity": cfg.min_severity
    }
