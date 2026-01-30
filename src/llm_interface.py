"""
LLM Interface Module - Handles communication with Ollama.
"""

import ollama
from pathlib import Path
from typing import Optional


class OllamaReviewer:
    """Handles code review requests to Ollama LLM."""
    
    DEFAULT_MODEL = "qwen2.5:7b-instruct"
    PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
    
    def __init__(self, model: Optional[str] = None):
        """
        Initialize the Ollama reviewer.
        
        Args:
            model: The Ollama model to use. Defaults to llama3.2.
        """
        self.model = model or self.DEFAULT_MODEL
        self._prompt_template: Optional[str] = None
    
    @property
    def prompt_template(self) -> str:
        """Load and cache the review prompt template."""
        if self._prompt_template is None:
            prompt_file = self.PROMPTS_DIR / "review_prompt.txt"
            if not prompt_file.exists():
                raise FileNotFoundError(f"Prompt file not found: {prompt_file}")
            self._prompt_template = prompt_file.read_text()
        return self._prompt_template
    
    def test_connection(self) -> bool:
        """
        Test if Ollama is running and the model is available.
        If the configured model is missing but others exist, it will try to switch.
        
        Returns:
            True if connection is successful, False otherwise.
        """
        try:
            models = ollama.list()
            available_models = [m.model for m in models.models]
            
            # 1. Exact match
            if self.model in available_models:
                return True
                
            # 2. Partial match (e.g. "qwen2.5" matching "qwen2.5:7b")
            for m in available_models:
                if self.model in m or m in self.model:
                    self.model = m # Update to the specific found model
                    return True
            
            # 3. Fallback: If we have ANY models, just use the first one and warn
            if available_models:
                print(f"Warning: Configured model '{self.model}' not found. Falling back to '{available_models[0]}'")
                self.model = available_models[0]
                return True
                
            return False
        except Exception as e:
            print(f"Connection check failed: {e}")
            return False
    
    def get_available_models(self) -> list[str]:
        """
        Get list of available Ollama models.
        
        Returns:
            List of model names.
        """
        try:
            models = ollama.list()
            return [m.model for m in models.models]
        except Exception:
            return []
    
    def review_code(self, code: str, custom_prompt: Optional[str] = None) -> str:
        """
        Send code to Ollama for review.
        
        Args:
            code: The Python code to review.
            custom_prompt: Optional custom prompt template. Uses default if not provided.
            
        Returns:
            The LLM's review response.
            
        Raises:
            ConnectionError: If Ollama is not available.
            RuntimeError: If the review request fails.
        """
        # Use custom prompt or default template
        if custom_prompt:
            full_prompt = custom_prompt
        else:
            full_prompt = self.prompt_template.format(code=code)
        
        try:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": full_prompt
                    }
                ]
            )
            return response["message"]["content"]
        except ollama.ResponseError as e:
            raise RuntimeError(f"Ollama request failed: {e}")
        except Exception as e:
            if "connection" in str(e).lower() or "refused" in str(e).lower():
                raise ConnectionError(
                    "Cannot connect to Ollama. Please ensure Ollama is running:\n"
                    "  1. Install: brew install ollama\n"
                    "  2. Start: ollama serve\n"
                    "  3. Pull model: ollama pull llama3.2"
                )
            raise RuntimeError(f"Review failed: {e}")
