"""
Interactive Mode Module - Enables follow-up questions and conversations.
"""

from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich.markdown import Markdown
from rich import box

from .llm_interface import OllamaReviewer
from .analyzer import CodeInfo


@dataclass
class ConversationContext:
    """Maintains context for an interactive review session."""
    filepath: Path
    code_info: CodeInfo
    initial_review: str
    messages: list[dict]  # list of {"role": "user"|"assistant", "content": str}
    
    def add_message(self, role: str, content: str) -> None:
        """Add a message to the conversation history."""
        self.messages.append({"role": role, "content": content})
    
    def get_conversation_prompt(self, user_question: str) -> str:
        """Build a prompt with conversation history."""
        prompt_parts = [
            "You are a senior Python developer in an interactive code review session.",
            "",
            "## Code Being Reviewed",
            f"File: {self.filepath}",
            "```python",
            self.code_info.content,
            "```",
            "",
            "## Previous Review",
            self.initial_review,
            "",
            "## Conversation History"
        ]
        
        for msg in self.messages:
            role = "User" if msg["role"] == "user" else "Assistant"
            prompt_parts.append(f"{role}: {msg['content']}")
        
        prompt_parts.extend([
            "",
            f"User's new question: {user_question}",
            "",
            "Please respond helpfully and specifically, referencing the code when relevant."
        ])
        
        return "\n".join(prompt_parts)


class InteractiveReviewer:
    """Enables interactive follow-up questions after a code review."""
    
    COMMANDS = {
        "exit": "Exit interactive mode",
        "quit": "Exit interactive mode", 
        "help": "Show available commands",
        "explain": "Get detailed explanation of an issue",
        "fix": "Request a fix suggestion for an issue",
        "code": "Show the code being reviewed",
        "summary": "Summarize all issues found",
    }
    
    def __init__(self, reviewer: OllamaReviewer):
        """
        Initialize interactive reviewer.
        
        Args:
            reviewer: OllamaReviewer instance for LLM communication.
        """
        self.reviewer = reviewer
        self.console = Console()
        self.context: Optional[ConversationContext] = None
    
    def start_session(
        self, 
        filepath: Path,
        code_info: CodeInfo,
        initial_review: str
    ) -> None:
        """
        Start an interactive review session.
        
        Args:
            filepath: Path to the file being reviewed.
            code_info: CodeInfo object with file content.
            initial_review: The initial review text from the LLM.
        """
        self.context = ConversationContext(
            filepath=filepath,
            code_info=code_info,
            initial_review=initial_review,
            messages=[]
        )
        
        self.console.print()
        self.console.print(Panel(
            "[bold cyan]Interactive Mode[/bold cyan]\n"
            "Ask follow-up questions about the review.\n"
            "Type 'help' for commands, 'exit' to quit.",
            box=box.ROUNDED
        ))
        
        self._run_loop()
    
    def _run_loop(self) -> None:
        """Main interaction loop."""
        while True:
            try:
                user_input = Prompt.ask("\n[bold blue]You[/bold blue]")
                
                if not user_input.strip():
                    continue
                
                # Check for commands
                command = user_input.lower().strip()
                
                if command in ("exit", "quit"):
                    self.console.print("[dim]Exiting interactive mode.[/dim]")
                    break
                
                if command == "help":
                    self._show_help()
                    continue
                
                if command == "code":
                    self._show_code()
                    continue
                
                if command == "summary":
                    user_input = "Please provide a brief summary of all the issues found in this code review."
                
                if command.startswith("explain "):
                    issue = command[8:]
                    user_input = f"Please explain in detail: {issue}"
                
                if command.startswith("fix "):
                    issue = command[4:]
                    user_input = f"Please provide corrected code for: {issue}"
                
                # Send to LLM
                response = self._ask_question(user_input)
                
                # Display response
                self.console.print()
                self.console.print(Panel(
                    Markdown(response),
                    title="[bold]Assistant[/bold]",
                    border_style="green",
                    box=box.ROUNDED
                ))
                
            except KeyboardInterrupt:
                self.console.print("\n[dim]Exiting interactive mode.[/dim]")
                break
            except Exception as e:
                self.console.print(f"[red]Error: {e}[/red]")
    
    def _ask_question(self, question: str) -> str:
        """
        Send a question to the LLM with context.
        
        Args:
            question: The user's question.
            
        Returns:
            The LLM's response.
        """
        if not self.context:
            return "No active review session."
        
        # Build prompt with context
        prompt = self.context.get_conversation_prompt(question)
        
        # Get response
        self.console.print("[dim]Thinking...[/dim]")
        response = self.reviewer.review_code(
            self.context.code_info.content,
            custom_prompt=prompt
        )
        
        # Add to conversation history
        self.context.add_message("user", question)
        self.context.add_message("assistant", response)
        
        return response
    
    def _show_help(self) -> None:
        """Display help for available commands."""
        self.console.print()
        self.console.print("[bold]Available Commands:[/bold]")
        for cmd, desc in self.COMMANDS.items():
            self.console.print(f"  [cyan]{cmd}[/cyan] - {desc}")
        self.console.print()
        self.console.print("[dim]Or just ask any question about the code![/dim]")
    
    def _show_code(self) -> None:
        """Display the code being reviewed."""
        if self.context:
            self.console.print()
            self.console.print(Panel(
                self.context.code_info.numbered_content,
                title=f"[bold]{self.context.filepath.name}[/bold]",
                box=box.ROUNDED
            ))
