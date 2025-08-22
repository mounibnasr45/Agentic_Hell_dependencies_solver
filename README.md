# 🤖 Agentic Dependency Hell Solver

**AI-powered Python dependency resolution using multi-agent architecture**

Automatically detect, analyze, and resolve complex dependency conflicts using Gemini AI agents, Z3 constraint solving, and real-time package registry integration.

## ⚡ Quick Start

```bash
# Install dependencies
pip install google-generativeai packaging requests z3-solver

# Set your API key
export GEMINI_API_KEY="your_api_key_here"

# Run on your requirements.txt
python dependency_solver.py requirements.txt

# Or run interactive demo
python dependency_solver.py
```

## 🏗️ Architecture
![alt text](image.png)

## 🎯 Key Features

### 🔧 **Production-Ready**
- **Real PyPI Integration**: Fetches live package metadata and versions
- **SQLite Caching**: Reduces API calls with intelligent caching
- **Z3 Constraint Solver**: Mathematical dependency resolution
- **Security Scanning**: Checks for known vulnerabilities

### 🤖 **AI-Powered Agents**
- **Dependency Analyst**: Parses requirements and fetches metadata  
- **Conflict Detective**: Detects circular deps, version conflicts, security issues
- **Resolution Strategist**: Creates multiple resolution strategies with risk assessment
- **Environment Validator**: Tests solutions in isolated environments
- **Communication Agent**: Generates comprehensive reports

### ⚡ **Smart Resolution**
- Multiple strategy generation (Conservative, Security-First, Modern, Aggressive)
- Automatic strategy selection based on conflict severity
- Real environment validation with virtual environments
- Detailed migration guides and risk assessments

## 📊 Example Output

```bash
🤖 Production Agentic Dependency Resolution...
📦 Analysis complete: 15 packages, 3 security advisories
🔴 Found 4 conflicts requiring resolution
📊 Generated 4 strategies, selected: Security-First Strategy
✅ Validation complete - Status: success
📋 Comprehensive report generation complete

┌─────────────────────┬─────────┐
│ Metric              │ Value   │
├─────────────────────┼─────────┤
│ Conflicts Resolved  │ 4       │
│ Packages Modified   │ 8       │
│ Solution Score      │ 0.850   │
│ Security Score      │ 0.923   │
│ Risk Level          │ medium  │
└─────────────────────┴─────────┘
```

## 🔍 Conflict Detection

- **Version Incompatibility**: Direct and transitive dependency conflicts
- **Circular Dependencies**: Uses DFS algorithm for cycle detection
- **Security Vulnerabilities**: Integration with security advisory databases
- **Python Version Conflicts**: Compatibility checking across versions
- **Environment Markers**: Handles platform-specific dependencies

## 🎛️ Usage Modes

### Command Line
```bash
# Analyze specific file
python dependency_solver.py requirements.txt

# Interactive demo with sample conflicts
python dependency_solver.py
```

### Programmatic API
```python
from dependency_solver import solve_requirements_text

requirements = """
fastapi==0.104.1
uvicorn[standard]==0.24.0
pandas==2.1.4
"""

result = await solve_requirements_text(requirements)
print(f"Status: {result['current_phase']}")
print(f"Lockfile: {result['lockfile']}")
```

## 📦 Generated Artifacts

- **requirements.lock**: Exact pinned versions for production
- **Resolution Report**: Comprehensive analysis and migration guide
- **Validation Results**: Environment testing outcomes
- **JSON Metadata**: Programmatic access to all resolution data

## 🔧 Requirements

```txt
google-generativeai  # Gemini AI integration
packaging           # Python package version handling
requests           # PyPI API calls
z3-solver          # Constraint satisfaction
```

## 🚀 Production Features

- **Caching Layer**: SQLite-based metadata caching reduces API calls
- **Rate Limiting**: Respectful PyPI API usage
- **Timeout Handling**: Robust error handling for network issues
- **Concurrent Processing**: Async/await for improved performance
- **Comprehensive Logging**: Detailed execution logging

## 🛡️ Security & Validation

- **Virtual Environment Testing**: Validates solutions in isolated environments  
- **Import Testing**: Verifies all packages can be imported successfully
- **Security Advisory Integration**: Checks against known vulnerabilities
- **Risk Assessment**: Multi-dimensional risk scoring

## 📈 Performance

- **Fast Mode**: Metadata-only validation using pip-compile (default)
- **Full Mode**: Complete virtual environment testing
- **Parallel Processing**: Concurrent package metadata fetching
- **Smart Caching**: Reduces redundant PyPI API calls

---

**Built with**: Gemini AI • LangGraph • Z3 Solver • PyPI API • Python 3.8+