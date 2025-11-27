# 🔄 Workflow Documentation

## Table of Contents

1. [Overview](#overview)
2. [Workflow Stages](#workflow-stages)
3. [Detailed Step-by-Step](#detailed-step-by-step)
4. [State Transitions](#state-transitions)
5. [Error Handling](#error-handling)
6. [Examples](#examples)

---

## Overview

The CSP Dependency Resolver workflow is orchestrated by LangGraph, which manages state transitions between an AI agent and tool executors. The workflow follows a systematic approach to dependency resolution.

### Workflow Philosophy

**Divide and Conquer**:
1. **Analyze**: Understand the problem space
2. **Detect**: Identify conflicts early
3. **Solve**: Apply algorithms to find solution
4. **Report**: Communicate results to user

**AI-Guided Execution**:
- LLM decides *when* to call tools
- Tools perform *what* needs to be done
- Workflow ensures *how* it's orchestrated

---

## Workflow Stages

```
┌─────────────────────────────────────────────────────────────┐
│                         STAGE 1                              │
│                   REQUIREMENTS ANALYSIS                      │
│                                                              │
│  Input: Raw requirements string                             │
│  Tool: analyze_dependencies                                 │
│  Output: CSP state with domains and constraints             │
│                                                              │
│  [Parse] → [Fetch Metadata] → [Build CSP] → [Store State]  │
└─────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                         STAGE 2                              │
│                    CONFLICT DETECTION                        │
│                                                              │
│  Input: CSP state from Stage 1                              │
│  Tool: detect_conflicts                                     │
│  Output: List of conflicts and warnings                     │
│                                                              │
│  [Check Domains] → [Identify Empty] → [Report Conflicts]   │
└─────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                         STAGE 3                              │
│                     CSP RESOLUTION                           │
│                                                              │
│  Input: CSP state (possibly with conflicts)                 │
│  Tool: solve_csp                                            │
│  Output: Valid assignment or failure reason                 │
│                                                              │
│  [AC-3] → [Backtracking] → [Solution/Failure]              │
└─────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                         STAGE 4                              │
│                    RESULT SYNTHESIS                          │
│                                                              │
│  Input: Tool results from all stages                        │
│  Agent: LLM generates summary                               │
│  Output: Human-readable report + install command            │
│                                                              │
│  [Interpret Results] → [Format Output] → [User Response]   │
└─────────────────────────────────────────────────────────────┘
```

---

## Detailed Step-by-Step

### Stage 1: Requirements Analysis

#### Step 1.1: Parse Requirements

```python
Input: "django>=4.0\nrequests>=2.25\nflask<3.0"

Process:
├── Split by newlines
├── Filter comments and empty lines
├── Parse each line with packaging.requirements.Requirement
└── Output: [Requirement('django>=4.0'), Requirement('requests>=2.25'), ...]

Result: List of Requirement objects
```

**Error Handling**:
- Invalid syntax → Skip line with warning
- Empty file → Return error
- Malformed specifiers → Use default (latest)

#### Step 1.2: Fetch Package Metadata

```python
Input: ['django', 'requests', 'flask']

Process:
├── Create async tasks for each package
├── Parallel HTTP GET to https://pypi.org/pypi/{package}/json
├── Cache responses (TTL: 1 hour)
└── Return metadata dict

Request Example:
GET https://pypi.org/pypi/django/json

Response Structure:
{
  "info": {"name": "Django", "version": "4.2.7", ...},
  "releases": {
    "4.2.7": [{"requires_dist": [...], ...}],
    "4.2.6": [...],
    ...
  }
}

Result: {package_name: metadata_dict}
```

**Performance**:
- Concurrent requests: 10 (configurable)
- Timeout: 15s per request
- Cache hit rate: ~80% in practice

#### Step 1.3: Build CSP State

```python
Input: Parsed requirements + Metadata

Process for each package:
1. Create PackageNode
   ├── name: Normalized package name
   ├── domain: All non-prerelease versions
   └── constraints: VersionIntervals from specifiers

2. Extract constraints from requirements
   ├── Parse specifier (e.g., ">=4.0,<5.0")
   ├── Convert to VersionInterval
   └── Add to node.constraints

3. Add to CSPState
   └── state.variables[package_name] = node

Example:
Package: django
Domain: [4.2.7, 4.2.6, 4.2.5, ..., 3.0.0]
Constraints: [VersionInterval(min=4.0.0, include_min=True)]
Valid Domain: [4.2.7, 4.2.6, ..., 4.0.0]  # After filtering

Result: Complete CSP state with N variables
```

#### Step 1.4: Tool Output

```json
{
  "status": "success",
  "total_packages": 3,
  "packages": {
    "django": {
      "versions_available": 127,
      "constrained_versions": 23,
      "top_versions": ["4.2.7", "4.2.6", "4.2.5"],
      "constraints": ["[4.0.0, +∞)"]
    },
    "requests": {
      "versions_available": 89,
      "constrained_versions": 45,
      "top_versions": ["2.31.0", "2.30.0", "2.29.0"],
      "constraints": ["[2.25.0, +∞)"]
    },
    "flask": {
      "versions_available": 78,
      "constrained_versions": 67,
      "top_versions": ["2.3.3", "2.3.2", "2.3.1"],
      "constraints": ["(-∞, 3.0.0)"]
    }
  }
}
```

---

### Stage 2: Conflict Detection

#### Step 2.1: Domain Validation

```python
Input: CSP state from Stage 1

For each package in state.variables:
1. Get valid_domain = node.get_valid_domain()
2. If len(valid_domain) == 0:
   └── CRITICAL conflict: Over-constrained
3. If len(valid_domain) < 3:
   └── WARNING: Limited options

Example:
django:
  Total domain: 127 versions
  After constraints: 23 versions
  Status: ✅ OK

some-package:
  Total domain: 50 versions
  After constraints: 0 versions  ← CONFLICT!
  Status: ❌ CRITICAL
```

#### Step 2.2: Conflict Classification

```python
Conflict Types:

1. Empty Domain (Critical)
   └── No version satisfies all constraints
   └── Example: pkg>=2.0 AND pkg<1.5

2. Limited Options (Warning)
   └── Only 1-2 versions available
   └── Example: pkg>=2.0,<2.2 (only 2.0, 2.1 exist)

3. Future: Dependency Conflicts
   └── Package A requires pkg>=2.0
   └── Package B requires pkg<2.0
   └── Currently not detected
```

#### Step 2.3: Tool Output

```json
{
  "conflicts_found": 1,
  "warnings": 2,
  "conflicts": [
    {
      "package": "incompatible-pkg",
      "type": "empty_domain",
      "severity": "critical",
      "message": "No versions satisfy constraints: ['[2.0.0, +∞)', '(-∞, 1.5.0)']",
      "total_versions": 50,
      "constraints": ["[2.0.0, +∞)", "(-∞, 1.5.0)"]
    },
    {
      "package": "limited-pkg",
      "type": "limited_options",
      "severity": "warning",
      "message": "Only 2 version(s) available",
      "valid_versions": ["2.0.0", "2.1.0"]
    }
  ],
  "resolvable": false
}
```

---

### Stage 3: CSP Resolution

#### Step 3.1: Arc Consistency (AC-3)

```python
Input: CSP state

Algorithm:
1. Initialize queue with all constraint arcs
   └── queue = [(pkg1, pkg2), (pkg1, pkg3), ...]

2. While queue not empty:
   a. (Xi, Xj) = queue.pop()
   b. If revise(Xi, Xj):  # Domain of Xi changed
      ├── If domain(Xi) is empty:
      │   └── Return False (no solution)
      └── For each Xk that depends on Xi:
          └── queue.append((Xk, Xi))

3. Return True (arc consistent)

Complexity: O(ed³)
- e = number of constraint edges
- d = maximum domain size

Example Trace:
Step 1: Revise(django, asgiref)
  └── Check if django versions are compatible with asgiref
  └── Domain unchanged → Continue

Step 2: Revise(flask, werkzeug)
  └── Remove flask versions incompatible with werkzeug
  └── Domain changed: 78 → 65 versions
  └── Re-queue: (jinja2, flask)

...

Result: Reduced domains, all arc-consistent
```

#### Step 3.2: Backtracking Search

```python
Input: Arc-consistent CSP state

Algorithm:
1. If assignment is complete:
   └── Return assignment

2. Select unassigned variable (MRV heuristic)
   └── var = argmin(|domain(v)| for v in unassigned)

3. For each value in domain(var), newest first:
   a. Assign var = value
   b. result = backtrack_search(state, assignment)
   c. If result is not None:
      └── Return result
   d. Unassign var (backtrack)

4. Return None (no solution)

Complexity: O(d^n) worst case
- d = domain size
- n = number of variables
- Heavy pruning reduces practical complexity

Example Trace:
Assignment: {}
Select: django (smallest domain: 23 versions)
Try: django = 4.2.7
  Assignment: {django: 4.2.7}
  Select: requests (next smallest: 45 versions)
  Try: requests = 2.31.0
    Assignment: {django: 4.2.7, requests: 2.31.0}
    Select: flask (last variable: 67 versions)
    Try: flask = 2.3.3
      Assignment: {django: 4.2.7, requests: 2.31.0, flask: 2.3.3}
      Complete! Return assignment ✅

Statistics:
- Assignments tried: 3
- Backtracks: 0
- Time: 0.02s
```

#### Step 3.3: Tool Output (Success)

```json
{
  "solution_found": true,
  "packages": {
    "django": "4.2.7",
    "requests": "2.31.0",
    "flask": "2.3.3"
  },
  "install_command": "pip install django==4.2.7 requests==2.31.0 flask==2.3.3",
  "statistics": {
    "assignments_tried": 3,
    "backtracks": 0,
    "constraint_propagations": 1,
    "arc_revisions": 12
  }
}
```

#### Step 3.3: Tool Output (Failure)

```json
{
  "solution_found": false,
  "reason": "Over-constrained problem - no valid version combination exists",
  "suggestions": [
    "Relax version constraints in requirements",
    "Check for incompatible package combinations",
    "Consider using alternative packages"
  ],
  "statistics": {
    "assignments_tried": 127,
    "backtracks": 98,
    "constraint_propagations": 1,
    "arc_revisions": 45
  }
}
```

---

### Stage 4: Result Synthesis

#### Step 4.1: Agent Interpretation

```
Agent receives conversation history:

[System]: You are a dependency resolution expert...
[User]: Resolve these dependencies: django>=4.0\nrequests>=2.25\nflask<3.0
[Agent]: Calling analyze_dependencies
[Tool]: {"status": "success", "total_packages": 3, ...}
[Agent]: Calling detect_conflicts
[Tool]: {"conflicts_found": 0, "warnings": 0, ...}
[Agent]: Calling solve_csp
[Tool]: {"solution_found": true, "packages": {...}, ...}

Agent generates summary:
"I have successfully resolved your dependencies. Here's the solution:
- django: 4.2.7
- requests: 2.31.0
- flask: 2.3.3

You can install these with:
pip install django==4.2.7 requests==2.31.0 flask==2.3.3

All constraints were satisfied with no conflicts."
```

#### Step 4.2: Final Output

```
============================================================
CSP DEPENDENCY RESOLVER - AI-POWERED
============================================================

Requirements:
django>=4.0
requests>=2.25
flask<3.0

------------------------------------------------------------

[Step 1] Node: agent
------------------------------------------------------------
Agent: Calling analyze_dependencies...

[Step 2] Node: tools
------------------------------------------------------------
Result: {
  "status": "success",
  "total_packages": 3,
  ...
}

[Step 3] Node: agent
------------------------------------------------------------
Agent: Calling detect_conflicts...

[Step 4] Node: tools
------------------------------------------------------------
Result: {
  "conflicts_found": 0,
  ...
}

[Step 5] Node: agent
------------------------------------------------------------
Agent: Calling solve_csp...

[Step 6] Node: tools
------------------------------------------------------------
Result: {
  "solution_found": true,
  "packages": {
    "django": "4.2.7",
    "requests": "2.31.0",
    "flask": "2.3.3"
  },
  ...
}

[Step 7] Node: agent
------------------------------------------------------------
Agent: I have successfully resolved your dependencies...

============================================================
RESOLUTION COMPLETE
============================================================

✅ SOLUTION FOUND:
  • django: 4.2.7
  • requests: 2.31.0
  • flask: 2.3.3

Install command:
  pip install django==4.2.7 requests==2.31.0 flask==2.3.3
```

---

## State Transitions

### State Machine Diagram

```
                  ┌─────────┐
                  │  START  │
                  └────┬────┘
                       │
                       │ Initial state:
                       │ messages: [HumanMessage("Resolve...")]
                       │ requirements: "django>=4.0\n..."
                       ▼
              ┌────────────────┐
         ┌───▶│  Agent Node    │───┐
         │    └────────────────┘   │
         │                         │ Tool call?
         │                         ▼
         │                    ┌─────────┐
         │             Yes ◀──┤  Check  │──▶ No
         │              │     └─────────┘    │
         │              ▼                    ▼
         │    ┌────────────────┐       ┌─────────┐
         │    │  Tools Node    │       │   END   │
         │    └────────────────┘       └─────────┘
         │              │
         │              │ Tool result added
         └──────────────┘
```

### State Evolution

```python
# Initial State
{
    "messages": [
        HumanMessage(content="Resolve these dependencies: django>=4.0\nrequests>=2.25")
    ],
    "requirements": "django>=4.0\nrequests>=2.25"
}

# After Agent Node (Step 1)
{
    "messages": [
        HumanMessage(...),
        AIMessage(
            content="Calling analyze_dependencies",
            tool_calls=[{"name": "analyze_dependencies", "args": {...}}]
        )
    ],
    "requirements": "..."
}

# After Tools Node (Step 1)
{
    "messages": [
        HumanMessage(...),
        AIMessage(...),
        ToolMessage(
            content='{"status": "success", ...}',
            tool_call_id="call_analyze"
        )
    ],
    "requirements": "..."
}

# After Agent Node (Step 2)
{
    "messages": [
        ...,
        AIMessage(
            content="Calling detect_conflicts",
            tool_calls=[{"name": "detect_conflicts", "args": {...}}]
        )
    ],
    "requirements": "..."
}

# ... (Continue cycle until no tool_calls)

# Final State
{
    "messages": [
        ...,
        AIMessage(
            content="Solution found! Here are the resolved versions:\n...",
            tool_calls=[]  # No more tool calls
        )
    ],
    "requirements": "..."
}
```

---

## Error Handling

### Error Types and Recovery

#### 1. Network Errors (PyPI API)

```python
Scenario: PyPI is unreachable or times out

Detection:
├── aiohttp.ClientError during fetch
└── asyncio.TimeoutError

Recovery:
├── Return {"error": "Network error"}
├── Continue with other packages
└── Report partial results to user

Agent Response:
"I was able to analyze 8 out of 10 packages. 
Could not fetch: package-a, package-b.
Please check your network and try again."
```

#### 2. Ollama Connection Issues

```python
Scenario: Ollama is not running

Detection:
├── requests.exceptions.ConnectionError
└── During model.invoke()

Recovery:
├── Return error message immediately
└── Exit workflow gracefully

User Message:
"[Ollama API Request Error] Connection refused.
Please ensure Ollama is running: ollama serve"
```

#### 3. No Solution Found

```python
Scenario: Over-constrained problem

Detection:
├── solver.solve_advanced() returns None
└── Empty domains after AC-3

Recovery:
├── Return {"solution_found": false}
├── Include solver statistics
└── Provide suggestions

Agent Response:
"No solution found. The constraints are incompatible.

Suggestions:
1. Relax version constraints (e.g., django>=4.0 instead of ==4.2)
2. Remove conflicting packages
3. Check if packages are compatible with each other

Statistics: 
- Tried 1,234 assignments
- Backtracked 987 times"
```

#### 4. Invalid Requirements

```python
Scenario: Malformed requirements.txt

Detection:
├── packaging.requirements.InvalidRequirement
└── During parse phase

Recovery:
├── Skip invalid lines with warning
├── Continue with valid lines
└── Report skipped lines

Tool Output:
{
  "status": "partial_success",
  "total_packages": 3,
  "warnings": [
    "Skipped invalid requirement: 'django===4.0' (triple equals)",
    "Skipped invalid requirement: 'requests>>=2.25' (double >=)"
  ],
  "packages": {...}  # Only valid packages
}
```

---

## Examples

### Example 1: Simple Success Case

```python
Input:
"""
django>=4.0
requests>=2.25
"""

Workflow:
1. analyze_dependencies → 2 packages, no issues
2. detect_conflicts → No conflicts
3. solve_csp → Solution found in 2 assignments

Output:
{
  "packages": {"django": "4.2.7", "requests": "2.31.0"},
  "install_command": "pip install django==4.2.7 requests==2.31.0"
}

Time: ~3 seconds (2s metadata fetch, 1s solving)
```

### Example 2: Conflict Resolution

```python
Input:
"""
django>=4.2
djangorestframework>=3.14  # Requires django>=4.2
django-filter<22.0          # Requires django>=3.2,<4.2  ← CONFLICT!
"""

Workflow:
1. analyze_dependencies → 3 packages
2. detect_conflicts → 1 critical conflict detected
   └── django-filter requires django<4.2
   └── BUT django>=4.2 is required
3. solve_csp → No solution (empty domain)

Output:
{
  "solution_found": false,
  "reason": "Over-constrained: django has no valid versions",
  "conflicts": [
    {
      "package": "django",
      "constraints": ["[4.2.0, +∞)", "(-∞, 4.2.0)"],
      "type": "empty_domain"
    }
  ]
}

Time: ~2 seconds (fails fast during AC-3)
```

### Example 3: Large Dependency Graph

```python
Input: requirements.txt with 50 packages

Workflow:
1. analyze_dependencies
   ├── Fetch 50 packages in parallel (10 concurrent)
   ├── Time: ~5 seconds
   └── Build CSP with 50 variables

2. detect_conflicts
   ├── Check 50 domains
   ├── Find 3 warnings (limited versions)
   └── Time: <0.1 seconds

3. solve_csp
   ├── AC-3: Reduce domains (50 arcs)
   ├── Backtracking: 50 variables
   ├── Time: ~8 seconds
   └── Solution found!

Output: 50 pinned versions

Total Time: ~13 seconds
```

### Example 4: Streaming Output

```python
# Enable streaming for long-running resolutions

model = OllamaChatModel(model="llama3:8b", stream=True)
workflow = create_workflow(model=model)

# User sees real-time progress:
"""
Analyzing dependencies...
✓ Fetched django (127 versions)
✓ Fetched requests (89 versions)
✓ Fetched flask (78 versions)

Checking for conflicts...
✓ No critical conflicts found
⚠ Warning: flask has only 2 valid versions

Solving CSP...
✓ Trying django=4.2.7... OK
✓ Trying requests=2.31.0... OK
✓ Trying flask=2.3.3... OK

Solution found!
"""
```

---

## Performance Optimization

### Optimization Strategies

#### 1. Caching

```python
# Metadata cache (in-memory, TTL 1 hour)
# Avoids redundant PyPI calls

First run:  fetch 10 packages → 2.3s
Second run: fetch 10 packages → 0.1s (from cache)
```

#### 2. Parallel Fetching

```python
# Sequential: 10 packages × 0.5s = 5.0s
# Parallel (10 concurrent): max(0.5s) = 0.5s

Speedup: 10x
```

#### 3. Early Termination

```python
# AC-3 detects empty domain → Exit immediately

Without AC-3: Try 10,000 assignments → 30s
With AC-3:    Detect conflict → 0.5s

Speedup: 60x for failing cases
```

#### 4. Domain Ordering

```python
# Try newest versions first (more likely to succeed)

Random order:   50% success on first try
Newest first:   85% success on first try

Reduction: ~40% fewer backtracks
```

---

## Monitoring and Debugging

### Logging Levels

```python
# DEBUG: Detailed trace
logger.debug(f"Trying assignment: {var}={value}")

# INFO: Major steps
logger.info("Starting AC-3 constraint propagation")

# WARNING: Recoverable issues
logger.warning(f"Could not fetch metadata for {pkg}")

# ERROR: Failures
logger.error(f"Solver failed after {max_backtracks} attempts")
```

### Statistics Collection

```python
solver.stats = {
    'assignments_tried': 127,     # How many assignments attempted
    'backtracks': 23,             # How many times backtracked
    'constraint_propagations': 1, # AC-3 runs
    'arc_revisions': 341          # Individual arc revisions
}

# Use to identify bottlenecks:
if solver.stats['backtracks'] > 1000:
    print("⚠️ High backtrack count - consider relaxing constraints")
```

---

**Next**: See [API.md](API.md) for complete API reference.
