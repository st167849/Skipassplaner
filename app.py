from dataclasses import dataclass
from itertools import combinations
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

# Subscription / Card Fees & Discounted Rates
SKIOGRANDE_UPFRONT = 15.00
SKIOGRANDE_VT_DAY = 58.80  # -20% off €73.50 (Val Thorens/Orelle only, max 3 days per 7-day window)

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

SUBSCRIPTION_CARDS = {
    "skiogrande": ("Skiogrande (€15)", SKIOGRANDE_UPFRONT, True),
    "passe_montagne": ("Passe Montagne (€13)", PASSE_MONTAGNE_UPFRONT, False),
    "ski_a_la_carte": ("Ski à la Carte (€19)", SKI_A_LA_CARTE_UPFRONT, True),
    "liberte": ("Pass 3 Vallées Liberté (€30)", LIBERTE_UPFRONT, True),
}


@dataclass
class DaySlot:
    kind: str  # "full_3v" or area key ("val_thorens", "meribel", "les_menuires", "courchevel")
    skio_eligible: bool = False  # True if covered by Skiogrande's 3-in-7 discount quota


@dataclass
class OptionResult:
    name: str
    per_person: float
    total_group: float
    hands_free: bool
    needs_shipping: bool
    num_cards: int
    breakdown: str


def build_day_slots(
    full_3v_days: int,
    area_days: dict[str, int],
    skio_quota: int,
) -> list[DaySlot]:
    slots: list[DaySlot] = [DaySlot(kind="full_3v") for _ in range(full_3v_days)]
    vt_used = 0
    for area_key, count in area_days.items():
        for _ in range(count):
            eligible = area_key == "val_thorens" and vt_used < skio_quota
            if eligible:
                vt_used += 1
            slots.append(DaySlot(kind=area_key, skio_eligible=eligible))
    return slots


def best_pass_for_day(slot: DaySlot, active_cards: set[str], is_saturday: bool) -> tuple[float, str]:
    """Returns (lowest_price, pass_label) for a single day given active subscription cards."""
    candidates: list[tuple[float, str]] = []

    if slot.kind == "full_3v":
        if is_saturday:
            candidates.append((FULL_3V_SAT, "Sat Full 3V Online (€67.30)"))
        else:
            candidates.append((FULL_3V_DAY, "Direct Full 3V Online (€84.20)"))
            if "passe_montagne" in active_cards:
                candidates.append((PASSE_MONTAGNE_3V_DAY, "Passe Montagne 3V (€75.80)"))
            if "ski_a_la_carte" in active_cards:
                candidates.append((SKI_A_LA_CARTE_3V_DAY, "Ski à la Carte 3V (€75.70)"))
            if "liberte" in active_cards:
                candidates.append((LIBERTE_3V_DAY, "Liberté 3V (€75.78)"))
    else:
        area_label, pub_rate, lib_rate, _ = AREAS[slot.kind]
        candidates.append((pub_rate, f"Direct {area_label} Online (€{pub_rate:.2f})"))

        if is_saturday:
            if slot.kind == "les_menuires":
                candidates.append((MENUIRE_SAT, "Sat Les Menuires Online (€41.00)"))
            else:
                candidates.append((FULL_3V_SAT, "Sat Full 3V Online (€67.30)"))

        if slot.skio_eligible and "skiogrande" in active_cards:
            candidates.append((SKIOGRANDE_VT_DAY, "Skiogrande VT/Orelle (€58.80)"))

        if "liberte" in active_cards:
            candidates.append((lib_rate, f"Liberté {area_label} (€{lib_rate:.2f})"))

        # Pre-order Full 3V passes can also cover a local day (saves money vs €77 Courchevel)
        if not is_saturday:
            if "passe_montagne" in active_cards:
                candidates.append((PASSE_MONTAGNE_3V_DAY, "Passe Montagne 3V (€75.80)"))
            if "ski_a_la_carte" in active_cards:
                candidates.append((SKI_A_LA_CARTE_3V_DAY, "Ski à la Carte 3V (€75.70)"))

    return min(candidates, key=lambda x: x[0])


def price_subset_with_optimal_saturdays(
    slots: list[DaySlot],
    active_cards: set[str],
    saturdays: int,
) -> tuple[float, dict[str, int]]:
    """Assigns available Saturdays to the days where Saturday pricing yields the largest drop."""
    sun_fri_choices = [best_pass_for_day(s, active_cards, is_saturday=False) for s in slots]
    sat_choices = [best_pass_for_day(s, active_cards, is_saturday=True) for s in slots]

    # Pick indices with greatest savings when scheduled on a Saturday
    indexed_savings = sorted(
        range(len(slots)),
        key=lambda i: sun_fri_choices[i][0] - sat_choices[i][0],
        reverse=True,
    )
    sat_indices = set(indexed_savings[:saturdays])

    upfront = sum(SUBSCRIPTION_CARDS[c][1] for c in active_cards)
    total = upfront
    usage_counts: dict[str, int] = {}

    for i in range(len(slots)):
        price, label = sat_choices[i] if i in sat_indices else sun_fri_choices[i]
        total += price
        usage_counts[label] = usage_counts.get(label, 0) + 1

    return total, usage_counts


