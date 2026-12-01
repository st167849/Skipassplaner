from dataclasses import dataclass
import streamlit as st

# 2026/2027 High Season Adult Rates (EUR)
FULL_3V_DAY = 84.20
FULL_3V_SAT = 67.30  # Online promo booked by Friday 23:59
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

# Single-Area Sun-Fri Rates: (public_day, liberte_day, 6_day_consecutive)
AREA_RATES = {
    "courchevel": (77.00, 69.30, 385.00),
    "val_thorens": (73.50, 62.48, 367.50),  # Liberté gives -15% in VT/Orelle
    "meribel": (71.20, 64.08, 356.00),
    "les_menuires": (70.00, 63.00, 350.00),
}


@dataclass
class OptionResult:
    name: str
    per_person: float
    total_group: float
    hands_free: bool
    needs_shipping: bool
    notes: str


def evaluate_options(
    total_days: int,
    consecutive: bool,
    calendar_span: int,
    saturdays: int,
    mode: str,
    area: str,
    sun_fri_full_3v: int,
    adults: int,
    youths: int,
) -> list[OptionResult]:
    group_size = adults + youths
    sun_fri_days = total_days - saturdays
    local_sun_fri_days = sun_fri_days - sun_fri_full_3v
    local_pub, local_lib, local_6d = AREA_RATES[area]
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

    # 2. Direct Online Single-Day Passes (no subscription, no shipping)
    if mode == "full":
        direct_pp = saturdays * FULL_3V_SAT + sun_fri_days * FULL_3V_DAY
        add(
            "Direct Online Single-Day Passes (Full 3V)",
            direct_pp,
            hands_free=False,
            needs_shipping=False,
            notes=f"{saturdays} Sat (€67.30) + {sun_fri_days} Sun-Fri (€84.20); buy Sat before Fri 23:59",
        )
    else:
        direct_pp = (
            saturdays * FULL_3V_SAT
            + sun_fri_full_3v * FULL_3V_DAY
            + local_sun_fri_days * local_pub
        )
        add(
            "Direct Online Single-Day Passes (Mixed/Local)",
            direct_pp,
            hands_free=False,
            needs_shipping=False,
            notes=f"{saturdays} Sat 3V + {sun_fri_full_3v} Full 3V + {local_sun_fri_days} {area} (€{local_pub:.2f})",
        )

    # 3. Direct Consecutive Multi-Day Pass (must cover entire calendar_span)
    if calendar_span in FULL_3V_MULTI:
        if mode == "single" and sun_fri_full_3v == 0 and calendar_span in (5, 6) and (saturdays == 0 or calendar_span == 6):
            add(
                f"Direct {calendar_span}-Day Single-Area Pass ({area})",
                local_6d,
                hands_free=True,
                needs_shipping=False,
                notes="Consecutive calendar days; single valley only",
            )
        add(
            f"Direct {calendar_span}-Day Consecutive Full 3V Pass",
            FULL_3V_MULTI[calendar_span],
            hands_free=True,
            needs_shipping=False,
            notes="Covers all 3 valleys every day; refundable until first lift scan",
        )

    # 4. Pass 3 Vallées Liberté (auto-detects single valley vs full 3V each day)
    liberte_pp = (
        LIBERTE_UPFRONT
        + saturdays * FULL_3V_SAT
        + sun_fri_full_3v * LIBERTE_3V_DAY
        + local_sun_fri_days * local_lib
    )
    add(
        "Pass 3 Vallées Liberté (€30/yr)",
        liberte_pp,
        hands_free=True,
        needs_shipping=True,
        notes="Auto-bills single-valley (-10%/-15%) or full 3V (-10%, Sat -20%) per day",
    )

    # 5. Passe Montagne App Reload (for Full 3V Sun-Fri days)
    if sun_fri_full_3v > 0:
        pm_pp = (
            PASSE_MONTAGNE_UPFRONT
            + saturdays * FULL_3V_SAT
            + sun_fri_full_3v * PASSE_MONTAGNE_3V_DAY
            + local_sun_fri_days * local_pub
        )
        label = (
            "Passe Montagne (€10 + €3 card)"
            if local_sun_fri_days == 0
            else "Hybrid: Passe Montagne (3V days) + Direct Online (local days)"
        )
        add(
            label,
            pm_pp,
            hands_free=False,
            needs_shipping=True,
            notes="Load Full 3V days in app each morning; buy local days online",
        )

        # 6. Passe Montagne + Ski à la Carte (hands-free auto-billing on Full 3V days)
        salc_pp = (
            SKI_A_LA_CARTE_UPFRONT
            + saturdays * FULL_3V_SAT
            + sun_fri_full_3v * SKI_A_LA_CARTE_3V_DAY
            + local_sun_fri_days * local_pub
        )
        salc_label = (
            "Passe Montagne (€10) + Ski à la Carte (€9)"
            if local_sun_fri_days == 0
            else "Hybrid: Ski à la Carte (3V days) + Direct Online (local days)"
        )
        add(
            salc_label,
            salc_pp,
            hands_free=True,
            needs_shipping=True,
            notes="Hands-free gate billing for Full 3V days; buy local days online",
        )

    # 7. Skiogrande (only worthwhile if exclusively skiing Val Thorens/Orelle for <= 3 days)
    if mode == "single" and area == "val_thorens" and total_days <= 3:
        skio_pp = 15.00 + total_days * 58.80
        add(
            "Skiogrande (€15/yr, Val Thorens/Orelle only)",
            skio_pp,
            hands_free=True,
            needs_shipping=True,
            notes="-20% (€58.80/day) up to 3 days in VT/Orelle only",
        )

    return sorted(results, key=lambda r: r.per_person)


