"""Core SRS Present Value & Recommendation Engine for EP Holders."""

from dataclasses import dataclass, asdict
from typing import List, Optional
from .tax_brackets import (
    FOREIGNER_SRS_ANNUAL_CAP,
    calculate_sg_resident_tax,
    calculate_upfront_srs_tax_savings,
    get_marginal_tax_rate,
)

UNINVESTED_SRS_CASH_RATE = 0.0005  # 0.05% p.a. typical bank SRS base rate
NON_RESIDENT_STANDARD_WHT = 0.24   # 24% standard non-resident withholding rate
NON_RESIDENT_CONCESSION_WHT = 0.15 # 15% Form IR37B(1) concessionary rate
FORM_IR37B1_WITHDRAWAL_LIMIT = 200_000.0
EARLY_WITHDRAWAL_PENALTY_RATE = 0.05


@dataclass
class SRSInputs:
    current_srs_balance: float = 0.0
    is_current_balance_invested: bool = True
    annual_contribution: float = 35_700.0
    contribution_years: int = 10
    invest_future_contributions: bool = True
    years_since_first_contribution: int = 0
    total_holding_years: Optional[int] = None  # Defaults to contribution_years
    annual_chargeable_income: float = 150_000.0
    other_personal_reliefs: float = 0.0
    will_be_sg_resident_at_retirement: bool = False
    has_other_sg_income_at_withdrawal: bool = False
    retirement_other_taxable_income: float = 0.0
    expected_return_conservative: float = 0.055
    expected_return_base: float = 0.07
    expected_return_optimistic: float = 0.09
    discount_rate: float = 0.03


@dataclass
class ScenarioResult:
    name: str
    annual_return: float
    final_srs_balance: float
    total_contributions: float
    upfront_tax_savings_nominal: float
    pv_upfront_tax_savings: float
    exit_tax_withheld: float
    exit_final_tax_liability: float
    early_withdrawal_penalty: float
    pv_exit_tax_and_penalty: float
    pv_net_tax_savings: float
    srs_net_after_tax_wealth: float
    post_tax_brokerage_wealth: float
    net_wealth_advantage: float
    pv_net_wealth_advantage: float
    withholding_rate_applied: float
    qualifies_for_10yr_concession: bool
    qualifies_for_ir37b1_15pct: bool
    verdict: str


@dataclass
class SRSRecommendation:
    verdict: str  # "CONTRIBUTE" | "CONDITIONAL" | "SKIP"
    headline: str
    reasons: List[str]
    warnings: List[str]
    marginal_tax_rate: float
    effective_annual_srs_relief: float
    annual_tax_savings: float
    scenarios: List[ScenarioResult]

    def to_dict(self) -> dict:
        return asdict(self)


def _compound_balance(
    initial_balance: float,
    initial_rate: float,
    annual_contribution: float,
    contrib_years: int,
    contrib_rate: float,
    total_years: int,
) -> float:
    """Compound initial balance and end-of-year/start-of-year contributions.

    Uses start-of-year annual contributions for clean year-by-year modeling.
    """
    init_bal = initial_balance * ((1.0 + initial_rate) ** total_years)
    contrib_bal = 0.0
    for year in range(1, contrib_years + 1):
        years_compounded = max(0, total_years - year + 1)
        contrib_bal += annual_contribution * ((1.0 + contrib_rate) ** years_compounded)
    return init_bal + contrib_bal


