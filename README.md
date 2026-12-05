# SG SRS Planner — Calculation Engine

Present Value (PV) tax-savings & investment simulator for **Singapore Employment Pass (EP) holders without CPF** who are uncertain whether they will retire in Singapore.

## Features
- **Singapore YA 2024+ Progressive Tax Brackets** with the **S$35,700** foreigner SRS cap and **S$80,000** overall personal relief cap.
- **3 Return Scenarios:** Conservative (`5.5%`), Base (`7.0%`), and Optimistic (`9.0%`), plus `0.05%` bank cash rate when SRS balances are uninvested.
- **Resident vs. Non-Resident Exit Logic:**
  - **Staying in SG:** 10-year staggered withdrawal (50% taxable at resident progressive rates).
  - **Leaving SG (<10 years):** 5% early withdrawal penalty + 100% taxable.
  - **Leaving SG (≥10 years):** 0% penalty + 50% taxable concession, auto-checking the **S$200,000 Form IR37B(1)** threshold (`15%` concessionary vs. `24%` standard withholding).
- **Apples-to-Apples Benchmark:** Compares SRS net after-tax wealth against paying tax upfront and investing post-tax cash in a 0% capital gains tax brokerage.

## Run Unit Tests
```bash
python3 -m unittest discover -s tests -v
```
