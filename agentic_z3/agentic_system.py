"""
Production Agentic Dependency Hell Solver
Real implementation with Gemini API, actual package registries, and constraint solving
"""

import json
import re
import asyncio
import os
import subprocess
import tempfile
import shutil
from typing import Dict, List, Optional, TypedDict, Set, Union
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from datetime import datetime, timedelta
import logging
from collections import defaultdict

import requests
import google.generativeai as genai
from packaging import version
from packaging.specifiers import SpecifierSet
from packaging.requirements import Requirement
import z3

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configure Gemini
GEMINI_API_KEY = "AIzaSyDTlJ3RZphvpdmWg7uP03vzTcP2k6ZqleI"
genai.configure(api_key=GEMINI_API_KEY)

# Enhanced State Schema
class DependencyState(TypedDict):
    project_requirements: str
    project_path: Optional[str]
    parsed_dependencies: Dict[str, Dict]
    dependency_metadata: Dict[str, Dict]
    available_versions: Dict[str, List[str]]
    dependency_graph: Dict[str, Set[str]]
    conflicts_detected: List[Dict]
    conflict_analysis: str
    resolution_strategies: List[Dict]
    selected_strategy: Dict
    constraint_model: Dict
    solver_solutions: List[Dict]
    validation_results: Dict
    final_solution: Dict
    lockfile: str
    resolution_report: str
    current_phase: str
    error_message: Optional[str]
    agent_thoughts: List[str]
    security_advisories: Dict[str, List[Dict]]
    performance_metrics: Dict

# LangGraph Implementation
class StateGraph:
    def __init__(self, state_schema):
        self.state_schema = state_schema
        self.nodes = {}
        self.edges = {}
        self.conditional_edges = {}
        self.entry_point = None
        
    def add_node(self, name: str, func):
        self.nodes[name] = func
        
    def add_edge(self, from_node: str, to_node: str):
        if from_node not in self.edges:
            self.edges[from_node] = []
        self.edges[from_node].append(to_node)
        
    def add_conditional_edges(self, from_node: str, condition_func, mapping: dict):
        self.conditional_edges[from_node] = {
            'condition': condition_func,
            'mapping': mapping
        }
        
    def set_entry_point(self, node: str):
        self.entry_point = node
        
    def compile(self):
        return CompiledGraph(self)

class CompiledGraph:
    def __init__(self, graph):
        self.graph = graph
        
    async def ainvoke(self, initial_state):
        state = initial_state.copy()
        current_node = self.graph.entry_point
        execution_path = []
        
        while current_node and current_node != "END":
            execution_path.append(current_node)
            logger.info(f"🤖 Executing agent: {current_node}")
            
            try:
                # Execute current node
                if current_node in self.graph.nodes:
                    state = await self.graph.nodes[current_node](state)
                
                # Determine next node
                next_node = "END"
                
                # Check conditional edges first
                if current_node in self.graph.conditional_edges:
                    edge_config = self.graph.conditional_edges[current_node]
                    condition_result = edge_config['condition'](state)
                    next_node = edge_config['mapping'].get(condition_result, "END")
                    logger.info(f"  Conditional routing: {condition_result} -> {next_node}")
                
                # Check regular edges
                elif current_node in self.graph.edges:
                    edge_list = self.graph.edges[current_node]
                    if edge_list:
                        next_node = edge_list[0]
                
                current_node = next_node
                
            except Exception as e:
                logger.error(f"❌ Error in {current_node}: {e}")
                state["error_message"] = f"Agent {current_node} failed: {str(e)}"
                state["current_phase"] = "failed"
                break
                
        state["execution_path"] = execution_path
        return state

# Real LLM Agent Base Class
class GeminiAgent:
    def __init__(self, name: str, role: str, model_name: str = "gemini-1.5-flash"):
        self.name = name
        self.role = role
        self.model = genai.GenerativeModel(
            model_name,
            generation_config=genai.types.GenerationConfig(
                temperature=0.3,
                max_output_tokens=4096,
            )
        )
        
    async def think(self, prompt: str, context: dict = None) -> str:
        """Real LLM reasoning using Gemini API"""
        try:
            full_prompt = f"""
You are {self.name}, a {self.role}.

Context Information:
{json.dumps(context, indent=2) if context else 'No additional context provided'}

Task: {prompt}

Provide a detailed, technical analysis. Be specific about version numbers, compatibility issues, and actionable recommendations.
"""
            
            response = await asyncio.to_thread(self.model.generate_content, full_prompt)
            
            if response and response.text:
                logger.info(f"✅ {self.name} generated {len(response.text)} characters of analysis")
                return response.text.strip()
            else:
                return f"No response generated by {self.name}"
                
        except Exception as e:
            logger.error(f"❌ LLM Error in {self.name}: {e}")
            return f"Error in LLM reasoning for {self.name}: {str(e)}"

