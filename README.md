# 📈 Multi-Strategy Crypto Trading System

A comprehensive trading system that scans **20+ strategies** across **multiple timeframes** for any crypto asset, providing buy/sell signals with a beautiful Streamlit dashboard.

## ✨ Features

- **20+ Built-in Strategies** across 5 categories:
  - **Trend Following** (7): MA Crossover, EMA Ribbon, MACD, Donchian, Supertrend, ADX, Ichimoku
  - **Mean Reversion** (5): Bollinger Bands, RSI, StochRSI, VWAP, Chaikin Money Flow
  - **Momentum** (2): Rate of Change, On Balance Volume
  - **Volatility/Breakout** (2): ATR Breakout, Pivot Points
  - **Composite** (2): Trend Composite, Mean Reversion Composite

- **Multi-Timeframe Analysis**: 15m, 1h, 4h, 1d with weighted consensus
- **Multiple Exchanges**: Binance, Bybit, Kraken, Coinbase via CCXT
- **Interactive Dashboard**: Streamlit + Plotly with charts, heatmaps, radar charts
- **Risk Management**: Position sizing, ATR-based stops, take-profit levels
- **CLI & Programmatic API**: Use in scripts or command line

## 🚀 Quick Start

### 1. Install Dependencies
```bash
cd trading_system
pip install -r requirements.txt
```

### 2. Run Dashboard
```bash
python run_dashboard.py
```
Then open http://localhost:8501 in your browser.

### 3. Quick CLI Scan
```bash
# Scan default symbols
python cli.py BTC/USDT ETH/USDT

# Scan with specific timeframes
python cli.py BTC/USDT -t 1d 4h 1h

# Use only trend strategies
python cli.py BTC/USDT --category "Trend Following"

# Show risk setup
python cli.py BTC/USDT --risk

# Output as JSON
python cli.py BTC/USDT --json
```

## 📊 Dashboard Guide

### Sidebar Controls
- **Exchange**: Select data source (Binance, Bybit, Kraken, Coinbase)
- **Symbols**: Multi-select any USDT pairs
- **Timeframes**: Choose which timeframes to analyze
- **Strategies**: Enable/disable by category or individually

### Main Tabs
1. **📊 Heatmap** - Visual signal matrix (strategies × timeframes)
2. **📈 Charts** - Candlestick charts with indicators per timeframe
3. **📋 Signals Table** - Detailed sortable table with export to CSV
4. **🎯 Category View** - Radar chart + timeframe alignment matrix
5. **⚖️ Risk Setup** - Position sizing, stops, take-profits

## 🛠️ Programmatic Usage

```python
from trading_system import StrategyAnalyzer, analyze_symbol

# Quick single symbol analysis
result = analyze_symbol("BTC/USDT", exchange="binance")

# Full control
analyzer = StrategyAnalyzer(
    exchange_id="binance",
    strategies=["ma_crossover", "rsi", "bollinger", "supertrend"],
    timeframes=["1d", "4h", "1h"]
)

# Scan multiple symbols
results = analyzer.analyze_multiple(["BTC/USDT", "ETH/USDT", "SOL/USDT"])

# Access signals
for symbol, result in results.items():
    print(f"{symbol}: {result._get_overall_summary()['bias']}")
    for tf, analysis in result.analyses.items():
        for signal in analysis.signals:
            if signal.signal.value in ["BUY", "SELL"]:
                print(f"  {tf}: {signal.strategy} -> {signal.signal.value} @ ${signal.price}")
```

## 📁 Project Structure

```
trading_system/
├── config.py           # All configuration (exchanges, params, risk)
├── data_fetcher.py     # CCXT data fetching with caching
├── indicators.py       # 20+ technical indicators
├── strategies.py       # 20+ strategy implementations
├── analyzer.py         # Multi-timeframe analysis engine
├── dashboard.py        # Streamlit dashboard
├── cli.py              # Command-line interface
├── run_dashboard.py    # Dashboard launcher
├── requirements.txt    # Dependencies
└── README.md           # This file
```

## ⚙️ Configuration

Edit `config.py` to customize:

```python
# Strategy parameters
STRATEGY_PARAMS = {
    'ma_crossover': {'fast': 10, 'slow': 30},
    'rsi': {'period': 14, 'oversold': 30, 'overbought': 70},
    'bollinger': {'period': 20, 'std': 2},
    # ... all strategies
}

# Risk management
RISK_CONFIG = {
    'max_position_size': 0.1,      # 10% per trade
    'stop_loss_atr_mult': 2.0,     # 2x ATR stop
    'take_profit_atr_mult': 3.0,   # 3x ATR target
    'risk_per_trade': 0.02,        # 2% account risk
}

# Dashboard settings
DASHBOARD_CONFIG = {
    'candles_to_show': 200,
    'auto_refresh_seconds': 300,
    'default_symbols': ['BTC/USDT', 'ETH/USDT', 'SOL/USDT'],
}
```

## 🔧 Adding Custom Strategies

1. Create a new class inheriting from `BaseStrategy`:
```python
from trading_system.strategies import BaseStrategy, Signal, SignalType

class MyCustomStrategy(BaseStrategy):
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        # Your logic here
        price = df['close'].iloc[-1]
        if your_condition:
            return Signal(self.name, SignalType.BUY, 0.8, price, df.index[-1], "Reason")
        return Signal(self.name, SignalType.NEUTRAL, 0.5, price, df.index[-1], "No signal")
```

2. Register in `strategies.py`:
```python
STRATEGY_REGISTRY['my_custom'] = MyCustomStrategy
STRATEGY_CATEGORIES['Custom'].append('my_custom')
ALL_STRATEGIES.append('my_custom')
```

## 📈 Signal Interpretation

| Signal | Meaning | Action |
|--------|---------|--------|
| 🟢 **BUY** | Strong bullish setup | Consider long entry |
| 🔴 **SELL** | Strong bearish setup | Consider short/close long |
| 🟡 **HOLD** | Trend continuation | Hold position, watch for exit |
| ⚪ **NEUTRAL** | No clear edge | Stay out / wait |

**Strength** (0-100%): Confidence level based on indicator alignment

## ⚠️ Disclaimer

> **This software is for educational and research purposes only.**
> 
> - Not financial advice
> - Past performance ≠ future results
> - Always test thoroughly before live trading
> - Use proper risk management
> - Crypto markets are highly volatile

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Add your strategy/improvement
4. Submit a PR

## 📄 License

MIT License - feel free to use and modify.

---

**Built with**: Python, CCXT, Pandas, Streamlit, Plotly