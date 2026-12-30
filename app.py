import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from shapely.geometry import MultiPolygon, Polygon

from planner import (
    DRONE_PRESETS,
    DroneParams,
    calculate_cost_comparison,
    compare_all_strategies,
    format_job_quote_text,
    get_crop_height_advisory,
    parse_csv_field,
    parse_geojson_field,
    polygon_from_coords,
    preset_khushab_fields,
    rectangle_field_from_acres,
)

st.set_page_config(page_title="Cane Spray Planner", page_icon="🌾", layout="wide")


def _plot_shapely_geom(ax, geom, facecolor, edgecolor="none", alpha=0.5, hatch=None, zorder=2):
    if geom.is_empty:
        return
    polys = []
    if isinstance(geom, Polygon):
        polys = [geom]
    elif isinstance(geom, MultiPolygon):
        polys = list(geom.geoms)
    elif hasattr(geom, "geoms"):
        for g in geom.geoms:
            if isinstance(g, Polygon):
                polys.append(g)
            elif isinstance(g, MultiPolygon):
                polys.extend(list(g.geoms))

    for p in polys:
        x, y = p.exterior.xy
        ax.fill(x, y, facecolor=facecolor, edgecolor=edgecolor, alpha=alpha, hatch=hatch, zorder=zorder)
        for interior in p.interiors:
            ix, iy = interior.xy
            ax.fill(ix, iy, facecolor="white", edgecolor="none", alpha=1.0, zorder=zorder + 0.1)


def make_coverage_figure(plan, show_overlap=True, show_missed=True):
    fig, ax = plt.subplots(figsize=(8.2, 5.8))

    ext_x, ext_y = plan.field_poly.exterior.xy
    ax.fill(ext_x, ext_y, color="#F3F4F6", alpha=0.95, zorder=1)

    if show_missed:
        _plot_shapely_geom(ax, plan.missed_poly, facecolor="#FFCDD2", edgecolor="#C62828", alpha=0.75, hatch="///", zorder=2)
    _plot_shapely_geom(ax, plan.single_poly, facecolor="#81C784", edgecolor="none", alpha=0.60, zorder=3)
    if show_overlap:
        _plot_shapely_geom(ax, plan.overlap_poly, facecolor="#FFB74D", edgecolor="none", alpha=0.80, zorder=4)

    ax.plot(ext_x, ext_y, color="#1B5E20", linewidth=2.2, zorder=5)

    for s in plan.headland_lines:
        hx, hy = s.xy
        ax.plot(hx, hy, color="#00695C", linewidth=1.6, zorder=6)
    for s in plan.sweep_lines:
        sx, sy = s.xy
        ax.plot(sx, sy, color="#0D47A1", linewidth=1.1, zorder=6)
    for t in plan.transit_lines:
        tx, ty = t.xy
        ax.plot(tx, ty, color="#E65100", linestyle="--", linewidth=0.85, alpha=0.85, zorder=7)

    legend_handles = [
        mpatches.Patch(facecolor="#81C784", alpha=0.7, label=f"Covered 1x ({plan.single_coverage_pct:.1f}%)"),
        mpatches.Patch(facecolor="#FFB74D", alpha=0.85, label=f"Overlap 2x+ ({plan.overlap_pct:.1f}%)"),
        mpatches.Patch(facecolor="#FFCDD2", edgecolor="#C62828", hatch="///", label=f"Missed strip ({plan.missed_pct:.1f}%)"),
        plt.Line2D([0], [0], color="#0D47A1", lw=1.4, label="Interior sweep"),
        plt.Line2D([0], [0], color="#E65100", lw=1.0, ls="--", label="Turn / transit"),
    ]
    if plan.headland_lines:
        legend_handles.append(plt.Line2D([0], [0], color="#00695C", lw=1.8, label="Headland pass"))

    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("East-West (meters)")
    ax.set_ylabel("North-South (meters)")
    ax.set_title(f"{plan.strategy_name} — {plan.field_area_acres:.2f} acres", fontsize=12, fontweight="bold")
    ax.grid(True, linestyle=":", alpha=0.4)
    ax.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, fontsize=8.5)
    fig.tight_layout()
    return fig


