from dataclasses import dataclass
import streamlit as st

# 2026/2027 High Season Adult Rates (EUR)
FULL_3V_DAY = 84.20
FULL_3V_SAT = 67.30  # Online promo booked by Friday 23:59
MENUIRE_SAT = 41.00  # Les Menuires/St-Martin online Saturday promo (booked by Fri 23:59)

FULL_3V_MULTI = {
    1: 84.20,
    2: 168.40,
    3: 252.60,
    4: 336.80,
    5: 421.00,
    6: 421.00,  # 6th day free
    7: 486.00,
    8: 551.00,
}
FAMILY_FLEX_5_TO_6D = 345.00  # Per person (min 3 skiers: max 2 adults + min 1 youth 5-17)

# Subscription / Card Fees & Discounted Full-3V Sun-Fri Rates
PASSE_MONTAGNE_UPFRONT = 13.00  # €10 annual fee + €3 RFID card
PASSE_MONTAGNE_3V_DAY = 75.80

SKI_A_LA_CARTE_UPFRONT = 19.00  # €10 Passe Montagne + €9 partner fee (hands-free)
SKI_A_LA_CARTE_3V_DAY = 75.70

LIBERTE_UPFRONT = 30.00  # Hands-free auto-billing
LIBERTE_3V_DAY = 75.78   # -10% off €84.20

# Single-Area Sun-Fri Rates: (label, public_day, liberte_day, 6_day_consecutive)
AREAS = {
    "val_thorens": ("Val Thorens / Orelle", 73.50, 62.48, 367.50),  # Liberté gives -15% in VT/Orelle
    "meribel": ("Méribel Valley", 71.20, 64.08, 356.00),
    "les_menuires": ("Les Menuires / St-Martin", 70.00, 63.00, 350.00),
    "courchevel": ("Courchevel Valley", 77.00, 69.30, 385.00),
}


@dataclass
class OptionResult:
    name: str
    per_person: float
    total_group: float
    hands_free: bool
    needs_shipping: bool
    notes: str


def allocate_saturdays(
    saturdays: int,
    full_3v_days: int,
    area_days: dict[str, int],
) -> tuple[int, int, int, dict[str, int]]:
    """
    Assigns available Saturdays to the days that save the most money:
    1. Full 3V days (€67.30 Sat online vs €75.70-€84.20 Sun-Fri)
    2. Les Menuires days (€41.00 Sat online vs €70.00 Sun-Fri)
    3. Remaining most-expensive local days (€67.30 Full 3V Sat online vs €71.20-€77.00 local)
    """
    sat_on_3v = min(saturdays, full_3v_days)
    sun_fri_3v = full_3v_days - sat_on_3v
    remaining_sats = saturdays - sat_on_3v

    sun_fri_area = dict(area_days)
    sat_menuires = min(remaining_sats, sun_fri_area["les_menuires"])
    sun_fri_area["les_menuires"] -= sat_menuires
    remaining_sats -= sat_menuires

    sat_other_local = 0
    for area_key in ("courchevel", "val_thorens", "meribel", "les_menuires"):
        if remaining_sats == 0:
            break
        take = min(remaining_sats, sun_fri_area[area_key])
        sun_fri_area[area_key] -= take
        sat_other_local += take
        remaining_sats -= take

    return sun_fri_3v, sat_on_3v + sat_other_local, sat_menuires, sun_fri_area