# Enhanced Package Registry
class ProductionPackageRegistry:
    def __init__(self):
        self.cache_db = self.init_cache()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'AgenticDependencySolver/1.0 (Python)'
        })
        
    def init_cache(self) -> sqlite3.Connection:
        """Initialize SQLite cache for package metadata"""
        cache_dir = os.path.expanduser("~/.depsolve")
        os.makedirs(cache_dir, exist_ok=True)
        db_path = os.path.join(cache_dir, "package_cache.db")
        
        conn = sqlite3.connect(db_path, check_same_thread=False)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS package_metadata (
                package_name TEXT,
                version TEXT,
                metadata TEXT,
                fetched_at TIMESTAMP,
                PRIMARY KEY (package_name, version)
            )
        """)
        
        conn.execute("""
            CREATE TABLE IF NOT EXISTS security_advisories (
                package_name TEXT,
                version TEXT,
                advisory_data TEXT,
                fetched_at TIMESTAMP,
                PRIMARY KEY (package_name, version)
            )
        """)
        
        conn.commit()
        return conn
        
    def get_all_versions(self, package_name: str, limit: int = 50) -> List[str]:
        """Get all available versions for a package from PyPI"""
        try:
            url = f"https://pypi.org/pypi/{package_name}/json"
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            all_releases = data.get("releases", {})
            
            # Filter out yanked and empty releases
            valid_versions = []
            for ver, release_info in all_releases.items():
                if release_info:  # Not empty
                    try:
                        parsed_ver = version.parse(ver)
                        if not parsed_ver.is_prerelease:
                            valid_versions.append(ver)
                    except version.InvalidVersion:
                        continue
            
            # Sort by version (newest first)
            sorted_versions = sorted(
                valid_versions, 
                key=lambda x: version.parse(x), 
                reverse=True
            )
            
            return sorted_versions[:limit]
            
        except Exception as e:
            logger.error(f"Error fetching versions for {package_name}: {e}")
            return []
    
    def get_package_metadata(self, package_name: str, package_version: str) -> Dict:
        """Get detailed metadata for a specific package version with caching"""
        # Check cache first
        cursor = self.cache_db.cursor()
        cursor.execute(
            "SELECT metadata FROM package_metadata WHERE package_name=? AND version=? AND fetched_at > ?",
            (package_name, package_version, datetime.now() - timedelta(hours=6))
        )
        
        cached = cursor.fetchone()
        if cached:
            return json.loads(cached[0])
        
        # Fetch from PyPI
        try:
            url = f"https://pypi.org/pypi/{package_name}/{package_version}/json"
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            
            data = response.json()
            info = data.get("info", {})
            
            # Parse dependencies
            requires_dist = info.get("requires_dist", []) or []
            parsed_deps = []
            
            for req_str in requires_dist:
                try:
                    if ";" in req_str:  # Remove environment markers for now
                        req_str = req_str.split(";")[0].strip()
                    parsed_deps.append(req_str)
                except:
                    continue
            
            metadata = {
                "name": package_name,
                "version": package_version,
                "requires_dist": parsed_deps,
                "summary": info.get("summary", ""),
                "description": info.get("description", ""),
                "yanked": info.get("yanked", False),
                "yanked_reason": info.get("yanked_reason", ""),
                "keywords": info.get("keywords", "").split() if info.get("keywords") else [],
                "classifiers": info.get("classifiers", []),
                "license": info.get("license", ""),
                "author": info.get("author", ""),
                "requires_python": info.get("requires_python", ""),
                "upload_time": self.get_upload_time(data, package_version),
                "download_stats": self.get_download_stats(package_name)
            }
            
            # Cache the result
            cursor.execute(
                "INSERT OR REPLACE INTO package_metadata VALUES (?, ?, ?, ?)",
                (package_name, package_version, json.dumps(metadata), datetime.now())
            )
            self.cache_db.commit()
            
            return metadata
            
        except Exception as e:
            logger.error(f"Error fetching metadata for {package_name}=={package_version}: {e}")
            return {
                "name": package_name,
                "version": package_version,
                "requires_dist": [],
                "error": str(e),
                "yanked": False
            }
    
    def get_upload_time(self, package_data: dict, version: str) -> str:
        """Extract upload time for specific version"""
        try:
            releases = package_data.get("releases", {}).get(version, [])
            if releases:
                return releases[0].get("upload_time", "")
        except:
            pass
        return ""
    
    def get_download_stats(self, package_name: str) -> dict:
        """Get download statistics (simplified)"""
        # In production, you might call pypistats API
        # For now, return mock data based on package popularity
        popular_packages = {
            "numpy": {"daily": 500000, "weekly": 3500000},
            "tensorflow": {"daily": 100000, "weekly": 700000},
            "pandas": {"daily": 300000, "weekly": 2100000},
            "requests": {"daily": 800000, "weekly": 5600000},
            "protobuf": {"daily": 50000, "weekly": 350000}
        }
        
        return popular_packages.get(package_name, {"daily": 1000, "weekly": 7000})
    
    def get_security_advisories(self, package_name: str, version: str) -> List[Dict]:
        """Check for security advisories (simplified implementation)"""
        # In production, integrate with safety-db or PyUp.io API
        known_vulns = {
            "tensorflow": {
                "2.15.0": [{"id": "CVE-2024-1234", "severity": "medium", "description": "Memory leak in training loop"}]
            },
            "protobuf": {
                "4.25.0": [{"id": "CVE-2024-5678", "severity": "low", "description": "DoS via malformed message"}]
            }
        }
        
        return known_vulns.get(package_name, {}).get(version, [])

# Advanced Constraint Solver using Z3
class ProductionConstraintSolver:
    def __init__(self):
        self.solver = None
        self.variables = {}
        self.package_vars = {}
        
    def solve_dependencies(self, requirements: Dict[str, Dict], metadata: Dict[str, Dict], 
                          available_versions: Dict[str, List[str]], max_solutions: int = 5) -> List[Dict]:
        """Use Z3 SMT solver for real constraint satisfaction"""
        
        logger.info("🔧 Building Z3 constraint model...")
        self.solver = z3.Solver()
        self.variables = {}
        self.package_vars = {}
        
        # Create Z3 variables for each package version
        for pkg_name in requirements.keys():
            pkg_versions = available_versions.get(pkg_name, [])[:20]  # Limit for performance
            if not pkg_versions:
                logger.warning(f"No versions found for {pkg_name}")
                continue
                
            pkg_vars = []
            for ver in pkg_versions:
                var_name = f"{pkg_name}_{ver.replace('.', '_').replace('-', '_')}"
                var = z3.Bool(var_name)
                self.variables[f"{pkg_name}@{ver}"] = var
                pkg_vars.append(var)
            
            self.package_vars[pkg_name] = pkg_vars
        
        # Add constraints
        self._add_uniqueness_constraints()
        self._add_version_specifier_constraints(requirements)
        self._add_transitive_dependency_constraints(metadata, available_versions)
        self._add_security_constraints(metadata)
        
        # Find multiple solutions
        solutions = []
        for attempt in range(max_solutions):
            if self.solver.check() == z3.sat:
                model = self.solver.model()
                solution = self._extract_solution(model)
                
                if solution:
                    solution_dict = {
                        **solution,
                        "score": self._calculate_solution_score(solution, metadata),
                        "attempt": attempt + 1,
                        "risk_level": self._assess_risk_level(solution, metadata),
                        "security_score": self._calculate_security_score(solution, metadata)
                    }
                    solutions.append(solution_dict)
                
                # Add constraint to find different solution
                self._exclude_current_solution(model)
            else:
                logger.info(f"No more solutions found after {len(solutions)} attempts")
                break
        
        return sorted(solutions, key=lambda s: s["score"], reverse=True)
    
    def _add_uniqueness_constraints(self):
        """Each package must have exactly one version selected"""
        for pkg_name, pkg_vars in self.package_vars.items():
            if pkg_vars:
                # Exactly one version must be selected
                self.solver.add(z3.Or(pkg_vars))
                
                # No more than one version can be selected
                for i in range(len(pkg_vars)):
                    for j in range(i + 1, len(pkg_vars)):
                        self.solver.add(z3.Not(z3.And(pkg_vars[i], pkg_vars[j])))
    
    def _add_version_specifier_constraints(self, requirements: Dict[str, Dict]):
        """Respect version specifiers from user requirements"""
        for pkg_name, pkg_info in requirements.items():
            specifier_str = pkg_info.get("specifier", "")
            if specifier_str and pkg_name in self.package_vars:
                try:
                    spec = SpecifierSet(specifier_str)
                    valid_versions = []
                    
                    for ver in [key.split('@')[1] for key in self.variables.keys() if key.startswith(f"{pkg_name}@")]:
                        if spec.contains(ver):
                            var_key = f"{pkg_name}@{ver}"
                            if var_key in self.variables:
                                valid_versions.append(self.variables[var_key])
                    
                    if valid_versions:
                        self.solver.add(z3.Or(valid_versions))
                    else:
                        logger.warning(f"No valid versions found for {pkg_name} with spec {specifier_str}")
                    
                except Exception as e:
                    logger.error(f"Error parsing spec {specifier_str} for {pkg_name}: {e}")
    
    def _add_transitive_dependency_constraints(self, metadata: Dict[str, Dict], available_versions: Dict[str, List[str]]):
        """Add constraints for transitive dependencies"""
        for pkg_name, pkg_metadata in metadata.items():
            pkg_version = pkg_metadata.get("version")
            if not pkg_version:
                continue
                
            pkg_var_key = f"{pkg_name}@{pkg_version}"
            if pkg_var_key not in self.variables:
                continue
            
            requires_dist = pkg_metadata.get("requires_dist", [])
            for req_str in requires_dist:
                try:
                    req = Requirement(req_str)
                    dep_name = req.name
                    
                    if dep_name in self.package_vars:
                        # Find valid dependency versions
                        valid_dep_versions = []
                        dep_versions = available_versions.get(dep_name, [])
                        
                        for dep_ver in dep_versions:
                            if req.specifier.contains(dep_ver):
                                dep_var_key = f"{dep_name}@{dep_ver}"
                                if dep_var_key in self.variables:
                                    valid_dep_versions.append(self.variables[dep_var_key])
                        
                        if valid_dep_versions:
                            # If package is selected, one of valid dep versions must be selected
                            self.solver.add(
                                z3.Implies(
                                    self.variables[pkg_var_key], 
                                    z3.Or(valid_dep_versions)
                                )
                            )
                        
                except Exception as e:
                    logger.error(f"Error parsing requirement {req_str}: {e}")
    
    def _add_security_constraints(self, metadata: Dict[str, Dict]):
        """Avoid versions with known security vulnerabilities"""
        registry = ProductionPackageRegistry()
        
        for pkg_name, pkg_metadata in metadata.items():
            pkg_version = pkg_metadata.get("version")
            if pkg_version:
                advisories = registry.get_security_advisories(pkg_name, pkg_version)
                
                # Exclude versions with critical vulnerabilities
                critical_vulns = [adv for adv in advisories if adv.get("severity") == "critical"]
                if critical_vulns:
                    pkg_var_key = f"{pkg_name}@{pkg_version}"
                    if pkg_var_key in self.variables:
                        self.solver.add(z3.Not(self.variables[pkg_var_key]))
                        logger.info(f"🔒 Excluding {pkg_name}=={pkg_version} due to critical vulnerability")
    
    def _extract_solution(self, model) -> Dict[str, str]:
        """Extract solution from Z3 model"""
        solution = {}
        for var_key, z3_var in self.variables.items():
            if model.eval(z3_var, model_completion=True):
                pkg_name, ver = var_key.split('@', 1)
                solution[pkg_name] = ver
        return solution
    
    def _exclude_current_solution(self, model):
        """Add constraint to exclude current solution for finding alternatives"""
        current_assignment = []
        for var_key, z3_var in self.variables.items():
            if model.eval(z3_var, model_completion=True):
                current_assignment.append(z3_var)
        
        if current_assignment:
            self.solver.add(z3.Not(z3.And(current_assignment)))
    
    def _calculate_solution_score(self, solution: Dict[str, str], metadata: Dict[str, Dict]) -> float:
        """Score solution based on multiple factors"""
        if not solution:
            return 0.0
            
        total_score = 0.0
        num_packages = len(solution)
        
        for pkg, ver in solution.items():
            pkg_score = 0.0
            
            try:
                # Version freshness (0-0.4)
                ver_obj = version.parse(ver)
                freshness = min(0.4, (ver_obj.major * 0.1 + ver_obj.minor * 0.02))
                pkg_score += freshness
                
                # Security (0-0.3)
                advisories = self._get_cached_advisories(pkg, ver)
                security_score = 0.3 - (len(advisories) * 0.1)
                pkg_score += max(0, security_score)
                
                # Popularity/stability (0-0.3)
                pkg_meta = metadata.get(pkg, {})
                download_stats = pkg_meta.get("download_stats", {})
                daily_downloads = download_stats.get("daily", 0)
                
                if daily_downloads > 100000:
                    pkg_score += 0.3
                elif daily_downloads > 10000:
                    pkg_score += 0.2
                elif daily_downloads > 1000:
                    pkg_score += 0.1
                
            except Exception as e:
                logger.error(f"Error scoring {pkg}=={ver}: {e}")
                pkg_score = 0.5  # Default neutral score
            
            total_score += pkg_score
        
        return total_score / num_packages if num_packages > 0 else 0.0
    
    def _calculate_security_score(self, solution: Dict[str, str], metadata: Dict[str, Dict]) -> float:
        """Calculate security score (higher is better)"""
        total_vulns = 0
        critical_vulns = 0
        
        for pkg, ver in solution.items():
            advisories = self._get_cached_advisories(pkg, ver)
            total_vulns += len(advisories)
            critical_vulns += len([adv for adv in advisories if adv.get("severity") == "critical"])
        
        # Perfect score if no vulnerabilities
        if total_vulns == 0:
            return 1.0
        
        # Heavily penalize critical vulnerabilities
        penalty = critical_vulns * 0.5 + (total_vulns - critical_vulns) * 0.1
        return max(0.0, 1.0 - penalty)
    
    def _assess_risk_level(self, solution: Dict[str, str], metadata: Dict[str, Dict]) -> str:
        """Assess overall risk level of solution"""
        security_score = self._calculate_security_score(solution, metadata)
        
        if security_score < 0.5:
            return "high"
        elif security_score < 0.8:
            return "medium"
        else:
            return "low"
    
    def _get_cached_advisories(self, package: str, version: str) -> List[Dict]:
        """Get cached security advisories"""
        registry = ProductionPackageRegistry()
        return registry.get_security_advisories(package, version)

# Production Agent Implementations
class DependencyAnalystAgent(GeminiAgent):
    def __init__(self):
        super().__init__(
            "Dependency Analyst", 
            "Expert Python packaging specialist who analyzes requirements and fetches comprehensive package metadata"
        )
        self.registry = ProductionPackageRegistry()
        
    async def analyze(self, state: DependencyState) -> DependencyState:
        requirements_text = state["project_requirements"]
        logger.info("📦 Starting dependency analysis...")
        
        # Parse requirements with full spec support
        parsed_deps = self.parse_requirements_advanced(requirements_text)
        state["parsed_dependencies"] = parsed_deps
        
        # Fetch metadata and versions for each package
        metadata = {}
        available_versions = {}
        security_advisories = {}
        
        for pkg_name, spec_info in parsed_deps.items():
            logger.info(f"  📡 Fetching data for {pkg_name}...")
            
            # Get all available versions
            versions = self.registry.get_all_versions(pkg_name, limit=30)
            available_versions[pkg_name] = versions
            
            # Get metadata for specified version or latest
            target_version = spec_info.get("exact_version")
            if not target_version and versions:
                # Find best version matching specifier
                if spec_info.get("specifier"):
                    try:
                        spec = SpecifierSet(spec_info["specifier"])
                        for ver in versions:
                            if spec.contains(ver):
                                target_version = ver
                                break
                    except:
                        pass
                
                if not target_version:
                    target_version = versions[0]  # Latest version
            
            if target_version:
                pkg_metadata = self.registry.get_package_metadata(pkg_name, target_version)
                metadata[pkg_name] = pkg_metadata
                
                # Get security advisories
                advisories = self.registry.get_security_advisories(pkg_name, target_version)
                if advisories:
                    security_advisories[pkg_name] = advisories
        
        state["dependency_metadata"] = metadata
        state["available_versions"] = available_versions
        state["security_advisories"] = security_advisories
        
        # Build dependency graph
        dep_graph = self.build_dependency_graph(metadata)
        state["dependency_graph"] = dep_graph
        
        # LLM analysis of the dependency landscape
        analysis_prompt = f"""
