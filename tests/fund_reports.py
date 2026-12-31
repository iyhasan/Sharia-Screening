"""A small Form N-PORT and the SEC pages around it, shaped like the live ones of 2026-12-31."""
import io
import zipfile

from sharia_screener.datasources.fund_holdings import FILINGS_URL, FUND_TICKERS_URL
from sharia_screener.datasources.sec_prices import FAILS_PAGE
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

FOLDER = "https://www.sec.gov/Archives/edgar/data/36405/{}/"


def holding(name, value, pct=None, cusip="N/A", isin=None, asset="EC", issuer="CORP", payoff="Long", title=None,
            extra="", loan=""):
    asset = asset if asset.startswith("<") else f"<assetCat>{asset}</assetCat>"
    issuer = issuer if issuer.startswith("<") else f"<issuerCat>{issuer}</issuerCat>"
    ids = f'<isin value="{isin}"/>' if isin else '<other otherDesc="FAID" value="1"/>'
    return (f"<invstOrSec><name>{name}</name><lei>N/A</lei><title>{title or name}</title><cusip>{cusip}</cusip>"
            f"<identifiers>{ids}</identifiers><valUSD>{value}</valUSD><pctVal>{value if pct is None else pct}</pctVal>"
            f"<payoffProfile>{payoff}</payoffProfile>{asset}{issuer}{extra}"
            f"<securityLending>{loan or '<isLoanByFund>N</isLoanByFund>'}</securityLending></invstOrSec>")


def report(*holdings, series="S1", day="2026-09-30", net="100", cik="0000036405", borrowed="0"):
    return (f'<edgarSubmission xmlns="http://www.sec.gov/edgar/nport"><formData><genInfo><regName>Trust</regName>'
            f"<regCik>{cik}</regCik><seriesName>{'Test Fund' if series else 'N/A'}</seriesName>"
            + (f"<seriesId>{series}</seriesId>" if series else "")
            + f"<repPdEnd>2026-12-31</repPdEnd><repPdDate>{day}</repPdDate><isFinalFiling>N</isFinalFiling></genInfo>"
            f"<fundInfo><netAssets>{net}</netAssets><assetsAttrMiscSec>0</assetsAttrMiscSec>"
            f"<amtPayOneYrBanksBorr>{borrowed}</amtPayOneYrBanksBorr>"
            f"<cshNotRptdInCorD>1.5</cshNotRptdInCorD></fundInfo>"
            f"<invstOrSecs>{''.join(holdings)}</invstOrSecs></formData></edgarSubmission>").encode()


def feed(*filings):
    entries = "".join(
        f"<entry><content><filing-date>{filed}</filing-date><filing-href>{FOLDER.format(number)}{number}-index.htm"
        f"</filing-href><filing-type>{form}</filing-type></content></entry>" for form, filed, number in filings)
    return f'<feed xmlns="http://www.w3.org/2005/Atom">{entries}</feed>'.encode()


def fails(rows):
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as archive:
        archive.writestr("f.txt", "\n".join(f"{day}|{cusip}|{symbol}|10|NAME|1.00" for day, cusip, symbol in rows))
    return body.getvalue()


class FakeSec(SecXbrlSource):
    """series: {fund ticker: series id}; filings: {series or CIK: [(form, filed, number)]}; reports: {number: bytes}."""

    def __init__(self, series, filings, reports, tickers=None, fails_rows=()):
        super().__init__("test")
        self._ticker_map = tickers or {}
        self.series = series
        self.pages = {FILINGS_URL.format(id=fund): feed(*given) for fund, given in filings.items()}
        self.pages.update({FOLDER.format(number) + "primary_doc.xml": body for number, body in reports.items()})
        self.pages[FAILS_PAGE] = b'<a href="/files/cnsfails202612a.zip">'
        self.pages["https://www.sec.gov/files/cnsfails202612a.zip"] = fails(fails_rows)

    def _fetch_json(self, url):
        assert url == FUND_TICKERS_URL
        return {"fields": ["cik", "seriesId", "classId", "symbol"],
                "data": [[36405, series, "C1", ticker] for ticker, series in self.series.items()]}

    def _fetch_bytes(self, url):
        return self.pages.get(url, feed())


def one_fund(*holdings, tickers=None, fails_rows=(), **options):
    return FakeSec({"FUND": "S1"}, {"S1": [("NPORT-P", "2026-11-27", "1")]}, {"1": report(*holdings, **options)},
                   tickers, fails_rows)