def make_comparison_figure(plans):
    labels = [p.strategy_name.split(" (")[0] for p in plans]
    turns = [p.num_turns for p in plans]
    flight_mins = [p.flight_time_min for p in plans]
    missed = [p.missed_pct for p in plans]
    overlap = [p.overlap_pct for p in plans]

    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.8))
    colors = ["#546E7A", "#78909C", "#2E7D32", "#00796B"]

    axes[0].bar(labels, turns, color=colors)
    axes[0].set_title("Turns (fewer = smoother)")
    axes[0].set_ylabel("Count")
    axes[0].tick_params(axis="x", rotation=18, labelsize=8.5)

    axes[1].bar(labels, flight_mins, color=colors)
    axes[1].set_title("Flight Time (min)")
    axes[1].set_ylabel("Minutes")
    axes[1].tick_params(axis="x", rotation=18, labelsize=8.5)

    x = range(len(labels))
    w = 0.36
    axes[2].bar([i - w / 2 for i in x], missed, width=w, color="#C62828", alpha=0.85, label="Missed %")
    axes[2].bar([i + w / 2 for i in x], overlap, width=w, color="#EF6C00", alpha=0.85, label="Overlap %")
    axes[2].set_xticks(list(x))
    axes[2].set_xticklabels(labels, rotation=18, fontsize=8.5)
    axes[2].set_title("Missed vs. Overlap (%)")
    axes[2].legend(fontsize=8)

    fig.tight_layout()
    return fig


st.title("Cane Spray Planner")
st.caption(
    "Hardware-free drone coverage path planning, chemical/battery estimation, and job cost quote "
    "for tall sugarcane fields in Khushab district, Punjab."
)

with st.sidebar:
    st.header("1. Field Boundary")
    input_mode = st.radio(
        "Choose input method",
        [
            "Khushab preset / test shape",
            "Rectangular field (acres)",
            "Custom corners (x, y meters)",
            "Upload CSV or GeoJSON",
        ],
    )

    try:
        if input_mode == "Khushab preset / test shape":
            presets = preset_khushab_fields()
            choice = st.selectbox("Select field shape", list(presets.keys()), index=0)
            field_poly = presets[choice]
        elif input_mode == "Rectangular field (acres)":
            acres = st.slider("Field size (acres)", 1.0, 40.0, 12.6, 0.2)
            aspect_ratio = st.slider("Length-to-width ratio", 1.0, 4.0, 1.6, 0.1)
            field_poly = rectangle_field_from_acres(acres, aspect_ratio)
        elif input_mode == "Custom corners (x, y meters)":
            default_coords = "0,0\n280,0\n235,195\n25,195"
            coords_text = st.text_area(
                "One (x, y) corner per line in meters:",
                value=default_coords,
                height=120,
            )
            parsed = []
            for line in coords_text.strip().splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) == 2:
                    parsed.append((float(parts[0]), float(parts[1])))
            field_poly = polygon_from_coords(parsed)
        else:
            uploaded = st.file_uploader("Upload .csv (x,y or lon,lat) or .geojson", type=["csv", "geojson", "json"])
            if uploaded is None:
                st.info("Showing default 12-acre trapezoid until a file is uploaded.")
                field_poly = preset_khushab_fields()["Synthetic Irregular — Trapezoid (~12 ac)"]
            else:
                raw_text = uploaded.read().decode("utf-8")
                if uploaded.name.lower().endswith(".csv"):
                    field_poly = parse_csv_field(raw_text)
                else:
                    field_poly = parse_geojson_field(raw_text)
    except Exception as exc:
        st.error(f"Invalid field input: {exc}")
        st.stop()

    row_angle = st.slider("Sugarcane row direction (deg)", 0, 175, 0, 5)
    crop_height_ft = st.slider("Crop height (ft)", 3.0, 15.0, 9.0, 0.5)
    advisory = get_crop_height_advisory(crop_height_ft)

    st.header("2. Drone & Spray Profile")
    preset_name = st.selectbox("Reference profile", list(DRONE_PRESETS.keys()), index=0)
    base_p = DRONE_PRESETS[preset_name]

    swath_width_m = st.number_input("Effective swath width (m)", 1.5, 13.0, float(base_p.swath_width_m), 0.5)
    speed_mps = st.number_input("Spray cruise speed (m/s)", 1.5, 10.0, float(base_p.speed_mps), 0.5)
    tank_size_l = st.number_input("Tank capacity (L)", 5.0, 100.0, float(base_p.tank_size_l), 1.0)
    spray_rate = st.number_input("Spray mix rate (L/acre)", 4.0, 35.0, float(base_p.spray_rate_l_per_acre), 0.5)
    battery_min = st.number_input("Loaded flight time / battery (min)", 5.0, 30.0, float(base_p.battery_minutes), 1.0)
    refill_min = st.number_input("Refill / swap stop time (min)", 1.0, 15.0, float(base_p.refill_time_min), 0.5)
    overlap_pct_in = st.slider("Desired swath overlap (%)", 0, 35, int(base_p.overlap_ratio * 100), 5)
    coordinated = st.checkbox("Combine tank refill & battery swap into same stop", value=True)
    angle_step = st.select_slider("Optimization angle step (deg)", options=[1, 5, 10, 15], value=5)

    st.header("3. Cost Inputs (PKR)")
    manual_cost = st.number_input(
        "Manual labour rate (Rs/acre, from Khushab interviews)",
        min_value=200, max_value=5000, value=1200, step=100,
    )
    drone_cost = st.number_input(
        "Drone operator rate (Rs/acre — editable assumption)",
        min_value=200, max_value=5000, value=1000, step=100,
    )
    chem_cost = st.number_input("Chemical cost (Rs/acre, optional)", 0, 10000, 0, 100)