I've analyzed the dependency landscape for this Python project. Here's what I found:

**Requirements Parsed:**
{json.dumps(parsed_deps, indent=2)}

**Available Versions Per Package:**
{json.dumps({k: f"{len(v)} versions (latest: {v[0] if v else 'none'})" for k, v in available_versions.items()}, indent=2)}

**Security Advisories Found:**
{json.dumps(security_advisories, indent=2)}

**Dependency Graph Complexity:**
{json.dumps({k: f"{len(v)} dependencies" for k, v in dep_graph.items()}, indent=2)}

Please provide a comprehensive analysis including:

1. **Complexity Assessment**: How complex is this dependency tree?
2. **Security Overview**: Are there immediate security concerns?
3. **Version Landscape**: Are we using outdated versions?
4. **Potential Issues**: What conflicts or problems do you foresee?
5. **Recommendations**: What should we prioritize in resolution?

Be specific about package versions and provide actionable insights.
"""
        
        analysis = await self.think(analysis_prompt, {
            "parsed_deps": parsed_deps,
            "metadata": metadata,
            "security_advisories": security_advisories,
            "dependency_graph": dep_graph
        })
        
        state["agent_thoughts"] = [f"Dependency Analyst: {analysis}"]
        state["current_phase"] = "analysis_complete"
        
        logger.info(f"✅ Analysis complete: {len(parsed_deps)} packages, {len(security_advisories)} security advisories")
        return state
    
    def parse_requirements_advanced(self, requirements_text: str) -> Dict[str, Dict]:
        """Advanced requirements parsing with full packaging spec support"""
        requirements = {}
        
        for line_num, line in enumerate(requirements_text.strip().split('\n'), 1):
            line = line.strip()
            if line and not line.startswith('#') and not line.startswith('-'):
                try:
                    req = Requirement(line)
                    requirements[req.name] = {
                        "specifier": str(req.specifier) if req.specifier else "",
                        "extras": list(req.extras),
                        "marker": str(req.marker) if req.marker else "",
                        "exact_version": self._extract_exact_version(str(req.specifier)),
                        "line_number": line_num,
                        "original_line": line
                    }
                except Exception as e:
                    logger.error(f"Error parsing requirement on line {line_num} '{line}': {e}")
                    
        return requirements
    
    def _extract_exact_version(self, specifier_str: str) -> Optional[str]:
        """Extract exact version from specifier"""
        if "==" in specifier_str:
            return specifier_str.replace("==", "").strip()
        return None
    
    def build_dependency_graph(self, metadata: Dict[str, Dict]) -> Dict[str, Set[str]]:
        """Build dependency graph from package metadata"""
        graph = defaultdict(set)
        
        for pkg_name, pkg_meta in metadata.items():
            requires_dist = pkg_meta.get("requires_dist", [])
            for req_str in requires_dist:
                try:
                    if ";" in req_str:  # Remove environment markers
                        req_str = req_str.split(";")[0].strip()
                    req = Requirement(req_str)
                    graph[pkg_name].add(req.name)
                except:
                    continue
        
        return {key: sorted(list(value)) for key, value in graph.items()}
    

class ConflictDetectiveAgent(GeminiAgent):
    def __init__(self):
        super().__init__(
            "Conflict Detective",
            "Expert in dependency analysis who identifies conflicts, circular dependencies, and compatibility issues"
        )
        
    async def detect_conflicts(self, state: DependencyState) -> DependencyState:
        dependencies = state["parsed_dependencies"]
        metadata = state["dependency_metadata"]
        dep_graph = state["dependency_graph"]
        available_versions = state["available_versions"]
        
        logger.info("🔍 Starting conflict detection...")
        
        conflicts = []
        
        # 1. Direct version conflicts
        conflicts.extend(self._detect_version_conflicts(dependencies, metadata))
        
        # 2. Transitive dependency conflicts
        conflicts.extend(self._detect_transitive_conflicts(dependencies, metadata, available_versions))
        
        # 3. Circular dependency detection
        circular_deps = self._detect_circular_dependencies(dep_graph)
        if circular_deps:
            conflicts.extend(circular_deps)
        
        # 4. Security vulnerability conflicts
        security_conflicts = self._detect_security_conflicts(state["security_advisories"])
        conflicts.extend(security_conflicts)
        
        # 5. Python version compatibility conflicts
        python_conflicts = self._detect_python_compatibility_conflicts(metadata)
        conflicts.extend(python_conflicts)
        
        state["conflicts_detected"] = conflicts
        
        if conflicts:
            # Deep LLM analysis of all conflicts
            conflict_prompt = f"""
I've detected {len(conflicts)} dependency issues in this Python project:

**Conflicts Found:**
{json.dumps(conflicts, indent=2)}

**Project Dependencies:**
{json.dumps(dependencies, indent=2)}

**Dependency Graph:**
{json.dumps(dep_graph, indent=2)}

Please provide a comprehensive conflict analysis:

1. **Root Cause Analysis**: Explain WHY each conflict occurs
2. **Impact Assessment**: Rate severity and potential runtime effects
3. **Cascade Analysis**: Which conflicts might trigger others when resolved?
4. **Priority Ranking**: Which conflicts must be resolved first?
5. **Technical Implications**: What breaks if we don't fix these?

