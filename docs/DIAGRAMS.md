# 🎨 Architecture & Workflow Diagrams

## System Architecture

### Layer Architecture

```
┌───────────────────────────────────────────────────────────────┐
│                     PRESENTATION LAYER                         │
│                                                                │
│    ┌─────────┐    ┌─────────┐    ┌─────────┐                 │
│    │   CLI   │    │ Jupyter │    │   API   │                 │
│    └─────────┘    └─────────┘    └─────────┘                 │
└───────────────────────────┬───────────────────────────────────┘
                            │
┌───────────────────────────▼───────────────────────────────────┐
│                   ORCHESTRATION LAYER                          │
│                                                                │
│    ┌──────────────────────────────────────────┐               │
│    │         LangGraph Workflow               │               │
│    │  ┌────────┐   ┌────────┐   ┌────────┐   │               │
│    │  │ Agent  │──▶│ Tools  │──▶│  End   │   │               │
│    │  │  Node  │◀──│  Node  │   │ State  │   │               │
│    │  └────────┘   └────────┘   └────────┘   │               │
│    └──────────────────────────────────────────┘               │
└───────────────────────────┬───────────────────────────────────┘
                            │
┌───────────────────────────▼───────────────────────────────────┐
│                   APPLICATION LAYER                            │
│                                                                │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐     │
│  │   CSP    │  │  Tools   │  │ Metadata │  │  Models  │     │
│  │  Solver  │  │ (analyze,│  │ Fetcher  │  │  (CSP)   │     │
│  │          │  │  detect, │  │          │  │          │     │
│  │          │  │  solve)  │  │          │  │          │     │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘     │
└───────────────────────────┬───────────────────────────────────┘
                            │
┌───────────────────────────▼───────────────────────────────────┐
│                  INFRASTRUCTURE LAYER                          │
│                                                                │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐     │
│  │  Ollama  │  │   PyPI   │  │  Cache   │  │  Config  │     │
│  │  Client  │  │ JSON API │  │  (TTL)   │  │  (.env)  │     │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘     │
└───────────────────────────────────────────────────────────────┘
```

---

## Workflow State Machine

### LangGraph Flow

```
                        START
                          │
                          │ Initialize state:
                          │ - messages: [HumanMessage]
                          │ - requirements: "..."
                          ▼
                  ┌───────────────┐
            ┌────▶│  Agent Node   │◀────┐
            │     └───────────────┘     │
            │            │              │
            │            │ Decide       │
            │            ▼              │
            │     ┌──────────────┐     │
            │     │ has_tool_    │     │
            │     │   calls?     │     │
            │     └──────────────┘     │
            │         │      │         │
            │        YES     NO        │
            │         │      │         │
            │         │      └────────────────┐
            │         ▼                       │
            │  ┌──────────────┐              │
            └──│  Tools Node  │              │
               └──────────────┘              │
                                             ▼
                                        ┌─────────┐
                                        │   END   │
                                        └─────────┘
```

---

## Complete Resolution Flow

### Stage-by-Stage Execution

```
┌─────────────────────────────────────────────────────────────┐
│                        STAGE 1                               │
│                  Requirements Analysis                       │
│                                                              │
│  User Input: "django>=4.0\nrequests>=2.25"                  │
│                       │                                      │
│                       ▼                                      │
│              ┌────────────────┐                             │
│              │ Parse Reqs     │                             │
│              │ • Split lines  │                             │
│              │ • Filter empty │                             │
│              │ • Parse each   │                             │
│              └────────┬───────┘                             │
│                       │                                      │
│                       ▼                                      │
│              ┌────────────────┐                             │
│              │ Fetch Metadata │                             │
│              │ • Async calls  │                             │
│              │ • 10 parallel  │                             │
│              │ • Cache hits   │                             │
│              └────────┬───────┘                             │
│                       │                                      │
│                       ▼                                      │
│              ┌────────────────┐                             │
│              │ Build CSP      │                             │
│              │ • Create nodes │                             │
│              │ • Add domains  │                             │
│              │ • Apply constr │                             │
│              └────────┬───────┘                             │
│                       │                                      │
│                       ▼                                      │
│         Output: CSPState with 2 packages                    │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                        STAGE 2                               │
│                   Conflict Detection                         │
│                                                              │
│  Input: CSPState from Stage 1                               │
│                       │                                      │
│                       ▼                                      │
│              ┌────────────────┐                             │
│              │ Check Domains  │                             │
│              │ For each pkg:  │                             │
│              │ • Get valid    │                             │
│              │ • Check empty  │                             │
│              │ • Classify     │                             │
│              └────────┬───────┘                             │
│                       │                                      │
│                       ▼                                      │
│         Output: {"conflicts_found": 0}                      │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                        STAGE 3                               │
│                    CSP Resolution                            │
│                                                              │
│  Input: CSPState (arc consistent)                           │
│                       │                                      │
│                       ▼                                      │
│              ┌────────────────┐                             │
│              │ AC-3 Algorithm │                             │
│              │ • Build queue  │                             │
│              │ • Revise arcs  │                             │
│              │ • Reduce doms  │                             │
│              └────────┬───────┘                             │
│                       │                                      │
│                       ▼                                      │
│              ┌────────────────┐                             │
│              │ Backtracking   │                             │
│              │ • Select var   │                             │
│              │   (MRV)        │                             │
│              │ • Try values   │                             │
│              │ • Recurse      │                             │
│              └────────┬───────┘                             │
│                       │                                      │
│                       ▼                                      │
│         Output: {django: 4.2.7, requests: 2.31.0}          │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                        STAGE 4                               │
│                   Result Synthesis                           │
│                                                              │
│  Input: All tool results                                    │
│                       │                                      │
│                       ▼                                      │
│              ┌────────────────┐                             │
│              │ LLM Summary    │                             │
│              │ • Interpret    │                             │
│              │ • Format       │                             │
│              │ • Present      │                             │
│              └────────┬───────┘                             │
│                       │                                      │
│                       ▼                                      │
│         Output: "Solution found! Install with..."           │
└─────────────────────────────────────────────────────────────┘
```