def evaluate_options(
    total_days: int,
    consecutive: bool,
    calendar_span: int,
    saturdays: int,
    full_3v_days: int,
    area_days: dict[str, int],
    adults: int,
    youths: int,
) -> list[OptionResult]:
    group_size = adults + youths
    sun_fri_days = total_days - saturdays
    sun_fri_3v, sat_3v_tickets, sat_menuires_tickets, sun_fri_area = allocate_saturdays(
        saturdays, full_3v_days, area_days
    )
    local_sun_fri_total = sum(sun_fri_area.values())
    results: list[OptionResult] = []

    def add(name: str, per_person: float, hands_free: bool, needs_shipping: bool, notes: str) -> None:
        results.append(
            OptionResult(
                name=name,
                per_person=round(per_person, 2),
                total_group=round(per_person * group_size, 2),
                hands_free=hands_free,
                needs_shipping=needs_shipping,
                notes=notes,
            )
        )

    local_direct_cost = sum(days * AREAS[k][1] for k, days in sun_fri_area.items())
    local_liberte_cost = sum(days * AREAS[k][2] for k, days in sun_fri_area.items())

    area_summary = ", ".join(
        f"{days}d {AREAS[k][0]}" for k, days in area_days.items() if days > 0
    )

    # 1. Family Flex check (5 or 6 consecutive days, 3+ people, max 2 adults + min 1 youth)
    if (
        consecutive
        and total_days in (5, 6)
        and group_size >= 3
        and 1 <= adults <= 2
        and youths >= 1
    ):
        add(
            f"Family Flex ({total_days}-Day Full 3 Vallées)",
            FAMILY_FLEX_5_TO_6D,
            hands_free=True,
            needs_shipping=False,
            notes="Everyone skis at the child rate across all 3 valleys",
        )

    # 2. Direct Online Single-Day Passes (no pre-order card or shipping)
    direct_pp = (
        sat_3v_tickets * FULL_3V_SAT
        + sat_menuires_tickets * MENUIRE_SAT
        + sun_fri_3v * FULL_3V_DAY
        + local_direct_cost
    )
    direct_label = (
        "Direct Online Single-Day Passes (Full 3V)"
        if local_sun_fri_total == 0 and sat_menuires_tickets == 0
        else "Direct Online Single-Day Passes (Per-Day Tickets)"
    )
    add(
        direct_label,
        direct_pp,
        hands_free=False,
        needs_shipping=False,
        notes=f"{full_3v_days}d Full 3V + {area_summary or '0d local'} (book Sat passes by Fri 23:59)",
    )

    # 3. Direct Consecutive Multi-Day Pass (must cover entire calendar_span)
    if calendar_span in FULL_3V_MULTI:
        active_areas = [k for k, d in area_days.items() if d > 0]
        if full_3v_days == 0 and len(active_areas) == 1 and calendar_span in (5, 6):
            only_area = active_areas[0]
            label_area, _, _, price_6d = AREAS[only_area]
            if saturdays == 0 or calendar_span == 6:
                add(
                    f"Direct {calendar_span}-Day Single-Area Pass ({label_area})",
                    price_6d,
                    hands_free=True,
                    needs_shipping=False,
                    notes=f"Covers {calendar_span} consecutive days in {label_area} only",
                )
        add(
            f"Direct {calendar_span}-Day Consecutive Full 3V Pass",
            FULL_3V_MULTI[calendar_span],
            hands_free=True,
            needs_shipping=False,
            notes="Upgrades all days to Full 3V; refundable until first lift scan",
        )

    # 4. Pass 3 Vallées Liberté (pre-order RFID card; auto-detects local vs Full 3V each day)
    liberte_pp = (
        LIBERTE_UPFRONT
        + sat_3v_tickets * FULL_3V_SAT
        + sat_menuires_tickets * MENUIRE_SAT
        + sun_fri_3v * LIBERTE_3V_DAY
        + local_liberte_cost
    )
    add(
        "Pass 3 Vallées Liberté (€30/yr)",
        liberte_pp,
        hands_free=True,
        needs_shipping=True,
        notes="Auto-bills single-valley (-10%/-15%) or Full 3V (-10%, Sat -20%) per day",
    )

    # 5. Passe Montagne — Full 3V across all ski days (always compared using 3V prices)
    pm_full_3v_pp = (
        PASSE_MONTAGNE_UPFRONT
        + saturdays * FULL_3V_SAT
        + sun_fri_days * PASSE_MONTAGNE_3V_DAY
    )
    pm_full_note = (
        "Load Full 3V days in app each morning (€75.80 Sun–Fri, €67.30 Sat)"
        if local_sun_fri_total == 0
        else "Upgrades all days to Full 3V via app reload (€75.80 Sun–Fri, €67.30 Sat)"
    )
    add(
        "Passe Montagne (€10 + €3 card) — Full 3V All Days",
        pm_full_3v_pp,
        hands_free=False,
        needs_shipping=True,
        notes=pm_full_note,
    )

    # 5b. Hybrid Passe Montagne (only when mixing Sun-Fri Full 3V days with Sun-Fri local days)
    if sun_fri_3v > 0 and local_sun_fri_total > 0:
        pm_hybrid_pp = (
            PASSE_MONTAGNE_UPFRONT
            + sat_3v_tickets * FULL_3V_SAT
            + sat_menuires_tickets * MENUIRE_SAT
            + sun_fri_3v * PASSE_MONTAGNE_3V_DAY
            + local_direct_cost
        )
        add(
            "Hybrid: Passe Montagne (3V days) + Direct Online (local days)",
            pm_hybrid_pp,
            hands_free=False,
            needs_shipping=True,
            notes="Load Full 3V days in app each morning; buy single-area days online",
        )

    # 6. Passe Montagne + Ski à la Carte — Full 3V across all ski days (hands-free auto-billing)
    salc_full_3v_pp = (
        SKI_A_LA_CARTE_UPFRONT
        + saturdays * FULL_3V_SAT
        + sun_fri_days * SKI_A_LA_CARTE_3V_DAY
    )
    salc_full_note = (
        "Hands-free gate billing across Full 3V (€75.70 Sun–Fri, €67.30 Sat)"
        if local_sun_fri_total == 0
        else "Hands-free gate billing; upgrades all days to Full 3V (€75.70 Sun–Fri, €67.30 Sat)"
    )
    add(
        "Passe Montagne (€10) + Ski à la Carte (€9) — Full 3V All Days",
        salc_full_3v_pp,
        hands_free=True,
        needs_shipping=True,
        notes=salc_full_note,
    )

    # 6b. Hybrid Ski à la Carte (only when mixing Sun-Fri Full 3V days with Sun-Fri local days)
    if sun_fri_3v > 0 and local_sun_fri_total > 0:
        salc_hybrid_pp = (
            SKI_A_LA_CARTE_UPFRONT
            + sat_3v_tickets * FULL_3V_SAT
            + sat_menuires_tickets * MENUIRE_SAT
            + sun_fri_3v * SKI_A_LA_CARTE_3V_DAY
            + local_direct_cost
        )
        add(
            "Hybrid: Ski à la Carte (3V days) + Direct Online (local days)",
            salc_hybrid_pp,
            hands_free=True,
            needs_shipping=True,
            notes="Hands-free gate billing on Full 3V days; buy single-area days online",
        )

    # 7. Skiogrande (whenever at least 1 Sun-Fri day is in Val Thorens / Orelle)
    vt_sun_fri = sun_fri_area["val_thorens"]
    if vt_sun_fri > 0:
        discounted_vt = min(3, vt_sun_fri)
        extra_vt = max(0, vt_sun_fri - 3)
        other_local_cost = sum(
            days * AREAS[k][1] for k, days in sun_fri_area.items() if k != "val_thorens"
        )
        skio_pp = (
            15.00
            + discounted_vt * 58.80
            + extra_vt * AREAS["val_thorens"][1]
            + sat_3v_tickets * FULL_3V_SAT
            + sat_menuires_tickets * MENUIRE_SAT
            + sun_fri_3v * FULL_3V_DAY
            + other_local_cost
        )
        skio_label = (
            "Skiogrande (€15/yr, Val Thorens/Orelle only)"
            if full_3v_days == 0 and area_days["val_thorens"] == total_days
            else "Hybrid: Skiogrande (VT/Orelle days) + Direct Online (other days)"
        )
        add(
            skio_label,
            skio_pp,
            hands_free=True,
            needs_shipping=True,
            notes=f"-20% (€58.80/d) on {discounted_vt} VT/Orelle day(s); regular online tickets on other days",
        )

    return sorted(results, key=lambda r: r.per_person)