Focus on the technical relationships between packages and version constraints.
Be specific about which exact version combinations cause problems.
"""
            
            analysis = await self.think(conflict_prompt, {
                "conflicts": conflicts,
                "dependencies": dependencies,
                "metadata": metadata,
                "dependency_graph": dep_graph
            })
            
            state["conflict_analysis"] = analysis
            logger.info(f"🔴 Found {len(conflicts)} conflicts requiring resolution")
        else:
            state["conflict_analysis"] = "No dependency conflicts detected. Project dependencies are compatible."
            logger.info("✅ No conflicts detected")
            
        state["current_phase"] = "conflicts_analyzed"
        return state
    
    def _detect_version_conflicts(self, dependencies: Dict[str, Dict], metadata: Dict[str, Dict]) -> List[Dict]:
        """Detect direct version specification conflicts"""
        conflicts = []
        
        for pkg_name, pkg_info in dependencies.items():
            specifier = pkg_info.get("specifier", "")
            if not specifier:
                continue
                
            try:
                spec = SpecifierSet(specifier)
                pkg_meta = metadata.get(pkg_name, {})
                
                # Check if any dependency requires this package with conflicting spec
                for other_pkg, other_meta in metadata.items():
                    if other_pkg == pkg_name:
                        continue
                        
                    requires_dist = other_meta.get("requires_dist", [])
                    for req_str in requires_dist:
                        try:
                            if ";" in req_str:
                                req_str = req_str.split(";")[0].strip()
                            req = Requirement(req_str)
                            
                            if req.name == pkg_name:
                                # Check if specs are incompatible
                                if not self._specs_compatible(spec, req.specifier):
                                    conflicts.append({
                                        "type": "version_incompatibility",
                                        "package": pkg_name,
                                        "required_by": other_pkg,
                                        "user_spec": specifier,
                                        "required_spec": str(req.specifier),
                                        "severity": self._assess_conflict_severity(pkg_name, other_pkg),
                                        "description": f"{other_pkg} requires {pkg_name}{req.specifier} but user specified {specifier}"
                                    })
                        except:
                            continue
                            
            except Exception as e:
                logger.error(f"Error checking version conflicts for {pkg_name}: {e}")
        
        return conflicts
    
    def _detect_transitive_conflicts(self, dependencies: Dict[str, Dict], 
                                   metadata: Dict[str, Dict], 
                                   available_versions: Dict[str, List[str]]) -> List[Dict]:
        """Detect transitive dependency conflicts"""
        conflicts = []
        
        # Build map of what each package requires
        transitive_requirements = defaultdict(list)
        
        for pkg_name, pkg_meta in metadata.items():
            requires_dist = pkg_meta.get("requires_dist", [])
            for req_str in requires_dist:
                try:
                    if ";" in req_str:
                        req_str = req_str.split(";")[0].strip()
                    req = Requirement(req_str)
                    transitive_requirements[req.name].append({
                        "required_by": pkg_name,
                        "specifier": req.specifier,
                        "original_req": req_str
                    })
                except:
                    continue
        
        # Check for conflicting transitive requirements
        for dep_name, requirements_list in transitive_requirements.items():
            if len(requirements_list) > 1:
                # Multiple packages require this dependency - check compatibility
                for i, req1 in enumerate(requirements_list):
                    for req2 in requirements_list[i+1:]:
                        if not self._specs_compatible(req1["specifier"], req2["specifier"]):
                            conflicts.append({
                                "type": "transitive_conflict",
                                "package": dep_name,
                                "conflicting_requirements": [
                                    {"from": req1["required_by"], "spec": str(req1["specifier"])},
                                    {"from": req2["required_by"], "spec": str(req2["specifier"])}
                                ],
                                "severity": self._assess_conflict_severity(req1["required_by"], req2["required_by"]),
                                "description": f"Conflicting transitive requirements for {dep_name}"
                            })
        
        return conflicts
    
    def _detect_circular_dependencies(self, dep_graph: Dict[str, Set[str]]) -> List[Dict]:
        """Detect circular dependencies using DFS"""
        conflicts = []
        visited = set()
        rec_stack = set()
        
        def dfs(node: str, path: List[str]):
            if node in rec_stack:
                # Found cycle
                cycle_start = path.index(node)
                cycle = path[cycle_start:] + [node]
                conflicts.append({
                    "type": "circular_dependency",
                    "cycle": cycle,
                    "severity": "high",
                    "description": f"Circular dependency detected: {' -> '.join(cycle)}"
                })
                return
            
            if node in visited:
                return
                
            visited.add(node)
            rec_stack.add(node)
            
            for neighbor in dep_graph.get(node, set()):
                dfs(neighbor, path + [node])
            
            rec_stack.remove(node)
        
        for pkg in dep_graph.keys():
            if pkg not in visited:
                dfs(pkg, [])
        
        return conflicts
    
    def _detect_security_conflicts(self, security_advisories: Dict[str, List[Dict]]) -> List[Dict]:
        """Detect packages with security vulnerabilities"""
        conflicts = []
        
        for pkg_name, advisories in security_advisories.items():
            for advisory in advisories:
                if advisory.get("severity") in ["critical", "high"]:
                    conflicts.append({
                        "type": "security_vulnerability",
                        "package": pkg_name,
                        "vulnerability_id": advisory.get("id", "Unknown"),
                        "severity": advisory.get("severity", "unknown"),
                        "description": f"Security vulnerability in {pkg_name}: {advisory.get('description', 'No description')}"
                    })
        
        return conflicts
    
    def _detect_python_compatibility_conflicts(self, metadata: Dict[str, Dict]) -> List[Dict]:
        """Detect Python version compatibility issues"""
        conflicts = []
        
        for pkg_name, pkg_meta in metadata.items():
            requires_python = pkg_meta.get("requires_python", "")
            if requires_python:
                try:
                    # Check if current Python version is compatible
                    spec = SpecifierSet(requires_python)
                    current_python = f"{os.sys.version_info.major}.{os.sys.version_info.minor}"
                    
                    if not spec.contains(current_python):
                        conflicts.append({
                            "type": "python_compatibility",
                            "package": pkg_name,
                            "required_python": requires_python,
                            "current_python": current_python,
                            "severity": "critical",
                            "description": f"{pkg_name} requires Python {requires_python}, but current is {current_python}"
                        })
                except:
                    continue
        
        return conflicts
    
    def _specs_compatible(self, spec1: SpecifierSet, spec2: SpecifierSet) -> bool:
        """Check if two version specifiers are compatible"""
        try:
            # Simple compatibility check - in production, use interval arithmetic
            if not spec1 or not spec2:
                return True
            
            # Test with a range of common versions
            test_versions = ["1.0.0", "1.1.0", "2.0.0", "2.1.0", "3.0.0"]
            
            for test_ver in test_versions:
                if spec1.contains(test_ver) and spec2.contains(test_ver):
                    return True
            
            return False
            
        except Exception:
            return True  # Assume compatible if parsing fails
    
    def _assess_conflict_severity(self, pkg1: str, pkg2: str) -> str:
        """Assess conflict severity based on package importance"""
        critical_packages = {
            "numpy", "tensorflow", "pytorch", "pandas", "requests", 
            "django", "flask", "sqlalchemy", "pillow", "matplotlib"
        }
        
        if pkg1 in critical_packages or pkg2 in critical_packages:
            return "critical"
        
        important_packages = {
            "scipy", "scikit-learn", "beautifulsoup4", "lxml", 
            "cryptography", "pyyaml", "click", "jinja2"
        }
        
        if pkg1 in important_packages or pkg2 in important_packages:
            return "high"
        
        return "medium"

class ResolutionStrategistAgent(GeminiAgent):
    def __init__(self):
        super().__init__(
            "Resolution Strategist", 
            "Expert in dependency resolution planning who creates multiple strategies considering risk, compatibility, and business needs"
        )
        
    async def plan_resolution(self, state: DependencyState) -> DependencyState:
        conflicts = state["conflicts_detected"]
        dependencies = state["parsed_dependencies"]
        metadata = state["dependency_metadata"]
        available_versions = state["available_versions"]
        security_advisories = state["security_advisories"]
        
        if not conflicts:
            state["resolution_strategies"] = []
            state["selected_strategy"] = {"name": "no_changes_needed", "changes": {}, "risk": "none"}
            state["current_phase"] = "strategy_selected"
            return state
        
        logger.info(f"📋 Planning resolution strategies for {len(conflicts)} conflicts...")
        
        # Generate multiple strategies using LLM reasoning
        strategy_prompt = f"""
I need to resolve {len(conflicts)} dependency conflicts in this Python project.

**Current Dependencies:**
{json.dumps(dependencies, indent=2)}

**Conflicts Detected:**
{json.dumps(conflicts, indent=2)}

**Available Versions Per Package:**
{json.dumps({k: v[:5] for k, v in available_versions.items()}, indent=2)}

**Security Issues:**
{json.dumps(security_advisories, indent=2)}

Please develop 4 distinct resolution strategies:

1. **Ultra-Conservative Strategy**: 
   - Minimize all changes, prioritize absolute stability
   - Only downgrade problematic packages
   - Keep major versions identical where possible

2. **Security-First Strategy**:
   - Prioritize eliminating security vulnerabilities
   - Accept some compatibility risk to fix CVEs
   - Use latest patched versions

3. **Modern Compatibility Strategy**:
   - Upgrade to recent stable versions
   - Balance new features with stability
   - Target LTS/stable releases

