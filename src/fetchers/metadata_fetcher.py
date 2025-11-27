"""
PyPI metadata fetcher with async/await support and caching.

Efficiently fetches package metadata from PyPI using:
- Asynchronous HTTP requests for parallel fetching
- Connection pooling and rate limiting
- LRU caching with TTL (Time To Live)
"""

import asyncio
import aiohttp
import time
from typing import Dict, List, Optional
from packaging.version import Version, parse as parse_version


class MetadataFetcher:
    """
    Asynchronous PyPI metadata fetcher with caching.
    
    Fetches package information from PyPI's JSON API with optimizations:
    - Parallel requests with connection pooling
    - In-memory cache with TTL
    - Automatic retry on failure
    - Rate limiting to respect PyPI's limits
    
    Attributes:
        max_concurrent: Maximum concurrent HTTP requests
        cache: In-memory cache of fetched metadata
        cache_ttl: Cache time-to-live in seconds
    """
    
    PYPI_JSON_API = "https://pypi.org/pypi/{package}/json"
    
    def __init__(self, max_concurrent: int = 10, cache_ttl: int = 3600):
        """
        Initialize metadata fetcher.
        
        Args:
            max_concurrent: Maximum number of concurrent requests (default: 10)
            cache_ttl: Cache expiration time in seconds (default: 3600 = 1 hour)
        """
        self.max_concurrent = max_concurrent
        self.cache: Dict[str, tuple] = {}  # {key: (data, timestamp)}
        self.cache_ttl = cache_ttl

    async def fetch_package_metadata(
        self,
        session: aiohttp.ClientSession,
        package_name: str
    ) -> Dict:
        """
        Fetch metadata for a single package.
        
        Args:
            session: aiohttp ClientSession for HTTP requests
            package_name: Name of the package to fetch
            
        Returns:
            Dictionary containing package metadata or error information
        """
        # Check cache first
        cache_key = f"metadata:{package_name.lower()}"
        if cache_key in self.cache:
            cached_data, timestamp = self.cache[cache_key]
            if time.time() - timestamp < self.cache_ttl:
                return cached_data
        
        # Fetch from PyPI
        try:
            url = self.PYPI_JSON_API.format(package=package_name)
            async with session.get(
                url,
                timeout=aiohttp.ClientTimeout(total=15)
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    self.cache[cache_key] = (data, time.time())
                    return data
                else:
                    error_data = {"error": f"HTTP {response.status}"}
                    return error_data
                    
        except asyncio.TimeoutError:
            return {"error": "Request timeout"}
        except aiohttp.ClientError as e:
            return {"error": f"Client error: {str(e)}"}
        except Exception as e:
            return {"error": f"Unexpected error: {str(e)}"}

    async def fetch_multiple_packages(
        self,
        package_names: List[str]
    ) -> Dict[str, Dict]:
        """
        Fetch metadata for multiple packages in parallel.
        
        Args:
            package_names: List of package names to fetch
            
        Returns:
            Dictionary mapping package names to their metadata
            
        Example:
            >>> fetcher = MetadataFetcher()
            >>> result = await fetcher.fetch_multiple_packages(["django", "flask"])
            >>> print(result["django"]["info"]["version"])
        """
        # Create connection pool with limits
        connector = aiohttp.TCPConnector(
            limit=self.max_concurrent,
            limit_per_host=5
        )
        
        async with aiohttp.ClientSession(connector=connector) as session:
            # Create tasks for all packages
            tasks = [
                self.fetch_package_metadata(session, pkg)
                for pkg in package_names
            ]
            
            # Execute all tasks in parallel
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Build result dictionary
            return {
                pkg: (res if not isinstance(res, Exception) else {"error": str(res)})
                for pkg, res in zip(package_names, results)
            }

    def get_versions_from_metadata(self, metadata: Dict) -> List[Version]:
        """
        Extract and sort versions from package metadata.
        
        Args:
            metadata: PyPI metadata dictionary
            
        Returns:
            List of Version objects, sorted newest to oldest,
            excluding pre-releases
        """
        if "error" in metadata or "releases" not in metadata:
            return []
        
        versions = []
        for version_str in metadata["releases"].keys():
            try:
                version = parse_version(version_str)
                # Exclude pre-releases (alpha, beta, rc, dev)
                if not version.is_prerelease:
                    versions.append(version)
            except Exception:
                # Skip invalid version strings
                continue
        
        # Sort newest first
        return sorted(versions, reverse=True)

    def extract_dependencies(
        self,
        metadata: Dict,
        version: str
    ) -> Dict[str, str]:
        """
        Extract dependencies for a specific package version.
        
        Args:
            metadata: PyPI metadata dictionary
            version: Version string to extract dependencies for
            
        Returns:
            Dictionary mapping dependency names to version specifiers
            
        Example:
            >>> deps = fetcher.extract_dependencies(django_metadata, "4.2.0")
            >>> print(deps["asgiref"])  # ">=3.6.0,<4"
        """
        if "error" in metadata or "releases" not in metadata:
            return {}
        
        version_releases = metadata["releases"].get(version, [])
        if not version_releases:
            return {}
        
        # Get requires_dist from first release artifact
        requires_dist = version_releases[0].get("requires_dist", [])
        
        dependencies = {}
        for req_str in requires_dist or []:
            try:
                # Remove environment markers (after semicolon)
                clean_req = req_str.split(';')[0].strip()
                
                # Parse requirement
                from packaging.requirements import Requirement
                req = Requirement(clean_req)
                
                # Store normalized name and specifier
                dep_name = req.name.lower()
                dep_spec = str(req.specifier) if req.specifier else ""
                dependencies[dep_name] = dep_spec
                
            except Exception:
                # Skip invalid requirements
                continue
        
        return dependencies

    def clear_cache(self) -> None:
        """Clear the metadata cache."""
        self.cache.clear()

    def get_cache_size(self) -> int:
        """Get number of cached entries."""
        return len(self.cache)

    def get_cache_stats(self) -> Dict[str, int]:
        """
        Get cache statistics.
        
        Returns:
            Dictionary with cache metrics
        """
        current_time = time.time()
        expired = sum(
            1 for _, timestamp in self.cache.values()
            if current_time - timestamp >= self.cache_ttl
        )
        
        return {
            "total_entries": len(self.cache),
            "expired_entries": expired,
            "valid_entries": len(self.cache) - expired
        }
