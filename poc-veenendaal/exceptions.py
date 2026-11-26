#!/usr/bin/env python3
"""Custom exceptions for poc-veenendaal.

This module provides a hierarchy of custom exceptions for consistent error handling
across the poc-veenendaal package.
"""

from typing import Optional, Any


class PocVeenendaalError(Exception):
    """Base exception for all poc-veenendaal errors."""
    
    def __init__(
        self,
        message: str,
        code: Optional[str] = None,
        details: Optional[dict] = None
    ):
        super().__init__(message)
        self.message = message
        self.code = code or "POC_VEENENDAAL_ERROR"
        self.details = details or {}
    
    def __str__(self) -> str:
        if self.details:
            return f"{self.code}: {self.message} | {self.details}"
        return f"{self.code}: {self.message}"
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self.message!r}, code={self.code!r})"


class ConfigurationError(PocVeenendaalError):
    """Raised when there's a configuration problem."""
    
    def __init__(self, message: str, config_key: Optional[str] = None):
        super().__init__(message, code="CONFIG_ERROR")
        self.config_key = config_key


class FileError(PocVeenendaalError):
    """Base class for file-related errors."""
    
    def __init__(self, message: str, path: Optional[str] = None):
        super().__init__(message, code="FILE_ERROR")
        self.path = path


class CacheError(PocVeenendaalError):
    """Base class for cache-related errors."""
    pass


class FetchError(PocVeenendaalError):
    """Base class for data fetching errors."""
    
    def __init__(self, message: str, url: Optional[str] = None, status_code: Optional[int] = None):
        super().__init__(message, code="FETCH_ERROR")
        self.url = url
        self.status_code = status_code


class GeometryError(PocVeenendaalError):
    """Base class for geometry-related errors."""
    pass


class InvalidGeometryError(GeometryError):
    """Raised when a geometry is invalid."""
    
    def __init__(self, message: str, geom: Optional[dict] = None):
        super().__init__(message, code="INVALID_GEOMETRY")
        self.geom = geom


class ValidationError(PocVeenendaalError):
    """Base class for validation errors."""
    
    def __init__(self, message: str, check: Optional[str] = None):
        super().__init__(message, code="VALIDATION_ERROR")
        self.check = check


class V0Error(ValidationError):
    """V0 validation error (structure)."""
    
    def __init__(self, message: str, check: Optional[str] = None):
        super().__init__(message, check=check, code="V0_ERROR")


class V1Error(ValidationError):
    """V1 validation error (geometry sanity)."""
    
    def __init__(self, message: str, check: Optional[str] = None):
        super().__init__(message, check=check, code="V1_ERROR")


class V2Error(ValidationError):
    """V2 validation error (source traceability)."""
    
    def __init__(self, message: str, check: Optional[str] = None):
        super().__init__(message, check=check, code="V2_ERROR")


class V3Error(ValidationError):
    """V3 validation error (independent recalculation)."""
    
    def __init__(self, message: str, check: Optional[str] = None):
        super().__init__(message, check=check, code="V3_ERROR")


class RunError(PocVeenendaalError):
    """Base class for run-related errors."""
    pass


class NoPreviousRunError(RunError):
    """Raised when a required previous run is not found."""
    
    def __init__(self, pattern: str, message: Optional[str] = None):
        msg = message or f"No previous run found for pattern: {pattern}"
        super().__init__(msg, code="NO_PREVIOUS_RUN")
        self.pattern = pattern