params = DroneParams(
    swath_width_m=swath_width_m,
    speed_mps=speed_mps,
    tank_size_l=tank_size_l,
    spray_rate_l_per_acre=spray_rate,
    battery_minutes=battery_min,
    refill_time_min=refill_min,
    overlap_ratio=overlap_pct_in / 100.0,
    crop_height_ft=crop_height_ft,
    coordinated_stops=coordinated,
    profile_name=preset_name,
)

if advisory["severity"] == "warning":
    st.warning(f"**{advisory['stage']}** — {advisory['note']}")
else:
    st.info(f"**{advisory['stage']}** — {advisory['note']}")

plans = compare_all_strategies(field_poly, float(row_angle), params, angle_step_deg=angle_step)
selected_name = st.selectbox("Active path strategy:", [p.strategy_name for p in plans], index=3)
active_plan = next(p for p in plans if p.strategy_name == selected_name)
quote = calculate_cost_comparison(active_plan.field_area_acres, manual_cost, drone_cost, chem_cost)

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Field Area", f"{active_plan.field_area_acres:.2f} ac")
k2.metric("Coverage", f"{active_plan.coverage_pct:.1f}%")
k3.metric("Flight Time", f"{active_plan.flight_time_min:.1f} min")
k4.metric("Total Job Time", f"{active_plan.total_job_time_min:.1f} min")
k5.metric("Tank Refills", f"{active_plan.tank_refills}")
k6.metric("Battery Swaps", f"{active_plan.battery_swaps}")

tab_map, tab_cmp, tab_cost, tab_ref = st.tabs(
    ["Coverage Map", "Strategy Comparison", "Job & Cost Quote", "Method & Sources"]
)

