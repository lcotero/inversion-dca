"""
Analisis DCA (Dollar Cost Averaging)

Simula compras de USD 25 todos los lunes entre 2025-01-01 y 2026-06-02
para los 9 activos definidos en GUIA_TECNICA.txt.

Modo por defecto:
  1. Intenta descargar datos reales desde Yahoo Finance con yfinance.
  2. Si no puede obtener datos, usa datos sinteticos reproducibles.

Uso:
  python dca_analysis.py
  python dca_analysis.py --mode synthetic
  python dca_analysis.py --mode real
"""

from __future__ import annotations

import argparse
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd


ASSETS = {
    "BTC-USD": {"trend": 0.08, "volatility": 0.15, "initial_price": 42500.00},
    "VTI": {"trend": 0.12, "volatility": 0.08, "initial_price": 245.50},
    "SPY": {"trend": 0.11, "volatility": 0.09, "initial_price": 480.00},
    "RSP": {"trend": 0.10, "volatility": 0.10, "initial_price": 165.00},
    "SCHD": {"trend": 0.06, "volatility": 0.06, "initial_price": 78.50},
    "XLK": {"trend": 0.13, "volatility": 0.11, "initial_price": 180.00},
    "YPF": {"trend": 0.05, "volatility": 0.20, "initial_price": 8.50},
    "GLD": {"trend": 0.03, "volatility": 0.08, "initial_price": 185.00},
    "TLT": {"trend": -0.02, "volatility": 0.07, "initial_price": 91.00},
}

WEEKLY_INVESTMENT = 25.0
START_DATE = "2025-01-01"
END_DATE = "2026-06-02"
SCRIPT_DIR = Path(__file__).resolve().parent

RESULTS_CSV = SCRIPT_DIR / "dca_results.csv"
PURCHASES_CSV = SCRIPT_DIR / "dca_purchase_history.csv"
SUMMARY_TXT = SCRIPT_DIR / "dca_summary.txt"


@dataclass(frozen=True)
class DcaResult:
    asset: str
    data_source: str
    capital_invested: float
    num_purchases: int
    units_accumulated: float
    avg_price_paid: float
    current_price: float
    current_value: float
    absolute_gain: float
    return_percent: float
    cagr: float
    max_drawdown: float


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analisis DCA semanal")
    parser.add_argument(
        "--mode",
        choices=("auto", "real", "synthetic"),
        default="auto",
        help="auto intenta datos reales y usa sinteticos si falla.",
    )
    parser.add_argument(
        "--weekly-investment",
        type=float,
        default=WEEKLY_INVESTMENT,
        help="Monto fijo invertido cada lunes por activo.",
    )
    return parser.parse_args()


def get_mondays_in_range(start_date: str, end_date: str) -> pd.DatetimeIndex:
    dates = pd.date_range(start=start_date, end=end_date, freq="B")
    return pd.DatetimeIndex([date for date in dates if date.weekday() == 0])