def main() -> None:
    st.set_page_config(
        page_title="Les 3 Vallées Ski Pass Optimizer",
        page_icon="⛷️",
        layout="centered",
    )

    st.title("⛷️ Les 3 Vallées Ski Pass Optimizer")
    st.caption("2026/2027 High Season • Finds the cheapest lift pass strategy for your schedule")

    st.subheader("1. Your Ski Schedule")
    total_days = st.slider("How many total days do you plan to ski?", min_value=1, max_value=8, value=5)

    if total_days in (1, 8):
        consecutive = True
        calendar_span = total_days
    else:
        consecutive = st.checkbox("Will you ski on consecutive calendar days?", value=True)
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
        "How many Saturdays are included in your ski days?",
        options=list(range(max_sats + 1)),
        index=min(1, max_sats),
        horizontal=True,
        help="Online Saturday Full 3 Vallées passes are €67.30 (-20%) if booked before Friday 23:59.",
    )
    sun_fri_days = total_days - saturdays

    st.subheader("2. Ski Area Preferences")
    domain_options = {
        "full": "Full Les 3 Vallées every ski day",
        "single": "One single area per day (never crossing valleys on the same day)",
        "mixed": "Mixed: at least 1 Full 3 Vallées day + single area on remaining days",
    }
    mode = st.radio(
        "How do you plan to explore the ski areas?",
        options=list(domain_options.keys()),
        format_func=lambda k: domain_options[k],
    )

    area = "courchevel"
    if mode == "full":
        sun_fri_full_3v = sun_fri_days
    else:
        area_options = {
            "courchevel": "Unknown / Varies → Worst-case single area (Courchevel, €77.00/day)",
            "val_thorens": "Val Thorens / Orelle (€73.50/day)",
            "meribel": "Méribel Valley (€71.20/day)",
            "les_menuires": "Les Menuires / St-Martin (€70.00/day)",
        }
        area = st.selectbox(
            "Which single area will you ski on local days?",
            options=list(area_options.keys()),
            format_func=lambda k: area_options[k],
        )
        if mode == "single":
            sun_fri_full_3v = 0
        else:
            sun_fri_full_3v = st.selectbox(
                "How many Sun–Fri days will be Full 3 Vallées days?",
                options=list(range(0, sun_fri_days + 1)),
                index=min(1, sun_fri_days),
            )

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
        mode=mode,
        area=area,
        sun_fri_full_3v=sun_fri_full_3v,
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
