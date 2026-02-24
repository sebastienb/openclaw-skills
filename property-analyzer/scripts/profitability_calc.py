#!/usr/bin/env python3
"""Calculate rental property profitability metrics."""

import argparse
import json
import sys


def calculate(
    purchase_price: float,
    down_payment_pct: float = 20.0,
    interest_rate: float = 7.0,
    loan_term_years: int = 30,
    monthly_rent: float = 0,
    property_tax_annual: float = 0,
    insurance_annual: float = 0,
    hoa_monthly: float = 0,
    maintenance_pct: float = 5.0,  # % of rent for maintenance reserve
    vacancy_pct: float = 8.0,  # % vacancy rate
    mgmt_fee_pct: float = 0.0,  # property management fee % of rent
    closing_cost_pct: float = 3.0,
):
    """Return a dict of profitability metrics."""

    down_payment = purchase_price * (down_payment_pct / 100)
    loan_amount = purchase_price - down_payment
    closing_costs = purchase_price * (closing_cost_pct / 100)
    total_cash_needed = down_payment + closing_costs

    # Monthly mortgage (P&I)
    monthly_rate = (interest_rate / 100) / 12
    n_payments = loan_term_years * 12
    if monthly_rate > 0:
        mortgage_payment = loan_amount * (monthly_rate * (1 + monthly_rate) ** n_payments) / ((1 + monthly_rate) ** n_payments - 1)
    else:
        mortgage_payment = loan_amount / n_payments

    # Monthly expenses
    property_tax_monthly = property_tax_annual / 12
    insurance_monthly = insurance_annual / 12
    maintenance_monthly = monthly_rent * (maintenance_pct / 100)
    vacancy_cost = monthly_rent * (vacancy_pct / 100)
    mgmt_fee = monthly_rent * (mgmt_fee_pct / 100)

    total_monthly_expense = (
        mortgage_payment + property_tax_monthly + insurance_monthly +
        hoa_monthly + maintenance_monthly + vacancy_cost + mgmt_fee
    )

    # Effective rent (after vacancy)
    effective_rent = monthly_rent * (1 - vacancy_pct / 100)

    # Cash flow
    monthly_cash_flow = effective_rent - total_monthly_expense + vacancy_cost  # vacancy already in expenses
    # Actually: net = gross_rent - vacancy - all_expenses
    monthly_cash_flow = monthly_rent - total_monthly_expense
    annual_cash_flow = monthly_cash_flow * 12

    # Cap rate (NOI / purchase price)
    noi = (monthly_rent * 12) * (1 - vacancy_pct / 100) - property_tax_annual - insurance_annual - (hoa_monthly * 12) - (maintenance_monthly * 12) - (mgmt_fee * 12)
    cap_rate = (noi / purchase_price) * 100 if purchase_price > 0 else 0

    # Cash-on-cash return
    cash_on_cash = (annual_cash_flow / total_cash_needed) * 100 if total_cash_needed > 0 else 0

    # GRM (Gross Rent Multiplier)
    annual_rent = monthly_rent * 12
    grm = purchase_price / annual_rent if annual_rent > 0 else 0

    # 1% rule
    one_pct_rule = monthly_rent / purchase_price * 100 if purchase_price > 0 else 0

    # DSCR (Debt Service Coverage Ratio)
    dscr = noi / (mortgage_payment * 12) if mortgage_payment > 0 else 0

    # 50% rule estimate (operating expenses ~50% of rent)
    fifty_pct_estimate_cashflow = (monthly_rent * 0.5) - mortgage_payment

    return {
        "purchase_price": purchase_price,
        "down_payment": down_payment,
        "down_payment_pct": down_payment_pct,
        "loan_amount": loan_amount,
        "closing_costs": closing_costs,
        "total_cash_needed": total_cash_needed,
        "monthly_mortgage": round(mortgage_payment, 2),
        "monthly_expenses_breakdown": {
            "mortgage_pi": round(mortgage_payment, 2),
            "property_tax": round(property_tax_monthly, 2),
            "insurance": round(insurance_monthly, 2),
            "hoa": round(hoa_monthly, 2),
            "maintenance_reserve": round(maintenance_monthly, 2),
            "vacancy_reserve": round(vacancy_cost, 2),
            "management_fee": round(mgmt_fee, 2),
        },
        "total_monthly_expense": round(total_monthly_expense, 2),
        "monthly_rent": monthly_rent,
        "monthly_cash_flow": round(monthly_cash_flow, 2),
        "annual_cash_flow": round(annual_cash_flow, 2),
        "cap_rate_pct": round(cap_rate, 2),
        "cash_on_cash_pct": round(cash_on_cash, 2),
        "grm": round(grm, 2),
        "one_pct_rule": round(one_pct_rule, 3),
        "dscr": round(dscr, 2),
        "fifty_pct_rule_cashflow": round(fifty_pct_estimate_cashflow, 2),
        "verdict": _verdict(cap_rate, cash_on_cash, one_pct_rule, monthly_cash_flow, dscr),
    }


