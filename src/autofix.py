"""
Auto-Fix Module - Generates and applies code fixes.
"""

import re
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.prompt import Confirm
from rich import box

from .llm_interface import OllamaReviewer
from .analyzer import CodeInfo


@dataclass
class CodeFix:
    """Represents a suggested code fix."""
    line_start: int
    line_end: int
    original_code: str
    fixed_code: str
    description: str
    severity: str


class AutoFixer:
    """Generates and applies code fixes based on review findings."""
    
    FIX_PROMPT_TEMPLATE = """You are a senior Python developer. Fix the following code issue.

## Original Code
File: {filepath}
```python
{code}
```

## Issue to Fix
{issue}

## Instructions
1. Provide ONLY the corrected code that replaces the problematic section
2. Keep the fix minimal and focused on the specific issue
3. Maintain the original code style and formatting
4. Include any necessary imports at the top

## Response Format
Respond with ONLY the fixed code in a code block, no explanations:
```python
# Your fixed code here
```
"""
    
    def __init__(self, reviewer: OllamaReviewer):
        """
        Initialize auto-fixer.
        
        Args:
            reviewer: OllamaReviewer instance for LLM communication.
        """
        self.reviewer = reviewer
        self.console = Console()
    
    def generate_fix(
        self,
        code_info: CodeInfo,
        issue_description: str
    ) -> Optional[str]:
        """
        Generate a fix for a specific issue.
        
        Args:
            code_info: CodeInfo object with file content.
            issue_description: Description of the issue to fix.
            
        Returns:
            Fixed code string or None if fix couldn't be generated.
        """
        prompt = self.FIX_PROMPT_TEMPLATE.format(
            filepath=code_info.filepath,
            code=code_info.content,
            issue=issue_description
        )
        
        self.console.print("[dim]Generating fix...[/dim]")
        
        response = self.reviewer.review_code(
            code_info.content,
            custom_prompt=prompt
        )
        
        # Extract code from response
        fixed_code = self._extract_code_block(response)
        
        return fixed_code
    
    def generate_safe_batch_fix(self, code_info: CodeInfo, review_text: Optional[str] = None) -> dict:
        """
        Run the robust 'Hybrid Fix' loop.
        1. Stage 0 Heuristics (Syntax)
        2. If valid syntax -> Stage 2 LLM Fixes (Logic/Runtime)
        """
        from .analyzer import CodeAnalyzer
        analyzer = CodeAnalyzer()
        
        # Start with current content
        current_code = code_info.content
        fixes_log = []
        max_attempts = 3
        status = "unknown"
        
        # Phase 1: Syntax Heuristics Loop
        for attempt in range(max_attempts):
            # Check syntax
            is_valid, _ = analyzer._check_syntax(current_code)
            
            if is_valid:
                status = "valid_syntax"
                break
                
            # Run Heuristics
            new_code, applied = analyzer.heuristic_fix_syntax(current_code)
            
            if new_code != current_code:
                current_code = new_code
                fixes_log.extend(applied)
                status = "fixed_syntax"
                continue
            else:
                status = "failed_syntax_fix"
                break
        
        # Phase 2: Logic Fixes (LLM)
        # Only if syntax is valid. 
        # CRITICAL CHANGE: If we fixed syntax headers, the original 'review_text' (which just said "Syntax Error") 
        # is USELESS for logic fixes. We MUST run a fresh analysis on the cleaned code.
        is_valid_now, _ = analyzer._check_syntax(current_code)
        
        if is_valid_now:
            # Decide if we need a fresh review.
            # If original review had "Critical Syntax", we definitely need a fresh look.
            # If review_text is None, we need a fresh look.
            need_fresh_analysis = (
                not review_text or 
                "Critical Syntax" in review_text or 
                "Syntax Error" in review_text or
                status == "fixed_syntax"
            )
            
            current_review = review_text
            
            if need_fresh_analysis:
                self.console.print("[dim]Syntax valid. Running fresh analysis for logic fixes...[/dim]")
                # Run fresh analysis using the reviewer
                # We need to strip the "Critical Syntax" part if we pass it, but better to just ask for a full review
                try:
                    current_review = self.reviewer.review_code(current_code)
                    fixes_log.append("Performed internal re-analysis")
                except Exception as e:
                    self.console.print(f"[red]Re-analysis failed: {e}[/red]")
            
            # Now generate fixes based on the (potentially fresh) review
            if current_review and ("Issues Detected" in current_review or "[BUG]" in current_review or "Error" in current_review):
                try:
                    # Create a temporary CodeInfo with the *current* (possibly syntax-fixed) code
                    temp_code_info = CodeInfo(
                        filepath=code_info.filepath,
                        content=current_code,
                        line_count=len(current_code.splitlines()),
                        is_valid_syntax=True,
                        syntax_error=None
                    )
                    
                    self.console.print("[dim]Asking LLM to fix detected logic issues...[/dim]")
                    llm_fixed_code = self.generate_all_fixes(temp_code_info, current_review)
                    
                    if llm_fixed_code and llm_fixed_code != current_code:
                        current_code = llm_fixed_code
                        fixes_log.append("Applied LLM logic fixes")
                        status = "fixed_logic"
                except Exception as e:
                    fixes_log.append(f"LLM fix failed: {str(e)}")

        # Return structured result
        return {
            "fixed_code": current_code,
            "fixes_applied": fixes_log,
            "status": status
        }

    def generate_all_fixes(
        self,
        code_info: CodeInfo,
        review_text: str
    ) -> Optional[str]:
        """
        Generate fixes for all issues found in a review.
        
        Args:
            code_info: CodeInfo object with file content.
            review_text: The review text containing issues.
            
        Returns:
            Fully fixed code string or None.
        """
        prompt = f"""You are a senior Python developer. Fix ALL issues found in this code review.

## Original Code
File: {code_info.filepath}
```python
{code_info.content}
```

## Issues Found (from code review)
{review_text}

## Instructions
1. Fix ALL the issues mentioned in the review
2. Keep fixes minimal and focused
3. Maintain the original code style
4. Add any necessary imports
5. Only output the complete fixed file

## Response Format
Respond with ONLY the complete fixed code file:
```python
# Complete fixed code here
```
"""
        
        self.console.print("[dim]Generating fixes for all issues...[/dim]")
        
        response = self.reviewer.review_code(
            code_info.content,
            custom_prompt=prompt
        )
        
        return self._extract_code_block(response)
    
    def preview_fix(
        self,
        filepath: Path,
        original_code: str,
        fixed_code: str
    ) -> None:
        """
        Display a preview of the fix.
        
        Args:
            filepath: Path to the file.
            original_code: Original code content.
            fixed_code: Fixed code content.
        """
        self.console.print()
        self.console.print(Panel(
            "[bold]Original Code[/bold]",
            box=box.SIMPLE
        ))
        self.console.print(Syntax(
            original_code[:500] + ("..." if len(original_code) > 500 else ""),
            "python",
            theme="monokai",
            line_numbers=True
        ))
        
        self.console.print()
        self.console.print(Panel(
            "[bold green]Fixed Code[/bold green]",
            box=box.SIMPLE
        ))
        self.console.print(Syntax(
            fixed_code[:500] + ("..." if len(fixed_code) > 500 else ""),
            "python", 
            theme="monokai",
            line_numbers=True
        ))
    
    def apply_fix(
        self,
        filepath: Path,
        fixed_code: str,
        backup: bool = True
    ) -> bool:
        """
        Apply a fix to a file with user confirmation.
        
        Args:
            filepath: Path to the file to fix.
            fixed_code: The fixed code content.
            backup: If True, create a backup before applying.
            
        Returns:
            True if fix was applied, False otherwise.
        """
        # Read original content
        original_content = filepath.read_text()
        
        # Show preview
        self.preview_fix(filepath, original_content, fixed_code)
        
        # Ask for confirmation
        self.console.print()
        if not Confirm.ask("[yellow]Apply this fix?[/yellow]"):
            self.console.print("[dim]Fix not applied.[/dim]")
            return False
        
        # Create backup if requested
        if backup:
            backup_path = filepath.with_suffix(".py.bak")
            backup_path.write_text(original_content)
            self.console.print(f"[dim]Backup saved to: {backup_path}[/dim]")
        
        # Apply fix
        filepath.write_text(fixed_code)
        self.console.print(f"[green]✓ Fix applied to: {filepath}[/green]")
        
        return True
    
    def _extract_code_block(self, text: str) -> Optional[str]:
        """
        Extract Python code from a markdown code block.
        
        Args:
            text: Text containing a code block.
            
        Returns:
            Extracted code or None.
        """
        # Try to find python code block
        pattern = r"```python\s*(.*?)\s*```"
        match = re.search(pattern, text, re.DOTALL)
        
        if match:
            return match.group(1).strip()
        
        # Try generic code block
        pattern = r"```\s*(.*?)\s*```"
        match = re.search(pattern, text, re.DOTALL)
        
        if match:
            return match.group(1).strip()
        
        return None