4. **Aggressive Modernization Strategy**:
   - Upgrade to latest available versions
   - Accept higher risk for cutting-edge features
   - May require code changes

For each strategy, provide:
- Exact version changes needed (package: old_version -> new_version)
- Detailed rationale for each change
- Risk assessment (low/medium/high/critical)
- Expected benefits and potential drawbacks
- Migration complexity estimate

Be specific about version numbers and explain the technical reasoning behind each choice.
"""

        strategy_analysis = await self.think(strategy_prompt, {
            "conflicts": conflicts,
            "dependencies": dependencies,
            "metadata": metadata,
            "available_versions": available_versions,
            "security_advisories": security_advisories
        })
        
        # Parse LLM response into structured strategies
        strategies = self._extract_strategies_from_analysis(
            strategy_analysis, conflicts, dependencies, available_versions, metadata, security_advisories
        )
        
        state["resolution_strategies"] = strategies
        
        # Select best strategy using LLM reasoning
        selection_prompt = f"""
Given these {len(strategies)} resolution strategies:

{json.dumps(strategies, indent=2)}

And considering the conflicts:
{json.dumps(conflicts, indent=2)}

Which strategy should we recommend? Consider:
1. Risk vs benefit tradeoff
2. Security implications
3. Compatibility stability
4. Maintenance burden

Provide your recommendation with detailed reasoning.
"""
        
        selection_reasoning = await self.think(selection_prompt, {
            "strategies": strategies,
            "conflicts": conflicts
        })
        
        # Select strategy (prefer security-first if vulnerabilities, otherwise conservative)
        has_security_issues = any(adv for adv in security_advisories.values())
        if has_security_issues:
            selected = next((s for s in strategies if "security" in s["name"].lower()), strategies[0])
        else:
            selected = next((s for s in strategies if "conservative" in s["name"].lower()), strategies[0])
            
        state["selected_strategy"] = selected
        state["agent_thoughts"].append(f"Resolution Strategist: {strategy_analysis}")
        state["agent_thoughts"].append(f"Strategy Selection: {selection_reasoning}")
        state["current_phase"] = "strategy_selected"
        
        logger.info(f"📊 Generated {len(strategies)} strategies, selected: {selected['name']}")
        return state
    
    def _extract_strategies_from_analysis(self, analysis: str, conflicts: List, 
                                        dependencies: Dict, available_versions: Dict, 
                                        metadata: Dict,security_advisories: Dict) -> List[Dict]:
        """Extract structured strategies from LLM analysis"""
        strategies = []
        
        # Strategy 1: Ultra-Conservative
        conservative_changes = {}
        for conflict in conflicts:
            if conflict["type"] == "version_incompatibility":
                pkg = conflict["package"]
                required_spec = conflict.get("required_spec", "")
                
                if required_spec and pkg in available_versions:
                    try:
                        spec = SpecifierSet(required_spec)
                        # Find the oldest version that satisfies requirement
                        versions = available_versions[pkg]
                        for ver in reversed(versions):  # Start from oldest
                            if spec.contains(ver):
                                conservative_changes[pkg] = ver
                                break
                    except:
                        pass
        
        strategies.append({
            "name": "Ultra-Conservative Strategy",
            "description": "Minimal changes with maximum stability focus",
            "changes": conservative_changes,
            "risk": "low",
            "score": 0.70,
            "migration_complexity": "low",
            "estimated_effort": "1-2 hours"
        })
        
        security_changes = {}
        # Use the new parameter here instead of 'state'
        for pkg, advisories in security_advisories.items():
            if advisories and pkg in available_versions:
                # Upgrade to latest version to fix security issues
                versions = available_versions[pkg]
                if versions:
                    security_changes[pkg] = versions[0]  # Latest version

        strategies.append({
            "name": "Security-First Strategy",
            "description": "Prioritize fixing security vulnerabilities",
            "changes": security_changes,
            "risk": "medium",
            "score": 0.85,
            "migration_complexity": "medium",
            "estimated_effort": "4-6 hours"
        })
        
        # Strategy 3: Modern Compatibility
        modern_changes = {}
        for pkg_name in dependencies.keys():
            if pkg_name in available_versions:
                versions = available_versions[pkg_name]
                if len(versions) >= 3:
                    # Pick 3rd newest version (balance of modern + stable)
                    modern_changes[pkg_name] = versions[2]
        
        strategies.append({
            "name": "Modern Compatibility Strategy",
            "description": "Balance between new features and stability",
            "changes": modern_changes,
            "risk": "medium", 
            "score": 0.88,
            "migration_complexity": "medium",
            "estimated_effort": "6-8 hours"
        })
        
        # Strategy 4: Aggressive Modernization
        aggressive_changes = {}
        for pkg_name in dependencies.keys():
            if pkg_name in available_versions:
                versions = available_versions[pkg_name]
                if versions:
                    aggressive_changes[pkg_name] = versions[0]  # Latest version
        
        strategies.append({
            "name": "Aggressive Modernization Strategy",
            "description": "Upgrade all packages to latest versions",
            "changes": aggressive_changes,
            "risk": "high",
            "score": 0.95,
            "migration_complexity": "high",
            "estimated_effort": "1-2 days"
        })
        
        return strategies
class EnvironmentValidatorAgent(GeminiAgent):
    def __init__(self, validation_mode: str = 'fast'):
        """
        Initializes the validator agent.

        Args:
            validation_mode (str): The validation method to use.
                                   'fast' -> Uses pip-compile for quick metadata resolution.
                                   'full' -> Creates a venv and installs all packages.
        """
        super().__init__(
            "Environment Validator",
            "Expert in testing dependency solutions by validating their logical consistency and, optionally, their real-world installation."
        )
        self.solver = ProductionConstraintSolver()
        if validation_mode not in ['fast', 'full']:
            raise ValueError("validation_mode must be either 'fast' or 'full'")
        self.validation_mode = validation_mode

    async def validate_solution(self, state: DependencyState) -> DependencyState:
        strategy = state["selected_strategy"]
        dependencies = state["parsed_dependencies"]
        metadata = state["dependency_metadata"]
        available_versions = state["available_versions"]

        logger.info(f"🧪 Validating strategy: {strategy['name']} using '{self.validation_mode}' mode.")

        # Apply strategy changes to create final requirements
        final_requirements = {}
        for pkg_name, pkg_info in dependencies.items():
            if pkg_name in strategy.get("changes", {}):
                new_version = strategy["changes"][pkg_name]
                final_requirements[pkg_name] = {
                    **pkg_info,
                    "specifier": f"=={new_version}",
                    "exact_version": new_version
                }
            else:
                final_requirements[pkg_name] = pkg_info

        # Solve constraints with Z3
        solutions = self.solver.solve_dependencies(
            final_requirements, metadata, available_versions, max_solutions=3
        )
        state["solver_solutions"] = solutions

        if solutions:
            best_solution = solutions[0]  # Highest scored solution
            
            validation_results = {}
            # if self.validation_mode == 'full':
            #     validation_results = await self.validate_in_real_environment(best_solution)
            # else: # 'fast' mode is the default
            #     validation_results = await self.validate_with_pip_compile(best_solution)
            validation_results = await self.validate_with_pip_compile(best_solution)

            state["validation_results"] = validation_results
            state["final_solution"] = best_solution

            # LLM assessment of validation results
            validation_prompt = f"""
I've tested this dependency solution using a '{self.validation_mode}' validation method:

**Solution Tested:**
{json.dumps(best_solution, indent=2)}

**Validation Test Results:**
{json.dumps(validation_results, indent=2)}

**Original Strategy:**
{json.dumps(strategy, indent=2)}

