"""Multi-timeframe strategy analyzer."""
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

from data_fetcher import DataFetcher, create_fetcher
from strategies import (
    BaseStrategy, Signal, SignalType, ALL_STRATEGIES, STRATEGY_CATEGORIES,
    create_strategy, get_all_strategies, get_strategies_by_category
)
from config import TIMEFRAMES, SIGNAL_TYPES, DASHBOARD_CONFIG, RISK_CONFIG


@dataclass
class TimeframeAnalysis:
    """Analysis results for a single timeframe."""
    timeframe: str
    signals: List[Signal]
    current_price: float
    timestamp: pd.Timestamp
    
    def to_dict(self) -> Dict:
        return {
            'timeframe': timeframe,
            'timeframe_label': TIMEFRAMES.get(self.timeframe, self.timeframe),
            'current_price': round(self.current_price, 6),
            'timestamp': self.timestamp.isoformat() if isinstance(self.timestamp, pd.Timestamp) else str(self.timestamp),
            'signals': [s.to_dict() for s in self.signals],
            'summary': self._get_summary()
        }
    
    def _get_summary(self) -> Dict:
        buy = sum(1 for s in self.signals if s.signal == SignalType.BUY)
        sell = sum(1 for s in self.signals if s.signal == SignalType.SELL)
        hold = sum(1 for s in self.signals if s.signal == SignalType.HOLD)
        neutral = sum(1 for s in self.signals if s.signal == SignalType.NEUTRAL)
        
        return {
            'buy': buy,
            'sell': sell,
            'hold': hold,
            'neutral': neutral,
            'total': len(self.signals),
            'net_bias': buy - sell
        }


@dataclass
class MultiTimeframeResult:
    """Complete multi-timeframe analysis for a symbol."""
    symbol: str
    exchange: str
    analyses: Dict[str, TimeframeAnalysis]
    timestamp: pd.Timestamp
    
    def to_dict(self) -> Dict:
        return {
            'symbol': self.symbol,
            'exchange': self.exchange,
            'timestamp': self.timestamp.isoformat() if isinstance(self.timestamp, pd.Timestamp) else str(self.timestamp),
            'timeframes': {tf: a.to_dict() for tf, a in self.analyses.items()},
            'overall_summary': self._get_overall_summary()
        }
    
    def _get_overall_summary(self) -> Dict:
        """Aggregate across timeframes with weights."""
        # Weight: daily=4, 4h=3, 1h=2, 15m=1
        weights = {'1d': 4, '4h': 3, '1h': 2, '15m': 1}
        
        weighted_buy = 0
        weighted_sell = 0
        total_weight = 0
        
        for tf, analysis in self.analyses.items():
            w = weights.get(tf, 1)
            total_weight += w
            summary = analysis._get_summary()
            weighted_buy += summary['buy'] * w
            weighted_sell += summary['sell'] * w
        
        if weighted_buy > weighted_sell * 1.5:
            bias = "BULLISH"
        elif weighted_sell > weighted_buy * 1.5:
            bias = "BEARISH"
        elif weighted_buy > weighted_sell:
            bias = "SLIGHTLY BULLISH"
        elif weighted_sell > weighted_buy:
            bias = "SLIGHTLY BEARISH"
        else:
            bias = "NEUTRAL"
        
        return {
            'bias': bias,
            'weighted_buy_score': round(weighted_buy, 1),
            'weighted_sell_score': round(weighted_sell, 1),
            'total_weight': total_weight
        }