def _verdict(cap_rate, cash_on_cash, one_pct, monthly_cf, dscr):
    """Quick investment verdict."""
    signals = []
    red_flags = 0
    green_flags = 0

    if cap_rate >= 8:
        signals.append(f"✅ Strong cap rate ({cap_rate:.1f}%)")
        green_flags += 1
    elif cap_rate >= 5:
        signals.append(f"🟡 Moderate cap rate ({cap_rate:.1f}%)")
    else:
        signals.append(f"🔴 Weak cap rate ({cap_rate:.1f}%)")
        red_flags += 1

    if cash_on_cash >= 10:
        signals.append(f"✅ Great cash-on-cash ({cash_on_cash:.1f}%)")
        green_flags += 1
    elif cash_on_cash >= 5:
        signals.append(f"🟡 OK cash-on-cash ({cash_on_cash:.1f}%)")
    else:
        signals.append(f"🔴 Poor cash-on-cash ({cash_on_cash:.1f}%)")
        red_flags += 1

    if one_pct >= 1.0:
        signals.append(f"✅ Passes 1% rule ({one_pct:.2f}%)")
        green_flags += 1
    elif one_pct >= 0.7:
        signals.append(f"🟡 Near 1% rule ({one_pct:.2f}%)")
    else:
        signals.append(f"🔴 Fails 1% rule ({one_pct:.2f}%)")
        red_flags += 1

    if monthly_cf > 200:
        signals.append(f"✅ Positive cash flow (${monthly_cf:.0f}/mo)")
        green_flags += 1
    elif monthly_cf > 0:
        signals.append(f"🟡 Thin cash flow (${monthly_cf:.0f}/mo)")
    else:
        signals.append(f"🔴 Negative cash flow (${monthly_cf:.0f}/mo)")
        red_flags += 1

    if dscr >= 1.25:
        signals.append(f"✅ Strong DSCR ({dscr:.2f})")
        green_flags += 1
    elif dscr >= 1.0:
        signals.append(f"🟡 Thin DSCR ({dscr:.2f})")
    else:
        signals.append(f"🔴 DSCR below 1 ({dscr:.2f})")
        red_flags += 1

    if red_flags >= 3:
        overall = "⛔ PASS — Too many red flags"
    elif red_flags >= 2:
        overall = "⚠️ RISKY — Needs strong upside to justify"
    elif green_flags >= 4:
        overall = "🏆 STRONG BUY — Numbers look solid"
    elif green_flags >= 2:
        overall = "👍 WORTH CONSIDERING — Decent fundamentals"
    else:
        overall = "🤔 MARGINAL — Dig deeper before committing"

    return {"overall": overall, "signals": signals}


