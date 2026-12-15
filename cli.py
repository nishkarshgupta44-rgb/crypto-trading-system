#!/usr/bin/env python
"""CLI for quick scanning without dashboard."""
import argparse
import sys
import json
from datetime import datetime
from tabulate import tabulate

from analyzer import StrategyAnalyzer, analyze_symbol
from config import TIMEFRAMES, SIGNAL_TYPES
from strategies import SignalType, ALL_STRATEGIES, STRATEGY_CATEGORIES


def print_signals_table(result, show_all=False):
    """Print signals in a formatted table."""
    rows = []
    
    for tf, analysis in result.analyses.items():
        tf_label = TIMEFRAMES.get(tf, tf)
        for signal in analysis.signals:
            if not show_all and signal.signal == SignalType.NEUTRAL:
                continue
            
            emoji = SIGNAL_TYPES[signal.signal.value]['emoji']
            rows.append([
                tf_label,
                signal.strategy,
                f"{emoji} {signal.signal.value}",
                f"{signal.strength:.0%}",
                f"${signal.price:,.6f}",
                signal.reason[:60]
            ])
    
    if not rows:
        print("No signals to display.")
        return
    
    headers = ["Timeframe", "Strategy", "Signal", "Strength", "Price", "Reason"]
    print(tabulate(rows, headers=headers, tablefmt="grid"))


def print_category_summary(result):
    """Print category breakdown."""
    print("\n📊 CATEGORY BREAKDOWN")
    print("=" * 80)
    
    for tf, analysis in result.analyses.items():
        tf_label = TIMEFRAMES.get(tf, tf)
        print(f"\n{tf_label}:")
        
        for cat, strat_names in STRATEGY_CATEGORIES.items():
            cat_signals = [s for s in analysis.signals if s.strategy in strat_names]
            
            if not cat_signals:
                continue
            
            buy = sum(1 for s in cat_signals if s.signal == SignalType.BUY)
            sell = sum(1 for s in cat_signals if s.signal == SignalType.SELL)
            hold = sum(1 for s in cat_signals if s.signal == SignalType.HOLD)
            neutral = sum(1 for s in cat_signals if s.signal == SignalType.NEUTRAL)
            net = buy - sell
            
            bias = "🟢 BULLISH" if net > 1 else "🟢 slightly bullish" if net > 0 else \
                   "🔴 BEARISH" if net < -1 else "🔴 slightly bearish" if net < 0 else "🟡 NEUTRAL"
            
            print(f"  {cat:20s} | BUY:{buy:2d} SELL:{sell:2d} HOLD:{hold:2d} NEU:{neutral:2d} | {bias}")


def print_overall_bias(result):
    """Print overall multi-timeframe bias."""
    overall = result._get_overall_summary()
    
    bias_emoji = {
        'BULLISH': '🟢',
        'SLIGHTLY BULLISH': '🟢',
        'BEARISH': '🔴',
        'SLIGHTLY BEARISH': '🔴',
        'NEUTRAL': '🟡'
    }.get(overall['bias'], '⚪')
    
    print(f"\n🎯 OVERALL BIAS: {bias_emoji} {overall['bias']}")
    print(f"   Weighted Buy Score:  {overall['weighted_buy_score']}")
    print(f"   Weighted Sell Score: {overall['weighted_sell_score']}")


def print_risk_setup(result):
    """Print risk management setup."""
    if not result.analyses:
        print("\n⚠️  No analysis data available for risk setup")
        return
    
    primary_tf = '1d' if '1d' in result.analyses else list(result.analyses.keys())[0]
    current_price = result.analyses[primary_tf].current_price
    
    # Find stops
    stops = []
    for tf, analysis in result.analyses.items():
        for signal in analysis.signals:
            if signal.metadata and 'stop' in signal.metadata and signal.signal == SignalType.BUY:
                stops.append((tf, signal.strategy, signal.metadata['stop']))
    
    if not stops:
        print("\n⚠️  No ATR-based stops found for risk calculation")
        return
    
    print(f"\n💰 RISK SETUP (Price: ${current_price:,.6f})")
    print("=" * 80)
    
    account_size = 10000
    risk_pct = 0.02
    max_pos = 0.1
    
    for tf, strat, stop in stops[:3]:
        risk_per_share = current_price - stop
        if risk_per_share <= 0:
            continue
        
        position_size = (account_size * risk_pct) / risk_per_share
        max_shares = (account_size * max_pos) / current_price
        actual_shares = min(position_size, max_shares)
        pos_value = actual_shares * current_price
        
        tp1 = current_price + risk_per_share * 3
        tp2 = current_price + risk_per_share * 4.5
        
        print(f"\n  {TIMEFRAMES.get(tf, tf)} - {strat}:")
        print(f"    Stop Loss:     ${stop:,.6f} ({risk_per_share/current_price*100:.2f}% risk)")
        print(f"    Position:      {actual_shares:,.4f} units (${pos_value:,.2f})")
        print(f"    TP1 (3R):      ${tp1:,.6f}")
        print(f"    TP2 (4.5R):    ${tp2:,.6f}")


def main():
    parser = argparse.ArgumentParser(description="Multi-Strategy Crypto Scanner CLI")
    parser.add_argument("symbols", nargs="+", help="Symbols to scan (e.g., BTC/USDT ETH/USDT)")
    parser.add_argument("-e", "--exchange", default="binance", 
                       choices=['binance', 'bybit', 'kraken', 'coinbase'],
                       help="Exchange to use")
    parser.add_argument("-t", "--timeframes", nargs="+", 
                       default=list(TIMEFRAMES.keys()),
                       choices=list(TIMEFRAMES.keys()),
                       help="Timeframes to analyze")
    parser.add_argument("-s", "--strategies", nargs="+",
                       default=ALL_STRATEGIES,
                       choices=ALL_STRATEGIES,
                       help="Strategies to run")
    parser.add_argument("--category", choices=list(STRATEGY_CATEGORIES.keys()),
                       help="Run only strategies from a category")
    parser.add_argument("--all", action="store_true", help="Show all signals including NEUTRAL")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    parser.add_argument("--risk", action="store_true", help="Show risk management setup")
    
    args = parser.parse_args()
    
    # Handle category filter
    if args.category:
        args.strategies = STRATEGY_CATEGORIES[args.category]
    
    print(f"🔍 Scanning {len(args.symbols)} symbol(s) on {args.exchange}...")
    print(f"   Timeframes: {', '.join(TIMEFRAMES[tf] for tf in args.timeframes)}")
    print(f"   Strategies: {len(args.strategies)} selected")
    print()
    
    analyzer = StrategyAnalyzer(
        exchange_id=args.exchange,
        strategies=args.strategies,
        timeframes=args.timeframes
    )
    
    results = analyzer.analyze_multiple(args.symbols, args.timeframes)
    
    for symbol, result in results.items():
        if result is None:
            print(f"\n❌ Failed to analyze {symbol}")
            continue
        
        print(f"\n{'='*80}")
        print(f"📈 {symbol} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*80}")
        
        if args.json:
            print(json.dumps(result.to_dict(), indent=2))
        else:
            print_signals_table(result, show_all=args.all)
            print_category_summary(result)
            print_overall_bias(result)
            
            if args.risk:
                print_risk_setup(result)


if __name__ == "__main__":
    main()