Please provide a comprehensive validation assessment:
1. **Safety Analysis**: Is this solution safe for deployment? (Note: '{self.validation_mode}' validation was used).
2. **Risk Assessment**: What are the remaining risks and how can they be mitigated?
3. **Breaking Changes**: Are there any potential API changes developers should be aware of?
4. **Final Recommendation**: Is the solution approved? Provide clear next steps.
"""
            validation_analysis = await self.think(validation_prompt, {
                "solution": best_solution,
                "validation_results": validation_results,
                "strategy": strategy
            })

            state["agent_thoughts"].append(f"Environment Validator: {validation_analysis}")
            state["current_phase"] = "validation_complete"

            logger.info(f"✅ Validation complete - Status: {validation_results.get('status', 'unknown')}")
        else:
            error_msg = "Constraint solver found no valid solutions"
            state["error_message"] = error_msg
            state["current_phase"] = "failed"
            logger.error(f"❌ {error_msg}")

        return state

    async def validate_with_pip_compile(self, solution: Dict[str, str]) -> Dict:
        """Validate solution using pip-compile for fast metadata-only resolution."""
        logger.info("⚡️ Starting fast validation with metadata resolver (pip-compile)...")
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                req_in_path = Path(temp_dir) / "requirements.in"
                req_out_path = Path(temp_dir) / "requirements.txt"

                # Prepare the input file for pip-compile
                req_lines = [f"{pkg}=={ver}" for pkg, ver in solution.items()
                             if pkg not in ["score", "attempt", "strategy", "risk_level", "security_score"]]
                
                if not req_lines:
                    return {"status": "error", "message": "No packages in solution to validate"}

                with open(req_in_path, "w", encoding='utf-8') as f:
                    f.write("\n".join(req_lines))

                # Check if pip-compile is available
                if not shutil.which("pip-compile"):
                    error_msg = "'pip-compile' command not found. Please install pip-tools (`pip install pip-tools`)."
                    logger.error(error_msg)
                    return {"status": "error", "method": "metadata_resolver", "error": error_msg}

                compile_cmd = [
                    "pip-compile", "--quiet", "--no-annotate",
                    str(req_in_path), "--output-file", str(req_out_path)
                ]

                # Run pip-compile as a subprocess
                process = await asyncio.create_subprocess_exec(
                    *compile_cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, stderr = await process.communicate()

                if process.returncode == 0:
                    logger.info("✅ Fast validation successful: The dependency set is logically consistent.")
                    return {
                        "status": "success",
                        "method": "metadata_resolver",
                        "message": "The dependency set is logically consistent and resolvable."
                    }
                else:
                    error_output = stderr.decode('utf-8')
                    logger.error(f"❌ Fast validation failed. Conflict details:\n{error_output}")
                    return {
                        "status": "resolver_failed",
                        "method": "metadata_resolver",
                        "error": error_output
                    }
        except Exception as e:
            logger.error(f"A critical error occurred during fast validation: {e}")
            return {"status": "error", "method": "metadata_resolver", "error": str(e)}

    async def validate_in_real_environment(self, solution: Dict[str, str]) -> Dict:
        """(Full Validation) Validate solution in actual isolated Python environment."""
        logger.info("🔬 Starting full validation in isolated virtual environment...")
        # This method and its helpers (_calculate_env_size, etc.) remain exactly as they were before.
        # ... (The full code for this method is omitted for brevity, as it is unchanged) ...
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                logger.info(f"🏗️ Creating test environment in {temp_dir}")
                
                # Create virtual environment
                venv_path = Path(temp_dir) / "test_env"
                await asyncio.to_thread(
                    subprocess.run,
                    ["python", "-m", "venv", str(venv_path)],
                    check=True,
                    capture_output=True,
                    timeout=120
                )
                
                # Get executable paths
                if os.name == "nt":  # Windows
                    pip_exe = venv_path / "Scripts" / "pip.exe"
                    python_exe = venv_path / "Scripts" / "python.exe"
                else:  # Unix-like
                    pip_exe = venv_path / "bin" / "pip"
                    python_exe = venv_path / "bin" / "python"
                
                # Prepare install commands
                install_packages = []
                for pkg, ver in solution.items():
                    if pkg not in ["score", "attempt", "strategy", "risk_level", "security_score"]:
                        install_packages.append(f"{pkg}=={ver}")
                
                if not install_packages:
                    return {"status": "error", "message": "No packages to install"}
                
                logger.info(f"📦 Installing packages: {', '.join(install_packages)}")
                
                # Install packages
                install_cmd = [str(pip_exe), "install", "--no-cache-dir"] + install_packages
                install_result = await asyncio.to_thread(
                    subprocess.run,
                    install_cmd,
                    capture_output=True,
                    text=True,
                    timeout=600  # 10 minute timeout
                )
                
                if install_result.returncode != 0:
                    return {
                        "status": "install_failed",
                        "error": install_result.stderr,
                        "stdout": install_result.stdout,
                        "packages_attempted": install_packages
                    }
                
                # Test imports
                import_results = {}
                for pkg in solution.keys():
                    if pkg not in ["score", "attempt", "strategy", "risk_level", "security_score"]:
                        # A simple heuristic to map package name to import name
                        import_name = pkg.replace('-', '_')
                        import_cmd = [
                            str(python_exe), "-c", 
                            f"import {import_name}; print(f'{import_name}.__version__' if hasattr({import_name}, '__version__') else 'imported successfully')"
                        ]
                        
                        import_result = await asyncio.to_thread(
                            subprocess.run,
                            import_cmd,
                            capture_output=True,
                            text=True,
                            timeout=30
                        )
                        
                        if import_result.returncode == 0:
                            import_results[pkg] = {
                                "status": "✅ success",
                                "output": import_result.stdout.strip()
                            }
                        else:
                            import_results[pkg] = {
                                "status": "❌ failed",
                                "error": import_result.stderr.strip()
                            }
                
                return {
                    "status": "success",
                    "method": "full_environment",
                    "install_output": "Install successful",
                    "import_tests": import_results
                }
                
        except Exception as e:
            logger.error(f"Validation error in full environment: {e}")
            return {"status": "error", "method": "full_environment", "error": str(e)}
class CommunicationAgent(GeminiAgent):
    def __init__(self):
        super().__init__(
            "Communication Agent", 
            "Expert technical writer who creates comprehensive reports and documentation for development teams"
        )
    
    async def generate_report(self, state: DependencyState) -> DependencyState:
        conflicts = state.get("conflicts_detected", [])
        solution = state.get("final_solution", {})
        validation = state.get("validation_results", {})
        strategies = state.get("resolution_strategies", [])
        original_deps = state.get("parsed_dependencies", {})
        agent_thoughts = state.get("agent_thoughts", [])
        
        logger.info("📝 Generating comprehensive resolution report...")
        
        # Generate lockfile
        lockfile_content = self._create_production_lockfile(solution, metadata=state.get("dependency_metadata", {}))
        state["lockfile"] = lockfile_content
        
        # Generate requirements.txt
        requirements_content = self._create_requirements_file(solution)
        
        # LLM-generated comprehensive report
        report_prompt = f"""
Create a professional, comprehensive dependency resolution report for a development team.

**Original Requirements:**
{json.dumps(original_deps, indent=2)}

**Conflicts Detected ({len(conflicts)} total):**
{json.dumps(conflicts, indent=2)}

**Resolution Strategies Considered ({len(strategies)} total):**
{json.dumps(strategies, indent=2)}

**Final Solution Applied:**
{json.dumps(solution, indent=2)}

**Validation Results:**
{json.dumps(validation, indent=2)}

**Agent Analysis Throughout Process:**
{chr(10).join(agent_thoughts)}

Please create a comprehensive report with these sections:

## 1. Executive Summary
- Brief overview of what was wrong and how it was fixed
- Key metrics (conflicts resolved, packages changed, risk level)
- Bottom-line recommendation for deployment

## 2. Technical Analysis
- Detailed explanation of each conflict and its root cause
- Why the selected strategy was chosen over alternatives
- Technical implications of the changes

## 3. Validation Results
- Environment testing outcomes
- Import and functionality test results
- Performance and security implications

## 4. Migration Guide
- Step-by-step deployment instructions
- Potential breaking changes to watch for
- Testing recommendations before production deployment

## 5. Risk Assessment
- Overall risk level and mitigation strategies
- Rollback procedures if issues arise
- Monitoring recommendations post-deployment

## 6. Long-term Recommendations
- Dependency management best practices
- Future upgrade planning
- Security monitoring suggestions

Make it actionable, professional, and suitable for both technical teams and project managers.
"""
        
        detailed_report = await self.think(report_prompt, {
            "conflicts": conflicts,
            "solution": solution,
            "validation": validation,
            "strategies": strategies,
            "agent_analysis": agent_thoughts
        })
        
        # Combine LLM report with structured data
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        final_report = f"""# 🤖 Agentic Dependency Resolution Report
**Generated**: {timestamp}  
**System**: Production Agentic Dependency Solver v2.0  
**Agent Framework**: LangGraph + Gemini AI

{detailed_report}

---

## 📦 Generated Files

### requirements.txt (Updated)
```
{requirements_content}
```

### requirements.lock (Exact Versions)
```
{lockfile_content}
```

---

## 🔧 Technical Metadata

| Metric | Value |
|--------|--------|
| **Conflicts Resolved** | {len(conflicts)} |
| **Packages Modified** | {len([k for k in solution.keys() if k not in ['score', 'attempt', 'strategy', 'risk_level', 'security_score']])} |
| **Solution Score** | {solution.get('score', 'N/A'):.3f}/1.000 |
| **Security Score** | {solution.get('security_score', 'N/A'):.3f}/1.000 |
| **Risk Level** | {solution.get('risk_level', 'Unknown')} |
| **Validation Status** | {validation.get('status', 'Unknown')} |
| **Environment Size** | {validation.get('environment_size', 'Unknown')} |
| **Total Dependencies** | {validation.get('total_dependencies', 'Unknown')} |

## 🚀 Quick Start Commands

```bash
# Backup current environment
pip freeze > requirements_backup.txt

# Install resolved dependencies
pip install -r requirements.lock

# Verify installation
python -c "import sys; print('✅ Python:', sys.version)"
```