def evaluate_all_combinations(
    total_days: int,
    consecutive: bool,
    calendar_span: int,
    saturdays: int,
    full_3v_days: int,
    area_days: dict[str, int],
    skio_quota: int,
    adults: int,
    youths: int,
) -> list[OptionResult]:
    group_size = adults + youths
    slots = build_day_slots(full_3v_days, area_days, skio_quota)
    results: list[OptionResult] = []
    seen_names: set[str] = set()

    def add(
        name: str,
        per_person: float,
        hands_free: bool,
        needs_shipping: bool,
        num_cards: int,
        breakdown: str,
    ) -> None:
        if name in seen_names:
            return
        seen_names.add(name)
        results.append(
            OptionResult(
                name=name,
                per_person=round(per_person, 2),
                total_group=round(per_person * group_size, 2),
                hands_free=hands_free,
                needs_shipping=needs_shipping,
                num_cards=num_cards,
                breakdown=breakdown,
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
            num_cards=0,
            breakdown="Everyone skis at child rate across all 3 valleys",
        )

    # 2. Direct Consecutive Multi-Day Passes (must cover entire calendar_span)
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
                    num_cards=0,
                    breakdown=f"Consecutive {calendar_span}-day pass in {label_area} only",
                )
        add(
            f"Direct {calendar_span}-Day Consecutive Full 3V Pass",
            FULL_3V_MULTI[calendar_span],
            hands_free=True,
            needs_shipping=False,
            num_cards=0,
            breakdown=f"Covers all {calendar_span} consecutive calendar days across all 3 valleys",
        )

    # 3. Evaluate all 2^4 = 16 subsets of subscription cards (including 0 cards = pure Direct Online)
    card_keys = list(SUBSCRIPTION_CARDS.keys())
    for r in range(len(card_keys) + 1):
        for combo in combinations(card_keys, r):
            # Avoid redundant combos carrying both Passe Montagne and Ski à la Carte
            if "passe_montagne" in combo and "ski_a_la_carte" in combo:
                continue

            active_set = set(combo)
            total_pp, usage = price_subset_with_optimal_saturdays(slots, active_set, saturdays)

            # Skip subsets where a paid subscription card was never actually used on any day
            used_text = " + ".join(f"{cnt}× {lbl}" for lbl, cnt in usage.items())
            if "skiogrande" in active_set and not any("Skiogrande" in k for k in usage):
                continue
            if "passe_montagne" in active_set and not any("Passe Montagne" in k for k in usage):
                continue
            if "ski_a_la_carte" in active_set and not any("Ski à la Carte" in k for k in usage):
                continue
            if "liberte" in active_set and not any("Liberté" in k for k in usage):
                continue

            if not active_set:
                name = "Direct Online Single-Day Passes (No Pre-Order Card)"
                hands_free = False
                needs_shipping = False
            else:
                card_labels = [SUBSCRIPTION_CARDS[c][0] for c in combo]
                prefix = "Combo: " if len(combo) > 1 else ""
                name = prefix + " + ".join(card_labels)
                hands_free = all(SUBSCRIPTION_CARDS[c][2] for c in combo) and not any(
                    "Online" in k for k in usage
                )
                needs_shipping = True

            add(
                name=name,
                per_person=total_pp,
                hands_free=hands_free,
                needs_shipping=needs_shipping,
                num_cards=len(active_set),
                breakdown=used_text,
            )

    return sorted(results, key=lambda r: r.per_person)


