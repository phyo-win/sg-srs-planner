"""Singapore resident progressive income tax brackets (YA 2024 onwards)."""

from typing import List, Tuple

# (bracket_upper_bound, marginal_rate)
# Source: IRAS Individual Income Tax Rates (YA 2024 onwards)
SG_RESIDENT_BRACKETS_YA2024: List[Tuple[float, float]] = [
    (20_000.0, 0.00),
    (30_000.0, 0.02),
    (40_000.0, 0.035),
    (80_000.0, 0.07),
    (120_000.0, 0.115),
    (160_000.0, 0.15),
    (200_000.0, 0.18),
    (240_000.0, 0.19),
    (280_000.0, 0.195),
    (320_000.0, 0.20),
    (500_000.0, 0.22),
    (1_000_000.0, 0.23),
    (float("inf"), 0.24),
]

FOREIGNER_SRS_ANNUAL_CAP = 35_700.0
PERSONAL_RELIEF_OVERALL_CAP = 80_000.0


def calculate_sg_resident_tax(chargeable_income: float) -> float:
    """Calculate Singapore resident income tax for a given chargeable income (SGD)."""
    if chargeable_income <= 0:
        return 0.0

    tax = 0.0
    prev_bound = 0.0
    for upper_bound, rate in SG_RESIDENT_BRACKETS_YA2024:
        if chargeable_income <= prev_bound:
            break
        taxable_in_band = min(chargeable_income, upper_bound) - prev_bound
        tax += taxable_in_band * rate
        prev_bound = upper_bound
    return round(tax, 2)


def get_marginal_tax_rate(chargeable_income: float) -> float:
    """Return the marginal tax rate for a given Singapore resident chargeable income."""
    if chargeable_income <= 0:
        return 0.0
    for upper_bound, rate in SG_RESIDENT_BRACKETS_YA2024:
        if chargeable_income <= upper_bound:
            return rate
    return 0.24


def calculate_upfront_srs_tax_savings(
    chargeable_income_before_srs: float,
    planned_srs_contribution: float,
    other_personal_reliefs: float = 0.0,
) -> Tuple[float, float]:
    """Calculate annual upfront income tax savings from an SRS contribution.

    Returns:
        (tax_savings, effective_srs_relief_claimed)
    """
    if chargeable_income_before_srs <= 0 or planned_srs_contribution <= 0:
        return 0.0, 0.0

    capped_srs = min(planned_srs_contribution, FOREIGNER_SRS_ANNUAL_CAP)
    remaining_relief_room = max(0.0, PERSONAL_RELIEF_OVERALL_CAP - max(0.0, other_personal_reliefs))
    effective_relief = min(capped_srs, remaining_relief_room)

    tax_before = calculate_sg_resident_tax(chargeable_income_before_srs)
    tax_after = calculate_sg_resident_tax(max(0.0, chargeable_income_before_srs - effective_relief))
    return round(tax_before - tax_after, 2), round(effective_relief, 2)
