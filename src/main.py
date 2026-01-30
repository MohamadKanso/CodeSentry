"""
Main CLI Entry Point - CodeSentry Local AI Code Reviewer.
"""

import click
import sys
import concurrent.futures
from pathlib import Path
from rich.console import Console
from typing import Optional

from .analyzer import CodeAnalyzer
from .llm_interface import OllamaReviewer
from .reporter import ReviewReporter, MarkdownReporter, ReviewResult
from .config import ReviewConfig, load_config, generate_config_template
from .git_integration import GitIntegration, get_pre_commit_hook_script
from .interactive import InteractiveReviewer
from .autofix import AutoFixer
from .cache import ReviewCache
from .ci_templates import CIGenerator


console = Console()


@click.group()
@click.version_option(version="0.4.0", prog_name="codesentry")
def cli():
    """
    CodeSentry - Local AI Code Review Assistant
    
    Review Python code using a locally-running LLM (Ollama).
    """
    pass


@cli.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("--model", "-m", help="Ollama model to use")
@click.option("--recursive", "-r", is_flag=True, help="Recursively scan directories")
@click.option("--output", "-o", type=click.Path(), help="Save report to file (markdown)")
@click.option("--config", "-c", type=click.Path(exists=True), help="Config file path")
@click.option("--min-severity", help="Minimum severity to report")
@click.option("--show-code", is_flag=True, help="Show code (single file only)")
@click.option("--interactive", "-i", is_flag=True, help="Enable interactive mode")
@click.option("--no-cache", is_flag=True, help="Disable review caching")
def review(
    path: str, 
    model: Optional[str], 
    recursive: bool,
    output: Optional[str],
    config: Optional[str],
    min_severity: Optional[str],
    show_code: bool,
    interactive: bool,
    no_cache: bool
):
    """
    Review Python file(s) or directories.
    """
    reporter = ReviewReporter()
    
    # Load config
    cfg = ReviewConfig()
    if config:
        try:
            cfg = load_config(config)
        except Exception as e:
            reporter.show_error(f"Failed to load config: {e}")
            raise click.Abort()
    
    # Override config
    model = model or cfg.model
    if min_severity:
        cfg.min_severity = min_severity
    if recursive:
        cfg.recursive = recursive
    if no_cache:
        cfg.cache_enabled = False
        
    analyzer = CodeAnalyzer(exclude_patterns=cfg.exclude_patterns)
    reviewer = OllamaReviewer(model=model)
    cache = ReviewCache() if cfg.cache_enabled else None
    
    target_path = Path(path)
    
    try:
        # Check Ollama connection first
        _check_ollama(reviewer, reporter)
        
        results = []
        if target_path.is_file():
            # Single file review
            result = _review_single_file(
                target_path, analyzer, reviewer, reporter, 
                model, cfg, cache, show_code
            )
            results.append(result)
            
            # Interactive mode (only for single file)
            if interactive and result.success and result.code_info:
                interactive_sess = InteractiveReviewer(reviewer)
                interactive_sess.start_session(target_path, result.code_info, result.review_text)
                
        else:
            # Batch review
            if interactive:
                reporter.show_warning("Interactive mode not supported for directory review.")
            
            results = _review_directory_parallel(
                target_path, analyzer, reviewer, reporter,
                model, cfg, cache
            )
            
        # Generate report
        if output:
            md_reporter = MarkdownReporter()
            content = md_reporter.generate_report(
                results, model, directory=target_path if target_path.is_dir() else None
            )
            md_reporter.save_report(content, output)
            reporter.show_success(f"Report saved to: {output}")
            
    except Exception as e:
        reporter.show_error(f"Error: {e}")
        raise click.Abort()


