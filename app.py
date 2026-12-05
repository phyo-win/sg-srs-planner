"""FastAPI web application for SG SRS Planner (EP Holders without CPF)."""

from pathlib import Path
from typing import Optional
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from srs_engine import SRSInputs, evaluate_srs_strategy

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="SG SRS Planner for EP Holders",
    description="Calculate Present Value of SRS tax savings across Conservative, Base, and Optimistic scenarios.",
    version="1.0.0",
)


class EvaluateRequest(BaseModel):
    current_srs_balance: float = Field(0.0, ge=0.0)
    is_current_balance_invested: bool = True
    annual_contribution: float = Field(35_700.0, ge=0.0)
    contribution_years: int = Field(10, ge=0, le=45)
    invest_future_contributions: bool = True
    years_since_first_contribution: int = Field(0, ge=0, le=45)
    total_holding_years: Optional[int] = Field(None, ge=1, le=50)
    annual_chargeable_income: float = Field(150_000.0, ge=0.0)
    other_personal_reliefs: float = Field(0.0, ge=0.0)
    will_be_sg_resident_at_retirement: bool = False
    has_other_sg_income_at_withdrawal: bool = False
    retirement_other_taxable_income: float = Field(0.0, ge=0.0)
    expected_return_conservative: float = Field(0.055, ge=0.0, le=0.30)
    expected_return_base: float = Field(0.07, ge=0.0, le=0.30)
    expected_return_optimistic: float = Field(0.09, ge=0.0, le=0.30)
    discount_rate: float = Field(0.03, ge=0.0, le=0.20)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/evaluate")
def evaluate(req: EvaluateRequest):
    inputs = SRSInputs(**req.model_dump())
    result = evaluate_srs_strategy(inputs)
    return result.to_dict()


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")