def main():
    parser = argparse.ArgumentParser(description="Rental property profitability calculator")
    parser.add_argument("--price", type=float, required=True, help="Purchase price")
    parser.add_argument("--rent", type=float, required=True, help="Expected monthly rent")
    parser.add_argument("--down", type=float, default=20.0, help="Down payment %% (default: 20)")
    parser.add_argument("--rate", type=float, default=7.0, help="Interest rate %% (default: 7.0)")
    parser.add_argument("--term", type=int, default=30, help="Loan term years (default: 30)")
    parser.add_argument("--tax", type=float, default=0, help="Annual property tax")
    parser.add_argument("--insurance", type=float, default=0, help="Annual insurance")
    parser.add_argument("--hoa", type=float, default=0, help="Monthly HOA fee")
    parser.add_argument("--maintenance", type=float, default=5.0, help="Maintenance reserve %% of rent (default: 5)")
    parser.add_argument("--vacancy", type=float, default=8.0, help="Vacancy rate %% (default: 8)")
    parser.add_argument("--mgmt", type=float, default=0, help="Property management fee %% of rent")
    parser.add_argument("--closing", type=float, default=3.0, help="Closing cost %% (default: 3)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    result = calculate(
        purchase_price=args.price,
        down_payment_pct=args.down,
        interest_rate=args.rate,
        loan_term_years=args.term,
        monthly_rent=args.rent,
        property_tax_annual=args.tax,
        insurance_annual=args.insurance,
        hoa_monthly=args.hoa,
        maintenance_pct=args.maintenance,
        vacancy_pct=args.vacancy,
        mgmt_fee_pct=args.mgmt,
        closing_cost_pct=args.closing,
    )

    if args.json:
        print(json.dumps(result, indent=2))
        return

    v = result["verdict"]
    b = result["monthly_expenses_breakdown"]

    print(f"""
{'='*55}
🏠 RENTAL PROPERTY ANALYSIS
{'='*55}

💰 PURCHASE
   Price:           ${result['purchase_price']:>12,.0f}
   Down Payment:    ${result['down_payment']:>12,.0f}  ({result['down_payment_pct']}%)
   Loan Amount:     ${result['loan_amount']:>12,.0f}
   Closing Costs:   ${result['closing_costs']:>12,.0f}
   Total Cash In:   ${result['total_cash_needed']:>12,.0f}

📊 MONTHLY BREAKDOWN
   Mortgage (P&I):  ${b['mortgage_pi']:>12,.2f}
   Property Tax:    ${b['property_tax']:>12,.2f}
   Insurance:       ${b['insurance']:>12,.2f}
   HOA:             ${b['hoa']:>12,.2f}
   Maintenance:     ${b['maintenance_reserve']:>12,.2f}
   Vacancy Reserve: ${b['vacancy_reserve']:>12,.2f}
   Management Fee:  ${b['management_fee']:>12,.2f}
   ─────────────────────────────────
   TOTAL EXPENSES:  ${result['total_monthly_expense']:>12,.2f}
   RENT INCOME:     ${result['monthly_rent']:>12,.2f}
   NET CASH FLOW:   ${result['monthly_cash_flow']:>12,.2f}

📈 KEY METRICS
   Cap Rate:        {result['cap_rate_pct']:>11.1f}%
   Cash-on-Cash:    {result['cash_on_cash_pct']:>11.1f}%
   GRM:             {result['grm']:>11.1f}
   1% Rule:         {result['one_pct_rule']:>11.3f}%  (target: ≥1.0%)
   DSCR:            {result['dscr']:>11.2f}   (target: ≥1.25)
   Annual CF:       ${result['annual_cash_flow']:>11,.0f}
   50% Rule Est:    ${result['fifty_pct_rule_cashflow']:>11,.0f}/mo

🎯 VERDICT: {v['overall']}
""")
    for s in v["signals"]:
        print(f"   {s}")
    print()


if __name__ == "__main__":
    main()
