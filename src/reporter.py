"""
Reporter Module - Handles terminal output formatting with Rich.
"""

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.markdown import Markdown
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskID
from rich import box
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass

from .analyzer import CodeInfo


@dataclass
class ReviewResult:
    """Container for a single file review result."""
    filepath: Path
    code_info: Optional[CodeInfo]
    review_text: Optional[str]
    error: Optional[str] = None
    
    @property
    def success(self) -> bool:
        return self.error is None and self.review_text is not None


class ReviewReporter:
    """Formats and displays code review results in the terminal."""
    
    # Severity color mapping
    SEVERITY_STYLES = {
        "BUG": ("red", "🔴"),
        "SECURITY": ("red", "🔒"),
        "WARNING": ("yellow", "🟡"),
        "SUGGESTION": ("green", "🟢"),
        "PERFORMANCE": ("cyan", "⚡"),
    }
    
    def __init__(self):
        """Initialize the reporter with a Rich console."""
        self.console = Console()
    
    def show_header(self, filepath: Path, model: str) -> None:
        """
        Display the review header.
        
        Args:
            filepath: Path to the file being reviewed.
            model: Name of the LLM model used.
        """
        header = Text()
        header.append("🔍 Code Review\n", style="bold blue")
        header.append(f"File: ", style="dim")
        header.append(str(filepath), style="bold white")
        header.append(f"\nModel: ", style="dim")
        header.append(model, style="bold cyan")
        
        self.console.print(Panel(header, box=box.ROUNDED))
    
    def show_batch_header(self, directory: Path, file_count: int, model: str) -> None:
        """
        Display header for batch review.
        
        Args:
            directory: Directory being reviewed.
            file_count: Number of files to review.
            model: LLM model name.
        """
        header = Text()
        header.append("🔍 Batch Code Review\n", style="bold blue")
        header.append(f"Directory: ", style="dim")
        header.append(str(directory), style="bold white")
        header.append(f"\nFiles: ", style="dim")
        header.append(str(file_count), style="bold cyan")
        header.append(f"\nModel: ", style="dim")
        header.append(model, style="bold cyan")
        
        self.console.print(Panel(header, box=box.ROUNDED))
    
    def show_file_info(self, code_info: CodeInfo) -> None:
        """
        Display file information before review.
        
        Args:
            code_info: CodeInfo object with file metadata.
        """
        table = Table(show_header=False, box=box.SIMPLE)
        table.add_column("Property", style="dim")
        table.add_column("Value")
        
        table.add_row("Lines", str(code_info.line_count))
        
        if code_info.is_valid_syntax:
            table.add_row("Syntax", Text("✓ Valid", style="green"))
        else:
            table.add_row("Syntax", Text(f"✗ Error: {code_info.syntax_error}", style="red"))
        
        self.console.print(table)
    
    def show_review(self, review_text: str) -> None:
        """
        Display the LLM review results with formatting.
        
        Args:
            review_text: Raw review text from the LLM.
        """
        self.console.print()
        self.console.print(Panel(
            Markdown(review_text),
            title="[bold]Review Results[/bold]",
            border_style="blue",
            box=box.ROUNDED
        ))
    
    def show_error(self, message: str, hint: Optional[str] = None) -> None:
        """
        Display an error message.
        
        Args:
            message: The error message.
            hint: Optional hint for resolution.
        """
        error_text = Text()
        error_text.append("❌ Error: ", style="bold red")
        error_text.append(message, style="red")
        
        if hint:
            error_text.append(f"\n💡 Hint: {hint}", style="dim")
        
        self.console.print(Panel(error_text, border_style="red"))
    
    def show_warning(self, message: str) -> None:
        """
        Display a warning message.
        
        Args:
            message: The warning message.
        """
        self.console.print(f"[yellow]⚠️  {message}[/yellow]")
    
    def show_success(self, message: str) -> None:
        """
        Display a success message.
        
        Args:
            message: The success message.
        """
        self.console.print(f"[green]✓ {message}[/green]")
    
    def show_spinner_start(self, message: str = "Analyzing code...") -> None:
        """
        Show a status message (for use before long operations).
        
        Args:
            message: Status message to display.
        """
        self.console.print(f"[dim]⏳ {message}[/dim]")
    
    def create_progress(self) -> Progress:
        """Create a progress bar for batch operations."""
        return Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=self.console
        )
    
    def show_summary(self, review_text: str) -> dict[str, int]:
        """
        Display a summary of issues found.
        
        Args:
            review_text: The review text to analyze.
            
        Returns:
            Dictionary of severity counts.
        """
        # Count severity occurrences
        counts = {}
        for severity in self.SEVERITY_STYLES.keys():
            count = review_text.upper().count(f"[{severity}]")
            if count > 0:
                counts[severity] = count
        
        if counts:
            self.console.print()
            summary = Table(title="Summary", box=box.ROUNDED)
            summary.add_column("Severity", style="bold")
            summary.add_column("Count", justify="right")
            
            for severity, count in counts.items():
                color, emoji = self.SEVERITY_STYLES[severity]
                summary.add_row(
                    f"{emoji} {severity}",
                    str(count),
                    style=color
                )
            
            self.console.print(summary)
        
        return counts
    
    def show_batch_summary(self, results: list[ReviewResult]) -> dict[str, int]:
        """
        Display summary of batch review.
        
        Args:
            results: List of ReviewResult objects.
            
        Returns:
            Aggregated severity counts.
        """
        total_files = len(results)
        successful = sum(1 for r in results if r.success)
        failed = total_files - successful
        
        # Aggregate all severity counts
        all_counts: dict[str, int] = {}
        for result in results:
            if result.review_text:
                for severity in self.SEVERITY_STYLES.keys():
                    count = result.review_text.upper().count(f"[{severity}]")
                    if count > 0:
                        all_counts[severity] = all_counts.get(severity, 0) + count
        
        self.console.print()
        summary = Table(title="Batch Review Summary", box=box.ROUNDED)
        summary.add_column("Metric", style="bold")
        summary.add_column("Value", justify="right")
        
        summary.add_row("Files Reviewed", str(total_files))
        summary.add_row("Successful", str(successful), style="green")
        if failed > 0:
            summary.add_row("Failed", str(failed), style="red")
        
        summary.add_row("", "")  # Spacer
        
        for severity, count in all_counts.items():
            color, emoji = self.SEVERITY_STYLES[severity]
            summary.add_row(f"{emoji} {severity}", str(count), style=color)
        
        self.console.print(summary)
        return all_counts


