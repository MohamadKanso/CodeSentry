"""
Git Integration Module - Handles git operations for code review.
"""

import subprocess
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


@dataclass
class GitFile:
    """Represents a file in a git diff."""
    path: Path
    status: str  # A=added, M=modified, D=deleted, R=renamed
    old_path: Optional[Path] = None  # For renames


@dataclass 
class GitInfo:
    """Git repository information."""
    root: Path
    branch: str
    commit: str
    is_dirty: bool


class GitIntegration:
    """Handles git operations for code review."""
    
    def __init__(self, repo_path: str | Path = "."):
        """
        Initialize git integration.
        
        Args:
            repo_path: Path to the git repository.
        """
        self.repo_path = Path(repo_path).resolve()
    
    def is_git_repo(self) -> bool:
        """Check if the path is inside a git repository."""
        try:
            result = self._run_git(["rev-parse", "--git-dir"])
            return result.returncode == 0
        except Exception:
            return False
    
    def get_repo_info(self) -> Optional[GitInfo]:
        """
        Get information about the git repository.
        
        Returns:
            GitInfo object or None if not a git repo.
        """
        if not self.is_git_repo():
            return None
        
        try:
            root = self._run_git(["rev-parse", "--show-toplevel"]).stdout.strip()
            branch = self._run_git(["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
            commit = self._run_git(["rev-parse", "--short", "HEAD"]).stdout.strip()
            
            # Check if working tree is dirty
            status = self._run_git(["status", "--porcelain"])
            is_dirty = len(status.stdout.strip()) > 0
            
            return GitInfo(
                root=Path(root),
                branch=branch,
                commit=commit,
                is_dirty=is_dirty
            )
        except Exception:
            return None
    
    def get_changed_files(
        self,
        staged_only: bool = False,
        include_untracked: bool = False
    ) -> list[GitFile]:
        """
        Get list of changed Python files in the working directory.
        
        Args:
            staged_only: If True, only return staged files.
            include_untracked: If True, include untracked files.
            
        Returns:
            List of GitFile objects.
        """
        files = []
        
        if staged_only:
            # Get staged files
            result = self._run_git(["diff", "--cached", "--name-status"])
        else:
            # Get all changed files (staged + unstaged)
            result = self._run_git(["diff", "--name-status", "HEAD"])
        
        if result.returncode == 0:
            for line in result.stdout.strip().split("\n"):
                if not line:
                    continue
                parts = line.split("\t")
                status = parts[0][0]  # First character is the status
                path = Path(parts[-1])
                
                # Only include Python files
                if path.suffix == ".py" and status != "D":
                    old_path = Path(parts[1]) if status == "R" else None
                    files.append(GitFile(path=path, status=status, old_path=old_path))
        
        # Include untracked files if requested
        if include_untracked:
            result = self._run_git(["ls-files", "--others", "--exclude-standard"])
            if result.returncode == 0:
                for line in result.stdout.strip().split("\n"):
                    if not line:
                        continue
                    path = Path(line)
                    if path.suffix == ".py":
                        files.append(GitFile(path=path, status="?"))
        
        return files
    
    def get_diff_between_commits(
        self,
        from_commit: str,
        to_commit: str = "HEAD"
    ) -> list[GitFile]:
        """
        Get changed Python files between two commits.
        
        Args:
            from_commit: Starting commit (older).
            to_commit: Ending commit (newer), defaults to HEAD.
            
        Returns:
            List of GitFile objects.
        """
        files = []
        
        result = self._run_git(["diff", "--name-status", from_commit, to_commit])
        
        if result.returncode == 0:
            for line in result.stdout.strip().split("\n"):
                if not line:
                    continue
                parts = line.split("\t")
                status = parts[0][0]
                path = Path(parts[-1])
                
                if path.suffix == ".py" and status != "D":
                    files.append(GitFile(path=path, status=status))
        
        return files
    
    def get_file_at_commit(self, filepath: str | Path, commit: str = "HEAD") -> Optional[str]:
        """
        Get file content at a specific commit.
        
        Args:
            filepath: Path to the file (relative to repo root).
            commit: Commit hash or reference.
            
        Returns:
            File content or None if file doesn't exist at that commit.
        """
        result = self._run_git(["show", f"{commit}:{filepath}"])
        if result.returncode == 0:
            return result.stdout
        return None
    
    def _run_git(self, args: list[str]) -> subprocess.CompletedProcess:
        """Run a git command and return the result."""
        return subprocess.run(
            ["git"] + args,
            cwd=self.repo_path,
            capture_output=True,
            text=True
        )


def get_pre_commit_hook_script() -> str:
    """
    Generate a pre-commit hook script for CodeSentry.
    
    Returns:
        Shell script content for pre-commit hook.
    """
    return '''#!/bin/bash
# CodeSentry Pre-commit Hook
# Reviews staged Python files before commit

echo "🔍 Running CodeSentry code review..."

# Get the directory where the hook is installed
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(git rev-parse --show-toplevel)"

# Check if codesentry is available
if ! command -v python &> /dev/null; then
    echo "⚠️  Python not found, skipping code review"
    exit 0
fi

# Run CodeSentry on staged files
cd "$REPO_ROOT"
python -m src.main review-git --staged --min-severity warning

# Check exit code
if [ $? -ne 0 ]; then
    echo ""
    echo "❌ Code review found issues. Please fix them before committing."
    echo "   To bypass this check, use: git commit --no-verify"
    exit 1
fi

echo "✓ Code review passed!"
exit 0
'''
