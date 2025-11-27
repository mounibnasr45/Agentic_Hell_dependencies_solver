"""
Advanced CSP manipulation examples.

Demonstrates manual control over the CSP solving process.
"""

import asyncio
from packaging.version import Version
from packaging.requirements import Requirement

from src.models import CSPState, PackageNode, VersionInterval
from src.fetchers import MetadataFetcher
from src.solvers import CSPSolver

print("=" * 70)
print("Advanced CSP Example: Manual Control")
print("=" * 70)

# Step 1: Create components
print("\n1. Creating components...")
fetcher = MetadataFetcher(max_concurrent=20, cache_ttl=7200)
solver = CSPSolver()

# Step 2: Define packages
packages = ['django', 'flask', 'requests', 'numpy']
print(f"2. Fetching metadata for {len(packages)} packages...")

# Step 3: Fetch metadata
metadata = asyncio.run(fetcher.fetch_multiple_packages(packages))

# Step 4: Build CSP state manually
print("3. Building CSP state...")
csp_state = CSPState()

for pkg_name in packages:
    meta = metadata.get(pkg_name, {})
    
    if "error" in meta:
        print(f"   ⚠️  Error fetching {pkg_name}: {meta['error']}")
        continue
    
    # Create node
    node = PackageNode(name=pkg_name)
    
    # Get all versions
    node.domain = fetcher.get_versions_from_metadata(meta)
    
    # Add custom constraints
    if pkg_name == 'django':
        node.add_constraint(">=4.0,<5.0")
    elif pkg_name == 'flask':
        node.add_constraint(">=2.0")
    elif pkg_name == 'requests':
        node.add_constraint(">=2.25")
    elif pkg_name == 'numpy':
        node.add_constraint(">=1.20,<2.0")
    
    # Add to state
    csp_state.add_package(node)
    
    valid_count = len(node.get_valid_domain())
    total_count = len(node.domain)
    print(f"   ✓ {pkg_name}: {valid_count}/{total_count} valid versions")

# Step 5: Add constraint edges (manual dependency graph)
print("\n4. Adding constraint edges...")
csp_state.add_constraint_edge('django', 'requests')
csp_state.add_constraint_edge('flask', 'requests')
print(f"   Added {len(csp_state.constraints_graph)} constraint edges")

# Step 6: Check state before solving
print("\n5. CSP State Summary:")
print(f"   Variables: {len(csp_state.variables)}")
print(f"   Constraint edges: {sum(len(v) for v in csp_state.constraints_graph.values())}")
print(f"   Complete: {csp_state.is_complete()}")
print(f"   Consistent: {csp_state.is_consistent()}")

# Step 7: Solve
print("\n6. Solving CSP...")
solution = solver.solve_advanced(csp_state)

# Step 8: Results
print("\n" + "=" * 70)
if solution:
    print("✅ SOLUTION FOUND")
    print("=" * 70)
    for pkg, version in sorted(solution.items()):
        print(f"  {pkg:20} {version}")
    
    print("\n" + "-" * 70)
    print("Statistics:")
    print("-" * 70)
    solver.print_statistics()
else:
    print("❌ NO SOLUTION")
    print("=" * 70)
    print("The constraints are over-constrained.")
    print("\nSolver Statistics:")
    solver.print_statistics()

# Step 9: Analyze domains
print("\n" + "=" * 70)
print("Domain Analysis:")
print("=" * 70)

for pkg_name, node in csp_state.variables.items():
    valid = node.get_valid_domain()
    print(f"\n{pkg_name}:")
    print(f"  Total versions: {len(node.domain)}")
    print(f"  Valid versions: {len(valid)}")
    print(f"  Constraints: {[str(c) for c in node.constraints]}")
    
    if valid:
        print(f"  Top 3 candidates: {[str(v) for v in valid[:3]]}")
    else:
        print(f"  ⚠️  Empty domain - over-constrained!")

print("\n" + "=" * 70)
print("Example Complete")
print("=" * 70)
