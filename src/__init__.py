"""
CSP Dependency Resolver - A constraint satisfaction approach to Python dependency resolution.
"""

__version__ = "1.0.0"
__author__ = "Your Name"

from .models.csp_models import VersionInterval, PackageNode, CSPState
from .solvers.csp_solver import CSPSolver
from .fetchers.metadata_fetcher import MetadataFetcher
from .agents.ollama_wrapper import OllamaChatModel
from .agents.workflow import create_workflow, resolve_dependencies

__all__ = [
    "VersionInterval",
    "PackageNode",
    "CSPState",
    "CSPSolver",
    "MetadataFetcher",
    "OllamaChatModel",
    "create_workflow",
    "resolve_dependencies",
]
