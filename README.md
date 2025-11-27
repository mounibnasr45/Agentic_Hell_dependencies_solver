# 🚀 CSP Dependency Resolver

[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code Style: Black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

**AI-Powered Python Dependency Resolution using Constraint Satisfaction Problems (CSP)**

An intelligent system that resolves Python package dependencies using advanced CSP algorithms combined with local AI models (Ollama) and LangGraph workflows.

---

## 📋 Table of Contents

- [Features](#-features)
- [Architecture](#-architecture)
- [Installation](#-installation)
- [Quick Start](#-quick-start)
- [Usage](#-usage)
- [Project Structure](#-project-structure)
- [Configuration](#-configuration)
- [Documentation](#-documentation)
- [Examples](#-examples)
- [Contributing](#-contributing)
- [License](#-license)

---

## ✨ Features

### Core Capabilities

- **🧠 AI-Powered Resolution**: Uses local Ollama models (Llama3, Gemma, etc.) for intelligent decision-making
- **📊 CSP Algorithms**: Advanced constraint satisfaction with AC-3 and backtracking
- **⚡ Async Metadata Fetching**: Parallel PyPI API calls with caching
- **🔍 Conflict Detection**: Identifies version conflicts and over-constrained problems
- **🎯 Smart Heuristics**: MRV (Minimum Remaining Values) for efficient search
- **📈 Performance Tracking**: Detailed solver statistics and metrics

### Technical Highlights

- **Mathematical Intervals**: Version constraints as interval arithmetic
- **Constraint Propagation**: AC-3 algorithm for early conflict detection
- **LangGraph Workflow**: Structured AI agent workflow with tool calling
- **Modular Architecture**: Clean separation of concerns
- **Comprehensive Logging**: Structured logging with configurable levels

---

## 🏗️ Architecture

### High-Level Overview

```
┌─────────────────────────────────────────────────────────────┐
│                      USER INTERFACE                          │
│              (CLI / Jupyter Notebook / API)                  │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    LANGGRAPH WORKFLOW                        │
│  ┌──────────┐      ┌──────────┐      ┌──────────┐          │
│  │  Agent   │─────▶│  Tools   │─────▶│   End    │          │
│  │  Node    │◀─────│  Node    │      │  State   │          │
│  └──────────┘      └──────────┘      └──────────┘          │
└──────────────────────────┬──────────────────────────────────┘
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
         ▼                 ▼                 ▼
┌─────────────────┐ ┌─────────────┐ ┌─────────────┐
│ OLLAMA WRAPPER  │ │ CSP TOOLS   │ │  METADATA   │
│  • Chat Model   │ │ • Analyze   │ │  FETCHER    │
│  • Streaming    │ │ • Detect    │ │ • Async     │
│  • Tool Binding │ │ • Solve     │ │ • Cache     │
└─────────────────┘ └──────┬──────┘ └──────┬──────┘
                           │                │
                           ▼                ▼
                    ┌──────────────┐ ┌──────────────┐
                    │  CSP SOLVER  │ │  PYPI API    │
                    │  • AC-3      │ │  • JSON API  │
                    │  • Backtrack │ │  • Releases  │
                    │  • MRV       │ │  • Metadata  │
                    └──────────────┘ └──────────────┘
```

### Component Interaction Flow

```
1. User Input (requirements.txt)
   └─▶ LangGraph Workflow
       └─▶ Agent Node (Ollama LLM)
           └─▶ Decides: Call analyze_dependencies
               └─▶ Tool Node
                   └─▶ Parse requirements
                   └─▶ Fetch PyPI metadata (async)
                   └─▶ Build CSP state
                   └─▶ Return results to Agent
                       └─▶ Agent decides: Call detect_conflicts
                           └─▶ Tool Node
                               └─▶ Check domain validity
                               └─▶ Identify conflicts
                               └─▶ Return to Agent
                                   └─▶ Agent decides: Call solve_csp
                                       └─▶ Tool Node
                                           └─▶ Apply AC-3
                                           └─▶ Backtrack search
                                           └─▶ Return solution
                                               └─▶ Agent summarizes
                                                   └─▶ Final output
```

---

## 🔧 Installation

### Prerequisites

1. **Python 3.8+**
2. **Ollama** (for local LLM support)
   ```bash
   # Install Ollama
   curl -fsSL https://ollama.com/install.sh | sh
   
   # Pull a model
   ollama pull llama3:8b
   # or
   ollama pull gemma:2b
   ```

### Install from Source

```bash
# Clone the repository
git clone https://github.com/yourusername/csp-dependency-resolver.git
cd csp-dependency-resolver

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Or install in development mode
pip install -e .
```

### Install from PyPI (Future)

```bash
pip install csp-dependency-resolver
```

---

## 🚀 Quick Start

### Python Script

```python
from src import resolve_dependencies

# Define your requirements
requirements = """
django>=4.0
requests>=2.25
flask>=2.0
"""

# Resolve dependencies
solution = resolve_dependencies(requirements)

# Check the solution
if solution:
    print("Solution found!")
    print(solution['install_command'])
else:
    print("No solution - constraints are over-constrained")
```

### Jupyter Notebook

```python
# Import the resolver
from src import resolve_dependencies

# Resolve dependencies
resolve_dependencies("""
pandas>=1.3.0
numpy>=1.20.0
matplotlib>=3.4.0
""", verbose=True)
```

### Command Line (Future)

```bash
# Resolve from requirements file
csp-resolve requirements.txt

# Interactive mode
csp-resolve --interactive

# Specify model
csp-resolve requirements.txt --model gemma:2b
```

---

## 📖 Usage

### Basic Usage

```python
from src.agents.workflow import resolve_dependencies

# Simple requirements
requirements = "django>=4.0\nrequests>=2.25"
solution = resolve_dependencies(requirements)

print(solution['packages'])
# Output: {'django': '4.2.7', 'requests': '2.31.0'}
```

### Advanced Usage

```python
from src.models import CSPState, PackageNode
from src.fetchers import MetadataFetcher
from src.solvers import CSPSolver
import asyncio

# Create components
fetcher = MetadataFetcher(max_concurrent=20, cache_ttl=7200)
solver = CSPSolver()

# Fetch metadata
packages = ['django', 'flask', 'requests']
metadata = asyncio.run(fetcher.fetch_multiple_packages(packages))

# Build CSP state manually
csp_state = CSPState()
for pkg_name, meta in metadata.items():
    node = PackageNode(name=pkg_name)
    node.domain = fetcher.get_versions_from_metadata(meta)
    csp_state.add_package(node)

# Solve
solution = solver.solve_advanced(csp_state)
print(f"Solution: {solution}")

# Get statistics
solver.print_statistics()
```

### Using Custom Ollama Models

```python
from src.agents import OllamaChatModel, create_workflow

# Use a different model
model = OllamaChatModel(
    model="gemma:2b",
    temperature=0.0,
    stream=False
)

# Create workflow with custom model
workflow = create_workflow(model=model)

# Use it...
```

---

## 📁 Project Structure

```
csp-dependency-resolver/
│
├── src/                          # Source code
│   ├── __init__.py              # Package exports
│   ├── models/                   # Data models
│   │   ├── __init__.py
│   │   └── csp_models.py        # CSP data structures
│   ├── solvers/                  # CSP solvers
│   │   ├── __init__.py
│   │   └── csp_solver.py        # AC-3 + Backtracking
│   ├── fetchers/                 # Metadata fetchers
│   │   ├── __init__.py
│   │   └── metadata_fetcher.py  # PyPI API client
│   ├── agents/                   # AI agent components
│   │   ├── __init__.py
│   │   ├── ollama_wrapper.py    # Ollama LLM wrapper
│   │   ├── tools.py             # LangChain tools
│   │   └── workflow.py          # LangGraph workflow
│   └── utils/                    # Utilities
│       ├── __init__.py
│       ├── config.py            # Configuration
│       └── logger.py            # Logging
│
├── tests/                        # Test suite
│   ├── test_models.py
│   ├── test_solver.py
│   ├── test_fetcher.py
│   └── test_workflow.py
│
├── docs/                         # Documentation
│   ├── ARCHITECTURE.md          # Architecture details
│   ├── WORKFLOW.md              # Workflow explanation
│   ├── API.md                   # API reference
│   └── images/                  # Diagrams
│
├── examples/                     # Usage examples
│   ├── basic_usage.py
│   ├── advanced_csp.py
│   ├── custom_model.py
│   └── notebooks/
│       └── tutorial.ipynb
│
├── configs/                      # Configuration files
│   └── default.yaml
│
├── requirements.txt              # Dependencies
├── setup.py                      # Setup script
├── pyproject.toml               # Project metadata
├── .env.example                 # Environment template
├── .gitignore
├── LICENSE
└── README.md                    # This file
```

---

## ⚙️ Configuration

### Environment Variables

Create a `.env` file from `.env.example`:

```bash
cp .env.example .env
```

Edit `.env`:

```bash
# Ollama Configuration
OLLAMA_API_URL=http://localhost:11434
OLLAMA_MODEL=llama3:8b
OLLAMA_TEMPERATURE=0.0
OLLAMA_TIMEOUT=180

# Metadata Fetcher
FETCHER_MAX_CONCURRENT=10
FETCHER_CACHE_TTL=3600

# CSP Solver
SOLVER_MAX_BACKTRACKS=10000
SOLVER_TIMEOUT=300

# Logging
LOG_LEVEL=INFO
```

### Programmatic Configuration

```python
from src.utils import load_config, update_config

# Load default config
config = load_config()

# Update specific values
update_config({
    "ollama": {
        "model": "gemma:2b",
        "temperature": 0.2
    },
    "fetcher": {
        "max_concurrent": 20
    }
})
```

---

## 📚 Documentation

Detailed documentation is available in the `docs/` directory:

- **[ARCHITECTURE.md](docs/ARCHITECTURE.md)**: System architecture and design decisions
- **[WORKFLOW.md](docs/WORKFLOW.md)**: Detailed workflow explanation with examples
- **[API.md](docs/API.md)**: Complete API reference

### Key Concepts

#### 1. Version Intervals

Version constraints are represented as mathematical intervals:

```python
from src.models import VersionInterval

# >=1.0.0,<2.0.0 becomes [1.0.0, 2.0.0)
interval = VersionInterval.from_specifier(">=1.0.0,<2.0.0")

# Check if version is in interval
from packaging.version import Version
print(interval.contains(Version("1.5.0")))  # True
print(interval.contains(Version("2.0.0")))  # False
```

#### 2. CSP State

The entire problem is encapsulated in `CSPState`:

```python
from src.models import CSPState, PackageNode

state = CSPState()

# Add packages
node = PackageNode(name="django")
node.domain = [Version("4.0.0"), Version("4.1.0"), Version("4.2.0")]
state.add_package(node)

# Add constraint edges
state.add_constraint_edge("django", "asgiref")
```

#### 3. Solver Statistics

Track solver performance:

```python
from src.solvers import CSPSolver

solver = CSPSolver()
solution = solver.solve_advanced(csp_state)

stats = solver.get_statistics()
print(f"Assignments tried: {stats['assignments_tried']}")
print(f"Backtracks: {stats['backtracks']}")
```

---

## 💡 Examples

### Example 1: Simple Resolution

```python
from src import resolve_dependencies

solution = resolve_dependencies("django>=4.0\nrequests>=2.25")
print(solution['install_command'])
# Output: pip install django==4.2.7 requests==2.31.0
```

### Example 2: Conflict Detection

```python
# Over-constrained requirements
requirements = """
django>=4.0,<4.1
djangorestframework>=3.14  # Requires django>=4.2
"""

solution = resolve_dependencies(requirements)
# Output: No solution - constraints are incompatible
```

### Example 3: Custom Workflow

See `examples/` directory for more:

- `basic_usage.py`: Simple examples
- `advanced_csp.py`: Manual CSP manipulation
- `custom_model.py`: Using different LLM models
- `notebooks/tutorial.ipynb`: Interactive tutorial

---

## 🧪 Testing

Run tests:

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_solver.py

# Run with verbose output
pytest -v
```

---

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. **Fork the repository**
2. **Create a feature branch**: `git checkout -b feature/amazing-feature`
3. **Make your changes**
4. **Run tests**: `pytest`
5. **Format code**: `black src/`
6. **Commit**: `git commit -m 'Add amazing feature'`
7. **Push**: `git push origin feature/amazing-feature`
8. **Open a Pull Request**

### Development Setup

```bash
# Install development dependencies
pip install -r requirements.txt
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install
```

---

## 🐛 Troubleshooting

### Ollama Connection Issues

```python
from src.agents.ollama_wrapper import test_ollama_connection

if not test_ollama_connection():
    print("Cannot connect to Ollama. Is it running?")
    print("Start with: ollama serve")
```

### Empty Solutions

If the solver returns `None`:
- Check for over-constrained requirements
- Use `detect_conflicts()` tool to identify issues
- Relax version constraints

### Performance Issues

- Increase `FETCHER_MAX_CONCURRENT` for faster metadata fetching
- Use caching by setting higher `FETCHER_CACHE_TTL`
- Limit `SOLVER_MAX_BACKTRACKS` to avoid infinite search

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

- **Ollama**: Local LLM inference
- **LangChain & LangGraph**: AI agent orchestration
- **PyPI**: Package metadata API
- **Packaging**: Python version parsing

---

## 📞 Contact

- **GitHub Issues**: [Report bugs](https://github.com/yourusername/csp-dependency-resolver/issues)
- **Email**: your.email@example.com
- **Documentation**: [Full Docs](https://github.com/yourusername/csp-dependency-resolver/tree/main/docs)

---

## 🗺️ Roadmap

- [ ] CLI interface
- [ ] Web UI dashboard
- [ ] Support for other package managers (npm, cargo)
- [ ] Distributed solving for large dependency graphs
- [ ] Integration with CI/CD pipelines
- [ ] Visualization of dependency graphs
- [ ] Automatic conflict resolution suggestions

---

Made with ❤️ by the CSP Resolver Team
