from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
from shapely.affinity import rotate
from shapely.geometry import (
    GeometryCollection,
    LineString,
    MultiLineString,
    MultiPolygon,
    Polygon,
    shape,
)
from shapely.ops import unary_union

ACRE_TO_SQM = 4046.8564224
HA_TO_ACRE = 2.47105381


@dataclass
class DroneParams:
    """Editable agricultural drone and spray settings."""

    swath_width_m: float = 3.0          # Effective spray width per pass (m)
    speed_mps: float = 3.0              # Cruise speed while spraying (m/s)
    turn_time_s: float = 6.0            # Average time per 180-degree turn (s)
    tank_size_l: float = 12.0           # Spray tank capacity (L)
    spray_rate_l_per_acre: float = 16.5 # Total mix applied per acre (L/acre; ~40.8 L/ha)
    battery_minutes: float = 12.0       # Effective loaded flight time per battery (min)
    refill_time_min: float = 4.0        # Ground time per refill / battery swap (min)
    overlap_ratio: float = 0.15         # Desired pass-to-pass overlap (0.0 to 0.4)
    crop_height_ft: float = 9.0         # Sugarcane height (ft)
    coordinated_stops: bool = True      # True = combine tank refill + battery swap when possible
    profile_name: str = "Published Sugarcane Trial (Gatkal et al.)"


# Reference profiles grounded in published sugarcane literature and official manufacturer specs
DRONE_PRESETS: Dict[str, DroneParams] = {
    "Published Sugarcane Trial (Gatkal et al.)": DroneParams(
        swath_width_m=3.0,          # Study range 2-4 m effective width; midpoint 3.0 m
        speed_mps=3.0,              # Optimized flying speed: 3 m/s
        turn_time_s=6.0,            # Planning assumption (editable)
        tank_size_l=12.0,           # Study max spraying payload: 12 L (AG-H1 trial class)
        spray_rate_l_per_acre=16.5, # 40.79 L/ha / 2.471 = 16.51 L/acre
        battery_minutes=12.0,       # Planning assumption (editable)
        refill_time_min=4.0,
        overlap_ratio=0.15,
        profile_name="Published Sugarcane Trial (Gatkal et al.)",
    ),
    "DJI Agras T25 (Compact / Village Service)": DroneParams(
        swath_width_m=5.5,          # Official effective spray width: 4-7 m (at 3 m above crop)
        speed_mps=5.0,              # Planning cruise speed (editable)
        turn_time_s=6.0,
        tank_size_l=20.0,           # Official spray tank: 20 L
        spray_rate_l_per_acre=12.0, # Editable application rate (~29.7 L/ha)
        battery_minutes=10.0,       # Conservative loaded flight estimate (editable)
        refill_time_min=4.0,
        overlap_ratio=0.10,
        profile_name="DJI Agras T25 (Compact / Village Service)",
    ),
    "DJI Agras T40 (Contractor Class)": DroneParams(
        swath_width_m=7.5,          # Official max effective spray width up to 11 m; 7.5 m typical
        speed_mps=5.0,              # Planning cruise speed (editable)
        turn_time_s=7.0,
        tank_size_l=40.0,           # Official spray tank: 40 L
        spray_rate_l_per_acre=12.0, # Editable application rate (~29.7 L/ha)
        battery_minutes=7.0,        # Official hover/spray time with full 40 L load (~7 min)
        refill_time_min=5.0,
        overlap_ratio=0.10,
        profile_name="DJI Agras T40 (Contractor Class)",
    ),
    "Custom Drone Settings": DroneParams(
        profile_name="Custom Drone Settings",
    ),
}


@dataclass
class PathPlanResult:
    strategy_name: str
    angle_deg: float
    sweep_lines: List[LineString]
    headland_lines: List[LineString]
    transit_lines: List[LineString]
    field_poly: Polygon
    field_area_sqm: float
    field_area_acres: float
    covered_union: object
    single_poly: object
    overlap_poly: object
    missed_poly: object
    num_passes: int
    num_turns: int
    spray_distance_m: float
    turn_distance_m: float
    total_distance_m: float
    flight_time_min: float
    total_job_time_min: float
    coverage_pct: float
    single_coverage_pct: float
    overlap_pct: float
    missed_pct: float
    overlap_area_sqm: float
    missed_area_sqm: float
    total_spray_l: float
    tank_refills: int
    battery_swaps: int
    ground_stops: int