def main() -> None:
    st.set_page_config(
        page_title="Les 3 Vallées Ski Pass Optimizer",
        page_icon="⛷️",
        layout="centered",
    )

    st.title("⛷️ Les 3 Vallées Ski Pass Optimizer")
    st.caption("2026/2027 High Season • Finds the cheapest lift pass strategy for your exact day-by-day plan")

    st.subheader("1. Your Ski Schedule")
    total_days = st.slider("Total days you plan to ski", min_value=1, max_value=8, value=5)

    if total_days in (1, 8):
        consecutive = True
        calendar_span = total_days
    else:
        consecutive = st.checkbox("Skiing on consecutive calendar days", value=True)
        if consecutive:
            calendar_span = total_days
        else:
            calendar_span = st.selectbox(
                "Total calendar span (days from your first ski day to your last)",
                options=list(range(total_days + 1, 9)),
                index=0,
            )

    max_sats = min(2, total_days)
    saturdays = st.radio(
        "Saturdays included in your ski days",
        options=list(range(max_sats + 1)),
        index=min(1, max_sats),
        horizontal=True,
        help="Online Saturday Full 3V passes are €67.30 (-20%) and Les Menuires are €41.00 if booked before Friday 23:59.",
    )

    st.subheader("2. Full 3 Vallées vs. Single-Area Days")
    full_3v_days = st.slider(
        "Days skiing the Full Les 3 Vallées domain",
        min_value=0,
        max_value=total_days,
        value=min(3, total_days),
    )
    local_days = total_days - full_3v_days

    if st.session_state.get("prev_local_days") != local_days:
        st.session_state["prev_local_days"] = local_days
        st.session_state["days_val_thorens"] = local_days
        st.session_state["days_meribel"] = 0
        st.session_state["days_les_menuires"] = 0
        st.session_state["days_courchevel"] = 0

    area_days = {"val_thorens": 0, "meribel": 0, "les_menuires": 0, "courchevel": 0}
    if local_days == 0:
        st.caption("All ski days are set to Full Les 3 Vallées.")
    else:
        st.markdown(f"**Assign your remaining `{local_days}` single-area day(s) by valley:**")
        c1, c2 = st.columns(2)
        with c1:
            area_days["val_thorens"] = st.number_input(
                "Val Thorens / Orelle (€73.50/d)",
                min_value=0,
                max_value=local_days,
                key="days_val_thorens",
            )
            area_days["les_menuires"] = st.number_input(
                "Les Menuires / St-Martin (€70.00/d)",
                min_value=0,
                max_value=local_days,
                key="days_les_menuires",
            )
        with c2:
            area_days["meribel"] = st.number_input(
                "Méribel Valley (€71.20/d)",
                min_value=0,
                max_value=local_days,
                key="days_meribel",
            )
            area_days["courchevel"] = st.number_input(
                "Courchevel Valley (€77.00/d)",
                min_value=0,
                max_value=local_days,
                key="days_courchevel",
            )

        assigned = sum(area_days.values())
        if assigned != local_days:
            diff = local_days - assigned
            action = f"add {diff} more" if diff > 0 else f"remove {-diff}"
            st.warning(
                f"Assigned single-area days ({assigned}) must equal {local_days} — please {action} day(s) above."
            )
            st.stop()

    st.subheader("3. Subgroup & Practical Filters")
    col1, col2 = st.columns(2)
    with col1:
        adults = st.number_input("Adults (ages 18–74)", min_value=1, max_value=15, value=1)
    with col2:
        youths = st.number_input("Children / Youths (ages 5–17)", min_value=0, max_value=15, value=0)

    hands_free_only = st.checkbox("Require hands-free passes (no morning app reloading)", value=False)
    can_ship_cards = st.checkbox("I have ~2 weeks for physical RFID card postal delivery", value=True)

    options = evaluate_options(
        total_days=total_days,
        consecutive=consecutive,
        calendar_span=calendar_span,
        saturdays=saturdays,
        full_3v_days=full_3v_days,
        area_days=area_days,
        adults=adults,
        youths=youths,
    )

    filtered = [
        o for o in options
        if (not hands_free_only or o.hands_free) and (can_ship_cards or not o.needs_shipping)
    ]

    st.divider()
    if not filtered:
        st.warning("No options matched all strict filters—showing all available options instead.")
        filtered = options

    best = filtered[0]
    group_size = adults + youths

    st.success(f"**Cheapest Option:** {best.name}")
    m1, m2 = st.columns(2)
    m1.metric("Cost per Person", f"€{best.per_person:.2f}")
    if group_size > 1:
        m2.metric(f"Group Total ({group_size} people)", f"€{best.total_group:.2f}")
    st.info(f"**How it works:** {best.notes}")

    st.subheader("All Matching Options (Ranked)")
    table_data = [
        {
            "Rank": idx,
            "Option": opt.name,
            "Per Person": f"€{opt.per_person:.2f}",
            "Group Total": f"€{opt.total_group:.2f}",
            "Hands-Free": "Yes" if opt.hands_free else "App/Web",
            "Postal Card": "Yes" if opt.needs_shipping else "No",
            "Details": opt.notes,
        }
        for idx, opt in enumerate(filtered, start=1)
    ]
    st.dataframe(table_data, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
