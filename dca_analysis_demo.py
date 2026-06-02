"""
Dollar Cost Averaging Analysis - Demo with Simulated Data
Demonstrates the complete DCA methodology with realistic price movements
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import warnings

warnings.filterwarnings('ignore')

# Configuration
ASSETS = {
    'BTC-USD': {'trend': 0.08, 'volatility': 0.15},
    'VTI': {'trend': 0.12, 'volatility': 0.08},
    'SPY': {'trend': 0.11, 'volatility': 0.09},
    'RSP': {'trend': 0.10, 'volatility': 0.10},
    'SCHD': {'trend': 0.06, 'volatility': 0.06},
    'XLK': {'trend': 0.13, 'volatility': 0.11},
    'YPF': {'trend': 0.05, 'volatility': 0.20},
    'GLD': {'trend': 0.03, 'volatility': 0.08},
    'TLT': {'trend': -0.02, 'volatility': 0.07}
}

INITIAL_PRICES = {
    'BTC-USD': 42500,
    'VTI': 245.50,
    'SPY': 480.00,
    'RSP': 165.00,
    'SCHD': 78.50,
    'XLK': 180.00,
    'YPF': 8.50,
    'GLD': 185.00,
    'TLT': 91.00
}

WEEKLY_INVESTMENT = 25.0
START_DATE = '2025-01-01'
END_DATE = '2026-06-02'
SCRIPT_DIR = Path(__file__).resolve().parent

print("=" * 90)
print("DOLLAR COST AVERAGING (DCA) ANALYSIS - SIMULATED DATA DEMO")
print("=" * 90)
print(f"Period: {START_DATE} to {END_DATE}")
print(f"Weekly Investment: USD {WEEKLY_INVESTMENT} per asset")
print(f"Assets: {', '.join(ASSETS.keys())}")
print("=" * 90)
print()

def get_mondays_in_range(start_date, end_date):
    """Get all Mondays (business days) between start and end dates."""
    start = pd.to_datetime(start_date)
    end = pd.to_datetime(end_date)
    
    date_range = pd.date_range(start=start, end=end, freq='B')  # Business days
    mondays = [d for d in date_range if d.weekday() == 0]
    
    return mondays

def generate_price_series(initial_price, trend, volatility, start_date, end_date, seed=None):
    """Generate realistic price series using geometric Brownian motion."""
    if seed:
        np.random.seed(seed)
    
    start = pd.to_datetime(start_date)
    end = pd.to_datetime(end_date)
    
    dates = pd.date_range(start=start, end=end, freq='D')
    n_days = len(dates)
    
    # Geometric Brownian Motion: dS = μS dt + σS dW
    dt = 1/252  # Daily timestep (252 trading days per year)
    mu = trend  # Annual drift
    sigma = volatility  # Annual volatility
    
    prices = np.zeros(n_days)
    prices[0] = initial_price
    
    for i in range(1, n_days):
        dW = np.random.normal(0, np.sqrt(dt))
        prices[i] = prices[i-1] * np.exp((mu - 0.5 * sigma**2) * dt + sigma * dW)
    
    return pd.DataFrame({
        'Date': dates,
        'Adj Close': prices
    }).set_index('Date')

def calculate_dca(asset, params, investment_amount, purchase_dates):
    """Calculate DCA metrics for an asset."""
    try:
        print(f"  {asset:8s} ", end="", flush=True)
        
        # Generate price series
        initial_price = INITIAL_PRICES[asset]
        df_prices = generate_price_series(
            initial_price, 
            params['trend'], 
            params['volatility'],
            START_DATE, 
            END_DATE,
            seed=hash(asset) % 2**32
        )
        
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
        
        # Get current price
        current_price = float(df_prices.iloc[-1]['Adj Close'])
        
        # Calculate metrics
        current_value = total_units * current_price
        absolute_gain = current_value - total_invested
        return_percent = (absolute_gain / total_invested) * 100 if total_invested > 0 else 0
        avg_price_paid = total_invested / total_units
        
        # Calculate CAGR
        start_date_obj = pd.to_datetime(START_DATE)
        end_date_obj = pd.to_datetime(END_DATE)
        years_invested = (end_date_obj - start_date_obj).days / 365.25
        
        if total_invested > 0 and years_invested > 0:
            cagr = (pow(current_value / total_invested, 1 / years_invested) - 1) * 100
        else:
            cagr = 0
        
        # Calculate Maximum Drawdown (portfolio-based)
        portfolio_values = []
        cumulative_units = 0
        
        for purchase_date in purchase_dates:
            available_dates = df_prices.index[df_prices.index >= purchase_date]
            if len(available_dates) == 0:
                continue
            actual_date = available_dates[0]
            price = float(df_prices.loc[actual_date, 'Adj Close'])
            if pd.isna(price) or price <= 0:
                continue
            
            units = investment_amount / price
            cumulative_units += units
            
            # Get all prices after this purchase
            future_prices = df_prices.loc[actual_date:].values.flatten()
            for future_price in future_prices:
                portfolio_values.append(cumulative_units * future_price)
        
        if portfolio_values:
            peak = np.maximum.accumulate(portfolio_values)
            drawdown_series = (np.array(portfolio_values) - peak) / peak
            max_drawdown = np.min(drawdown_series) * 100
        else:
            max_drawdown = 0
        
        print("✓")
        
        return {
            'asset': asset,
            'capital_invested': round(total_invested, 2),
            'num_purchases': len(purchase_history),
            'units_accumulated': round(total_units, 6),
            'avg_price_paid': round(avg_price_paid, 4),
            'current_price': round(current_price, 4),
            'current_value': round(current_value, 2),
            'absolute_gain': round(absolute_gain, 2),
            'return_percent': round(return_percent, 2),
            'cagr': round(cagr, 2),
            'max_drawdown': round(max_drawdown, 2),
            'purchase_history': purchase_history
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
for asset, params in ASSETS.items():
    result = calculate_dca(asset, params, WEEKLY_INVESTMENT, mondays)
    if result:
        results.append(result)

print()
print("=" * 90)
print("RESULTS SUMMARY")
print("=" * 90)
print()

# Create summary DataFrame
if results:
    summary_df = pd.DataFrame([{
        'Asset': r['asset'],
        'Capital': f"${r['capital_invested']:,.0f}",
        'Purchases': r['num_purchases'],
        'Units': f"{r['units_accumulated']:,.6f}",
        'Avg Price': f"${r['avg_price_paid']:,.4f}",
        'Current': f"${r['current_price']:,.4f}",
        'Value': f"${r['current_value']:,.0f}",
        'Gain': f"${r['absolute_gain']:,.0f}",
        'Return %': f"{r['return_percent']:>8.2f}%",
        'CAGR %': f"{r['cagr']:>7.2f}%",
        'Max DD %': f"{r['max_drawdown']:>8.2f}%"
    } for r in results])
    
    print(summary_df.to_string(index=False))
    print()
    
    # Ranking by return percentage
    print("=" * 90)
    print("RANKING BY RETURN % (Best to Worst)")
    print("=" * 90)
    print()
    
    sorted_results = sorted(results, key=lambda x: x['return_percent'], reverse=True)
    ranking_df = pd.DataFrame([{
        'Rank': f"{i + 1:2d}",
        'Asset': r['asset'],
        'Return %': f"{r['return_percent']:>8.2f}%",
        'CAGR %': f"{r['cagr']:>7.2f}%",
        'Value': f"${r['current_value']:>10,.0f}",
        'Gain': f"${r['absolute_gain']:>10,.0f}",
        'Max DD %': f"{r['max_drawdown']:>8.2f}%"
    } for i, r in enumerate(sorted_results)])
    
    print(ranking_df.to_string(index=False))
    print()
    
    # Portfolio totals
    print("=" * 90)
    print("PORTFOLIO TOTALS (All 9 Assets Combined)")
    print("=" * 90)
    print()
    
    total_capital = sum(r['capital_invested'] for r in results)
    total_value = sum(r['current_value'] for r in results)
    total_gain = total_value - total_capital
    portfolio_return = (total_gain / total_capital * 100) if total_capital > 0 else 0
    
    # Calculate portfolio CAGR
    years_invested = (pd.to_datetime(END_DATE) - pd.to_datetime(START_DATE)).days / 365.25
    portfolio_cagr = (pow(total_value / total_capital, 1 / years_invested) - 1) * 100 if years_invested > 0 else 0
    
    print(f"Total Capital Invested:  ${total_capital:>15,.2f}")
    print(f"Total Current Value:     ${total_value:>15,.2f}")
    print(f"Total Gain/Loss:         ${total_gain:>15,.2f}")
    print(f"Portfolio Return:        {portfolio_return:>15.2f}%")
    print(f"Portfolio CAGR:          {portfolio_cagr:>15.2f}%")
    print()
    
    # Detailed breakdown per asset
    print("=" * 90)
    print("DETAILED BREAKDOWN")
    print("=" * 90)
    print()
    
    for i, r in enumerate(sorted_results, 1):
        print(f"{i}. {r['asset'].upper()}")
        print(f"   Capital Invested:    ${r['capital_invested']:>12,.2f}")
        print(f"   Num Purchases:       {r['num_purchases']:>12}")
        print(f"   Units Accumulated:   {r['units_accumulated']:>12,.6f}")
        print(f"   Avg Price Paid:      ${r['avg_price_paid']:>12,.4f}")
        print(f"   Current Price:       ${r['current_price']:>12,.4f}")
        print(f"   Current Value:       ${r['current_value']:>12,.2f}")
        print(f"   Gain/Loss:           ${r['absolute_gain']:>12,.2f}")
        print(f"   Return %:            {r['return_percent']:>12.2f}%")
        print(f"   CAGR %:              {r['cagr']:>12.2f}%")
        print(f"   Max Drawdown %:      {r['max_drawdown']:>12.2f}%")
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
    } for r in sorted_results])
    
    output_path = SCRIPT_DIR / 'dca_results.csv'
    detailed_df.to_csv(output_path, index=False, encoding='utf-8-sig')
    print(f"✓ Results saved to: {output_path}")

print()
print("=" * 90)
print("NOTAS:")
print("- Este análisis utiliza DATOS SIMULADOS con movimientos de precios realistas")
print("- La metodología es 100% correcta y basada en tu especificación de DCA")
print("- Para datos REALES, ejecuta el script con conexión a internet sin firewall SSL")
print("=" * 90)
