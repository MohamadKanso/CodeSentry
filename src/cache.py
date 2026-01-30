"""
Cache Module - Handles caching of review results.
"""

import json
import hashlib
from pathlib import Path
from typing import Optional, Any
from dataclasses import asdict
import sqlite3
from datetime import datetime

from .config import ReviewConfig


class ReviewCache:
    """
    Manages caching of code reviews to avoid re-analyzing unchanged files.
    
    Uses SQLite to store:
    - File path and hash
    - Configuration hash (model, settings)
    - Review result
    - Timestamp
    """
    
    DB_NAME = ".codesentry_cache.db"
    
    def __init__(self, cache_dir: str | Path = "."):
        """
        Initialize the cache.
        
        Args:
            cache_dir: Directory to store the cache database.
        """
        self.cache_dir = Path(cache_dir)
        self.db_path = self.cache_dir / self.DB_NAME
        self._init_db()
        
    def _init_db(self) -> None:
        """Initialize the SQLite database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_path TEXT NOT NULL,
                    file_hash TEXT NOT NULL,
                    config_hash TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    model TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(file_path, file_hash, config_hash, model)
                )
            """)
            conn.commit()
    
    def get_cached_result(
        self,
        filepath: str | Path,
        content: str,
        config: ReviewConfig,
        model: str
    ) -> Optional[str]:
        """
        Retrieve cached review result if available and valid.
        
        Args:
            filepath: Path to the file.
            content: Current file content.
            config: Current review configuration.
            model: Model used for review.
            
        Returns:
            Review text if found, None otherwise.
        """
        file_hash = self._compute_hash(content)
        config_hash = self._compute_config_hash(config)
        
        filepath_str = str(filepath)
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT result_json FROM reviews 
                WHERE file_path = ? 
                AND file_hash = ? 
                AND config_hash = ? 
                AND model = ?
                """,
                (filepath_str, file_hash, config_hash, model)
            )
            row = cursor.fetchone()
            
            if row:
                return row[0]
            return None
            
    def cache_result(
        self,
        filepath: str | Path,
        content: str,
        config: ReviewConfig,
        model: str,
        result: str
    ) -> None:
        """
        Cache a review result.
        
        Args:
            filepath: Path to the file.
            content: Current file content.
            config: Current review configuration.
            model: Model used for review.
            result: Review text to cache.
        """
        file_hash = self._compute_hash(content)
        config_hash = self._compute_config_hash(config)
        
        filepath_str = str(filepath)
        
        with sqlite3.connect(self.db_path) as conn:
            # Upsert (using REPLACE for simplicity)
            conn.execute(
                """
                INSERT OR REPLACE INTO reviews 
                (file_path, file_hash, config_hash, result_json, model)
                VALUES (?, ?, ?, ?, ?)
                """,
                (filepath_str, file_hash, config_hash, result, model)
            )
            conn.commit()
            
    def clear(self) -> None:
        """Clear the entire cache."""
        if self.db_path.exists():
            self.db_path.unlink()
            self._init_db()
            
    def get_stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        if not self.db_path.exists():
            return {"entries": 0, "size_bytes": 0}
            
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM reviews")
            count = cursor.fetchone()[0]
            
        return {
            "entries": count,
            "size_bytes": self.db_path.stat().st_size
        }
    
    def _compute_hash(self, content: str) -> str:
        """Compute SHA-256 hash of content."""
        return hashlib.sha256(content.encode("utf-8")).hexdigest()
        
    def _compute_config_hash(self, config: ReviewConfig) -> str:
        """Compute hash of configuration relevant to review output."""
        # Only include fields that affect the review content
        relevant_config = {
            "focus": sorted(config.focus),
            "min_severity": config.min_severity,
            "prompt_file": config.prompt_file
        }
        config_str = json.dumps(relevant_config, sort_keys=True)
        return self._compute_hash(config_str)
