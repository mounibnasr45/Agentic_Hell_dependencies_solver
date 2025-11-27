"""Configuration management."""

import os
from typing import Dict, Any, Optional


_config: Optional[Dict[str, Any]] = None


def load_config(config_dict: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Load configuration from environment variables or provided dict.
    
    Args:
        config_dict: Optional configuration dictionary
        
    Returns:
        Configuration dictionary
    """
    global _config
    
    if config_dict is not None:
        _config = config_dict
        return _config
    
    _config = {
        # Ollama settings
        "ollama": {
            "api_url": os.getenv("OLLAMA_API_URL", "http://localhost:11434"),
            "model": os.getenv("OLLAMA_MODEL", "llama3:8b"),
            "temperature": float(os.getenv("OLLAMA_TEMPERATURE", "0.0")),
            "timeout": int(os.getenv("OLLAMA_TIMEOUT", "180")),
        },
        
        # Metadata fetcher settings
        "fetcher": {
            "max_concurrent": int(os.getenv("FETCHER_MAX_CONCURRENT", "10")),
            "cache_ttl": int(os.getenv("FETCHER_CACHE_TTL", "3600")),
        },
        
        # Solver settings
        "solver": {
            "max_backtracks": int(os.getenv("SOLVER_MAX_BACKTRACKS", "10000")),
            "timeout": int(os.getenv("SOLVER_TIMEOUT", "300")),
        },
        
        # Logging
        "logging": {
            "level": os.getenv("LOG_LEVEL", "INFO"),
            "file": os.getenv("LOG_FILE", None),
        }
    }
    
    return _config


def get_config() -> Dict[str, Any]:
    """
    Get the current configuration, loading if necessary.
    
    Returns:
        Configuration dictionary
    """
    global _config
    if _config is None:
        _config = load_config()
    return _config


def update_config(updates: Dict[str, Any]) -> None:
    """
    Update configuration values.
    
    Args:
        updates: Dictionary of configuration updates
    """
    global _config
    if _config is None:
        _config = load_config()
    
    def deep_update(base: dict, updates: dict) -> None:
        for key, value in updates.items():
            if isinstance(value, dict) and key in base:
                deep_update(base[key], value)
            else:
                base[key] = value
    
    deep_update(_config, updates)