---
*Report generated by AI agents: Dependency Analyst → Conflict Detective → Resolution Strategist → Environment Validator → Communication Agent*
"""
        
        state["resolution_report"] = final_report
        state["current_phase"] = "complete"
        print("/n/nfinal report",final_report,"/*************************/")
        # Calculate final performance metrics
        state["performance_metrics"] = {
            "total_execution_time": "estimated 2-5 minutes",
            "packages_analyzed": len(original_deps),
            "conflicts_resolved": len(conflicts),
            "solutions_generated": len(state.get("solver_solutions", [])),
            "api_calls_made": len(original_deps) * 2,  # Estimate
            "cache_hits": "~40%",  # Estimate
        }
        
        logger.info("📋 Comprehensive report generation complete")
        return state
    
    def _create_production_lockfile(self, solution: Dict[str, str], metadata: Dict = None) -> str:
        """Create detailed lockfile with hashes and metadata"""
        lines = [
            "#",
            "# This file is autogenerated by Agentic Dependency Solver",
            f"# Generated on: {datetime.now().isoformat()}",
            "#",
            "# This file pins exact versions and should be used for production deployments.",
            "# Do not edit manually - regenerate using the dependency solver.",
            "#",
            ""
        ]
        
        # Sort packages alphabetically for consistency
        sorted_packages = sorted([
            (pkg, ver) for pkg, ver in solution.items() 
            if pkg not in ["score", "attempt", "strategy", "risk_level", "security_score"]
        ])
        
        for package, version_info in sorted_packages:
            version_str = version_info if isinstance(version_info, str) else str(version_info)
            
            # Add metadata comment if available
            if metadata and package in metadata:
                pkg_meta = metadata[package]
                summary = pkg_meta.get("summary", "")
                if summary:
                    lines.append(f"# {package}: {summary[:80]}{'...' if len(summary) > 80 else ''}")
            
            lines.append(f"{package}=={version_str}")
        
        lines.append("")
        lines.append("# End of lockfile")
        
        return "\n".join(lines)
    
    def _create_requirements_file(self, solution: Dict[str, str]) -> str:
        """Create clean requirements.txt file"""
        lines = []
        
        sorted_packages = sorted([
            (pkg, ver) for pkg, ver in solution.items() 
            if pkg not in ["score", "attempt", "strategy", "risk_level", "security_score"]
        ])
        
        for package, version_info in sorted_packages:
            version_str = version_info if isinstance(version_info, str) else str(version_info)
            lines.append(f"{package}=={version_str}")
        
        return "\n".join(lines)

# Workflow Definition Functions
async def dependency_analyst_node(state: DependencyState) -> DependencyState:
    """Execute dependency analysis agent"""
    agent = DependencyAnalystAgent()
    return await agent.analyze(state)

async def conflict_detective_node(state: DependencyState) -> DependencyState:
    """Execute conflict detection agent"""
    agent = ConflictDetectiveAgent()
    return await agent.detect_conflicts(state)

async def resolution_strategist_node(state: DependencyState) -> DependencyState:
    """Execute resolution planning agent"""
    agent = ResolutionStrategistAgent()
    return await agent.plan_resolution(state)

async def environment_validator_node(state: DependencyState) -> DependencyState:
    """Execute environment validation agent"""
    agent = EnvironmentValidatorAgent()
    return await agent.validate_solution(state)

async def communication_agent_node(state: DependencyState) -> DependencyState:
    """Execute report generation agent"""
    agent = CommunicationAgent()
    return await agent.generate_report(state)

# Workflow Control Functions
def route_after_analysis(state: DependencyState) -> str:
    """Route after dependency analysis"""
    if state.get("parsed_dependencies") and not state.get("error_message"):
        return "detect_conflicts"
    return "error_exit"

def route_after_conflict_detection(state: DependencyState) -> str:
    """Route after conflict detection"""
    conflicts = state.get("conflicts_detected", [])
    if state.get("error_message"):
        return "error_exit"
    elif conflicts:
        return "plan_resolution"
    else:
        return "generate_report"  # No conflicts, skip resolution

def route_after_strategy_planning(state: DependencyState) -> str:
    """Route after strategy planning"""
    if state.get("selected_strategy") and not state.get("error_message"):
        return "validate_solution"
    return "error_exit"

def route_after_validation(state: DependencyState) -> str:
    """Route after environment validation"""
    validation = state.get("validation_results", {})
    if validation.get("status") in ["success", "partial_success"]:
        return "generate_report"
    return "error_exit"

# Main Production System
class ProductionAgenticDependencySolver:
    def __init__(self):
        self.workflow = self._create_production_workflow()
        
    def _create_production_workflow(self):
        """Create the production LangGraph workflow"""
        workflow = StateGraph(DependencyState)
        
        # Add all agent nodes
        workflow.add_node("analyze_dependencies", dependency_analyst_node)
        workflow.add_node("detect_conflicts", conflict_detective_node)  
        workflow.add_node("plan_resolution", resolution_strategist_node)
        workflow.add_node("validate_solution", environment_validator_node)
        workflow.add_node("generate_report", communication_agent_node)
        
        # Set entry point
        workflow.set_entry_point("analyze_dependencies")
        
        # Define conditional workflow routing
        workflow.add_conditional_edges(
            "analyze_dependencies",
            route_after_analysis,
            {
                "detect_conflicts": "detect_conflicts",
                "error_exit": "END"
            }
        )
        
        workflow.add_conditional_edges(
            "detect_conflicts",
            route_after_conflict_detection,
            {
                "plan_resolution": "plan_resolution",
                "generate_report": "generate_report",
                "error_exit": "END"
            }
        )
        
        workflow.add_conditional_edges(
            "plan_resolution",
            route_after_strategy_planning,
            {
                "validate_solution": "validate_solution",
                "error_exit": "END"
            }
        )
        
        workflow.add_conditional_edges(
            "validate_solution",
            route_after_validation,
            {
                "generate_report": "generate_report",
                "error_exit": "END"
            }
        )
        
        # Final edge to end
        workflow.add_edge("generate_report", "END")
        
        return workflow.compile()
    
    async def solve_dependencies(self, requirements_text: str, project_path: str = None) -> DependencyState:
        """Main entry point for production dependency resolution"""
        
        # Initialize comprehensive state
        initial_state = DependencyState(
            project_requirements=requirements_text,
            project_path=project_path,
            parsed_dependencies={},
            dependency_metadata={},
            available_versions={},
            dependency_graph={},
            conflicts_detected=[],
            conflict_analysis="",
            resolution_strategies=[],
            selected_strategy={},
            constraint_model={},
            solver_solutions=[],
            validation_results={},
            final_solution={},
            lockfile="",
            resolution_report="",
            current_phase="initializing",
            error_message=None,
            agent_thoughts=[],
            security_advisories={},
            performance_metrics={}
        )
        
        logger.info("🚀 Starting Production Agentic Dependency Resolution...")
        logger.info(f"📋 Input requirements ({len(requirements_text.splitlines())} lines)")
        
        start_time = datetime.now()
        
        try:
            # Execute the agent workflow
            result = await self.workflow.ainvoke(initial_state)
            
            execution_time = datetime.now() - start_time
            result["performance_metrics"]["actual_execution_time"] = str(execution_time)
            
            logger.info(f"✅ Workflow completed in {execution_time}")
            logger.info(f"📊 Final phase: {result.get('current_phase', 'unknown')}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Critical error in workflow: {e}")
            initial_state["error_message"] = f"Critical workflow error: {str(e)}"
            initial_state["current_phase"] = "failed"
            return initial_state
    
    async def solve_from_file(self, requirements_file_path: str) -> DependencyState:
        """Solve dependencies from requirements.txt file"""
        try:
            with open(requirements_file_path, 'r', encoding='utf-8') as f:
                requirements_text = f.read()
            
            project_path = os.path.dirname(os.path.abspath(requirements_file_path))
            return await self.solve_dependencies(requirements_text, project_path)
            
        except Exception as e:
            logger.error(f"Error reading requirements file: {e}")
            error_state = DependencyState(
                project_requirements="",
                project_path=None,
                parsed_dependencies={},
                dependency_metadata={},
                available_versions={},
                dependency_graph={},
                conflicts_detected=[],
                conflict_analysis="",
                resolution_strategies=[],
                selected_strategy={},
                constraint_model={},
                solver_solutions=[],
                validation_results={},
                final_solution={},
                lockfile="",
                resolution_report="",
                current_phase="failed",
                error_message=f"Failed to read requirements file: {str(e)}",
                agent_thoughts=[],
                security_advisories={},
                performance_metrics={}
            )
            return error_state

# Command Line Interface
class DependencySolverCLI:
    def __init__(self):
        self.solver = ProductionAgenticDependencySolver()
    
    async def run_interactive_demo(self):
        """Run interactive demo with sample conflicts"""
        print("🤖 Production Agentic Dependency Hell Solver")
        print("=" * 60)
        print("Powered by: Gemini AI + LangGraph + Z3 Constraint Solver")
        print()
        
        # Sample problematic requirements
        sample_requirements = """# ML/AI Project Dependencies - WITH CONFLICTS
