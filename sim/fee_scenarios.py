#!/usr/bin/env python3
"""Deterministic fee-scenario math for illustrations.

No market data, execution, or trading logic. daily_fee_rate is a decimal
(0.007 means 0.7% per day). simple_fee_estimate uses linear accrual;
compounded_fee_estimate uses daily reinvestment regardless of reinvest_fees.
"""
from __future__ import annotations


def fee_scenario(capital_usd, daily_fee_rate, days, reinvest_fees) -> dict:
    capital_usd = float(capital_usd)
    daily_fee_rate = float(daily_fee_rate)
    days = float(days)
    if capital_usd < 0:
        raise ValueError('capital_usd must be non-negative')
    if daily_fee_rate < 0:
        raise ValueError('daily_fee_rate must be non-negative')
    if days < 0:
        raise ValueError('days must be non-negative')

    starting_capital_usd = round(capital_usd, 2)
    daily_fee_estimate_usd = round(capital_usd * daily_fee_rate, 2)
    simple_fee_estimate_usd = round(capital_usd * daily_fee_rate * days, 2)
    compounded_ending = capital_usd * ((1.0 + daily_fee_rate) ** days)
    compounded_fee_estimate_usd = round(compounded_ending - capital_usd, 2)
    if reinvest_fees:
        ending_capital_usd = round(compounded_ending, 2)
    else:
        ending_capital_usd = round(capital_usd + capital_usd * daily_fee_rate * days, 2)

    return {
        'starting_capital_usd': starting_capital_usd,
        'daily_fee_estimate_usd': daily_fee_estimate_usd,
        'simple_fee_estimate_usd': simple_fee_estimate_usd,
        'ending_capital_usd': ending_capital_usd,
        'compounded_fee_estimate_usd': compounded_fee_estimate_usd,
    }