with tab_map:
    col_l, col_r = st.columns([3, 1.4])
    with col_l:
        t1, t2 = st.columns(2)
        show_ov = t1.checkbox("Highlight overlap strips (2x+)", value=True)
        show_ms = t2.checkbox("Highlight missed strips", value=True)
        fig = make_coverage_figure(active_plan, show_overlap=show_ov, show_missed=show_ms)
        st.pyplot(fig)
        plt.close(fig)

    with col_r:
        st.subheader("Plan Details")
        details = [
            f"- **Passes:** {active_plan.num_passes} ({len(active_plan.headland_lines)} headland + {len(active_plan.sweep_lines)} sweep)",
            f"- **Turns:** {active_plan.num_turns}",
            f"- **Spray distance:** {active_plan.spray_distance_m:,.1f} m",
            f"- **Turn / transit distance:** {active_plan.turn_distance_m:,.1f} m",
            f"- **Single-pass coverage:** {active_plan.single_coverage_pct:.1f}%",
            f"- **Overlap area:** {active_plan.overlap_pct:.1f}% ({active_plan.overlap_area_sqm:,.0f} m²)",
            f"- **Missed strip area:** {active_plan.missed_pct:.1f}% ({active_plan.missed_area_sqm:,.0f} m²)",
            f"- **Mix volume needed:** {active_plan.total_spray_l:.1f} L",
            f"- **Ground stops:** {active_plan.ground_stops} ({'combined' if params.coordinated_stops else 'separate'})",
        ]
        st.markdown("\n".join(details))
        quote_txt = format_job_quote_text(active_plan, params, quote)
        st.download_button(
            "Download WhatsApp-Ready Quote (.txt)",
            data=quote_txt,
            file_name="cane_spray_job_quote.txt",
            mime="text/plain",
        )

with tab_cmp:
    st.subheader("Coverage Path Strategy Comparison")
    comp_df = pd.DataFrame(
        [
            {
                "Strategy": p.strategy_name,
                "Passes": p.num_passes,
                "Turns": p.num_turns,
                "Total Dist (m)": round(p.total_distance_m, 1),
                "Flight (min)": round(p.flight_time_min, 1),
                "Job Time (min)": round(p.total_job_time_min, 1),
                "Coverage (%)": round(p.coverage_pct, 2),
                "Overlap (%)": round(p.overlap_pct, 2),
                "Missed (%)": round(p.missed_pct, 2),
            }
            for p in plans
        ]
    )
    st.dataframe(comp_df, use_container_width=True, hide_index=True)

    fig_cmp = make_comparison_figure(plans)
    st.pyplot(fig_cmp)
    plt.close(fig_cmp)

    st.download_button(
        "Download Comparison Table (.csv)",
        data=comp_df.to_csv(index=False),
        file_name="strategy_comparison.csv",
        mime="text/csv",
    )

with tab_cost:
    st.subheader("Manual Labour vs. Drone Spraying Quote (PKR)")
    st.caption(
        "Manual baseline defaults to Rs 1,200/acre (labour only) reported by all 5 Khushab farmers interviewed. "
        "Update the drone operator rate once confirmed locally."
    )
    q_df = pd.DataFrame(
        [
            {
                "Method": "Manual labour (baseline)",
                "Rate (Rs/acre)": f"{quote['manual_cost_per_acre']:,.0f}",
                "Service / Labour (PKR)": f"{quote['manual_labor_pkr']:,.0f}",
                "Total incl. Chemical (PKR)": f"{quote['manual_total_pkr']:,.0f}",
            },
            {
                "Method": "Drone spraying (estimate)",
                "Rate (Rs/acre)": f"{quote['drone_service_per_acre']:,.0f}",
                "Service / Labour (PKR)": f"{quote['drone_service_pkr']:,.0f}",
                "Total incl. Chemical (PKR)": f"{quote['drone_total_pkr']:,.0f}",
            },
        ]
    )
    st.dataframe(q_df, use_container_width=True, hide_index=True)

    if quote["savings_pkr"] >= 0:
        st.success(
            f"At Rs {drone_cost:,.0f}/acre, drone spraying saves **Rs {quote['savings_pkr']:,.0f}** "
            f"({quote['savings_pct']:.1f}%) vs. Rs {manual_cost:,.0f}/acre manual labour."
        )
    else:
        st.warning(
            f"At Rs {drone_cost:,.0f}/acre, drone spraying costs **Rs {abs(quote['savings_pkr']):,.0f}** more "
            f"than manual labour. Break-even rate is **Rs {quote['break_even_drone_rate_pkr']:,.0f}/acre**."
        )

    st.markdown(
        f"- **Break-even drone rate:** `Rs {quote['break_even_drone_rate_pkr']:,.0f} / acre` (labour-only comparison)\n"
        f"- **Published sugarcane trial spray rate:** `40.79 L/ha` (`~16.5 L/acre`) at `1.5 m` above canopy and `3 m/s` (Gatkal et al., 2025/2026)."
    )

