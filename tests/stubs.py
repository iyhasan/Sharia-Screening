"""Shared by the stub providers in these tests."""


class StatementDatedCap:
    """Takes the stub's market_cap as the figure at its balance-sheet date (the owner default)."""

    def market_cap_for(self, ticker, method, financials, today):
        if method != "statement_date":
            return {"method": method, "value": None, "unknown_reason": "the stub has no price history"}
        return {"method": method, "value": financials.market_cap, "date": financials.balance_sheet_date,
                "source": "test stub", "unknown_reason": None}
