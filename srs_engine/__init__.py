"""SG SRS Planner calculation engine."""

from .calculator import SRSInputs, SRSRecommendation, ScenarioResult, evaluate_srs_strategy
from .tax_brackets import (
    FOREIGNER_SRS_ANNUAL_CAP,
    PERSONAL_RELIEF_OVERALL_CAP,
    calculate_sg_resident_tax,
    calculate_upfront_srs_tax_savings,
    get_marginal_tax_rate,
)

__all__ = [
    "SRSInputs",
    "SRSRecommendation",
    "ScenarioResult",
    "evaluate_srs_strategy",
    "FOREIGNER_SRS_ANNUAL_CAP",
    "PERSONAL_RELIEF_OVERALL_CAP",
    "calculate_sg_resident_tax",
    "calculate_upfront_srs_tax_savings",
    "get_marginal_tax_rate",
]
