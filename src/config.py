"""
Configuration Module - Handles review settings and YAML config files.
"""

import yaml
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class ReviewConfig:
    """Configuration for code review settings."""
    
    # LLM settings
    model: str = "qwen2.5:7b-instruct"
    
    # Review focus areas
    focus: list[str] = field(default_factory=lambda: [
        "bugs", "security", "performance", "style"
    ])
    
    # Minimum severity to report (bug, security, warning, suggestion)
    min_severity: str = "suggestion"
    
    # Output settings
    output_format: str = "terminal"  # terminal, markdown, json
    
    # Batch processing
    recursive: bool = True
    exclude_patterns: list[str] = field(default_factory=lambda: [
        "__pycache__", ".git", ".venv", "venv", "node_modules"
    ])
    
    # Performance settings
    parallel_jobs: int = 4
    cache_enabled: bool = True
    
    # Custom prompt file (optional)
    prompt_file: Optional[str] = None
    
    # Severity levels in order of priority
    SEVERITY_ORDER = ["bug", "security", "warning", "performance", "suggestion"]
    
    def should_include_severity(self, severity: str) -> bool:
        """
        Check if a severity level should be included based on min_severity.
        
        Args:
            severity: The severity level to check.
            
        Returns:
            True if the severity should be included.
        """
        severity = severity.lower()
        min_sev = self.min_severity.lower()
        
        if min_sev not in self.SEVERITY_ORDER:
            return True
        if severity not in self.SEVERITY_ORDER:
            return True
            
        return self.SEVERITY_ORDER.index(severity) <= self.SEVERITY_ORDER.index(min_sev)
    
    def to_dict(self) -> dict:
        """Convert config to dictionary."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> "ReviewConfig":
        """Create config from dictionary."""
        # Filter only known fields
        known_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)


def load_config(config_path: str | Path) -> ReviewConfig:
    """
    Load configuration from a YAML file.
    
    Args:
        config_path: Path to the YAML config file.
        
    Returns:
        ReviewConfig object.
        
    Raises:
        FileNotFoundError: If config file doesn't exist.
    """
    path = Path(config_path)
    
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    
    with open(path, "r") as f:
        data = yaml.safe_load(f) or {}
    
    return ReviewConfig.from_dict(data)


def save_config(config: ReviewConfig, config_path: str | Path) -> None:
    """
    Save configuration to a YAML file.
    
    Args:
        config: ReviewConfig object to save.
        config_path: Path to save the YAML file.
    """
    path = Path(config_path)
    
    with open(path, "w") as f:
        yaml.dump(config.to_dict(), f, default_flow_style=False, sort_keys=False)


def get_default_config() -> ReviewConfig:
    """Get default configuration."""
    return ReviewConfig()


def generate_config_template(output_path: str | Path) -> None:
    """
    Generate a config template file.
    
    Args:
        output_path: Path to save the template.
    """
    config = get_default_config()
    save_config(config, output_path)
