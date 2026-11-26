#!/usr/bin/env python3
"""Utility functions for poc-veenendaal.

This module contains common utility functions used throughout the poc-veenendaal package.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar, Union

import requests

# Configure module-level logger
logger = logging.getLogger(__name__)

# Type variable for generic functions
T = TypeVar('T')


# ============================================================================
# TIME UTILITIES
# ============================================================================

def utcnow() -> str:
    """Get current UTC timestamp in ISO format.
    
    Returns:
        ISO formatted UTC timestamp string.
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_duration(seconds: float) -> str:
    """Format a duration in seconds to a human-readable string.
    
    Args:
        seconds: Duration in seconds.
        
    Returns:
        Formatted string (e.g., "1h 23m 45s" or "45.2s").
    """
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes}m {secs:.1f}s"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = seconds % 60
        return f"{hours}h {minutes}m {secs:.1f}s"


# ============================================================================
# HASHING UTILITIES
# ============================================================================

def sha256_file(path: Path) -> str:
    """Calculate SHA256 hash of a file.
    
    Args:
        path: Path to the file.
        
    Returns:
        Hexadecimal SHA256 hash.
        
    Raises:
        FileNotFoundError: If the file doesn't exist.
    """
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def sha256_data(data: bytes) -> str:
    """Calculate SHA256 hash of raw data.
    
    Args:
        data: Raw bytes.
        
    Returns:
        Hexadecimal SHA256 hash.
    """
    return hashlib.sha256(data).hexdigest()


def sha256_json(obj: Any) -> str:
    """Calculate SHA256 hash of a JSON-serializable object.
    
    Args:
        obj: JSON-serializable object.
        
    Returns:
        Hexadecimal SHA256 hash.
    """
    data = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(data).hexdigest()


# ============================================================================
# FILE UTILITIES
# ============================================================================

def ensure_directory(path: Path) -> None:
    """Ensure a directory exists, create if it doesn't.
    
    Args:
        path: Path to the directory.
    """
    path.mkdir(parents=True, exist_ok=True)


def read_json_file(path: Path) -> Dict[str, Any]:
    """Read and parse a JSON file.
    
    Args:
        path: Path to the JSON file.
        
    Returns:
        Parsed JSON as a dictionary.
        
    Raises:
        FileNotFoundError: If the file doesn't exist.
        json.JSONDecodeError: If the file contains invalid JSON.
    """
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def write_json_file(path: Path, data: Any, indent: int = 2, ensure_ascii: bool = False) -> None:
    """Write a JSON file.
    
    Args:
        path: Path to the file.
        data: Data to write.
        indent: Indentation level.
        ensure_ascii: If True, escape non-ASCII characters.
    """
    ensure_directory(path.parent)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=indent, ensure_ascii=ensure_ascii)


def file_size_mb(path: Path) -> float:
    """Get file size in megabytes.
    
    Args:
        path: Path to the file.
        
    Returns:
        File size in MB.
    """
    return path.stat().st_size / (1024 * 1024)


# ============================================================================
# HTTP UTILITIES
# ============================================================================

class HTTPError(Exception):
    """HTTP request error."""
    
    def __init__(self, url: str, status_code: int, message: str = "", response: Optional[str] = None):
        self.url = url
        self.status_code = status_code
        self.message = message
        self.response = response
        super().__init__(f"HTTP {status_code} for {url}: {message}")


