"""
Dollar Cost Averaging Analysis - PowerShell Web Request Version
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import warnings

warnings.filterwarnings('ignore')

# Configuration
ASSETS = ['BTC-USD', 'VTI', 'SPY', 'RSP', 'SCHD', 'XLK', 'YPF', 'GLD', 'TLT']
WEEKLY_INVESTMENT = 25.0
START_DATE = '2025-01-01'
END_DATE = '2026-06-02'
SCRIPT_DIR = Path(__file__).resolve().parent

print("=" * 80)
print("DOLLAR COST AVERAGING (DCA) ANALYSIS")
print("=" * 80)
print(f"Period: {START_DATE} to {END_DATE}")
print(f"Weekly Investment: USD {WEEKLY_INVESTMENT}")
print(f"Assets: {', '.join(ASSETS)}")
print("=" * 80)
print()

def get_mondays_in_range(start_date, end_date):
    """Get all Mondays (business days) between start and end dates."""
    start = pd.to_datetime(start_date)
    end = pd.to_datetime(end_date)
    
    date_range = pd.date_range(start=start, end=end, freq='B')
    mondays = [d for d in date_range if d.weekday() == 0]
    
    return mondays

def download_csv_from_yahoo_powershell(ticker, start_date, end_date):
    """Download CSV from Yahoo Finance using PowerShell Invoke-WebRequest."""
    try:
        import subprocess
        
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        
        start_ts = int(start.timestamp())
        end_ts = int(end.timestamp())
        
        url = f"https://query1.finance.yahoo.com/v7/finance/download/{ticker}?period1={start_ts}&period2={end_ts}&interval=1d&events=history&includeAdjustedClose=true"
        
        # PowerShell command with proper escaping
        ps_cmd = f"""