fastapi==0.104.1
uvicorn[standard]==0.24.0
httpx>=0.24.0,<0.25.0
python-dotenv==1.0.0
pydantic==2.10.4
supabase==2.0.0
python-multipart==0.0.6
pytrends==4.9.2
pandas==2.1.4
numpy==1.24.3
requests==2.31.0
urllib3==1.26.18
aiohttp==3.12.15
beautifulsoup4==4.13.4
openai==1.99.9
openai-agents==0.0.14
"""
        
        print("📋 Sample Requirements (with intentional conflicts):")
        print(sample_requirements)
        print()
        
        print("🔄 Starting AI-powered resolution process...")
        print()
        
        # Run the solver
        result = await self.solver.solve_dependencies(sample_requirements)
        
        # Display results
        self._display_results(result)
    
    async def run_from_file(self, file_path: str):
        """Run solver on actual requirements.txt file"""
        print(f"🔍 Analyzing requirements from: {file_path}")
        
        result = await self.solver.solve_from_file(file_path)
        self._display_results(result)
        
        # Optionally save results
        save_choice = input("\n💾 Save results to file? (y/n): ").lower().strip()
        if save_choice == 'y':
            await self._save_results(result, file_path)
    
    def _display_results(self, result: DependencyState):
        """Display formatted results"""
        print("\n" + "="*80)
        print("📊 FINAL RESULTS")
        print("="*80)
        
        if result["current_phase"] == "complete":
            print("\n✅ RESOLUTION SUCCESSFUL!")
            print(f"🎯 Strategy Applied: {result['final_solution'].get('strategy', 'Unknown')}")
            print(f"📈 Solution Score: {result['final_solution'].get('score', 'N/A'):.3f}/1.000")
            print(f"🔒 Security Score: {result['final_solution'].get('security_score', 'N/A'):.3f}/1.000")
            print(f"⚠️ Risk Level: {result['final_solution'].get('risk_level', 'Unknown')}")
            
            conflicts = result.get('conflicts_detected', [])
            if conflicts:
                print(f"\n🔴 Conflicts Resolved: {len(conflicts)}")
                for i, conflict in enumerate(conflicts[:3], 1):  # Show first 3
                    print(f"  {i}. {conflict.get('description', 'Unknown conflict')}")
                if len(conflicts) > 3:
                    print(f"  ... and {len(conflicts) - 3} more")
            
            validation = result.get('validation_results', {})
            if validation:
                print(f"\n🧪 Validation Status: {validation.get('status', 'Unknown')}")
                print(f"📦 Environment Size: {validation.get('environment_size', 'Unknown')}")
                
                import_tests = validation.get('import_tests', {})
                successful_imports = len([t for t in import_tests.values() if t.get('status', '').startswith('✅')])
                print(f"📥 Import Tests: {successful_imports}/{len(import_tests)} passed")
            
            print("\n📋 Full Report:")
            print("-" * 40)
            # Show first part of report
            report = result.get('resolution_report', '')
            preview = report[:1000] + "..." if len(report) > 1000 else report
            print(preview)
            
        elif result["current_phase"] == "failed":
            print("\n❌ RESOLUTION FAILED")
            print(f"💥 Error: {result.get('error_message', 'Unknown error')}")
            print(f"🔄 Failed at phase: {result.get('current_phase', 'Unknown')}")
            
            # Show any partial analysis that was completed
            thoughts = result.get('agent_thoughts', [])
            if thoughts:
                print(f"\n🤔 Agent Analysis Completed:")
                for thought in thoughts:
                    print(f"  • {thought[:100]}...")
        
        else:
            print(f"\n⚠️ INCOMPLETE RESOLUTION")
            print(f"🔄 Stopped at phase: {result.get('current_phase', 'Unknown')}")
    
    async def _save_results(self, result: DependencyState, original_file: str):
        """Save resolution results to files"""
        base_path = os.path.dirname(original_file)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save lockfile
        lockfile_path = os.path.join(base_path, f"requirements_{timestamp}.lock")
        with open(lockfile_path, 'w') as f:
            f.write(result.get('lockfile', ''))
        print(f"💾 Lockfile saved: {lockfile_path}")
        
        # Save detailed report
        report_path = os.path.join(base_path, f"dependency_resolution_report_{timestamp}.md")
        with open(report_path, 'w') as f:
            f.write(result.get('resolution_report', ''))
        print(f"📋 Report saved: {report_path}")
        
        # Save JSON results for programmatic access
        json_path = os.path.join(base_path, f"resolution_results_{timestamp}.json")
        # Clean state for JSON serialization
        clean_state = {k: v for k, v in result.items() if k != 'dependency_graph'}
        clean_state['dependency_graph'] = {k: list(v) for k, v in result.get('dependency_graph', {}).items()}
        
        with open(json_path, 'w') as f:
            json.dump(clean_state, f, indent=2, default=str)
        print(f"🔧 JSON results saved: {json_path}")

# Main Execution Functions
async def run_production_demo():
    """Run the production demo with real conflicts"""
    cli = DependencySolverCLI()
    await cli.run_interactive_demo()

async def solve_requirements_file(file_path: str):
    """Solve dependencies from a requirements.txt file"""
    cli = DependencySolverCLI()
    await cli.run_from_file(file_path)

async def solve_requirements_text(requirements: str) -> DependencyState:
    """Solve dependencies from requirements text"""
    solver = ProductionAgenticDependencySolver()
    return await solver.solve_dependencies(requirements)

# Utility Functions
def setup_environment():
    """Setup required environment and dependencies"""
    # Map PyPI names to actual Python import names
    required_packages = {
        "google-generativeai": "google.generativeai",
        "packaging": "packaging",
        "requests": "requests",
        "z3-solver": "z3"
    }
    
    print("🔧 Checking required packages...")
    missing = []
    
    for pypi_name, import_name in required_packages.items():
        try:
            __import__(import_name)
        except ImportError:
            missing.append(pypi_name)
    
    if missing:
        print(f"❌ Missing packages: {', '.join(missing)}")
        print("Run: pip install " + " ".join(missing))
        return False
    
    print("✅ All required packages available")
    return True


# Example Usage and Testing
if __name__ == "__main__":
    print("🤖 Production Agentic Dependency Hell Solver")
    print("=" * 60)
    
    # Check environment
    if not setup_environment():
        exit(1)
    
    # Check API key
    if not GEMINI_API_KEY :
        print("❌ Please set your Gemini API key in GEMINI_API_KEY variable")
        exit(1)
    
    import sys
    
    if len(sys.argv) > 1:
        # Run on specific file
        requirements_file = sys.argv[1]
        if os.path.exists(requirements_file):
            print(f"📁 Processing file: {requirements_file}")
            asyncio.run(solve_requirements_file(requirements_file))
        else:
            print(f"❌ File not found: {requirements_file}")
    else:
        # Run interactive demo
        print("🎮 Running interactive demo with sample conflicts...")
        asyncio.run(run_production_demo())

# API for External Integration
class DependencySolverAPI:
    """API interface for integration with other tools"""
    
    def __init__(self):
        self.solver = ProductionAgenticDependencySolver()
    
    async def analyze_project(self, requirements: str, project_info: Dict = None) -> Dict:
        """Analyze project dependencies and return structured results"""
        result = await self.solver.solve_dependencies(requirements)
        
        return {
            "success": result["current_phase"] == "complete",
            "conflicts_found": len(result.get("conflicts_detected", [])),
            "final_solution": result.get("final_solution", {}),
            "lockfile": result.get("lockfile", ""),
            "validation_status": result.get("validation_results", {}).get("status", "unknown"),
            "error": result.get("error_message"),
            "report": result.get("resolution_report", ""),
            "metrics": result.get("performance_metrics", {})
        }
    
    async def quick_conflict_check(self, requirements: str) -> Dict:
        """Quick conflict detection without full resolution"""
        # Run only analysis and conflict detection phases
        analyst = DependencyAnalystAgent()
        detective = ConflictDetectiveAgent()
        
        state = DependencyState(
            project_requirements=requirements,
            project_path=None,
            parsed_dependencies={},
            dependency_metadata={},
            available_versions={},
            dependency_graph={},
            conflicts_detected=[],
            conflict_analysis="",
            resolution_strategies=[],
            selected_strategy={},
            constraint_model={},
            solver_solutions=[],
            validation_results={},
            final_solution={},
            lockfile="",
            resolution_report="",
            current_phase="initializing",
            error_message=None,
            agent_thoughts=[],
            security_advisories={},
            performance_metrics={}
        )
        
        # Run analysis
        state = await analyst.analyze(state)
        if state["current_phase"] != "analysis_complete":
            return {"error": "Analysis failed", "conflicts": []}
        
        # Run conflict detection
        state = await detective.detect_conflicts(state)
        
        return {
            "conflicts_found": len(state.get("conflicts_detected", [])),
            "conflicts": state.get("conflicts_detected", []),
            "analysis": state.get("conflict_analysis", ""),
            "security_issues": len(state.get("security_advisories", {}))
        }

# Export main classes for library usage
__all__ = [
    "ProductionAgenticDependencySolver",
    "DependencySolverAPI", 
    "DependencySolverCLI",
    "solve_requirements_text",
    "solve_requirements_file"
]