#!/usr/bin/env python3
"""Validation utilities for poc-veenendaal.

This module provides validation functions for geometry, data, and configurations
to ensure the poc-veenendaal engine operates correctly and produces reliable results.
"""

from __future__ import annotations

import math
from typing import List, Tuple, Optional, Union, Any

# Type aliases
Point = Tuple[float, float]
Ring = List[Point]
Polygon = List[Ring]


# ============================================================================
# CONSTANTS
# ============================================================================

# Floating point tolerance for comparisons
EPSILON = 1e-9

# Minimum number of points for valid geometries
MIN_POINTS_LINE = 2
MIN_POINTS_POLYGON = 3

# Coordinate bounds for RD coordinates (EPSG:28992)
# Netherlands is roughly: x in [0, 300000], y in [300000, 650000]
RD_X_MIN = -1000000
RD_X_MAX = 1000000
RD_Y_MIN = -1000000
RD_Y_MAX = 1000000

# Maximum polygon area (1000 km²) - reasonable for Dutch municipalities
MAX_POLYGON_AREA = 1e9  # m² = 1000 km²


# ============================================================================
# COORDINATE VALIDATION
# ============================================================================

def is_valid_coordinate(coord: Any) -> bool:
    """Check if a coordinate is valid (finite number).
    
    Args:
        coord: Coordinate value to check.
        
    Returns:
        True if coordinate is a finite number, False otherwise.
    """
    if not isinstance(coord, (int, float)):
        return False
    return not (math.isinf(coord) or math.isnan(coord))


def is_valid_point(point: Any) -> bool:
    """Check if a point has valid coordinates.
    
    Args:
        point: A (x, y) tuple or list.
        
    Returns:
        True if point has valid coordinates, False otherwise.
    """
    if not isinstance(point, (list, tuple)) or len(point) < 2:
        return False
    return all(is_valid_coordinate(c) for c in point[:2])


def is_valid_ring(ring: Ring, closed: bool = True) -> Tuple[bool, Optional[str]]:
    """Validate a polygon ring.
    
    Checks:
    - Has at least MIN_POINTS_POLYGON points
    - All points have valid coordinates
    - Optionally, if closed: first point == last point
    - No duplicate consecutive points
    - Not self-intersecting (basic check)
    
    Args:
        ring: List of (x, y) points.
        closed: If True, require the ring to be closed.
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    # Check minimum points
    if len(ring) < MIN_POINTS_POLYGON:
        return False, f"Ring has {len(ring)} points, minimum is {MIN_POINTS_POLYGON}"
    
    # Check all points are valid
    for i, point in enumerate(ring):
        if not is_valid_point(point):
            return False, f"Invalid point at index {i}: {point}"
    
    # Check if closed (first == last)
    if closed and len(ring) > 0:
        if ring[0] != ring[-1]:
            return False, "Ring is not closed (first point != last point)"
    
    # Check for duplicate consecutive points
    for i in range(len(ring) - 1):
        p1, p2 = ring[i], ring[i + 1]
        if p1 == p2:
            return False, f"Duplicate consecutive points at index {i}"
    
    # Check for self-intersections (basic check)
    if has_self_intersections(ring):
        return False, "Ring appears to be self-intersecting"
    
    return True, None


def is_valid_polygon(poly: Polygon) -> Tuple[bool, Optional[str]]:
    """Validate a polygon with optional holes.
    
    Args:
        poly: Polygon as list of rings.
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not poly:
        return False, "Polygon is empty"
    
    # First ring must be exterior (not closed or can be closed)
    valid, msg = is_valid_ring(poly[0], closed=False)
    if not valid:
        return False, f"Invalid exterior ring: {msg}"
    
    # Check holes (if any)
    for i, hole in enumerate(poly[1:], 1):
        valid, msg = is_valid_ring(hole, closed=False)
        if not valid:
            return False, f"Invalid hole {i}: {msg}"
    
    return True, None


# ============================================================================
# SELF-INTERSECTION DETECTION
# ============================================================================