---

## Data Flow Diagram

### Package → Solution Flow

```
┌──────────────┐
│ requirements │  "django>=4.0\nrequests>=2.25"
│   .txt       │
└──────┬───────┘
       │
       ▼
┌──────────────────────────────────────────┐
│      Parse & Normalize                   │
│  ["django>=4.0", "requests>=2.25"]       │
└──────┬───────────────────────────────────┘
       │
       ├─────────────────┬──────────────────┐
       ▼                 ▼                  ▼
┌─────────────┐   ┌─────────────┐   ┌─────────────┐
│ PyPI API    │   │ PyPI API    │   │  (parallel) │
│ /django     │   │ /requests   │   │             │
└──────┬──────┘   └──────┬──────┘   └─────────────┘
       │                 │
       └────────┬────────┘
                │
                ▼
┌───────────────────────────────────────────┐
│         Metadata Dict                     │
│  {django: {...}, requests: {...}}         │
└───────────────┬───────────────────────────┘
                │
                ▼
┌───────────────────────────────────────────┐
│         Build CSP State                   │
│                                           │
│  variables = {                            │
│    'django': PackageNode(                 │
│      domain=[4.2.7, 4.2.6, ...],         │
│      constraints=[>=4.0]                  │
│    ),                                     │
│    'requests': PackageNode(...)           │
│  }                                        │
└───────────────┬───────────────────────────┘
                │
                ▼
┌───────────────────────────────────────────┐
│         CSP Solver                        │
│                                           │
│  1. AC-3: Reduce domains                 │
│  2. Backtrack: Find assignment           │
│     • django = 4.2.7                     │
│     • requests = 2.31.0                  │
└───────────────┬───────────────────────────┘
                │
                ▼
┌───────────────────────────────────────────┐
│         Solution                          │
│                                           │
│  {                                        │
│    "packages": {                          │
│      "django": "4.2.7",                   │
│      "requests": "2.31.0"                 │
│    },                                     │
│    "install_command": "pip install ..."   │
│  }                                        │
└───────────────────────────────────────────┘
```

---

## Component Interaction Diagram

### How Components Talk to Each Other

```
┌─────────────────────────────────────────────────────────────┐
│                      User Request                            │
│            "Resolve: django>=4.0, requests>=2.25"            │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
           ┌───────────────────────────────┐
           │   LangGraph Workflow          │
           │   (State Machine)             │
           └───────────────┬───────────────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
              ▼            ▼            ▼
         ┌────────┐  ┌─────────┐  ┌─────────┐
         │ Agent  │  │ Tools   │  │ Router  │
         │ Node   │  │ Node    │  │         │
         └────┬───┘  └────┬────┘  └─────────┘
              │           │
              │ "Call     │ Execute
              │  tool"    │ tool
              │           │
              └───────────┤
                          │
         ┌────────────────┼─────────────────┐
         │                │                 │
         ▼                ▼                 ▼
    ┌─────────┐    ┌──────────┐    ┌──────────┐
    │ analyze │    │ detect   │    │  solve   │
    │  _deps  │    │_conflicts│    │  _csp    │
    └────┬────┘    └────┬─────┘    └────┬─────┘
         │              │               │
         │              │               │
    ┌────▼────┐    ┌────▼────┐    ┌────▼────┐
    │ Fetcher │    │  State  │    │ Solver  │
    │         │    │ Checker │    │ (AC-3 + │
    │         │    │         │    │  BT)    │
    └────┬────┘    └────┬────┘    └────┬────┘
         │              │               │
         │              │               │
    ┌────▼─────┐        │          ┌────▼────┐
    │   PyPI   │        │          │   CSP   │
    │   API    │        │          │  State  │
    └──────────┘        │          └─────────┘
                        │
                   ┌────▼────┐
                   │   CSP   │
                   │  State  │
                   └─────────┘
```

---

## Module Dependencies

### Import Graph