[System.Net.ServicePointManager]::ServerCertificateValidationCallback = {{ return $true }}
$ErrorActionPreference = 'Stop'
try {{
    $response = Invoke-WebRequest -Uri '{url}' -UseBasicParsing -TimeoutSec 30 -ErrorAction Stop
    Write-Output $response.Content
}} catch {{
    Write-Error "Download failed: $_"
}}
"""
        
        result = subprocess.run(
            ['powershell', '-NoProfile', '-Command', ps_cmd],
            capture_output=True,
            text=True,
            timeout=40
        )
        
        if result.returncode == 0 and result.stdout and 'Error' not in result.stderr:
            from io import StringIO
            df = pd.read_csv(StringIO(result.stdout))
            return df
        
        return None
        
    except Exception as e:
        return None

def calculate_dca(asset, investment_amount, purchase_dates):
    """Calculate DCA metrics for an asset."""
    try:
        print(f"  {asset:8s} ", end="", flush=True)
        
        df = download_csv_from_yahoo_powershell(asset, START_DATE, END_DATE)
        
        if df is None or df.empty:
            print("✗ (No data)")
            return None
        
        df['Date'] = pd.to_datetime(df['Date'])
        df = df.sort_values('Date')
        df.set_index('Date', inplace=True)
        
        if 'Adj Close' not in df.columns:
            print("✗ (No Adj Close column)")
            return None
        
        df_prices = df[['Adj Close']].copy()
        
        # Initialize tracking
        total_invested = 0
        total_units = 0
        purchase_history = []
        
        for purchase_date in purchase_dates:
            available_dates = df_prices.index[df_prices.index >= purchase_date]
            
            if len(available_dates) == 0:
                continue
            
            actual_date = available_dates[0]
            price = float(df_prices.loc[actual_date, 'Adj Close'])
            
            if pd.isna(price) or price <= 0:
                continue
            
            units = investment_amount / price
            total_invested += investment_amount
            total_units += units
            
            purchase_history.append({
                'date': purchase_date.date(),
                'price': price,
                'investment': investment_amount,
                'units': units
            })
        
        if total_invested == 0 or total_units == 0:
            print("✗ (No purchases)")
            return None
        
        current_price = float(df_prices.iloc[-1]['Adj Close'])
        current_value = total_units * current_price
        absolute_gain = current_value - total_invested
        return_percent = (absolute_gain / total_invested) * 100 if total_invested > 0 else 0
        avg_price_paid = total_invested / total_units
        
        # CAGR
        start_date_obj = pd.to_datetime(START_DATE)
        end_date_obj = pd.to_datetime(END_DATE)
        years_invested = (end_date_obj - start_date_obj).days / 365.25
        
        cagr = (pow(current_value / total_invested, 1 / years_invested) - 1) * 100 if years_invested > 0 else 0
        
        # Max Drawdown
        prices_series = df_prices['Adj Close'].values
        peak = np.maximum.accumulate(prices_series)
        drawdown = (prices_series - peak) / peak
        max_drawdown = np.min(drawdown) * 100 if len(drawdown) > 0 else 0
        
        print("✓")
        
        return {
            'asset': asset,
            'capital_invested': round(total_invested, 2),
            'num_purchases': len(purchase_history),
            'units_accumulated': round(total_units, 4),
            'avg_price_paid': round(avg_price_paid, 2),
            'current_price': round(current_price, 2),
            'current_value': round(current_value, 2),
            'absolute_gain': round(absolute_gain, 2),
            'return_percent': round(return_percent, 2),
            'cagr': round(cagr, 2),
            'max_drawdown': round(max_drawdown, 2)
        }
        
    except Exception as e:
        print(f"✗ (Error: {str(e)[:30]})")
        return None

# Get all Mondays for purchases
mondays = get_mondays_in_range(START_DATE, END_DATE)
print(f"Total purchase dates (Mondays): {len(mondays)}")
print()

# Calculate DCA for each asset
results = []
print("Processing assets:")
for asset in ASSETS:
    result = calculate_dca(asset, WEEKLY_INVESTMENT, mondays)
    if result:
        results.append(result)

print()
print("=" * 80)
print("RESULTS SUMMARY")
print("=" * 80)
print()

# Create summary DataFrame
if results:
    summary_df = pd.DataFrame([{
        'Asset': r['asset'],
        'Capital': f"${r['capital_invested']:,.0f}",
        'Purchases': r['num_purchases'],
        'Units': f"{r['units_accumulated']:,.4f}",
        'Avg Price': f"${r['avg_price_paid']:,.2f}",
        'Current': f"${r['current_price']:,.2f}",
        'Value': f"${r['current_value']:,.0f}",
        'Gain': f"${r['absolute_gain']:,.0f}",
        'Return %': f"{r['return_percent']:.2f}%",
        'CAGR %': f"{r['cagr']:.2f}%",
        'Max DD %': f"{r['max_drawdown']:.2f}%"
    } for r in results])
    
    print(summary_df.to_string(index=False))
    print()
    
    # Ranking by return percentage
    print("=" * 80)
    print("RANKING BY RETURN %")
    print("=" * 80)
    print()
    
    sorted_results = sorted(results, key=lambda x: x['return_percent'], reverse=True)
    ranking_df = pd.DataFrame([{
        'Rank': i + 1,
        'Asset': r['asset'],
        'Return %': f"{r['return_percent']:.2f}%",
        'CAGR %': f"{r['cagr']:.2f}%",
        'Value': f"${r['current_value']:,.0f}",
        'Max DD %': f"{r['max_drawdown']:.2f}%"
    } for i, r in enumerate(sorted_results)])
    
    print(ranking_df.to_string(index=False))
    print()
    
    # Portfolio totals
    print("=" * 80)
    print("PORTFOLIO TOTALS")
    print("=" * 80)
    print()
    
    total_capital = sum(r['capital_invested'] for r in results)
    total_value = sum(r['current_value'] for r in results)
    total_gain = total_value - total_capital
    portfolio_return = (total_gain / total_capital * 100) if total_capital > 0 else 0
    
    print(f"Total Capital Invested:  ${total_capital:,.2f}")
    print(f"Total Current Value:     ${total_value:,.2f}")
    print(f"Total Gain/Loss:         ${total_gain:,.2f}")
    print(f"Portfolio Return:        {portfolio_return:.2f}%")
    print()
    
    # Save detailed results
    detailed_df = pd.DataFrame([{
        'Asset': r['asset'],
        'Capital_Invested': r['capital_invested'],
        'Num_Purchases': r['num_purchases'],
        'Units_Accumulated': r['units_accumulated'],
        'Avg_Price_Paid': r['avg_price_paid'],
        'Current_Price': r['current_price'],
        'Current_Value': r['current_value'],
        'Absolute_Gain': r['absolute_gain'],
        'Return_Percent': r['return_percent'],
        'CAGR': r['cagr'],
        'Max_Drawdown': r['max_drawdown']
    } for r in results])
    
    output_path = SCRIPT_DIR / 'dca_results.csv'
    detailed_df.to_csv(output_path, index=False, encoding='utf-8-sig')
    print(f"✓ Results saved to: {output_path}")
else:
    print("No data could be retrieved. Network connectivity issue.")

print()
print("=" * 80)