with tab_ref:
    st.subheader("How the Coverage Path-Planning Engine Works")
    st.markdown(
        """
        1. **Boundary ingestion:** Accepts preset shapes, rectangular acreage, `(x, y)` meter corners, or CSV/GeoJSON boundaries (WGS84 lon/lat auto-projected to local meters).
        2. **Coordinate rotation (`shapely.affinity.rotate`):** Rotates the field polygon by `-angle` so sweep lines become horizontal, then clips parallel lines spaced `swath x (1 - overlap)` across the polygon.
        3. **Alternating boustrophedon ordering:** Reverses every second pass to minimize deadhead travel distance and forms turn/transit connectors.
        4. **Headland + interior mode:** Adds an inset perimeter spray ring (`buffer(-swath/2)`) to eliminate missed boundary wedges on angled or irregular plots.
        5. **Exact coverage decomposition:** Buffers each spray pass to swath width, intersects pairs to isolate **overlap (2x+)** polygons, subtracts overlap for **1x coverage**, and takes `field.difference(covered_union)` for **missed strips**.
        6. **Angle optimization:** Searches sweep angles (`0°–175°`) using fast geometry checks to minimize turn count (tie-broken by shortest total distance), then computes exact coverage layers once for the winning angle.
        """
    )
    st.subheader("Existing Tools Compared")
    tools_df = pd.DataFrame(
        [
            {"Tool": "DJI SmartFarm App / Web", "Primary Purpose": "DJI Agras fleet/field management, map archives, NDVI & route sync", "Gap for Khushab Farmers": "Assumes DJI Agras ownership; no hardware-free manual-vs-drone PKR quote"},
            {"Tool": "DroneDeploy (Agriculture)", "Primary Purpose": "Cloud aerial mapping, NDVI crop stress, stand counts & VRA zones ($1,908/yr Ag Lite)", "Gap for Khushab Farmers": "Commercial mapping platform; not a free browser spray-plan cost tool"},
            {"Tool": "Mission Planner / QGroundControl", "Primary Purpose": "Open-source MAVLink autopilot ground stations with polygon survey grids", "Gap for Khushab Farmers": "Autopilot setup overhead; lacks tank refills, overlap maps & PKR quotes"},
        ]
    )
    st.dataframe(tools_df, use_container_width=True, hide_index=True)

    st.subheader("References")
    st.markdown(
        """
        - Gatkal, N. R., Nalawade, S. M., Shelke, M. S., Sahni, R. K., Bhanage, G. B., More, N. M., Walunj, A. A., Kadam, P. B., & Singh, S. P. (2025/2026). *A Comprehensive Study on Operational Parameters Optimization of Quadcopter Unmanned Aerial Vehicle-Based Spraying System in Sugarcane*. Sugar Tech, 28(2), 445–466. DOI: `10.1007/s12355-025-01586-2`.
        - Zhang, P., et al. (2021). *Effects of Spray Parameters on the Effective Spray Width of Single-Rotor Drone in Sugarcane Plant Protection*. Sugar Tech, 23(2), 308–315.
        - DJI Official Product Docs: SmartFarm App (`dji.com/ag-platform`), SmartFarm Web (`ag.dji.com/smartfarm-web`), Agras T25 & T40 Specifications (`dji.com/global/t40/specs`).
        - DroneDeploy Agriculture (`dronedeploy.com/solutions/agriculture`) & Yields Logic 2026 pricing comparison.
        - ArduPilot Mission Planner & QGroundControl documentation.
        """
    )

st.divider()
st.info(
    "**Limitation:** All outputs are geometric planning estimates based on user-supplied parameters "
    "and published drone specifications—not measured field spray deposition, drift, or battery voltage sag."
)