def _evaluate_scenario(name: str, market_return: float, inp: SRSInputs) -> ScenarioResult:
    holding_years = inp.total_holding_years if inp.total_holding_years is not None else inp.contribution_years
    holding_years = max(1, holding_years)
    contrib_years = min(max(0, inp.contribution_years), holding_years)

    capped_contrib = min(max(0.0, inp.annual_contribution), FOREIGNER_SRS_ANNUAL_CAP)
    annual_tax_saved, _ = calculate_upfront_srs_tax_savings(
        inp.annual_chargeable_income, capped_contrib, inp.other_personal_reliefs
    )

    current_rate = market_return if inp.is_current_balance_invested else UNINVESTED_SRS_CASH_RATE
    future_rate = market_return if inp.invest_future_contributions else UNINVESTED_SRS_CASH_RATE

    final_srs = _compound_balance(
        initial_balance=max(0.0, inp.current_srs_balance),
        initial_rate=current_rate,
        annual_contribution=capped_contrib,
        contrib_years=contrib_years,
        contrib_rate=future_rate,
        total_years=holding_years,
    )

    # Apples-to-apples comparison: same out-of-pocket cash invested in a 0% CGT taxable brokerage
    # Existing balance is already inside SRS; for net-new cash, user invests (contrib - tax_saved)
    post_tax_annual_invest = max(0.0, capped_contrib - annual_tax_saved)
    # If existing SRS balance were withdrawn today vs kept, we compare total wealth assuming
    # existing SRS stays in SRS for both or compounds at market_return in brokerage baseline:
    post_tax_brokerage = _compound_balance(
        initial_balance=max(0.0, inp.current_srs_balance),
        initial_rate=market_return,
        annual_contribution=post_tax_annual_invest,
        contrib_years=contrib_years,
        contrib_rate=market_return,
        total_years=holding_years,
    )

    account_age_at_exit = inp.years_since_first_contribution + holding_years
    qualifies_10yr = account_age_at_exit >= 10

    # Calculate exit tax & penalty
    penalty = 0.0
    wht_rate = 0.0
    qualifies_ir37b1 = False

    if inp.will_be_sg_resident_at_retirement:
        other_ret_inc = max(0.0, inp.retirement_other_taxable_income)
        if qualifies_10yr:
            # 10-year staggered withdrawal (50% taxable each year), incremental tax above other retirement income
            annual_draw = final_srs / 10.0
            annual_taxable = 0.50 * annual_draw
            annual_exit_tax = (
                calculate_sg_resident_tax(other_ret_inc + annual_taxable)
                - calculate_sg_resident_tax(other_ret_inc)
            )
            exit_tax_withheld = 0.0
            exit_final_tax = annual_exit_tax * 10.0
        else:
            penalty = EARLY_WITHDRAWAL_PENALTY_RATE * final_srs
            exit_tax_withheld = 0.0
            exit_final_tax = (
                calculate_sg_resident_tax(other_ret_inc + final_srs)
                - calculate_sg_resident_tax(other_ret_inc)
            )
    else:
        # Non-resident at withdrawal
        taxable_fraction = 0.50 if qualifies_10yr else 1.00
        if not qualifies_10yr:
            penalty = EARLY_WITHDRAWAL_PENALTY_RATE * final_srs

        taxable_amount = taxable_fraction * final_srs
        qualifies_ir37b1 = (final_srs <= FORM_IR37B1_WITHDRAWAL_LIMIT) and (not inp.has_other_sg_income_at_withdrawal)
        wht_rate = NON_RESIDENT_CONCESSION_WHT if qualifies_ir37b1 else NON_RESIDENT_STANDARD_WHT
        exit_tax_withheld = taxable_amount * wht_rate
        # Non-resident final IRAS tax on taxable portion is max(15%, progressive resident rates)
        exit_final_tax = max(NON_RESIDENT_CONCESSION_WHT * taxable_amount, calculate_sg_resident_tax(taxable_amount))

    # Present Value calculations
    upfront_nominal = annual_tax_saved * contrib_years
    pv_upfront = sum(
        annual_tax_saved / ((1.0 + inp.discount_rate) ** t)
        for t in range(contrib_years)
    )
    pv_exit = (exit_final_tax + penalty) / ((1.0 + inp.discount_rate) ** holding_years)
    pv_net_tax_savings = pv_upfront - pv_exit

    srs_after_tax = final_srs - exit_final_tax - penalty
    net_wealth_adv = srs_after_tax - post_tax_brokerage
    pv_net_wealth_adv = net_wealth_adv / ((1.0 + inp.discount_rate) ** holding_years)

    if pv_net_wealth_adv > 0 and pv_net_tax_savings > 0:
        scen_verdict = "CONTRIBUTE" if qualifies_10yr else "CONDITIONAL"
    elif pv_net_tax_savings > 0 and pv_net_wealth_adv <= 0:
        scen_verdict = "CONDITIONAL"
    else:
        scen_verdict = "SKIP"

    return ScenarioResult(
        name=name,
        annual_return=market_return,
        final_srs_balance=round(final_srs, 2),
        total_contributions=round(capped_contrib * contrib_years, 2),
        upfront_tax_savings_nominal=round(upfront_nominal, 2),
        pv_upfront_tax_savings=round(pv_upfront, 2),
        exit_tax_withheld=round(exit_tax_withheld, 2),
        exit_final_tax_liability=round(exit_final_tax, 2),
        early_withdrawal_penalty=round(penalty, 2),
        pv_exit_tax_and_penalty=round(pv_exit, 2),
        pv_net_tax_savings=round(pv_net_tax_savings, 2),
        srs_net_after_tax_wealth=round(srs_after_tax, 2),
        post_tax_brokerage_wealth=round(post_tax_brokerage, 2),
        net_wealth_advantage=round(net_wealth_adv, 2),
        pv_net_wealth_advantage=round(pv_net_wealth_adv, 2),
        withholding_rate_applied=wht_rate,
        qualifies_for_10yr_concession=qualifies_10yr,
        qualifies_for_ir37b1_15pct=qualifies_ir37b1,
        verdict=scen_verdict,
    )