def segments_intersect(
    a1: Point, a2: Point,
    b1: Point, b2: Point,
    ignore_shared_endpoints: bool = True
) -> bool:
    """Check if two line segments intersect.
    
    Uses the cross-product method to detect intersection.
    
    Args:
        a1, a2: Endpoints of first segment.
        b1, b2: Endpoints of second segment.
        ignore_shared_endpoints: If True, segments sharing an endpoint don't count as intersecting.
        
    Returns:
        True if segments intersect (properly or improperly).
    """
    # Unpack points
    ax1, ay1 = a1
    ax2, ay2 = a2
    bx1, by1 = b1
    bx2, by2 = b2
    
    # Check if segments share an endpoint
    if ignore_shared_endpoints:
        if (a1 == b1 or a1 == b2 or a2 == b1 or a2 == b2):
            return False
    
    # Calculate orientation using cross products
    def ccw(A: Point, B: Point, C: Point) -> float:
        return (B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0])
    
    # Check if the segments straddle each other
    d1 = ccw(a1, a2, b1)
    d2 = ccw(a1, a2, b2)
    d3 = ccw(b1, b2, a1)
    d4 = ccw(b1, b2, a2)
    
    # If the segments straddle each other
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return True
    
    # Check for collinear segments that overlap
    if d1 == 0 and d2 == 0 and d3 == 0 and d4 == 0:
        # Segments are collinear, check if they overlap
        return segments_overlap(a1, a2, b1, b2)
    
    return False


def segments_overlap(
    a1: Point, a2: Point,
    b1: Point, b2: Point
) -> bool:
    """Check if two collinear segments overlap.
    
    Args:
        a1, a2: Endpoints of first segment.
        b1, b2: Endpoints of second segment.
        
    Returns:
        True if segments overlap.
    """
    # Project segments onto x-axis (or y-axis if vertical)
    if a1[0] != a2[0]:  # Not vertical
        a_min = min(a1[0], a2[0])
        a_max = max(a1[0], a2[0])
        b_min = min(b1[0], b2[0])
        b_max = max(b1[0], b2[0])
        return a_max > b_min and b_max > a_min
    else:  # Vertical
        a_min = min(a1[1], a2[1])
        a_max = max(a1[1], a2[1])
        b_min = min(b1[1], b2[1])
        b_max = max(b1[1], b2[1])
        return a_max > b_min and b_max > a_min


def has_self_intersections(ring: Ring) -> bool:
    """Check if a ring has self-intersections.
    
    This is a simplified check that only looks for obvious self-intersections.
    For complex cases, consider using a more sophisticated algorithm or shapely.
    
    Args:
        ring: List of (x, y) points.
        
    Returns:
        True if ring appears to self-intersect.
    """
    n = len(ring)
    if n < 4:
        return False  # Need at least 4 points for self-intersection
    
    # Check non-adjacent edges for intersection
    for i in range(n):
        a1, a2 = ring[i], ring[(i + 1) % n]
        
        # Skip adjacent edges
        for j in range(i + 2, n):
            # Skip edges that share a vertex
            if j == (i + 1) % n or j == (i - 1) % n:
                continue
            
            b1, b2 = ring[j], ring[(j + 1) % n]
            
            if segments_intersect(a1, a2, b1, b2):
                return True
    
    return False


# ============================================================================
# GEOJSON VALIDATION
# ============================================================================