@cli.command("review-git")
@click.option("--staged", is_flag=True, help="Review only staged files")
@click.option("--commit", help="Review specific commit")
@click.option("--model", "-m", help="Ollama model to use")
@click.option("--min-severity", help="Minimum severity to report")
@click.option("--no-cache", is_flag=True, help="Disable review caching")
def review_git(staged: bool, commit: Optional[str], model: Optional[str], min_severity: Optional[str], no_cache: bool):
    """
    Review changed files in code repository.
    """
    reporter = ReviewReporter()
    git = GitIntegration()
    
    if not git.is_git_repo():
        reporter.show_error("Not a git repository")
        raise click.Abort()
    
    # Load default config
    cfg = ReviewConfig()
    model = model or cfg.model
    if min_severity:
        cfg.min_severity = min_severity
    if no_cache:
        cfg.cache_enabled = False
        
    reviewer = OllamaReviewer(model=model)
    analyzer = CodeAnalyzer(exclude_patterns=cfg.exclude_patterns)
    cache = ReviewCache() if cfg.cache_enabled else None
    
    try:
        _check_ollama(reviewer, reporter)
        
        # Get files to review
        if commit:
            files = git.get_diff_between_commits(commit)
            reporter.show_header(Path(f"Commit {commit}"), model)
        else:
            files = git.get_changed_files(staged_only=staged)
            title = "Staged Changes" if staged else "Working Changes"
            reporter.show_header(Path(title), model)
            
        if not files:
            reporter.show_warning("No Python files to review")
            return
            
        # Review files parallel
        results = []
        with reporter.create_progress() as progress:
            task = progress.add_task("Reviewing...", total=len(files))
            
            def process_git_file(file):
                try:
                    # Handle file loading
                    if commit:
                        # For commits, we get content from git
                        content = git.get_file_at_commit(file.path, commit)
                        if content is None:
                            return None # Deleted or empty
                        
                        # Manually Create CodeInfo (bypassing read_file disk check)
                        # We need to construct CodeInfo manually here since analyzer.read_file expects existing path
                        # Simplified implementation:
                        is_valid = True # Assume valid or check syntax on string
                        syntax_error = None
                        try:
                            import ast
                            ast.parse(content)
                        except SyntaxError as e:
                            is_valid = False
                            syntax_error = f"Line {e.lineno}: {e.msg}"
                            
                        # Add line numbers
                        lines = content.splitlines()
                        width = len(str(len(lines)))
                        numbered = "\n".join([f"{i+1:>{width}} | {line}" for i, line in enumerate(lines)])
                        
                        from .analyzer import CodeInfo
                        code_info = CodeInfo(
                            filepath=file.path,
                            content=content,
                            line_count=len(lines),
                            is_valid_syntax=is_valid,
                            syntax_error=syntax_error,
                            numbered_content=numbered
                        )
                    else:
                        # Working directory - read from disk
                        if not file.path.exists():
                            return None
                        code_info = analyzer.read_file(file.path)

                    # Check cache using content hash
                    if cache:
                        cached_result = cache.get_cached_result(file.path, code_info.content, cfg, model)
                        if cached_result:
                            return ReviewResult(file.path, code_info, cached_result)
                    
                    # Review
                    code_for_review = analyzer.prepare_for_review(code_info)
                    review_text = reviewer.review_code(code_for_review)
                    
                    # Save cache
                    if cache:
                        cache.cache_result(file.path, code_info.content, cfg, model, review_text)
                        
                    return ReviewResult(file.path, code_info, review_text)
                    
                except Exception as e:
                    return ReviewResult(file.path, None, None, str(e))

            # Execute parallel
            with concurrent.futures.ThreadPoolExecutor(max_workers=cfg.parallel_jobs) as executor:
                future_to_file = {executor.submit(process_git_file, f): f for f in files}
                for future in concurrent.futures.as_completed(future_to_file):
                    res = future.result()
                    if res:
                        results.append(res)
                    progress.update(task, advance=1)
                
        # Summary
        reporter.show_batch_summary(results)
        
        # Check for failures for exit code
        has_issues = False
        for r in results:
            if r.success and r.review_text:
                if "[BUG]" in r.review_text or "[SECURITY]" in r.review_text:
                     # Respect severity filter if we implemented parsing
                     has_issues = True
        
        if has_issues:
            sys.exit(1)
            
    except Exception as e:
        reporter.show_error(f"Error: {e}")
        raise click.Abort()