def stable_seed(text: str) -> int:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def normalize_price_frame(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [col[0] if isinstance(col, tuple) else col for col in df.columns]

    price_column = "Adj Close" if "Adj Close" in df.columns else "Close"
    if price_column not in df.columns:
        return pd.DataFrame()

    prices = df[[price_column]].rename(columns={price_column: "price"}).copy()
    prices.index = pd.to_datetime(prices.index).tz_localize(None)
    prices = prices.sort_index()
    prices["price"] = pd.to_numeric(prices["price"], errors="coerce")
    prices = prices.dropna()
    prices = prices[prices["price"] > 0]
    return prices


def download_real_prices(asset: str, start_date: str, end_date: str) -> pd.DataFrame:
    try:
        import yfinance as yf
    except ImportError as exc:
        raise RuntimeError("yfinance no esta instalado") from exc

    # yfinance trata end como exclusivo, por eso se suma un dia.
    end_exclusive = (pd.to_datetime(end_date) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    df = yf.download(asset, start=start_date, end=end_exclusive, progress=False, auto_adjust=False)
    prices = normalize_price_frame(df)

    if prices.empty:
        raise RuntimeError("no se obtuvieron precios reales")

    return prices


def generate_synthetic_prices(asset: str, start_date: str, end_date: str) -> pd.DataFrame:
    params = ASSETS[asset]
    dates = pd.date_range(start=start_date, end=end_date, freq="B")
    rng = np.random.default_rng(stable_seed(asset))

    dt = 1 / 252
    drift = params["trend"]
    volatility = params["volatility"]

    prices = np.empty(len(dates))
    prices[0] = params["initial_price"]

    for idx in range(1, len(dates)):
        random_step = rng.normal(0, np.sqrt(dt))
        prices[idx] = prices[idx - 1] * np.exp(
            (drift - 0.5 * volatility**2) * dt + volatility * random_step
        )

    return pd.DataFrame({"price": prices}, index=dates)


def get_price_loader(mode: str) -> Callable[[str, str, str], tuple[pd.DataFrame, str]]:
    def load_prices(asset: str, start_date: str, end_date: str) -> tuple[pd.DataFrame, str]:
        if mode in {"auto", "real"}:
            try:
                return download_real_prices(asset, start_date, end_date), "real"
            except Exception as exc:
                if mode == "real":
                    raise
                print(f"  {asset:8s} datos reales no disponibles ({exc}); usando sinteticos")

        return generate_synthetic_prices(asset, start_date, end_date), "synthetic"

    return load_prices


def calculate_dca(
    asset: str,
    prices: pd.DataFrame,
    source: str,
    purchase_dates: pd.DatetimeIndex,
    weekly_investment: float,
) -> tuple[DcaResult, list[dict]]:
    total_invested = 0.0
    total_units = 0.0
    purchase_history: list[dict] = []
    purchases_by_date: dict[pd.Timestamp, float] = {}

    for purchase_date in purchase_dates:
        available_dates = prices.index[prices.index >= purchase_date]
        if len(available_dates) == 0:
            continue

        actual_date = available_dates[0]
        price = float(prices.loc[actual_date, "price"])
        units = weekly_investment / price

        total_invested += weekly_investment
        total_units += units
        purchases_by_date[actual_date] = purchases_by_date.get(actual_date, 0.0) + units

        purchase_history.append(
            {
                "Asset": asset,
                "Data_Source": source,
                "Scheduled_Date": purchase_date.date().isoformat(),
                "Actual_Date": actual_date.date().isoformat(),
                "Price": round(price, 6),
                "Investment": round(weekly_investment, 2),
                "Units": round(units, 10),
                "Cumulative_Units": round(total_units, 10),
                "Cumulative_Invested": round(total_invested, 2),
            }
        )

    if total_invested == 0 or total_units == 0:
        raise RuntimeError(f"{asset}: no hubo compras validas")

    current_price = float(prices.iloc[-1]["price"])
    current_value = total_units * current_price
    absolute_gain = current_value - total_invested
    return_percent = (absolute_gain / total_invested) * 100
    avg_price_paid = total_invested / total_units

    years = (pd.to_datetime(END_DATE) - pd.to_datetime(START_DATE)).days / 365.25
    cagr = (pow(current_value / total_invested, 1 / years) - 1) * 100 if years > 0 else 0.0

    running_units = 0.0
    portfolio_values = []
    for date, row in prices.iterrows():
        running_units += purchases_by_date.get(date, 0.0)
        if running_units > 0:
            portfolio_values.append(running_units * float(row["price"]))

    values = np.array(portfolio_values)
    peaks = np.maximum.accumulate(values)
    drawdowns = (values - peaks) / peaks
    max_drawdown = float(np.min(drawdowns) * 100) if len(drawdowns) else 0.0

    result = DcaResult(
        asset=asset,
        data_source=source,
        capital_invested=round(total_invested, 2),
        num_purchases=len(purchase_history),
        units_accumulated=round(total_units, 6),
        avg_price_paid=round(avg_price_paid, 4),
        current_price=round(current_price, 4),
        current_value=round(current_value, 2),
        absolute_gain=round(absolute_gain, 2),
        return_percent=round(return_percent, 2),
        cagr=round(cagr, 2),
        max_drawdown=round(max_drawdown, 2),
    )

    return result, purchase_history


def results_to_dataframe(results: list[DcaResult]) -> pd.DataFrame:
    rows = [
        {
            "Asset": result.asset,
            "Data_Source": result.data_source,
            "Capital_Invested": result.capital_invested,
            "Num_Purchases": result.num_purchases,
            "Units_Accumulated": result.units_accumulated,
            "Avg_Price_Paid": result.avg_price_paid,
            "Current_Price": result.current_price,
            "Current_Value": result.current_value,
            "Absolute_Gain": result.absolute_gain,
            "Return_Percent": result.return_percent,
            "CAGR": result.cagr,
            "Max_Drawdown": result.max_drawdown,
        }
        for result in results
    ]
    return pd.DataFrame(rows).sort_values("Return_Percent", ascending=False)


def print_report(results_df: pd.DataFrame) -> str:
    total_capital = float(results_df["Capital_Invested"].sum())
    total_value = float(results_df["Current_Value"].sum())
    total_gain = total_value - total_capital
    portfolio_return = (total_gain / total_capital) * 100 if total_capital else 0.0
    years = (pd.to_datetime(END_DATE) - pd.to_datetime(START_DATE)).days / 365.25
    portfolio_cagr = (pow(total_value / total_capital, 1 / years) - 1) * 100 if total_capital else 0.0

    display_df = results_df.copy()
    for column in [
        "Capital_Invested",
        "Units_Accumulated",
        "Avg_Price_Paid",
        "Current_Price",
        "Current_Value",
        "Absolute_Gain",
        "Return_Percent",
        "CAGR",
        "Max_Drawdown",
    ]:
        display_df[column] = display_df[column].map(lambda value: f"{value:,.2f}")

    lines = [
        "=" * 90,
        "ANALISIS DCA - USD 25 TODOS LOS LUNES",
        "=" * 90,
        f"Periodo: {START_DATE} a {END_DATE}",
        f"Activos: {', '.join(ASSETS.keys())}",
        "",
        "RANKING POR RENTABILIDAD",
        "-" * 90,
        display_df.to_string(index=False),
        "",
        "TOTALES DE CARTERA",
        "-" * 90,
        f"Capital invertido:   USD {total_capital:,.2f}",
        f"Valor actual:        USD {total_value:,.2f}",
        f"Ganancia/perdida:    USD {total_gain:,.2f}",
        f"Rentabilidad:        {portfolio_return:,.2f}%",
        f"CAGR:                {portfolio_cagr:,.2f}%",
        "=" * 90,
    ]
    report = "\n".join(lines)
    print(report)
    return report


def main() -> None:
    args = parse_args()
    purchase_dates = get_mondays_in_range(START_DATE, END_DATE)
    load_prices = get_price_loader(args.mode)

    print("=" * 90)
    print("DCA ANALYSIS")
    print("=" * 90)
    print(f"Modo: {args.mode}")
    print(f"Compras programadas: {len(purchase_dates)} lunes")
    print(f"Inversion semanal: USD {args.weekly_investment:,.2f} por activo")
    print()

    results: list[DcaResult] = []
    all_purchases: list[dict] = []

    for asset in ASSETS:
        print(f"Procesando {asset:8s} ...", end="", flush=True)
        prices, source = load_prices(asset, START_DATE, END_DATE)
        result, purchases = calculate_dca(
            asset=asset,
            prices=prices,
            source=source,
            purchase_dates=purchase_dates,
            weekly_investment=args.weekly_investment,
        )
        results.append(result)
        all_purchases.extend(purchases)
        print(f" OK ({source}, {result.num_purchases} compras)")

    results_df = results_to_dataframe(results)
    purchases_df = pd.DataFrame(all_purchases)

    results_df.to_csv(RESULTS_CSV, index=False, encoding="utf-8-sig")
    purchases_df.to_csv(PURCHASES_CSV, index=False, encoding="utf-8-sig")
    report = print_report(results_df)
    SUMMARY_TXT.write_text(report + "\n", encoding="utf-8")

    print()
    print(f"Resultados guardados en: {RESULTS_CSV}")
    print(f"Historial guardado en:   {PURCHASES_CSV}")
    print(f"Resumen guardado en:     {SUMMARY_TXT}")


if __name__ == "__main__":
    main()