class StrategyAnalyzer:
    """Analyzes symbols across multiple timeframes and strategies."""
    
    def __init__(self, exchange_id: str = 'binance', strategies: List[str] = None,
                 timeframes: List[str] = None, max_workers: int = 4):
        self.fetcher = create_fetcher(exchange_id)
        self.exchange_id = exchange_id
        self.strategies = strategies or ALL_STRATEGIES
        self.timeframes = timeframes or list(TIMEFRAMES.keys())
        self.max_workers = max_workers
        self._strategy_instances = {}
        self._init_strategies()
    
    def _init_strategies(self):
        """Pre-create strategy instances."""
        for name in self.strategies:
            self._strategy_instances[name] = create_strategy(name)
    
    def analyze_symbol(self, symbol: str, timeframes: List[str] = None,
                       limit: int = 500) -> MultiTimeframeResult:
        """Analyze a single symbol across all timeframes."""
        if timeframes is None:
            timeframes = self.timeframes
        
        # Fetch multi-timeframe data
        print(f"Fetching data for {symbol}...")
        mtf_data = self.fetcher.fetch_multi_timeframe(symbol, timeframes, limit)
        
        analyses = {}
        for tf in timeframes:
            df = mtf_data.get(tf)
            if df is None or len(df) < 50:
                print(f"  Insufficient data for {symbol} {tf}")
                continue
            
            analyses[tf] = self._analyze_timeframe(symbol, tf, df)
        
        return MultiTimeframeResult(
            symbol=symbol,
            exchange=self.exchange_id,
            analyses=analyses,
            timestamp=pd.Timestamp.now()
        )
    
    def _analyze_timeframe(self, symbol: str, timeframe: str, df: pd.DataFrame) -> TimeframeAnalysis:
        """Run all strategies on a single timeframe."""
        signals = []
        
        for name, strategy in self._strategy_instances.items():
            try:
                signal = strategy.analyze(df.copy(), timeframe)
                signals.append(signal)
            except Exception as e:
                print(f"  Strategy {name} failed on {symbol} {timeframe}: {e}")
                # Add neutral signal for failed strategy
                signals.append(Signal(
                    strategy=name,
                    signal=SignalType.NEUTRAL,
                    strength=0.0,
                    price=df['close'].iloc[-1],
                    timestamp=df.index[-1],
                    reason=f"Error: {str(e)[:50]}"
                ))
        
        return TimeframeAnalysis(
            timeframe=timeframe,
            signals=signals,
            current_price=df['close'].iloc[-1],
            timestamp=df.index[-1]
        )
    
    def analyze_multiple(self, symbols: List[str], timeframes: List[str] = None,
                         limit: int = 500) -> Dict[str, MultiTimeframeResult]:
        """Analyze multiple symbols in parallel."""
        results = {}
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_symbol = {
                executor.submit(self.analyze_symbol, sym, timeframes, limit): sym
                for sym in symbols
            }
            
            for future in as_completed(future_to_symbol):
                symbol = future_to_symbol[future]
                try:
                    results[symbol] = future.result()
                    print(f"✓ Completed {symbol}")
                except Exception as e:
                    print(f"✗ Failed {symbol}: {e}")
                    results[symbol] = None
        
        return results
    
    def get_signals_summary(self, result: MultiTimeframeResult) -> pd.DataFrame:
        """Convert signals to summary DataFrame."""
        rows = []
        for tf, analysis in result.analyses.items():
            for signal in analysis.signals:
                rows.append({
                    'Timeframe': TIMEFRAMES.get(tf, tf),
                    'Strategy': signal.strategy,
                    'Signal': signal.signal.value,
                    'Strength': round(signal.strength, 2),
                    'Price': round(signal.price, 6),
                    'Reason': signal.reason[:80] + ('...' if len(signal.reason) > 80 else ''),
                })
        return pd.DataFrame(rows)
    
    def get_category_summary(self, result: MultiTimeframeResult) -> Dict:
        """Summarize signals by category and timeframe."""
        summary = {}
        
        for tf, analysis in result.analyses.items():
            tf_label = TIMEFRAMES.get(tf, tf)
            cat_summary = {}
            
            for cat, strat_names in STRATEGY_CATEGORIES.items():
                cat_signals = [s for s in analysis.signals if s.strategy in strat_names]
                buy = sum(1 for s in cat_signals if s.signal == SignalType.BUY)
                sell = sum(1 for s in cat_signals if s.signal == SignalType.SELL)
                hold = sum(1 for s in cat_signals if s.signal == SignalType.HOLD)
                neutral = sum(1 for s in cat_signals if s.signal == SignalType.NEUTRAL)
                
                cat_summary[cat] = {
                    'buy': buy, 'sell': sell, 'hold': hold, 'neutral': neutral,
                    'total': len(cat_signals),
                    'net': buy - sell
                }
            
            summary[tf_label] = cat_summary
        
        return summary


# Convenience functions
def analyze_symbol(symbol: str, exchange: str = 'binance',
                   strategies: List[str] = None, timeframes: List[str] = None) -> MultiTimeframeResult:
    """Quick analysis of a single symbol."""
    analyzer = StrategyAnalyzer(exchange, strategies, timeframes)
    return analyzer.analyze_symbol(symbol)


def scan_watchlist(symbols: List[str], exchange: str = 'binance',
                   strategies: List[str] = None, timeframes: List[str] = None) -> Dict:
    """Scan a watchlist of symbols."""
    analyzer = StrategyAnalyzer(exchange, strategies, timeframes)
    return analyzer.analyze_multiple(symbols)