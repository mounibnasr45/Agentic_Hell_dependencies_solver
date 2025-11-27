"""
Core CSP data models for dependency resolution.

This module defines the fundamental data structures used in constraint satisfaction
problem (CSP) formulation for Python package dependency resolution.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional
from collections import defaultdict
from packaging.version import Version, parse as parse_version
from packaging.specifiers import SpecifierSet


@dataclass
class VersionInterval:
    """
    Mathematical interval representation of version constraints.
    
    Represents version constraints as mathematical intervals with inclusive/exclusive bounds.
    This allows for efficient intersection operations and conflict detection.
    
    Attributes:
        min_version: Lower bound of the interval (None means no lower bound)
        max_version: Upper bound of the interval (None means no upper bound)
        include_min: Whether the lower bound is inclusive
        include_max: Whether the upper bound is inclusive
    
    Examples:
        >>> # Represents >=1.0.0
        >>> interval = VersionInterval(min_version=Version("1.0.0"), include_min=True)
        
        >>> # Represents >1.0.0,<2.0.0
        >>> interval = VersionInterval(
        ...     min_version=Version("1.0.0"), 
        ...     max_version=Version("2.0.0"),
        ...     include_min=False,
        ...     include_max=False
        ... )
    """
    
    min_version: Optional[Version] = None
    max_version: Optional[Version] = None
    include_min: bool = True
    include_max: bool = False

    @classmethod
    def from_specifier(cls, specifier: str) -> 'VersionInterval':
        """
        Create a VersionInterval from a PEP 440 version specifier string.
        
        Args:
            specifier: Version specifier string (e.g., ">=1.0.0,<2.0.0")
            
        Returns:
            VersionInterval representing the constraint
            
        Examples:
            >>> interval = VersionInterval.from_specifier(">=1.0.0,<2.0.0")
            >>> interval.min_version
            <Version('1.0.0')>
        """
        if not specifier or specifier == "*":
            return cls()
        
        spec_set = SpecifierSet(specifier)
        min_ver, max_ver = None, None
        include_min, include_max = True, False
        
        for spec in spec_set:
            if spec.operator == ">=":
                min_ver = parse_version(spec.version)
                include_min = True
            elif spec.operator == ">":
                min_ver = parse_version(spec.version)
                include_min = False
            elif spec.operator == "<=":
                max_ver = parse_version(spec.version)
                include_max = True
            elif spec.operator == "<":
                max_ver = parse_version(spec.version)
                include_max = False
            elif spec.operator == "==":
                min_ver = max_ver = parse_version(spec.version)
                include_min = include_max = True
        
        return cls(
            min_version=min_ver,
            max_version=max_ver,
            include_min=include_min,
            include_max=include_max
        )

    def contains(self, version: Version) -> bool:
        """
        Check if a version falls within this interval.
        
        Args:
            version: The version to check
            
        Returns:
            True if version is within the interval, False otherwise
        """
        if self.min_version is not None:
            if version < self.min_version:
                return False
            if version == self.min_version and not self.include_min:
                return False
        
        if self.max_version is not None:
            if version > self.max_version:
                return False
            if version == self.max_version and not self.include_max:
                return False
        
        return True

    def intersect(self, other: 'VersionInterval') -> 'VersionInterval':
        """
        Compute the intersection of two version intervals.
        
        Args:
            other: Another VersionInterval
            
        Returns:
            A new VersionInterval representing the intersection
            
        Examples:
            >>> i1 = VersionInterval.from_specifier(">=1.0.0")
            >>> i2 = VersionInterval.from_specifier("<2.0.0")
            >>> i3 = i1.intersect(i2)  # Results in [1.0.0, 2.0.0)
        """
        # Determine new minimum
        if self.min_version is None:
            new_min, new_include_min = other.min_version, other.include_min
        elif other.min_version is None:
            new_min, new_include_min = self.min_version, self.include_min
        else:
            if self.min_version > other.min_version:
                new_min, new_include_min = self.min_version, self.include_min
            elif self.min_version < other.min_version:
                new_min, new_include_min = other.min_version, other.include_min
            else:
                new_min = self.min_version
                new_include_min = self.include_min and other.include_min
        
        # Determine new maximum
        if self.max_version is None:
            new_max, new_include_max = other.max_version, other.include_max
        elif other.max_version is None:
            new_max, new_include_max = self.max_version, self.include_max
        else:
            if self.max_version < other.max_version:
                new_max, new_include_max = self.max_version, self.include_max
            elif self.max_version > other.max_version:
                new_max, new_include_max = other.max_version, other.include_max
            else:
                new_max = self.max_version
                new_include_max = self.include_max and other.include_max
        
        return VersionInterval(new_min, new_max, new_include_min, new_include_max)

    def is_empty(self) -> bool:
        """
        Check if the interval is empty (contains no valid versions).
        
        Returns:
            True if the interval is empty, False otherwise
        """
        if self.min_version is None or self.max_version is None:
            return False
        
        if self.min_version > self.max_version:
            return True
        
        if self.min_version == self.max_version:
            return not (self.include_min and self.include_max)
        
        return False

    def __repr__(self) -> str:
        """String representation of the interval."""
        left = "[" if self.include_min else "("
        right = "]" if self.include_max else ")"
        min_str = str(self.min_version) if self.min_version else "-∞"
        max_str = str(self.max_version) if self.max_version else "+∞"
        return f"{left}{min_str}, {max_str}{right}"


@dataclass
class PackageNode:
    """
    Represents a package as a CSP variable.
    
    Each package is a variable in the CSP with:
    - A domain of possible versions
    - Constraints from requirement specifiers
    - Dependencies that link to other packages
    
    Attributes:
        name: Package name (normalized to lowercase)
        domain: All available versions from PyPI
        constraints: Version interval constraints from requirements
        dependencies: Dict mapping version -> {dep_name: version_spec}
    """
    
    name: str
    domain: List[Version] = field(default_factory=list)
    constraints: List[VersionInterval] = field(default_factory=list)
    dependencies: Dict[str, Dict[str, str]] = field(default_factory=dict)

    def get_valid_domain(self) -> List[Version]:
        """
        Get the subset of domain that satisfies all constraints.
        
        Returns:
            List of versions that satisfy all constraints, sorted newest first
        """
        if not self.constraints:
            return self.domain
        
        # Intersect all constraints
        combined_interval = self.constraints[0]
        for constraint in self.constraints[1:]:
            combined_interval = combined_interval.intersect(constraint)
            if combined_interval.is_empty():
                return []
        
        # Filter domain
        return [v for v in self.domain if combined_interval.contains(v)]

    def add_constraint(self, specifier: str) -> None:
        """
        Add a new constraint from a version specifier.
        
        Args:
            specifier: PEP 440 version specifier string
        """
        if specifier and specifier != "*":
            constraint = VersionInterval.from_specifier(specifier)
            self.constraints.append(constraint)

    def __repr__(self) -> str:
        """String representation showing package name and valid domain size."""
        valid_count = len(self.get_valid_domain())
        total_count = len(self.domain)
        return f"PackageNode({self.name}, {valid_count}/{total_count} valid versions)"


@dataclass
class CSPState:
    """
    Complete state of the CSP problem.
    
    Represents the entire constraint satisfaction problem including:
    - All package variables
    - Current variable assignments
    - Constraint propagation graph
    
    Attributes:
        variables: Dict mapping package name to PackageNode
        assignment: Current partial/complete assignment of versions
        constraints_graph: Directed graph of constraint dependencies
    """
    
    variables: Dict[str, PackageNode] = field(default_factory=dict)
    assignment: Dict[str, Version] = field(default_factory=dict)
    constraints_graph: Dict[str, Set[str]] = field(
        default_factory=lambda: defaultdict(set)
    )

    def add_package(self, package: PackageNode) -> None:
        """
        Add a package to the CSP state.
        
        Args:
            package: PackageNode to add
        """
        self.variables[package.name] = package

    def add_constraint_edge(self, pkg1: str, pkg2: str) -> None:
        """
        Add a directed constraint edge between two packages.
        
        Args:
            pkg1: Source package name
            pkg2: Dependent package name
        """
        self.constraints_graph[pkg1].add(pkg2)

    def is_complete(self) -> bool:
        """Check if all variables have been assigned."""
        return len(self.assignment) == len(self.variables)

    def is_consistent(self) -> bool:
        """Check if current assignment satisfies all constraints."""
        for pkg_name, version in self.assignment.items():
            node = self.variables[pkg_name]
            if version not in node.get_valid_domain():
                return False
        return True

    def get_unassigned_variables(self) -> List[str]:
        """Get list of package names that haven't been assigned yet."""
        return [pkg for pkg in self.variables if pkg not in self.assignment]

    def __repr__(self) -> str:
        """String representation showing problem size and assignment progress."""
        total = len(self.variables)
        assigned = len(self.assignment)
        return f"CSPState({assigned}/{total} assigned, {len(self.constraints_graph)} constraint edges)"