def main() -> None:
    st.set_page_config(
        page_title="Les 3 Vallées Ski Pass Optimizer",
        page_icon="⛷️",
        layout="centered",
    )

    st.title("⛷️ Les 3 Vallées Ski Pass Optimizer")
    st.caption("2026/2027 High Season • Finds single passes and multi-pass combinations")

    st.subheader("1. Your Ski Schedule")
    total_days = st.slider("Total days you plan to ski", min_value=1, max_value=8, value=6)

    if total_days in (1, 8):
        consecutive = True
        calendar_span = total_days
    else:
        consecutive = st.checkbox("Skiing on consecutive calendar days", value=False)
        if consecutive:
            calendar_span = total_days
        else:
            calendar_span = st.selectbox(
                "Total calendar span (days from your first ski day to your last)",
                options=list(range(total_days + 1, 9)),
                index=len(range(total_days + 1, 9)) - 1,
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

    # Skiogrande 7-day rolling window option when spanning 8 calendar days
    skio_quota = 3
    if calendar_span >= 8 and area_days["val_thorens"] >= 4:
        allow_4th_skio = st.checkbox(
            "Skiogrande 8-day rule: I will ski Val Thorens/Orelle on both Day 1 and Day 8 (unlocks 4th discounted day)",
            value=True,
        )
        skio_quota = 4 if allow_4th_skio else 3

    st.subheader("3. Subgroup & Practical Filters")
    col1, col2 = st.columns(2)
    with col1:
        adults = st.number_input("Adults (ages 18–74)", min_value=1, max_value=15, value=1)
    with col2:
        youths = st.number_input("Children / Youths (ages 5–17)", min_value=0, max_value=15, value=0)

    f1, f2, f3 = st.columns(3)
    with f1:
        allow_combos = st.checkbox("Allow combining multiple passes", value=True)
    with f2:
        hands_free_only = st.checkbox("Hands-free only", value=False)
    with f3:
        can_ship_cards = st.checkbox("Can receive postal cards (~2 wks)", value=True)

    options = evaluate_all_combinations(
        total_days=total_days,
        consecutive=consecutive,
        calendar_span=calendar_span,
        saturdays=saturdays,
        full_3v_days=full_3v_days,
        area_days=area_days,
        skio_quota=skio_quota,
        adults=adults,
        youths=youths,
    )

    filtered = [
        o for o in options
        if (allow_combos or o.num_cards <= 1)
        and (not hands_free_only or o.hands_free)
        and (can_ship_cards or not o.needs_shipping)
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
    st.info(f"**Day-by-Day Allocation:** {best.breakdown}")

    if best.num_cards > 1:
        st.warning(
            "**Pocket Tip for Multi-Card Combos:** Keep only the active day's RFID card in your jacket pocket and leave the other card in your backpack/room so lift gates do not scan and bill both cards."
        )

    st.subheader("All Matching Options & Combinations (Ranked)")
    table_data = [
        {
            "Rank": idx,
            "Option / Combination": opt.name,
            "Per Person": f"€{opt.per_person:.2f}",
            "Group Total": f"€{opt.total_group:.2f}",
            "Postal Cards": opt.num_cards,
            "Day-by-Day Breakdown": opt.breakdown,
        }
        for idx, opt in enumerate(filtered, start=1)
    ]
    st.dataframe(table_data, use_container_width=True, hide_index=True)

    # Interactive Custom Mix Builder
    with st.expander("🛠️ Test Your Own Custom Pass Mix (e.g., 3d Skiogrande + 3d Passe Montagne)"):
        st.caption("Manually assign your ski days across pass types to see the exact price of any custom split.")
        mc1, mc2 = st.columns(2)
        with mc1:
            c_skio = st.number_input("Skiogrande VT/Orelle days (€58.80/d + €15)", 0, total_days, 0)
            c_pm = st.number_input("Passe Montagne 3V days (€75.80/d + €13)", 0, total_days, 0)
            c_salc = st.number_input("Ski à la Carte 3V days (€75.70/d + €19)", 0, total_days, 0)
        with mc2:
            c_lib_3v = st.number_input("Liberté Full 3V days (€75.78/d + €30)", 0, total_days, 0)
            c_lib_local = st.number_input("Liberté Single-Valley days (avg ~€64.08/d)", 0, total_days, 0)
            c_sat = st.number_input("Online Saturday Full 3V days (€67.30/d)", 0, min(2, total_days), 0)

        assigned_custom = c_skio + c_pm + c_salc + c_lib_3v + c_lib_local + c_sat
        remaining_direct = total_days - assigned_custom

        if remaining_direct < 0:
            st.error(f"You assigned {assigned_custom} days, which exceeds your {total_days} total ski days.")
        else:
            st.caption(f"Remaining `{remaining_direct}` day(s) priced as Direct Full 3V Online (`€84.20/day`).")
            custom_total = (
                (SKIOGRANDE_UPFRONT if c_skio > 0 else 0.0)
                + (PASSE_MONTAGNE_UPFRONT if c_pm > 0 else 0.0)
                + (SKI_A_LA_CARTE_UPFRONT if c_salc > 0 else 0.0)
                + (LIBERTE_UPFRONT if (c_lib_3v + c_lib_local) > 0 else 0.0)
                + c_skio * SKIOGRANDE_VT_DAY
                + c_pm * PASSE_MONTAGNE_3V_DAY
                + c_salc * SKI_A_LA_CARTE_3V_DAY
                + c_lib_3v * LIBERTE_3V_DAY
                + c_lib_local * 64.08
                + c_sat * FULL_3V_SAT
                + remaining_direct * FULL_3V_DAY
            )
            diff_vs_best = custom_total - best.per_person
            st.metric(
                "Custom Mix Cost per Person",
                f"€{custom_total:.2f}",
                delta=f"{diff_vs_best:+.2f} vs. cheapest option",
                delta_color="inverse",
            )


if __name__ == "__main__":
    main()