```
┌────────────────┐
│     main       │
│  (entry point) │
└───────┬────────┘
        │
        ├─────────────────┬─────────────────┐
        │                 │                 │
        ▼                 ▼                 ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│    agents    │  │    models    │  │    utils     │
│  • workflow  │  │  • csp_models│  │  • config    │
│  • tools     │  └──────────────┘  │  • logger    │
│  • ollama    │                    └──────────────┘
└──────┬───────┘
       │
       ├─────────────────┬─────────────────┐
       │                 │                 │
       ▼                 ▼                 ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   solvers    │  │   fetchers   │  │    models    │
│  • csp_solver│  │  • metadata  │  │  (already    │
└──────────────┘  └──────────────┘  │   imported)  │
                                    └──────────────┘
```

---

## Version Interval Operations

### Constraint Intersection Example

```
Constraint 1: django >= 4.0
┌─────────────────────────────────────────────────────────────┐
│         [4.0.0 ───────────────────────────────────────▶ +∞  │
└─────────────────────────────────────────────────────────────┘

Constraint 2: django < 5.0
┌─────────────────────────────────────────────────────────────┐
│  -∞ ◀───────────────────────────────────────────) 5.0.0     │
└─────────────────────────────────────────────────────────────┘

Intersection: [4.0.0, 5.0.0)
┌─────────────────────────────────────────────────────────────┐
│         [4.0.0 ──────────────────────────────────) 5.0.0    │
└─────────────────────────────────────────────────────────────┘

Valid versions in domain: [4.2.7, 4.2.6, 4.2.5, ..., 4.0.0]
```

---

## Backtracking Search Tree

### Example Search Process

```
                        {}
                        │
                        │ Select: django (MRV: 23 versions)
                        ▼
                   django=4.2.7
                        │
                        │ Select: requests (MRV: 45 versions)
                        ▼
              django=4.2.7, requests=2.31.0
                        │
                        │ All assigned?
                        ▼
                    ✅ SOLUTION FOUND!

If conflict occurred:
                        {}
                        │
                        ▼
                   django=4.2.7
                        │
                        ├──────────┬──────────┐
                        │          │          │
                   req=2.31    req=2.30   req=2.29
                        │          │          │
                    ✅ Success  ❌ Fail    (not tried)
```

---

## Caching Strategy

### Multi-Level Cache

```
┌─────────────────────────────────────────────────────────────┐
│                     Request: django                          │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │ L1: Memory  │
                    │ Cache (TTL) │
                    └──────┬──────┘
                           │
                      Hit? │ No
                           ▼
                    ┌─────────────┐
                    │ L2: Network │
                    │ (PyPI API)  │
                    └──────┬──────┘
                           │
                           │ Store in L1
                           ▼
                    ┌─────────────┐
                    │   Return    │
                    │  Metadata   │
                    └─────────────┘

Cache Entry Structure:
{
  "metadata:django": (
    {
      "info": {...},
      "releases": {...}
    },
    timestamp: 1697123456.789  # Unix time
  )
}

TTL Check:
if (current_time - timestamp) > cache_ttl:
    # Expired, fetch fresh
else:
    # Valid, return cached
```

---

## Error Propagation

### How Errors Flow Through System

```
┌─────────────────────────────────────────────────────────────┐
│                    Network Error                             │
│              (PyPI API unreachable)                          │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
                ┌──────────────────────┐
                │  MetadataFetcher     │
                │  • Catch exception   │
                │  • Return error dict │
                └──────────┬───────────┘
                           │
                           ▼
                ┌──────────────────────┐
                │  analyze_dependencies│
                │  • Check for errors  │
                │  • Skip package      │
                │  • Continue others   │
                └──────────┬───────────┘
                           │
                           ▼
                ┌──────────────────────┐
                │  Tool Result         │
                │  {                   │
                │    "status": "partial│
                │    "warnings": [...]  │
                │  }                   │
                └──────────┬───────────┘
                           │
                           ▼
                ┌──────────────────────┐
                │  Agent (LLM)         │
                │  • Interpret warning │
                │  • Explain to user   │
                └──────────┬───────────┘
                           │
                           ▼
                ┌──────────────────────┐
                │  User Message        │
                │  "Could not fetch 2  │
                │   packages. Please   │
                │   check network."    │
                └──────────────────────┘
```

---

## Performance Timeline

### Typical Execution Breakdown

```
Time (seconds)
0.0 ├─ START
    │
0.1 ├─ Parse requirements
    │
2.5 ├─ Fetch metadata (async)
    │  ├─ pkg1: 0.5s
    │  ├─ pkg2: 0.4s
    │  ├─ pkg3: 0.6s  (parallel)
    │  ├─ pkg4: 0.5s
    │  └─ pkg5: 0.5s
    │
2.6 ├─ Build CSP state
    │
3.1 ├─ AC-3 propagation
    │
4.3 ├─ Backtracking search
    │  ├─ Assignment 1
    │  ├─ Assignment 2
    │  └─ Solution!
    │
4.4 ├─ Format result
    │
4.5 └─ END

Total: 4.5 seconds for 5 packages
```

---

**Note**: These diagrams are text-based for universal compatibility. For production documentation, consider using:
- Mermaid.js for interactive diagrams
- PlantUML for UML diagrams
- Draw.io for custom visuals
