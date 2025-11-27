"""
LangChain tools for dependency resolution workflow.

Defines callable tools that the AI agent can use:
- analyze_dependencies: Parse and analyze requirements
- detect_conflicts: Find version conflicts
- solve_csp: Solve the constraint satisfaction problem
"""

import json
import asyncio
from typing import Optional
from langchain_core.tools import tool
from packaging.requirements import Requirement

from ..models.csp_models import CSPState, PackageNode, VersionInterval
from ..fetchers.metadata_fetcher import MetadataFetcher
from ..solvers.csp_solver import CSPSolver


# Global state shared across tools
_current_csp_state: Optional[CSPState] = None
_metadata_fetcher = MetadataFetcher()
_csp_solver = CSPSolver()


def get_csp_state() -> Optional[CSPState]:
    """Get the current global CSP state."""
    return _current_csp_state


def set_csp_state(state: CSPState) -> None:
    """Set the global CSP state."""
    global _current_csp_state
    _current_csp_state = state


@tool
def analyze_dependencies(requirements: str) -> str:
    """
    Analyze Python package dependencies from requirements.
    
    Parses requirements, fetches package metadata from PyPI,
    and builds the initial CSP state with version domains and constraints.
    
    Args:
        requirements: Multi-line string of package requirements
                     (e.g., "django>=4.0\\nrequests>=2.25")
    
    Returns:
        JSON string with analysis results including:
        - Total packages analyzed
        - Available versions per package
        - Constrained versions after applying specifiers
        - Top 3 candidate versions
    """
    try:
        # Parse requirements
        parsed_reqs = []
        for line in requirements.strip().split('\n'):
            line = line.strip()
            if line and not line.startswith('#'):
                try:
                    parsed_reqs.append(Requirement(line))
                except Exception as e:
                    print(f"Warning: Could not parse requirement '{line}': {e}")
        
        if not parsed_reqs:
            return json.dumps({"error": "No valid requirements found"})
        
        initial_packages = [req.name.lower() for req in parsed_reqs]
        
        # Fetch metadata from PyPI
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        initial_metadata = loop.run_until_complete(
            _metadata_fetcher.fetch_multiple_packages(initial_packages)
        )
        
        # Build CSP state
        csp_state = CSPState()
        
        for pkg_name in initial_packages:
            metadata = initial_metadata.get(pkg_name, {})
            
            if "error" in metadata:
                print(f"Warning: Could not fetch metadata for '{pkg_name}': {metadata['error']}")
                continue
            
            # Create package node
            node = PackageNode(name=pkg_name)
            node.domain = _metadata_fetcher.get_versions_from_metadata(metadata)
            
            # Add constraints from requirements
            for req in parsed_reqs:
                if req.name.lower() == pkg_name and req.specifier:
                    constraint = VersionInterval.from_specifier(str(req.specifier))
                    node.constraints.append(constraint)
            
            csp_state.variables[pkg_name] = node
        
        # Store globally
        set_csp_state(csp_state)
        
        # Build result
        result = {
            "status": "success",
            "total_packages": len(csp_state.variables),
            "packages": {
                pkg: {
                    "versions_available": len(node.domain),
                    "constrained_versions": len(node.get_valid_domain()),
                    "top_versions": [str(v) for v in node.get_valid_domain()[:3]],
                    "constraints": [str(c) for c in node.constraints]
                }
                for pkg, node in csp_state.variables.items()
            }
        }
        
        return json.dumps(result, indent=2)
        
    except Exception as e:
        return json.dumps({"error": f"Analysis failed: {str(e)}"})


@tool
def detect_conflicts() -> str:
    """
    Detect version conflicts in the current CSP state.
    
    Identifies packages with empty valid domains (over-constrained)
    and reports conflict severity.
    
    Returns:
        JSON string with conflict information:
        - Number of conflicts found
        - List of conflicted packages with severity levels
        - Suggested resolution strategies
    """
    csp_state = get_csp_state()
    
    if csp_state is None:
        return json.dumps({
            "error": "No CSP state available. Run analyze_dependencies first."
        })
    
    conflicts = []
    
    for pkg_name, node in csp_state.variables.items():
        valid_domain = node.get_valid_domain()
        
        if not valid_domain:
            conflicts.append({
                "package": pkg_name,
                "type": "empty_domain",
                "severity": "critical",
                "message": f"No versions satisfy constraints: {[str(c) for c in node.constraints]}",
                "total_versions": len(node.domain),
                "constraints": [str(c) for c in node.constraints]
            })
        elif len(valid_domain) < 3:
            conflicts.append({
                "package": pkg_name,
                "type": "limited_options",
                "severity": "warning",
                "message": f"Only {len(valid_domain)} version(s) available",
                "valid_versions": [str(v) for v in valid_domain]
            })
    
    result = {
        "conflicts_found": len([c for c in conflicts if c["severity"] == "critical"]),
        "warnings": len([c for c in conflicts if c["severity"] == "warning"]),
        "conflicts": conflicts,
        "resolvable": all(c["severity"] != "critical" for c in conflicts)
    }
    
    return json.dumps(result, indent=2)


@tool
def solve_csp() -> str:
    """
    Solve the constraint satisfaction problem.
    
    Uses advanced CSP algorithms (AC-3 + backtracking) to find
    a valid assignment of package versions.
    
    Returns:
        JSON string with solution:
        - Whether solution was found
        - Package-to-version mapping
        - pip install command
        - Solver statistics
    """
    csp_state = get_csp_state()
    
    if csp_state is None:
        return json.dumps({
            "error": "No CSP state available. Run analyze_dependencies first."
        })
    
    # Attempt to solve
    solution = _csp_solver.solve_advanced(csp_state)
    
    if solution:
        result = {
            "solution_found": True,
            "packages": {pkg: str(ver) for pkg, ver in solution.items()},
            "install_command": "pip install " + " ".join([
                f"{p}=={v}" for p, v in solution.items()
            ]),
            "statistics": _csp_solver.get_statistics()
        }
    else:
        result = {
            "solution_found": False,
            "reason": "Over-constrained problem - no valid version combination exists",
            "suggestions": [
                "Relax version constraints in requirements",
                "Check for incompatible package combinations",
                "Consider using alternative packages"
            ],
            "statistics": _csp_solver.get_statistics()
        }
    
    return json.dumps(result, indent=2)


def create_tools():
    """
    Create list of tools for the agent.
    
    Returns:
        List of LangChain tool objects
    """
    return [analyze_dependencies, detect_conflicts, solve_csp]


def reset_state():
    """Reset the global CSP state (useful for testing)."""
    global _current_csp_state
    _current_csp_state = None