@cli.command("fix")
@click.argument("file", type=click.Path(exists=True))
@click.option("--model", "-m", help="Ollama model")
def fix_file(file: str, model: Optional[str]):
    """
    Auto-fix issues in a file.
    """
    reporter = ReviewReporter()
    path = Path(file)
    
    cfg = ReviewConfig()
    model = model or cfg.model
    
    reviewer = OllamaReviewer(model=model)
    analyzer = CodeAnalyzer()
    autofixer = AutoFixer(reviewer)
    
    try:
        _check_ollama(reviewer, reporter)
        
        # 1. Analyze
        reporter.show_spinner_start("Analyzing file...")
        code_info = analyzer.read_file(path)
        review_text = reviewer.review_code(analyzer.prepare_for_review(code_info))
        
        reporter.show_review(review_text)
        
        # 2. Confirm
        if not click.confirm("\nAttempt to generate fixes for these issues?"):
            return
            
        # 3. Generate Fix
        fixed_code = autofixer.generate_all_fixes(code_info, review_text)
        
        if fixed_code:
            # 4. Apply
            autofixer.apply_fix(path, fixed_code)
        else:
            reporter.show_error("Failed to generate valid fix.")
            
    except Exception as e:
        reporter.show_error(f"Error: {e}")


@cli.command("install-hook")
def install_hook():
    """Install git pre-commit hook."""
    reporter = ReviewReporter()
    git = GitIntegration()
    
    if not git.is_git_repo():
        reporter.show_error("Not a git repository")
        return
        
    hook_path = git.repo_path / ".git" / "hooks" / "pre-commit"
    script = get_pre_commit_hook_script()
    
    try:
        hook_path.write_text(script)
        import os
        os.chmod(hook_path, 0o755)
        reporter.show_success(f"Pre-commit hook installed to {hook_path}")
    except Exception as e:
        reporter.show_error(f"Failed to install hook: {e}")


@cli.command("ci-config")
@click.option("--provider", default="github", help="CI provider (default: github)")
@click.option("--output", "-o", help="Output path")
def ci_config(provider: str, output: Optional[str]):
    """Generate CI/CD configuration."""
    reporter = ReviewReporter()
    generator = CIGenerator()
    
    if provider.lower() != "github":
        reporter.show_error("Only GitHub Actions is currently supported.")
        return
        
    path = Path(output) if output else Path(".github/workflows/codesentry.yml")
    
    try:
        if path.exists():
            if not click.confirm(f"{path} exists. Overwrite?"):
                return
                
        generator.generate_github_action(path)
        reporter.show_success(f"Generated GitHub Actions workflow: {path}")
    except Exception as e:
        reporter.show_error(f"Failed to generate output: {e}")


@cli.command("cache")
@click.option("--clear", is_flag=True, help="Clear the cache")
@click.option("--stats", is_flag=True, help="Show cache statistics")
def manage_cache(clear: bool, stats: bool):
    """Manage review cache."""
    cache = ReviewCache()
    reporter = ReviewReporter()
    
    if clear:
        cache.clear()
        reporter.show_success("Cache cleared.")
        return
        
    if stats:
        stats_data = cache.get_stats()
        console.print(f"Cache entries: {stats_data['entries']}")
        console.print(f"Cache size: {stats_data['size_bytes'] / 1024:.2f} KB")


@cli.command()
def models():
    """List available Ollama models."""
    reviewer = OllamaReviewer()
    available = reviewer.get_available_models()
    if available:
        console.print("[bold]Available Models:[/bold]")
        for m in available:
            console.print(f"  • {m}")
    else:
        console.print("[red]No models found or Ollama not running.[/red]")


@cli.command()
def check():
    """Check configuration."""
    reviewer = OllamaReviewer()
    if reviewer.test_connection():
        console.print(f"[green]✓ Connected to Ollama (Default: {reviewer.model})[/green]")
    else:
        console.print("[red]✗ Cannot connect to Ollama[/red]")


@cli.command("init-config")
@click.option("--output", "-o", default="config.yaml")
def init_config(output: str):
    """Generate config file."""
    path = Path(output)
    if path.exists():
        if not click.confirm(f"{output} exists. Overwrite?"):
            return
    generate_config_template(path)
    console.print(f"[green]✓ Config saved to {output}[/green]")


def _check_ollama(reviewer, reporter):
    if not reviewer.test_connection():
        reporter.show_error("Cannot connect to Ollama")
        # In main logic we might raise Abort, but here we just return
        raise click.Abort()

