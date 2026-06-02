"""
Dollar Cost Averaging Analysis
Period: 01/01/2025 to 02/06/2026
Weekly investment: USD 25 per asset
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import requests
import urllib3
import json
from pathlib import Path
import warnings

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings('ignore')

# Monkey patch requests to disable SSL verification
requests.packages.urllib3.disable_warnings()

# Configuration
ASSETS = ['BTC-USD', 'VTI', 'SPY', 'RSP', 'SCHD', 'XLK', 'YPF', 'GLD', 'TLT']
WEEKLY_INVESTMENT = 25.0
START_DATE = '2025-01-01'
END_DATE = '2026-06-02'
ANALYSIS_DATE = datetime(2026, 6, 2)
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
    
    # Create date range
    date_range = pd.date_range(start=start, end=end, freq='B')  # B = business days
    
    # Filter for Mondays
    mondays = [d for d in date_range if d.weekday() == 0]
    
    return mondays

def download_yahoo_data(ticker, start_date, end_date):
    """Download data from Yahoo Finance using requests with SSL disabled."""
    try:
        # Format dates for Yahoo Finance
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        
        start_ts = int(start.timestamp())
        end_ts = int(end.timestamp())
        
        # Yahoo Finance URL
        url = f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{ticker}?modules=financialData,quoteData"
        
        # Alternative: use a more direct approach with yfinance but with retry logic
        session = requests.Session()
        session.verify = False
        
        # Try downloading with pandas_datareader
        from pandas_datareader import data as web
        import yfinance as yf
        
        # Use yfinance with ssl disabled
        df = yf.download(ticker, start=start_date, end=end_date, progress=False, verify=False)
        
        return df
        
    except Exception as e:
        print(f"  Error downloading {ticker}: {str(e)}")
        return None

def calculate_dca(asset, investment_amount, purchase_dates):
    """Calculate DCA metrics for an asset."""
    try:
        # Download historical data
        print(f"  Downloading {asset}...", end="", flush=True)
        
        import yfinance as yf
        df = yf.download(asset, start=START_DATE, end=END_DATE, progress=False)
        
        print(" OK")
        
        if df.empty or 'Adj Close' not in df.columns:
            print(f"  Error: No data for {asset}")
            return None
        
        df_prices = df[['Adj Close']].copy()
        df_prices.index = pd.to_datetime(df_prices.index)
        
        # Initialize tracking
        total_invested = 0
        total_units = 0
        purchase_history = []
        
        for purchase_date in purchase_dates:
            # Find the closest available price for this Monday
            available_dates = df_prices.index[df_prices.index >= purchase_date]
            
            if len(available_dates) == 0:
                continue
            
            actual_date = available_dates[0]
            price = df_prices.loc[actual_date, 'Adj Close']
            
            if pd.isna(price) or price <= 0:
                continue
            
            # Calculate units purchased
            units = investment_amount / price
            
            # Update totals
            total_invested += investment_amount
            total_units += units
            
            purchase_history.append({
                'date': purchase_date.date(),
                'actual_date': actual_date.date(),
                'price': price,
                'investment': investment_amount,
                'units': units
            })
        
        if total_invested == 0 or total_units == 0:
            return None
        
        # Get current price
        current_price = df_prices.iloc[-1]
        
        # Calculate metrics
        current_value = total_units * current_price
        absolute_gain = current_value - total_invested
        return_percent = (absolute_gain / total_invested) * 100 if total_invested > 0 else 0
        
        # Average price paid
        avg_price_paid = total_invested / total_units
        
        # Calculate CAGR
        start_date_obj = pd.to_datetime(START_DATE)
        end_date_obj = pd.to_datetime(END_DATE)
        years_invested = (end_date_obj - start_date_obj).days / 365.25
        
        if total_invested > 0 and years_invested > 0:
            cagr = (pow(current_value / total_invested, 1 / years_invested) - 1) * 100
        else:
            cagr = 0
        
        # Calculate Maximum Drawdown
        prices_series = df_prices['Adj Close'].values
        cumsum = np.maximum.accumulate(prices_series)
        drawdown = (prices_series - cumsum) / cumsum
        max_drawdown = np.min(drawdown) * 100
        
        # Calculate running portfolio value for drawdown analysis
        portfolio_values = []
        cumulative_units = 0
        
        for purchase_date in purchase_dates:
            available_dates = df_prices.index[df_prices.index >= purchase_date]
            if len(available_dates) == 0:
                continue
            actual_date = available_dates[0]
            price = df_prices.loc[actual_date, 'Adj Close']
            if pd.isna(price) or price <= 0:
                continue
            
            units = WEEKLY_INVESTMENT / price
            cumulative_units += units
            
            # Get all prices after this purchase
            future_prices = df_prices.loc[actual_date:].values.flatten()
            for future_price in future_prices:
                portfolio_values.append(cumulative_units * future_price)
        
        if portfolio_values:
            peak = np.maximum.accumulate(portfolio_values)
            drawdown_series = (np.array(portfolio_values) - peak) / peak
            max_portfolio_drawdown = np.min(drawdown_series) * 100
        else:
            max_portfolio_drawdown = 0
        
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
            'max_drawdown': round(max_portfolio_drawdown, 2),
            'purchase_history': purchase_history
        }
        
    except Exception as e:
        print(f"  Error: {str(e)}")
        return None

# Get all Mondays for purchases
mondays = get_mondays_in_range(START_DATE, END_DATE)
print(f"Total purchase dates (Mondays): {len(mondays)}")
print()

# Calculate DCA for each asset
results = []
print("Processing assets...")
for asset in ASSETS:
    result = calculate_dca(asset, WEEKLY_INVESTMENT, mondays)
    if result:
        results.append(result)
    else:
        print(f"  ✗ {asset}")

print()
print("=" * 80)
print("RESULTS SUMMARY")
print("=" * 80)
print()

# Create summary DataFrame
if results:
    summary_df = pd.DataFrame([{
        'Asset': r['asset'],
        'Capital Invested': f"${r['capital_invested']:,.2f}",
        'Purchases': r['num_purchases'],
        'Units': f"{r['units_accumulated']:,.4f}",
        'Avg Price': f"${r['avg_price_paid']:,.2f}",
        'Current Price': f"${r['current_price']:,.2f}",
        'Current Value': f"${r['current_value']:,.2f}",
        'Gain/Loss': f"${r['absolute_gain']:,.2f}",
        'Return %': f"{r['return_percent']:,.2f}%",
        'CAGR %': f"{r['cagr']:,.2f}%",
        'Max Drawdown %': f"{r['max_drawdown']:,.2f}%"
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
        'Return %': f"{r['return_percent']:,.2f}%",
        'CAGR %': f"{r['cagr']:,.2f}%",
        'Current Value': f"${r['current_value']:,.2f}",
        'Max Drawdown %': f"{r['max_drawdown']:,.2f}%"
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
    
    # Save detailed results to CSV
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
    print(f"✓ Detailed results saved to: {output_path}")

print()
print("=" * 80)