def evaluate_srs_strategy(inp: SRSInputs) -> SRSRecommendation:
    """Run Conservative, Base, and Optimistic SRS scenarios and return a recommendation."""
    capped_contrib = min(max(0.0, inp.annual_contribution), FOREIGNER_SRS_ANNUAL_CAP)
    annual_tax_saved, effective_relief = calculate_upfront_srs_tax_savings(
        inp.annual_chargeable_income, capped_contrib, inp.other_personal_reliefs
    )
    marginal_rate = get_marginal_tax_rate(inp.annual_chargeable_income)

    scenarios = [
        _evaluate_scenario("Conservative", inp.expected_return_conservative, inp),
        _evaluate_scenario("Base", inp.expected_return_base, inp),
        _evaluate_scenario("Optimistic", inp.expected_return_optimistic, inp),
    ]
    base = scenarios[1]

    reasons: List[str] = []
    warnings: List[str] = []

    if not inp.is_current_balance_invested and inp.current_srs_balance > 0:
        warnings.append(
            f"Your current SRS balance (S${inp.current_srs_balance:,.0f}) is uninvested and earns only 0.05% p.a. Invest it to avoid severe cash drag."
        )
    if not inp.invest_future_contributions:
        warnings.append("Future SRS contributions are set to uninvested (0.05% p.a.), which erodes returns vs. investing post-tax cash.")
    if inp.annual_contribution > FOREIGNER_SRS_ANNUAL_CAP:
        warnings.append(f"Contributions capped at the foreigner limit of S${FOREIGNER_SRS_ANNUAL_CAP:,.0f}/year.")
    if effective_relief < capped_contrib:
        warnings.append("Overall S$80,000 personal relief cap limits your claimable SRS tax relief.")
    if not base.qualifies_for_10yr_concession:
        warnings.append("Holding period < 10 years triggers a 5% early withdrawal penalty and 100% taxation.")
    elif not inp.will_be_sg_resident_at_retirement and not base.qualifies_for_ir37b1_15pct:
        warnings.append(
            "Projected SRS balance exceeds S$200,000 (or you have other SG income), so 24% standard withholding applies instead of the 15% Form IR37B(1) concession."
        )

    # Recommendation logic based on Base case PV net tax savings & net wealth advantage
    if base.pv_net_wealth_advantage > 0 and base.pv_net_tax_savings > 0:
        if not base.qualifies_for_10yr_concession:
            verdict = "CONDITIONAL"
            headline = "Hold at least 10 years, otherwise skip SRS."
        else:
            verdict = "CONTRIBUTE"
            headline = f"Contribute to SRS — Base case adds S${base.pv_net_wealth_advantage:,.0f} in PV net wealth."
        reasons.append(
            f"Your {marginal_rate*100:.1f}% marginal tax bracket saves S${annual_tax_saved:,.0f}/year upfront."
        )
        reasons.append(
            f"Base case PV of net tax savings is S${base.pv_net_tax_savings:,.0f}."
        )
    elif base.pv_net_tax_savings > 0 and base.pv_net_wealth_advantage <= 0:
        verdict = "CONDITIONAL"
        headline = "Borderline — invest SRS funds or keep exit balance ≤ S$200,000."
        reasons.append("Tax arbitrage is positive, but uninvested cash drag or high exit tax reduces net wealth.")
    else:
        verdict = "SKIP"
        headline = "Skip SRS — investing post-tax cash outperforms in the Base case."
        reasons.append(
            f"Your {marginal_rate*100:.1f}% marginal tax rate does not outweigh the exit tax/penalty."
        )

    return SRSRecommendation(
        verdict=verdict,
        headline=headline,
        reasons=reasons,
        warnings=warnings,
        marginal_tax_rate=marginal_rate,
        effective_annual_srs_relief=effective_relief,
        annual_tax_savings=annual_tax_saved,
        scenarios=scenarios,
    )