def validate_geojson_geometry(geom: dict) -> Tuple[bool, Optional[str]]:
    """Validate a GeoJSON geometry object.
    
    Args:
        geom: GeoJSON geometry dict.
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not isinstance(geom, dict):
        return False, "Geometry is not a dict"
    
    geom_type = geom.get("type")
    if not geom_type:
        return False, "Geometry has no 'type' field"
    
    coords = geom.get("coordinates")
    if coords is None:
        return False, f"Geometry of type {geom_type} has no 'coordinates'"
    
    # Validate based on type
    if geom_type == "Point":
        if not is_valid_point(coords):
            return False, "Invalid Point coordinates"
    
    elif geom_type == "LineString":
        if not isinstance(coords, list) or len(coords) < MIN_POINTS_LINE:
            return False, f"LineString has {len(coords) if isinstance(coords, list) else 0} points, minimum is {MIN_POINTS_LINE}"
        for i, point in enumerate(coords):
            if not is_valid_point(point):
                return False, f"Invalid point at index {i} in LineString"
    
    elif geom_type == "Polygon":
        valid, msg = is_valid_polygon(coords)
        if not valid:
            return False, f"Invalid Polygon: {msg}"
    
    elif geom_type == "MultiPoint":
        if not isinstance(coords, list):
            return False, "MultiPoint coordinates is not a list"
        for i, point in enumerate(coords):
            if not is_valid_point(point):
                return False, f"Invalid point at index {i} in MultiPoint"
    
    elif geom_type == "MultiLineString":
        if not isinstance(coords, list):
            return False, "MultiLineString coordinates is not a list"
        for i, line in enumerate(coords):
            if not isinstance(line, list) or len(line) < MIN_POINTS_LINE:
                return False, f"LineString {i} has {len(line) if isinstance(line, list) else 0} points, minimum is {MIN_POINTS_LINE}"
            for j, point in enumerate(line):
                if not is_valid_point(point):
                    return False, f"Invalid point at index {j} in LineString {i}"
    
    elif geom_type == "MultiPolygon":
        if not isinstance(coords, list):
            return False, "MultiPolygon coordinates is not a list"
        for i, poly in enumerate(coords):
            valid, msg = is_valid_polygon(poly)
            if not valid:
                return False, f"Invalid Polygon {i}: {msg}"
    
    elif geom_type == "GeometryCollection":
        geometries = geom.get("geometries", [])
        for i, g in enumerate(geometries):
            valid, msg = validate_geojson_geometry(g)
            if not valid:
                return False, f"Invalid geometry {i} in GeometryCollection: {msg}"
    
    else:
        return False, f"Unknown geometry type: {geom_type}"
    
    return True, None


def validate_feature(feature: dict) -> Tuple[bool, Optional[str]]:
    """Validate a GeoJSON feature.
    
    Args:
        feature: GeoJSON feature dict.
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not isinstance(feature, dict):
        return False, "Feature is not a dict"
    
    # Check type
    if feature.get("type") != "Feature":
        return False, f"Feature has type '{feature.get('type')}', expected 'Feature'"
    
    # Check geometry
    geom = feature.get("geometry")
    if geom is None:
        return False, "Feature has no geometry"
    
    valid, msg = validate_geojson_geometry(geom)
    if not valid:
        return False, f"Invalid geometry: {msg}"
    
    return True, None


def validate_feature_collection(fc: dict) -> Tuple[bool, Optional[str]]:
    """Validate a GeoJSON FeatureCollection.
    
    Args:
        fc: GeoJSON FeatureCollection dict.
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not isinstance(fc, dict):
        return False, "FeatureCollection is not a dict"
    
    if fc.get("type") != "FeatureCollection":
        return False, f"Type is '{fc.get('type')}', expected 'FeatureCollection'"
    
    features = fc.get("features", [])
    if not isinstance(features, list):
        return False, "Features is not a list"
    
    for i, feature in enumerate(features):
        valid, msg = validate_feature(feature)
        if not valid:
            return False, f"Invalid feature {i}: {msg}"
    
    return True, None


# ============================================================================
# DATA VALIDATION
# ============================================================================

def validate_bbox(bbox: Any) -> Tuple[bool, Optional[str]]:
    """Validate a bounding box.
    
    Args:
        bbox: Bounding box as (minx, miny, maxx, maxy) or list/tuple.
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return False, f"Bbox must be a 4-element sequence, got {type(bbox)} with length {len(bbox) if hasattr(bbox, '__len__') else 'unknown'}"
    
    minx, miny, maxx, maxy = bbox
    
    # Check all coordinates are valid
    for i, coord in enumerate(bbox):
        if not is_valid_coordinate(coord):
            return False, f"Invalid bbox coordinate at index {i}: {coord}"
    
    # Check order: minx <= maxx, miny <= maxy
    if minx > maxx:
        return False, f"minx ({minx}) > maxx ({maxx})"
    if miny > maxy:
        return False, f"miny ({miny}) > maxy ({maxy})"
    
    return True, None