def _review_single_file(filepath, analyzer, reviewer, reporter, model, cfg, cache, show_code):
    reporter.show_header(filepath, model)
    code_info = analyzer.read_file(filepath)
    reporter.show_file_info(code_info)
    
    if show_code:
        console.print(f"\n{code_info.numbered_content}\n")
    
    # Check cache
    review_text = None
    cached = False
    if cache:
        review_text = cache.get_cached_result(filepath, code_info.content, cfg, model)
        if review_text:
            cached = True
    
    if cached:
        reporter.show_success("Using cached review result")
    else:
        reporter.show_spinner_start("Reviewing...")
        code_for_review = analyzer.prepare_for_review(code_info)
        review_text = reviewer.review_code(code_for_review)
        
        # Cache result
        if cache:
            cache.cache_result(filepath, code_info.content, cfg, model, review_text)
    
    reporter.show_review(review_text)
    reporter.show_summary(review_text)
    
    return ReviewResult(filepath, code_info, review_text)


def _review_directory_parallel(directory, analyzer, reviewer, reporter, model, cfg, cache):
    files = list(analyzer.scan_directory(directory, recursive=cfg.recursive))
    if not files:
        reporter.show_warning("No files found")
        return []
        
    reporter.show_batch_header(directory, len(files), model)
    results = []
    
    # Process function for threads
    def process_file(filepath):
        try:
            code_info = analyzer.read_file(filepath)
            
            # Check cache
            if cache:
                cached = cache.get_cached_result(filepath, code_info.content, cfg, model)
                if cached:
                    return ReviewResult(filepath, code_info, cached)
            
            # Use separate reviewer instance per thread? Ollama handles concurrent requests.
            # But Analyzer is stateless. Reviewer is stateless.
            
            code_for_review = analyzer.prepare_for_review(code_info)
            # Note: Ollama might queue requests if overloaded, but ThreadPoolExecutor manages client parallelism
            review_text = reviewer.review_code(code_for_review)
            
            if cache:
                cache.cache_result(filepath, code_info.content, cfg, model, review_text)
                
            return ReviewResult(filepath, code_info, review_text)
        except Exception as e:
            return ReviewResult(filepath, None, None, str(e))

    # Parallel execution
    with reporter.create_progress() as progress:
        task = progress.add_task("Batch review...", total=len(files))
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=cfg.parallel_jobs) as executor:
            future_to_file = {executor.submit(process_file, f): f for f in files}
            
            for future in concurrent.futures.as_completed(future_to_file):
                res = future.result()
                results.append(res)
                progress.update(task, advance=1)
                
    reporter.show_batch_summary(results)
    return results

@cli.command()
@click.option("--port", default=8000, help="Port to run the UI server on")
@click.option("--reload/--no-reload", default=True, help="Enable auto-reload for development")
def ui(port, reload):
    """Start the CodeSentry Web UI server."""
    try:
        import uvicorn
    except ImportError:
        click.echo("[bold red]Error:[/bold red] Web UI dependencies not installed.")
        click.echo("Please run: pip install fastapi uvicorn python-multipart")
        raise click.Abort()

    click.echo(f"[bold green]Starting CodeSentry API Server on http://localhost:{port}[/bold green]")
    
    # Start Frontend
    frontend_process = None
    web_ui_path = Path("src/web_ui")
    if web_ui_path.exists():
        click.echo("Launching Frontend...")
        try:
            # Check if node_modules exists
            if not (web_ui_path / "node_modules").exists():
                 click.echo("[yellow]Warning: node_modules not found in src/web_ui. Please run 'npm install' manually if frontend fails.[/yellow]")
            
            import subprocess
            frontend_process = subprocess.Popen(
                ["npm", "run", "dev"], 
                cwd=web_ui_path,
                # stdout=subprocess.DEVNULL, 
                # Keep stderr visible for errors
            )
            click.echo("Frontend running on http://localhost:5173")
        except Exception as e:
            click.echo(f"[red]Failed to start frontend: {e}[/red]")
    else:
        click.echo("Frontend directory not found.")

    # Run Uvicorn
    try:
        uvicorn.run("src.server:app", host="127.0.0.1", port=port, reload=reload)
    finally:
        if frontend_process:
            frontend_process.terminate()

if __name__ == "__main__":
    cli()