def get_crop_height_advisory(crop_height_ft: float) -> Dict[str, object]:
    """Return transparent planning guidance based on sugarcane height (ft)."""
    height_m = crop_height_ft * 0.3048
    target_clearance_m = 1.5  # Recommended height above canopy (Gatkal et al., 2025/2026)
    recommended_agl_m = round(height_m + target_clearance_m, 1)

    if crop_height_ft < 6.0:
        return {
            "stage": "Short / Early Canopy (< 6 ft)",
            "recommended_speed_mps": 4.0,
            "recommended_overlap_pct": 10,
            "recommended_agl_m": recommended_agl_m,
            "note": (
                "Early cane allows easier ground access; drone spraying still reduces "
                "soil compaction and speeds up covering large plots."
            ),
            "severity": "info",
        }
    if crop_height_ft < 9.0:
        return {
            "stage": "Mid-Tall Canopy (6 to 8.9 ft)",
            "recommended_speed_mps": 3.0,
            "recommended_overlap_pct": 15,
            "recommended_agl_m": recommended_agl_m,
            "note": (
                "Manual entry becomes slow and tough on workers. Keep flight height ~1.5 m "
                f"above canopy (~{recommended_agl_m} m AGL) with 15% overlap."
            ),
            "severity": "warning",
        }
    return {
        "stage": "Tall / Mature Sugarcane (>= 9 ft)",
        "recommended_speed_mps": 3.0,
        "recommended_overlap_pct": 15,
        "recommended_agl_m": recommended_agl_m,
        "note": (
            "Workers struggle to walk through dense mature cane and sharp leaves can injure them. "
            "Slower speed (3 m/s) and >= 15% overlap help maintain uniform canopy coverage. "
            f"Verify local obstacle clearance (trees, wires) above {recommended_agl_m} m AGL."
        ),
        "severity": "warning",
    }


def rectangle_field_from_acres(acres: float, aspect_ratio: float = 1.5) -> Polygon:
    """Create a rectangular field Polygon (meters) matching an area in acres."""
    if acres <= 0:
        raise ValueError("Field size in acres must be positive.")
    if aspect_ratio <= 0:
        raise ValueError("Aspect ratio must be positive.")
    area_sqm = acres * ACRE_TO_SQM
    width = math.sqrt(area_sqm * aspect_ratio)
    height = area_sqm / width
    return Polygon([(0.0, 0.0), (width, 0.0), (width, height), (0.0, height)])


def polygon_from_coords(coords: List[Tuple[float, float]]) -> Polygon:
    """Create and repair a valid Shapely Polygon from (x, y) meter coordinates."""
    if len(coords) < 3:
        raise ValueError("At least 3 corner coordinates are required to define a field.")
    poly = Polygon(coords)
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.geom_type == "MultiPolygon":
        poly = max(poly.geoms, key=lambda g: g.area)
    if poly.is_empty or poly.area <= 0:
        raise ValueError("Field polygon has zero or invalid area.")
    return poly