def validate_geojson_object(obj: dict) -> Tuple[bool, Optional[str]]:
    """Validate any GeoJSON object (Geometry, Feature, FeatureCollection).
    
    Args:
        obj: GeoJSON object to validate.
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    obj_type = obj.get("type")
    
    if not obj_type:
        return False, "GeoJSON object has no 'type' field"
    
    # Check for valid GeoJSON types
    valid_types = {
        "Point", "LineString", "Polygon", "MultiPoint", 
        "MultiLineString", "MultiPolygon", "GeometryCollection",
        "Feature", "FeatureCollection"
    }
    
    if obj_type not in valid_types:
        return False, f"Unknown GeoJSON type: {obj_type}"
    
    # Validate based on type
    if obj_type == "Feature":
        return validate_feature(obj)
    elif obj_type == "FeatureCollection":
        return validate_feature_collection(obj)
    else:
        return validate_geojson_geometry(obj)


# ============================================================================
# AREA VALIDATION
# ============================================================================

def is_reasonable_area(area_m2: float, context: str = "polygon") -> Tuple[bool, Optional[str]]:
    """Check if an area is reasonable for the given context.
    
    Args:
        area_m2: Area in square meters.
        context: Context string (e.g., "polygon", "building", "municipality").
        
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not is_valid_coordinate(area_m2):
        return False, f"Invalid area value: {area_m2}"
    
    if area_m2 < 0:
        return False, f"Negative area: {area_m2} m²"
    
    # Context-specific limits
    limits = {
        "point": 1.0,           # Points should have ~0 area
        "building": 10000.0,     # Buildings typically < 10,000 m²
        "polygon": MAX_POLYGON_AREA,  # General polygons
        "municipality": 1e9,     # Municipalities typically < 1,000 km²
        "netherlands": 4e10,     # Netherlands is ~41,000 km²
    }
    
    limit = limits.get(context, MAX_POLYGON_AREA)
    
    if area_m2 > limit:
        return False, f"Area {area_m2} m² exceeds limit for {context} ({limit} m²)"
    
    return True, None


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def validate_all_features(features: List[dict]) -> Tuple[int, List[str]]:
    """Validate a list of features and collect all errors.
    
    Args:
        features: List of GeoJSON features to validate.
        
    Returns:
        Tuple of (valid_count, error_messages).
    """
    valid_count = 0
    errors = []
    
    for i, feature in enumerate(features):
        valid, msg = validate_feature(feature)
        if valid:
            valid_count += 1
        else:
            errors.append(f"Feature {i}: {msg}")
    
    return valid_count, errors


def assert_valid_geometry(geom: dict, name: str = "geometry") -> None:
    """Assert that a geometry is valid, raise an exception if not.
    
    Args:
        geom: GeoJSON geometry to validate.
        name: Name to use in error message.
        
    Raises:
        ValueError: If the geometry is invalid.
    """
    valid, msg = validate_geojson_geometry(geom)
    if not valid:
        raise ValueError(f"Invalid {name}: {msg}")


def assert_valid_ring(ring: Ring, name: str = "ring") -> None:
    """Assert that a ring is valid, raise an exception if not.
    
    Args:
        ring: Ring to validate.
        name: Name to use in error message.
        
    Raises:
        ValueError: If the ring is invalid.
    """
    valid, msg = is_valid_ring(ring, closed=False)
    if not valid:
        raise ValueError(f"Invalid {name}: {msg}")


def assert_valid_polygon(poly: Polygon, name: str = "polygon") -> None:
    """Assert that a polygon is valid, raise an exception if not.
    
    Args:
        poly: Polygon to validate.
        name: Name to use in error message.
        
    Raises:
        ValueError: If the polygon is invalid.
    """
    valid, msg = is_valid_polygon(poly)
    if not valid:
        raise ValueError(f"Invalid {name}: {msg}")
