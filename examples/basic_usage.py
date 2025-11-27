"""
Basic usage examples for CSP Dependency Resolver.
"""

from src import resolve_dependencies

# Example 1: Simple requirements
print("=" * 70)
print("Example 1: Simple Requirements")
print("=" * 70)

requirements1 = """
django>=4.0
requests>=2.25
"""

solution1 = resolve_dependencies(requirements1, verbose=True)

if solution1:
    print("\n✅ Success!")
    print(f"Install: {solution1['install_command']}")
else:
    print("\n❌ No solution found")

print("\n" * 2)

# Example 2: Multiple packages
print("=" * 70)
print("Example 2: Data Science Stack")
print("=" * 70)

requirements2 = """
numpy>=1.20.0
pandas>=1.3.0
matplotlib>=3.4.0
scipy>=1.7.0
"""

solution2 = resolve_dependencies(requirements2, verbose=False)

if solution2:
    print("✅ Resolved data science stack:")
    for pkg, version in solution2['packages'].items():
        print(f"  • {pkg}: {version}")
else:
    print("❌ Could not resolve")

print("\n" * 2)

# Example 3: Web framework
print("=" * 70)
print("Example 3: Web Framework")
print("=" * 70)

requirements3 = """
flask>=2.0
flask-sqlalchemy>=2.5
flask-login>=0.6
"""

solution3 = resolve_dependencies(requirements3, verbose=False)

if solution3:
    print("✅ Resolved web framework:")
    for pkg, version in solution3['packages'].items():
        print(f"  • {pkg}: {version}")
    print(f"\nStats:")
    stats = solution3.get('statistics', {})
    for key, value in stats.items():
        print(f"  {key}: {value}")
else:
    print("❌ Could not resolve")