def project_lonlat_to_meters(coords_lonlat: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Project WGS84 (longitude, latitude) degrees to local tangent-plane meters."""
    if not coords_lonlat:
        raise ValueError("Coordinate list is empty.")
    lon0 = float(np.mean([p[0] for p in coords_lonlat]))
    lat0 = float(np.mean([p[1] for p in coords_lonlat]))
    lat0_rad = math.radians(lat0)
    meters_per_deg_lat = 111_132.92 - 559.82 * math.cos(2 * lat0_rad)
    meters_per_deg_lon = 111_412.84 * math.cos(lat0_rad) - 93.5 * math.cos(3 * lat0_rad)

    local_pts = [
        ((lon - lon0) * meters_per_deg_lon, (lat - lat0) * meters_per_deg_lat)
        for lon, lat in coords_lonlat
    ]
    min_x = min(p[0] for p in local_pts)
    min_y = min(p[1] for p in local_pts)
    return [(x - min_x, y - min_y) for x, y in local_pts]


def parse_csv_field(csv_text: str) -> Polygon:
    """Parse a CSV containing x,y (meters) OR lon,lat (degrees) vertices."""
    reader = csv.reader(io.StringIO(csv_text.strip()))
    points: List[Tuple[float, float]] = []
    coord_mode = "meters"

    for row in reader:
        if not row or len(row) < 2:
            continue
        c0, c1 = row[0].strip(), row[1].strip()
        if c0.lower() in {"x", "lon", "lng", "longitude"}:
            if "lon" in c0.lower() or "lng" in c0.lower():
                coord_mode = "lonlat"
            continue
        try:
            points.append((float(c0), float(c1)))
        except ValueError as exc:
            raise ValueError(f"Could not parse coordinate row: {row}") from exc

    if len(points) < 3:
        raise ValueError("CSV must contain at least 3 valid coordinate rows.")

    if coord_mode == "lonlat":
        points = project_lonlat_to_meters(points)
    return polygon_from_coords(points)


def parse_geojson_field(geojson_text: str) -> Polygon:
    """Parse a GeoJSON Polygon, Feature, or FeatureCollection into local meters."""
    data = json.loads(geojson_text)
    geom_obj = None
    gtype = data.get("type")
    if gtype == "FeatureCollection":
        features = data.get("features", [])
        if not features:
            raise ValueError("GeoJSON FeatureCollection contains no features.")
        geom_obj = features[0].get("geometry")
    elif gtype == "Feature":
        geom_obj = data.get("geometry")
    elif gtype in {"Polygon", "MultiPolygon"}:
        geom_obj = data
    else:
        raise ValueError(f"Unsupported GeoJSON type: {gtype}")

    geom = shape(geom_obj)
    if geom.geom_type == "MultiPolygon":
        geom = max(geom.geoms, key=lambda g: g.area)
    if geom.geom_type != "Polygon":
        raise ValueError("GeoJSON geometry must be a Polygon or MultiPolygon.")

    raw_coords = [(float(x), float(y)) for x, y in list(geom.exterior.coords)]
    if all(-180.0 <= x <= 180.0 and -90.0 <= y <= 90.0 for x, y in raw_coords):
        local_coords = project_lonlat_to_meters(raw_coords)
    else:
        local_coords = raw_coords
    return polygon_from_coords(local_coords)


def preset_khushab_fields() -> Dict[str, Polygon]:
    """Representative test shapes (rectangular sizes match the 5 interviewed farmers)."""
    return {
        "Farmer 1 — 10 acres (Rect)": rectangle_field_from_acres(10.0, 1.5),
        "Farmer 2 — 15 acres (Rect)": rectangle_field_from_acres(15.0, 1.8),
        "Farmer 3 — 8 acres (Rect)": rectangle_field_from_acres(8.0, 1.4),
        "Farmer 4 — 12 acres (Rect)": rectangle_field_from_acres(12.0, 1.6),
        "Farmer 5 — 18 acres (Rect)": rectangle_field_from_acres(18.0, 2.0),
        "Synthetic Irregular — Trapezoid (~12 ac)": polygon_from_coords(
            [(0, 0), (280, 0), (235, 195), (25, 195)]
        ),
        "Synthetic Irregular — L-Shape (~10 ac)": polygon_from_coords(
            [(0, 0), (260, 0), (260, 110), (145, 110), (145, 220), (0, 220)]
        ),
        "Synthetic Irregular — Skewed Canal Plot (~11 ac)": polygon_from_coords(
            [(0, 0), (240, 25), (275, 200), (40, 215)]
        ),
    }


def _extract_lines(geom) -> List[LineString]:
    if geom.is_empty:
        return []
    if isinstance(geom, LineString):
        return [geom]
    if isinstance(geom, MultiLineString):
        return list(geom.geoms)
    if isinstance(geom, GeometryCollection):
        out: List[LineString] = []
        for g in geom.geoms:
            out.extend(_extract_lines(g))
        return out
    return []


def _extract_polygons(geom):
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    if isinstance(geom, GeometryCollection):
        polys = []
        for g in geom.geoms:
            polys.extend(_extract_polygons(g))
        return polys
    return []


def _compute_coverage_layers(field_poly: Polygon, spray_lines: List[LineString], swath_width_m: float):
    """Decompose field coverage into exact single-pass, overlap (2+ passes), and missed polygons."""
    half_swath = swath_width_m / 2.0
    clipped_swaths = []
    for line in spray_lines:
        buf = line.buffer(half_swath, cap_style=2, join_style=2).intersection(field_poly)
        if not buf.is_empty and buf.area > 1e-6:
            clipped_swaths.append(buf)

    if not clipped_swaths:
        empty = GeometryCollection()
        return empty, empty, empty, field_poly

    covered_union = unary_union(clipped_swaths).intersection(field_poly)

    # Pairwise intersections using bounding-box pruning isolate regions covered by >= 2 passes
    overlap_pieces = []
    bounds_list = [s.bounds for s in clipped_swaths]
    n = len(clipped_swaths)
    for i in range(n):
        bi = bounds_list[i]
        for j in range(i + 1, n):
            bj = bounds_list[j]
            if bi[2] < bj[0] or bj[2] < bi[0] or bi[3] < bj[1] or bj[3] < bi[1]:
                continue
            inter = clipped_swaths[i].intersection(clipped_swaths[j])
            if not inter.is_empty and inter.area > 1e-4:
                overlap_pieces.append(inter)

    if overlap_pieces:
        overlap_poly = unary_union(overlap_pieces).intersection(field_poly)
        single_poly = covered_union.difference(overlap_poly)
    else:
        overlap_poly = GeometryCollection()
        single_poly = covered_union

    missed_poly = field_poly.difference(covered_union)
    return covered_union, single_poly, overlap_poly, missed_poly


def generate_coverage_plan(
    field_poly: Polygon,
    angle_deg: float,
    params: DroneParams,
    strategy_name: str = "Custom Angle",
    include_headland: bool = False,
    compute_layers: bool = True,
) -> PathPlanResult:
    """Generate a boustrophedon (lawnmower) coverage path, optionally with a perimeter headland pass."""
    if field_poly.area <= 0:
        raise ValueError("Field polygon must have positive area.")
    if params.swath_width_m <= 0:
        raise ValueError("Swath width must be positive.")
    if not (0.0 <= params.overlap_ratio < 0.8):
        raise ValueError("Overlap ratio must be between 0.0 and 0.8.")

    half_swath = params.swath_width_m / 2.0
    spacing = max(params.swath_width_m * (1.0 - params.overlap_ratio), 0.5)

    headland_lines: List[LineString] = []
    target_poly = field_poly

    if include_headland:
        inset = field_poly.buffer(-half_swath)
        if not inset.is_empty and inset.area > 0:
            for p in _extract_polygons(inset):
                headland_lines.append(LineString(list(p.exterior.coords)))
            inner_inset = field_poly.buffer(-(params.swath_width_m * (1.0 - params.overlap_ratio)))
            if not inner_inset.is_empty and inner_inset.area > 0:
                target_poly = inner_inset

    centroid = field_poly.centroid
    rotated = rotate(target_poly, -angle_deg, origin=centroid)
    minx, miny, maxx, maxy = rotated.bounds

    y_positions = np.arange(miny + half_swath, maxy, spacing)
    if len(y_positions) == 0:
        y_positions = np.array([(miny + maxy) / 2.0])
    elif (maxy - y_positions[-1]) > (half_swath * 1.15):
        y_positions = np.append(y_positions, maxy - half_swath)

    sweep_lines_rot: List[LineString] = []
    for i, y in enumerate(y_positions):
        raw_line = LineString([(minx - 10.0, float(y)), (maxx + 10.0, float(y))])
        clipped = rotated.intersection(raw_line)
        segments = [s for s in _extract_lines(clipped) if s.length > 0.5]
        segments.sort(key=lambda s: s.bounds[0], reverse=(i % 2 == 1))
        for seg in segments:
            if i % 2 == 1:
                seg = LineString(list(seg.coords)[::-1])
            sweep_lines_rot.append(seg)

    sweep_lines = [rotate(seg, angle_deg, origin=centroid) for seg in sweep_lines_rot]

    ordered_lines = headland_lines + sweep_lines
    transit_lines: List[LineString] = []
    for a, b in zip(ordered_lines[:-1], ordered_lines[1:]):
        dist = math.dist(a.coords[-1], b.coords[0])
        if dist > 0.5:
            transit_lines.append(LineString([a.coords[-1], b.coords[0]]))

    spray_distance_m = sum(line.length for line in ordered_lines)
    turn_distance_m = sum(t.length for t in transit_lines)
    total_distance_m = spray_distance_m + turn_distance_m

    num_passes = len(sweep_lines) + len(headland_lines)
    num_turns = len(transit_lines)

    spray_time_s = spray_distance_m / max(params.speed_mps, 0.5)
    turn_time_total_s = num_turns * params.turn_time_s
    flight_time_min = (spray_time_s + turn_time_total_s) / 60.0

    field_area_sqm = field_poly.area
    field_area_acres = field_area_sqm / ACRE_TO_SQM

    if compute_layers:
        covered_union, single_poly, overlap_poly, missed_poly = _compute_coverage_layers(
            field_poly, ordered_lines, params.swath_width_m
        )
        covered_area = covered_union.area
        single_area = single_poly.area
        overlap_area = overlap_poly.area
        missed_area = missed_poly.area
    else:
        covered_union = single_poly = overlap_poly = missed_poly = GeometryCollection()
        covered_area = single_area = overlap_area = missed_area = 0.0

    coverage_pct = min((covered_area / field_area_sqm) * 100.0, 100.0)
    single_coverage_pct = min((single_area / field_area_sqm) * 100.0, 100.0)
    overlap_pct = (overlap_area / field_area_sqm) * 100.0
    missed_pct = max((missed_area / field_area_sqm) * 100.0, 0.0)

    total_spray_l = field_area_acres * params.spray_rate_l_per_acre
    tank_refills = max(math.ceil(total_spray_l / max(params.tank_size_l, 0.5)) - 1, 0)
    battery_swaps = max(math.ceil(flight_time_min / max(params.battery_minutes, 1.0)) - 1, 0)
    ground_stops = (
        max(tank_refills, battery_swaps)
        if params.coordinated_stops
        else (tank_refills + battery_swaps)
    )
    total_job_time_min = flight_time_min + ground_stops * params.refill_time_min

    return PathPlanResult(
        strategy_name=strategy_name,
        angle_deg=angle_deg,
        sweep_lines=sweep_lines,
        headland_lines=headland_lines,
        transit_lines=transit_lines,
        field_poly=field_poly,
        field_area_sqm=field_area_sqm,
        field_area_acres=field_area_acres,
        covered_union=covered_union,
        single_poly=single_poly,
        overlap_poly=overlap_poly,
        missed_poly=missed_poly,
        num_passes=num_passes,
        num_turns=num_turns,
        spray_distance_m=spray_distance_m,
        turn_distance_m=turn_distance_m,
        total_distance_m=total_distance_m,
        flight_time_min=flight_time_min,
        total_job_time_min=total_job_time_min,
        coverage_pct=coverage_pct,
        single_coverage_pct=single_coverage_pct,
        overlap_pct=overlap_pct,
        missed_pct=missed_pct,
        overlap_area_sqm=overlap_area,
        missed_area_sqm=missed_area,
        total_spray_l=total_spray_l,
        tank_refills=tank_refills,
        battery_swaps=battery_swaps,
        ground_stops=ground_stops,
    )


def find_optimal_angle_plan(
    field_poly: Polygon,
    params: DroneParams,
    step_deg: int = 5,
    include_headland: bool = False,
) -> PathPlanResult:
    """Search sweep angles from 0 to 179 deg minimizing turns, then total distance.

    Uses fast geometry-only evaluation (compute_layers=False) during search,
    then computes exact 1x/overlap/missed polygons once for the winning angle.
    """
    best_angle = 0
    best_key = None
    for angle in range(0, 180, max(1, step_deg)):
        candidate = generate_coverage_plan(
            field_poly,
            float(angle),
            params,
            strategy_name="search",
            include_headland=include_headland,
            compute_layers=False,
        )
        key = (candidate.num_turns, candidate.total_distance_m)
        if best_key is None or key < best_key:
            best_key = key
            best_angle = angle

    label = (
        f"Headland + Optimal ({best_angle}°)"
        if include_headland
        else f"Optimal Sweeps ({best_angle}°)"
    )
    return generate_coverage_plan(
        field_poly,
        float(best_angle),
        params,
        strategy_name=label,
        include_headland=include_headland,
        compute_layers=True,
    )


def compare_all_strategies(
    field_poly: Polygon,
    row_angle_deg: float,
    params: DroneParams,
    angle_step_deg: int = 5,
) -> List[PathPlanResult]:
    """Compare Row-Aligned, Perpendicular, Optimal Sweeps, and Headland + Optimal."""
    perp_angle = (row_angle_deg + 90.0) % 180.0
    plan_row = generate_coverage_plan(
        field_poly, float(row_angle_deg), params, strategy_name=f"Row-Aligned ({row_angle_deg:.0f}°)"
    )
    plan_perp = generate_coverage_plan(
        field_poly, float(perp_angle), params, strategy_name=f"Perpendicular ({perp_angle:.0f}°)"
    )
    plan_opt = find_optimal_angle_plan(field_poly, params, step_deg=angle_step_deg, include_headland=False)
    plan_head = find_optimal_angle_plan(field_poly, params, step_deg=angle_step_deg, include_headland=True)
    return [plan_row, plan_perp, plan_opt, plan_head]


def calculate_cost_comparison(
    acres: float,
    manual_cost_per_acre: float = 1200.0,
    drone_service_per_acre: float = 1000.0,
    chemical_cost_per_acre: float = 0.0,
) -> dict:
    """Compare manual labour vs. drone spraying service costs in PKR."""
    manual_labor = acres * manual_cost_per_acre
    drone_service = acres * drone_service_per_acre
    chemical_total = acres * chemical_cost_per_acre
    savings = manual_labor - drone_service

    return {
        "acres": acres,
        "manual_cost_per_acre": manual_cost_per_acre,
        "drone_service_per_acre": drone_service_per_acre,
        "chemical_cost_per_acre": chemical_cost_per_acre,
        "manual_labor_pkr": manual_labor,
        "manual_total_pkr": manual_labor + chemical_total,
        "drone_service_pkr": drone_service,
        "drone_total_pkr": drone_service + chemical_total,
        "savings_pkr": savings,
        "savings_pct": (savings / manual_labor * 100.0) if manual_labor > 0 else 0.0,
        "break_even_drone_rate_pkr": manual_cost_per_acre,
    }


def format_job_quote_text(plan: PathPlanResult, params: DroneParams, quote: dict) -> str:
    """Generate a plain-text WhatsApp-ready job summary for farmers or spray operators."""
    lines = [
        "Cane Spray Planner — Job Estimate",
        "=================================",
        f"Field Area: {plan.field_area_acres:.2f} acres ({plan.field_area_sqm:,.0f} m²)",
        f"Drone Profile: {params.profile_name}",
        f"Crop Height: {params.crop_height_ft:.1f} ft | Swath: {params.swath_width_m:.1f} m | Overlap: {params.overlap_ratio*100:.0f}%",
        f"Path Strategy: {plan.strategy_name}",
        f"Passes / Turns: {plan.num_passes} passes / {plan.num_turns} turns",
        f"Coverage: {plan.coverage_pct:.1f}% | Overlap Area: {plan.overlap_pct:.1f}% | Missed: {plan.missed_pct:.1f}%",
        f"Flight Time: {plan.flight_time_min:.1f} min | Total Job Time (incl. stops): {plan.total_job_time_min:.1f} min",
        f"Total Mix Required: {plan.total_spray_l:.1f} L",
        f"Tank Refills: {plan.tank_refills} | Battery Swaps: {plan.battery_swaps} | Ground Stops: {plan.ground_stops}",
        "---------------------------------",
        f"Manual Labour Baseline: Rs {quote['manual_labor_pkr']:,.0f} (at Rs {quote['manual_cost_per_acre']:,.0f}/acre)",
        f"Drone Service Estimate: Rs {quote['drone_service_pkr']:,.0f} (at Rs {quote['drone_service_per_acre']:,.0f}/acre)",
        f"Difference vs. Manual: Rs {quote['savings_pkr']:,.0f} ({quote['savings_pct']:.1f}%)",
        "Note: Planning estimate only — not measured field spray deposition or drift.",
        "Replace drone operator rate with a confirmed local quote before booking.",
    ]
    return "\n".join(lines) + "\n"