class MarkdownReporter:
    """Generates markdown reports from review results."""
    
    SEVERITY_STYLES = ReviewReporter.SEVERITY_STYLES
    
    def generate_report(
        self,
        results: list[ReviewResult],
        model: str,
        directory: Optional[Path] = None
    ) -> str:
        """
        Generate a markdown report from review results.
        
        Args:
            results: List of ReviewResult objects.
            model: LLM model used.
            directory: Optional directory path for batch reviews.
            
        Returns:
            Markdown formatted report string.
        """
        lines = []
        
        # Header
        lines.append("# Code Review Report")
        lines.append("")
        lines.append(f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"**Model**: {model}")
        if directory:
            lines.append(f"**Directory**: `{directory}`")
        lines.append(f"**Files Reviewed**: {len(results)}")
        lines.append("")
        
        # Summary statistics
        lines.append("## Summary")
        lines.append("")
        
        successful = sum(1 for r in results if r.success)
        failed = len(results) - successful
        
        # Count severities
        all_counts: dict[str, int] = {}
        for result in results:
            if result.review_text:
                for severity in self.SEVERITY_STYLES.keys():
                    count = result.review_text.upper().count(f"[{severity}]")
                    if count > 0:
                        all_counts[severity] = all_counts.get(severity, 0) + count
        
        lines.append("| Metric | Count |")
        lines.append("|--------|-------|")
        lines.append(f"| Files Reviewed | {len(results)} |")
        lines.append(f"| Successful | {successful} |")
        if failed > 0:
            lines.append(f"| Failed | {failed} |")
        
        for severity, count in all_counts.items():
            emoji = self.SEVERITY_STYLES[severity][1]
            lines.append(f"| {emoji} {severity} | {count} |")
        
        lines.append("")
        
        # Individual file reviews
        lines.append("## File Reviews")
        lines.append("")
        
        for result in results:
            lines.append(f"### `{result.filepath.name}`")
            lines.append("")
            lines.append(f"**Path**: `{result.filepath}`")
            
            if result.code_info:
                lines.append(f"**Lines**: {result.code_info.line_count}")
                syntax = "✓ Valid" if result.code_info.is_valid_syntax else f"✗ {result.code_info.syntax_error}"
                lines.append(f"**Syntax**: {syntax}")
            
            lines.append("")
            
            if result.error:
                lines.append(f"> ⚠️ **Error**: {result.error}")
            elif result.review_text:
                lines.append(result.review_text)
            
            lines.append("")
            lines.append("---")
            lines.append("")
        
        return "\n".join(lines)
    
    def save_report(self, content: str, filepath: str | Path) -> None:
        """
        Save markdown report to file.
        
        Args:
            content: Markdown content to save.
            filepath: Path to save the report.
        """
        path = Path(filepath)
        path.write_text(content, encoding="utf-8")

