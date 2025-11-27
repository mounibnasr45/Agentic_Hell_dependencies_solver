"""
Unit tests for CSP models.
"""

import pytest
from packaging.version import Version

from src.models import VersionInterval, PackageNode, CSPState


class TestVersionInterval:
    def test_from_specifier_simple(self):
        interval = VersionInterval.from_specifier(">=1.0.0")
        assert interval.min_version == Version("1.0.0")
        assert interval.include_min == True
        assert interval.max_version is None
    
    def test_from_specifier_range(self):
        interval = VersionInterval.from_specifier(">=1.0.0,<2.0.0")
        assert interval.min_version == Version("1.0.0")
        assert interval.max_version == Version("2.0.0")
        assert interval.include_min == True
        assert interval.include_max == False
    
    def test_contains(self):
        interval = VersionInterval.from_specifier(">=1.0.0,<2.0.0")
        assert interval.contains(Version("1.5.0")) == True
        assert interval.contains(Version("2.0.0")) == False
        assert interval.contains(Version("0.9.0")) == False
    
    def test_intersect(self):
        i1 = VersionInterval.from_specifier(">=1.0.0")
        i2 = VersionInterval.from_specifier("<2.0.0")
        i3 = i1.intersect(i2)
        
        assert i3.min_version == Version("1.0.0")
        assert i3.max_version == Version("2.0.0")
        assert i3.contains(Version("1.5.0"))
    
    def test_is_empty(self):
        interval = VersionInterval(
            min_version=Version("2.0.0"),
            max_version=Version("1.0.0")
        )
        assert interval.is_empty() == True


class TestPackageNode:
    def test_creation(self):
        node = PackageNode(name="django")
        assert node.name == "django"
        assert len(node.domain) == 0
        assert len(node.constraints) == 0
    
    def test_add_constraint(self):
        node = PackageNode(name="django")
        node.domain = [Version("4.2.0"), Version("4.1.0"), Version("3.2.0")]
        node.add_constraint(">=4.0")
        
        valid = node.get_valid_domain()
        assert Version("4.2.0") in valid
        assert Version("4.1.0") in valid
        assert Version("3.2.0") not in valid
    
    def test_get_valid_domain(self):
        node = PackageNode(name="requests")
        node.domain = [
            Version("2.31.0"),
            Version("2.30.0"),
            Version("2.25.0"),
            Version("2.20.0")
        ]
        node.add_constraint(">=2.25.0,<2.31.0")
        
        valid = node.get_valid_domain()
        assert len(valid) == 2
        assert Version("2.30.0") in valid
        assert Version("2.25.0") in valid


class TestCSPState:
    def test_creation(self):
        state = CSPState()
        assert len(state.variables) == 0
        assert len(state.assignment) == 0
    
    def test_add_package(self):
        state = CSPState()
        node = PackageNode(name="django")
        state.add_package(node)
        
        assert "django" in state.variables
        assert state.variables["django"] == node
    
    def test_add_constraint_edge(self):
        state = CSPState()
        state.add_constraint_edge("django", "asgiref")
        
        assert "asgiref" in state.constraints_graph["django"]
    
    def test_is_complete(self):
        state = CSPState()
        node1 = PackageNode(name="django")
        node2 = PackageNode(name="requests")
        state.add_package(node1)
        state.add_package(node2)
        
        assert state.is_complete() == False
        
        state.assignment["django"] = Version("4.2.0")
        state.assignment["requests"] = Version("2.31.0")
        
        assert state.is_complete() == True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