def fetch_url(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    timeout: int = 90,
    max_retries: int = 3,
    retry_delay: float = 1.0
) -> requests.Response:
    """Fetch a URL with retry logic and error handling.
    
    Args:
        url: URL to fetch.
        params: Query parameters.
        timeout: Timeout in seconds.
        max_retries: Maximum number of retry attempts.
        retry_delay: Base delay between retries in seconds.
        
    Returns:
        requests.Response object.
        
    Raises:
        HTTPError: If the request fails after all retries.
    """
    for attempt in range(max_retries):
        try:
            response = requests.get(url, params=params, timeout=timeout)
            
            # Check for success
            if response.status_code < 400:
                return response
            
            # Check for rate limiting
            if response.status_code == 429:
                retry_after = float(response.headers.get("Retry-After", retry_delay * (2 ** attempt)))
                if attempt < max_retries - 1:
                    logger.warning(f"Rate limited on attempt {attempt + 1}. Retrying in {retry_after:.1f}s...")
                    time.sleep(retry_after)
                    continue
            
            # Other errors
            response.raise_for_status()
            
        except requests.exceptions.Timeout as e:
            logger.warning(f"Timeout on attempt {attempt + 1}: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay * (2 ** attempt))  # Exponential backoff
                continue
            raise HTTPError(url, 0, str(e))
        
        except requests.exceptions.RequestException as e:
            logger.warning(f"Request failed on attempt {attempt + 1}: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay * (2 ** attempt))
                continue
            raise HTTPError(url, 0, str(e))
    
    # Should not reach here, but just in case
    raise HTTPError(url, 0, f"Failed after {max_retries} attempts")


# ============================================================================
# RETRY DECORATOR
# ============================================================================

def retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Tuple[type, ...] = (Exception,),
    log_level: str = "warning"
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator to retry a function on failure.
    
    Args:
        max_attempts: Maximum number of attempts.
        delay: Initial delay between attempts in seconds.
        backoff: Multiplier for delay after each attempt.
        exceptions: Tuple of exception types to catch and retry on.
        log_level: Log level for retry messages.
        
    Returns:
        Decorated function.
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception: Optional[Exception] = None
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    
                    if attempt < max_attempts - 1:
                        actual_delay = delay * (backoff ** attempt)
                        getattr(logger, log_level)(
                            f"Attempt {attempt + 1}/{max_attempts} failed: {e}. "
                            f"Retrying in {actual_delay:.1f}s..."
                        )
                        time.sleep(actual_delay)
                    else:
                        logger.error(f"All {max_attempts} attempts failed")
            
            # All attempts failed
            raise last_exception  # type: ignore
        
        return wrapper
    return decorator


# ============================================================================
# CACHING UTILITIES
# ============================================================================

class CacheEntry:
    """Represents a cache entry with metadata."""
    
    def __init__(
        self,
        path: Path,
        meta_path: Path,
        data: Any,
        sha256: str,
        fetched_at: str,
        source: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None
    ):
        self.path = path
        self.meta_path = meta_path
        self.data = data
        self.sha256 = sha256
        self.fetched_at = fetched_at
        self.source = source
        self.params = params
    
    def save(self) -> None:
        """Save the cache entry to disk."""
        ensure_directory(self.path.parent)
        
        # Save data
        write_json_file(self.path, self.data)
        
        # Save metadata
        meta = {
            "sha256": self.sha256,
            "fetchedAt": self.fetched_at,
            "source": self.source,
            "params": self.params,
            "size": self.path.stat().st_size if self.path.exists() else 0
        }
        write_json_file(self.meta_path, meta)
    
    @classmethod
    def load(cls, path: Path, meta_path: Path) -> Optional['CacheEntry']:
        """Load a cache entry from disk.
        
        Args:
            path: Path to the cached data file.
            meta_path: Path to the metadata file.
            
        Returns:
            CacheEntry if valid, None otherwise.
        """
        if not path.exists() or not meta_path.exists():
            return None
        
        try:
            data = read_json_file(path)
            meta = read_json_file(meta_path)
            
            # Verify SHA256
            calculated_sha = sha256_file(path)
            if calculated_sha != meta.get("sha256"):
                logger.warning(f"SHA256 mismatch for {path}. Cache may be corrupted.")
                return None
            
            return cls(
                path=path,
                meta_path=meta_path,
                data=data,
                sha256=meta.get("sha256", ""),
                fetched_at=meta.get("fetchedAt", ""),
                source=meta.get("source"),
                params=meta.get("params")
            )
        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"Failed to load cache entry: {e}")
            return None


def load_or_fetch(
    cache_key: str,
    fetch_func: Callable[[], Any],
    cache_dir: Path,
    ttl_seconds: Optional[float] = None
) -> Tuple[Any, bool]:
    """Load from cache or fetch fresh data.
    
    Args:
        cache_key: Unique key for the cache entry.
        fetch_func: Function to call to fetch fresh data.
        cache_dir: Directory to store cache files.
        ttl_seconds: Optional TTL in seconds. If None, cache never expires.
        
    Returns:
        Tuple of (data, was_cached).
    """
    ensure_directory(cache_dir)
    
    cache_path = cache_dir / f"{cache_key}.json"
    meta_path = cache_dir / f"{cache_key}.meta.json"
    
    # Try to load from cache
    entry = CacheEntry.load(cache_path, meta_path)
    if entry is not None:
        # Check TTL
        if ttl_seconds is not None:
            fetched_at = datetime.fromisoformat(entry.fetched_at.replace('Z', '+00:00'))
            age = datetime.now(timezone.utc) - fetched_at
            if age.total_seconds() > ttl_seconds:
                # Cache expired
                entry = None
    
    if entry is not None:
        return entry.data, True
    
    # Fetch fresh data
    logger.info(f"Cache miss for {cache_key}, fetching fresh data...")
    data = fetch_func()
    
    # Save to cache
    sha = sha256_json(data)
    entry = CacheEntry(
        path=cache_path,
        meta_path=meta_path,
        data=data,
        sha256=sha,
        fetched_at=utcnow()
    )
    entry.save()
    
    return data, False


# ============================================================================
# STRING UTILITIES
# ============================================================================

def format_number(num: float, decimals: int = 2) -> str:
    """Format a number with thousand separators and specified decimals.
    
    Args:
        num: Number to format.
        decimals: Number of decimal places.
        
    Returns:
        Formatted string.
    """
    return f"{num:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def truncate_string(s: str, max_length: int = 50, ellipsis: str = "...") -> str:
    """Truncate a string to a maximum length.
    
    Args:
        s: String to truncate.
        max_length: Maximum length.
        ellipsis: Ellipsis to use when truncating.
        
    Returns:
        Truncated string.
    """
    if len(s) <= max_length:
        return s
    return s[:max_length - len(ellipsis)] + ellipsis


# ============================================================================
# PROGRESS UTILITIES
# ============================================================================

class ProgressBar:
    """Simple text-based progress bar."""
    
    def __init__(self, total: int, description: str = "", width: int = 40):
        self.total = total
        self.current = 0
        self.description = description
        self.width = width
        self.start_time = time.time()
    
    def update(self, n: int = 1) -> None:
        """Update progress by n items."""
        self.current += n
        self._display()
    
    def _display(self) -> None:
        """Display the current progress."""
        if self.total == 0:
            percent = 100
        else:
            percent = (self.current / self.total) * 100
        
        filled = int(self.width * percent / 100)
        bar = "█" * filled + "░" * (self.width - filled)
        
        elapsed = time.time() - self.start_time
        if self.current > 0 and elapsed > 0:
            rate = self.current / elapsed
            eta = (self.total - self.current) / rate if rate > 0 else 0
            eta_str = format_duration(eta)
        else:
            eta_str = "--:--"
        
        desc = f" {self.description}" if self.description else ""
        print(f"\r{desc} [{bar}] {self.current}/{self.total} ({percent:.1f}%) ETA: {eta_str}", end="")
    
    def finish(self) -> None:
        """Finish the progress bar and print a newline."""
        self.current = self.total
        self._display()
        print()


def progressbar(iterable: Any, total: Optional[int] = None, description: str = "") -> Any:
    """Wrap an iterable with a progress bar.
    
    Args:
        iterable: Iterable to wrap.
        total: Total number of items (if not provided, will try to get from len()).
        description: Description to display.
        
    Returns:
        The same iterable, but with progress display.
    """
    if total is None:
        try:
            total = len(iterable)
        except TypeError:
            total = 0
    
    pbar = ProgressBar(total, description)
    
    for item in iterable:
        yield item
        pbar.update(1)
    
    pbar.finish()


# ============================================================================
# DICTIONARY UTILITIES
# ============================================================================

def get_nested(d: Dict[str, Any], keys: List[str], default: Any = None) -> Any:
    """Get a nested value from a dictionary.
    
    Args:
        d: Dictionary to search.
        keys: List of keys to traverse.
        default: Default value if key not found.
        
    Returns:
        Value at the nested path, or default if not found.
    """
    current = d
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return default
    return current


def set_nested(d: Dict[str, Any], keys: List[str], value: Any) -> None:
    """Set a nested value in a dictionary.
    
    Args:
        d: Dictionary to modify.
        keys: List of keys to traverse.
        value: Value to set.
    """
    current = d
    for key in keys[:-1]:
        if key not in current:
            current[key] = {}
        current = current[key]
    current[keys[-1]] = value


def merge_dicts(*dicts: Dict[str, Any]) -> Dict[str, Any]:
    """Merge multiple dictionaries, with later dicts overriding earlier ones.
    
    Args:
        *dicts: Dictionaries to merge.
        
    Returns:
        Merged dictionary.
    """
    result: Dict[str, Any] = {}
    for d in dicts:
        if d:
            result.update(d)
    return result


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Deep merge two dictionaries.
    
    Values from override take precedence over base.
    Nested dictionaries are merged recursively.
    
    Args:
        base: Base dictionary.
        override: Dictionary with override values.
        
    Returns:
        Merged dictionary.
    """
    result = base.copy()
    
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    
    return result


# ============================================================================
# LIST UTILITIES
# ============================================================================

def chunked(iterable: Any, size: int) -> List[List[Any]]:
    """Split an iterable into chunks of specified size.
    
    Args:
        iterable: Iterable to chunk.
        size: Chunk size.
        
    Returns:
        List of chunks.
    """
    result = []
    chunk = []
    for item in iterable:
        chunk.append(item)
        if len(chunk) == size:
            result.append(chunk)
            chunk = []
    if chunk:
        result.append(chunk)
    return result


def first(iterable: Any, default: Any = None) -> Any:
    """Get the first item from an iterable.
    
    Args:
        iterable: Iterable to search.
        default: Default value if iterable is empty.
        
    Returns:
        First item, or default if empty.
    """
    try:
        return next(iter(iterable))
    except StopIteration:
        return default


def last(iterable: Any, default: Any = None) -> Any:
    """Get the last item from an iterable.
    
    Args:
        iterable: Iterable to search.
        default: Default value if iterable is empty.
        
    Returns:
        Last item, or default if empty.
    """
    try:
        *_, item = iterable
        return item
    except (ValueError, TypeError):
        return default


# ============================================================================
# PATH UTILITIES
# ============================================================================

def find_files(directory: Path, pattern: str = "*", recursive: bool = True) -> List[Path]:
    """Find files matching a pattern in a directory.
    
    Args:
        directory: Directory to search.
        pattern: Glob pattern to match.
        recursive: If True, search recursively.
        
    Returns:
        List of matching file paths.
    """
    if recursive:
        return list(directory.rglob(pattern))
    return list(directory.glob(pattern))


def get_latest_file(directory: Path, pattern: str = "*") -> Optional[Path]:
    """Get the most recently modified file matching a pattern.
    
    Args:
        directory: Directory to search.
        pattern: Glob pattern to match.
        
    Returns:
        Path to the latest file, or None if no matches.
    """
    files = find_files(directory, pattern)
    if not files:
        return None
    return max(files, key=lambda p: p.stat().st_mtime)
