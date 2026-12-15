"""Streamlit Dashboard for Multi-Strategy Crypto Scanner."""
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.express as px
from datetime import datetime, timedelta
import json
import time
from typing import Dict, List, Optional

from config import (
    TIMEFRAMES, SIGNAL_TYPES, DASHBOARD_CONFIG, RISK_CONFIG
)
from strategies import SignalType, STRATEGY_CATEGORIES, ALL_STRATEGIES
from data_fetcher import create_fetcher, DataFetcher
from analyzer import StrategyAnalyzer, analyze_symbol, scan_watchlist


# Page config
st.set_page_config(
    page_title=DASHBOARD_CONFIG['title'],
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .signal-buy { background-color: #00C853; color: white; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
    .signal-sell { background-color: #FF1744; color: white; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
    .signal-hold { background-color: #FFD600; color: black; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
    .signal-neutral { background-color: #64B5F6; color: white; padding: 4px 8px; border-radius: 4px; font-weight: bold; }
    .metric-card { background: #1e1e1e; padding: 16px; border-radius: 8px; border: 1px solid #333; }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
    .stTabs [data-baseweb="tab"] { height: 40px; padding: 0 16px; }
    div[data-testid="stMetricValue"] { font-size: 28px; }
</style>
""", unsafe_allow_html=True)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

@st.cache_resource
def get_fetcher(exchange_id: str) -> DataFetcher:
    """Cached fetcher instance."""
    return create_fetcher(exchange_id)


@st.cache_data(ttl=300)
def get_symbols(exchange_id: str, quote: str = 'USDT') -> List[str]:
    """Get available symbols."""
    fetcher = get_fetcher(exchange_id)
    return fetcher.get_symbols(quote)


@st.cache_data(ttl=60)
def get_ticker_stats(exchange_id: str, symbol: str) -> Dict:
    """Get 24h ticker stats."""
    fetcher = get_fetcher(exchange_id)
    return fetcher.get_24h_stats(symbol)


def format_signal_badge(signal: SignalType, strength: float) -> str:
    """Format signal as HTML badge."""
    config = SIGNAL_TYPES[signal.value]
    return f'<span class="signal-{signal.value.lower()}">{config["emoji"]} {signal.value} ({strength:.0%})</span>'


def create_candlestick_chart(df: pd.DataFrame, symbol: str, timeframe: str,
                             indicators: Dict = None) -> go.Figure:
    """Create candlestick chart with optional indicators."""
    tf_label = TIMEFRAMES.get(timeframe, timeframe)
    
    fig = make_subplots(
        rows=3, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.02,
        row_heights=[0.6, 0.2, 0.2],
        subplot_titles=(f'{symbol} - {tf_label}', 'Volume', 'RSI')
    )
    
    # Candlesticks
    fig.add_trace(go.Candlestick(
        x=df.index,
        open=df['open'],
        high=df['high'],
        low=df['low'],
        close=df['close'],
        name='Price',
        increasing_line_color='#00C853',
        decreasing_line_color='#FF1744'
    ), row=1, col=1)
    
    # Add indicators if provided
    if indicators:
        for name, data in indicators.items():
            if name in df.columns:
                color = {'ma_fast': '#FFD600', 'ma_slow': '#64B5F6',
                         'bb_upper': '#FF1744', 'bb_lower': '#00C853',
                         'bb_middle': '#FFD600', 'vwap': '#FF6D00',
                         'supertrend': '#AA00FF'}.get(name, '#FFFFFF')
                
                dash = 'dash' if 'upper' in name or 'lower' in name else 'solid'
                fig.add_trace(go.Scatter(
                    x=df.index, y=df[name],
                    name=name, line=dict(color=color, width=1, dash=dash)
                ), row=1, col=1)
    
    # Volume
    colors = ['#00C853' if c >= o else '#FF1744' for c, o in zip(df['close'], df['open'])]
    fig.add_trace(go.Bar(
        x=df.index, y=df['volume'],
        name='Volume', marker_color=colors, opacity=0.7
    ), row=2, col=1)
    
    # RSI
    if 'rsi' in df.columns:
        fig.add_trace(go.Scatter(
            x=df.index, y=df['rsi'],
            name='RSI', line_color='#FFD600'
        ), row=3, col=1)
        fig.add_hline(y=70, line_dash="dash", line_color="#FF1744", row=3, col=1)
        fig.add_hline(y=30, line_dash="dash", line_color="#00C853", row=3, col=1)
        fig.add_hline(y=50, line_dash="dot", line_color="#666", row=3, col=1)
    
    fig.update_layout(
        template='plotly_dark',
        height=700,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis_rangeslider_visible=False,
        margin=dict(l=10, r=10, t=50, b=10)
    )
    
    fig.update_yaxes(title_text="Price", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)
    fig.update_yaxes(title_text="RSI", range=[0, 100], row=3, col=1)
    
    return fig


def create_signal_heatmap(result) -> go.Figure:
    """Create signal heatmap across timeframes and strategies."""
    # Prepare data
    strategies = []
    timeframes = []
    signals = []
    
    for tf, analysis in result.analyses.items():
        tf_label = TIMEFRAMES.get(tf, tf)
        for signal in analysis.signals:
            strategies.append(signal.strategy)
            timeframes.append(tf_label)
            # Convert signal to numeric: BUY=2, HOLD=1, NEUTRAL=0, SELL=-1
            val_map = {SignalType.BUY: 2, SignalType.HOLD: 1, SignalType.NEUTRAL: 0, SignalType.SELL: -1}
            signals.append(val_map.get(signal.signal, 0))
    
    if not strategies:
        return go.Figure()
    
    df = pd.DataFrame({'Strategy': strategies, 'Timeframe': timeframes, 'Signal': signals})
    pivot = df.pivot_table(index='Strategy', columns='Timeframe', values='Signal', aggfunc='first')
    
    # Reorder timeframes
    tf_order = [TIMEFRAMES.get(tf, tf) for tf in ['1d', '4h', '1h', '15m'] if tf in result.analyses]
    pivot = pivot.reindex(columns=[c for c in tf_order if c in pivot.columns])
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot.values,
        x=pivot.columns,
        y=pivot.index,
        colorscale=[[0, '#FF1744'], [0.33, '#64B5F6'], [0.5, '#FFD600'], [0.66, '#FFD600'], [1, '#00C853']],
        zmin=-1, zmax=2,
        colorbar=dict(
            title="Signal",
            tickvals=[-1, 0, 1, 2],
            ticktext=['SELL', 'NEUTRAL', 'HOLD', 'BUY'],
            thickness=15
        ),
        hovertemplate='Strategy: %{y}<br>Timeframe: %{x}<br>Signal: %{z}<extra></extra>'
    ))
    
    fig.update_layout(
        template='plotly_dark',
        height=600,
        title='Signal Heatmap: Strategies × Timeframes',
        xaxis_title='Timeframe',
        yaxis_title='Strategy',
        margin=dict(l=10, r=10, t=50, b=10)
    )
    
    return fig


def create_category_radar(result) -> go.Figure:
    """Create radar chart of category bias per timeframe."""
    categories = list(STRATEGY_CATEGORIES.keys())
    
    fig = go.Figure()
    
    for tf, analysis in result.analyses.items():
        tf_label = TIMEFRAMES.get(tf, tf)
        values = []
        
        for cat in categories:
            strat_names = STRATEGY_CATEGORIES[cat]
            cat_signals = [s for s in analysis.signals if s.strategy in strat_names]
            
            if cat_signals:
                buy = sum(1 for s in cat_signals if s.signal == SignalType.BUY)
                sell = sum(1 for s in cat_signals if s.signal == SignalType.SELL)
                total = len(cat_signals)
                net = (buy - sell) / total if total > 0 else 0
            else:
                net = 0
            values.append(net)
        
        # Close the radar
        values.append(values[0])
        cats = categories + [categories[0]]
        
        fig.add_trace(go.Scatterpolar(
            r=values,
            theta=cats,
            fill='toself',
            name=tf_label,
            opacity=0.6
        ))
    
    fig.update_layout(
        template='plotly_dark',
        polar=dict(
            radialaxis=dict(visible=True, range=[-1, 1], tickvals=[-1, -0.5, 0, 0.5, 1])
        ),
        title='Category Bias by Timeframe',
        height=500,
        showlegend=True
    )
    
    return fig


# ============================================================
# MAIN DASHBOARD
# ============================================================

def main():
    st.title(f"📈 {DASHBOARD_CONFIG['title']}")
    
    # Sidebar
    with st.sidebar:
        st.header("⚙️ Settings")
        
        # Exchange selection
        exchange = st.selectbox(
            "Exchange",
            ['binance', 'bybit', 'kraken', 'coinbase'],
            index=0
        )
        
        # Symbol selection
        with st.spinner("Loading symbols..."):
            symbols = get_symbols(exchange)
        
        default_symbols = [s for s in DASHBOARD_CONFIG['default_symbols'] if s in symbols]
        selected_symbols = st.multiselect(
            "Symbols to Scan",
            symbols,
            default=default_symbols[:5],
            max_selections=20
        )
        
        # Timeframes
        selected_tfs = st.multiselect(
            "Timeframes",
            list(TIMEFRAMES.keys()),
            default=list(TIMEFRAMES.keys()),
            format_func=lambda x: TIMEFRAMES[x]
        )
        
        # Strategy selection
        st.subheader("Strategies")
        strategy_categories = st.multiselect(
            "Categories",
            list(STRATEGY_CATEGORIES.keys()),
            default=list(STRATEGY_CATEGORIES.keys())
        )
        
        selected_strategies = []
        for cat in strategy_categories:
            selected_strategies.extend(STRATEGY_CATEGORIES[cat])
        
        # Individual strategy toggles
        with st.expander("Individual Strategies"):
            for strat in ALL_STRATEGIES:
                if st.checkbox(strat, value=strat in selected_strategies):
                    if strat not in selected_strategies:
                        selected_strategies.append(strat)
                elif strat in selected_strategies:
                    selected_strategies.remove(strat)
        
        # Scan button
        scan_button = st.button("🔍 Scan Selected", type="primary", use_container_width=True)
        
        # Auto-refresh
        auto_refresh = st.checkbox("Auto-refresh (5 min)", value=False)
        if auto_refresh:
            time.sleep(DASHBOARD_CONFIG['auto_refresh_seconds'])
            st.rerun()
    
    # Main content
    if not selected_symbols:
        st.warning("Please select at least one symbol from the sidebar.")
        return
    
    if not selected_tfs:
        st.warning("Please select at least one timeframe.")
        return
    
    if not selected_strategies:
        st.warning("Please select at least one strategy.")
        return
    
    # Scan trigger
    if scan_button or 'last_results' not in st.session_state:
        with st.spinner(f"Scanning {len(selected_symbols)} symbols across {len(selected_tfs)} timeframes..."):
            analyzer = StrategyAnalyzer(
                exchange_id=exchange,
                strategies=selected_strategies,
                timeframes=selected_tfs
            )
            results = analyzer.analyze_multiple(selected_symbols, selected_tfs)
            st.session_state.last_results = results
            st.session_state.last_scan = datetime.now()
            st.success(f"Scan completed at {st.session_state.last_scan.strftime('%H:%M:%S')}")
    
    results = st.session_state.get('last_results', {})
    
    if not results:
        st.info("Click 'Scan Selected' to start analysis.")
        return
    
    # Show last scan time
    if 'last_scan' in st.session_state:
        st.caption(f"Last scan: {st.session_state.last_scan.strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Symbol tabs
    tabs = st.tabs([f"{sym}" for sym in selected_symbols if sym in results and results[sym]])
    
    for i, symbol in enumerate(selected_symbols):
        if symbol not in results or results[symbol] is None:
            continue
        
        result = results[symbol]
        
        with tabs[i]:
            render_symbol_analysis(result, exchange, selected_tfs)


def render_symbol_analysis(result, exchange: str, timeframes: List[str]):
    """Render detailed analysis for a single symbol."""
    
    # Header with key metrics
    overall = result._get_overall_summary()
    current_price = list(result.analyses.values())[0].current_price if result.analyses else 0
    
    # 24h stats
    stats = get_ticker_stats(exchange, result.symbol)
    
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    
    with col1:
        bias_color = {
            'BULLISH': '#00C853', 'SLIGHTLY BULLISH': '#76FF03',
            'BEARISH': '#FF1744', 'SLIGHTLY BEARISH': '#FF6D00',
            'NEUTRAL': '#FFD600'
        }.get(overall['bias'], '#64B5F6')
        
        st.markdown(f"""
        <div class="metric-card">
            <h4 style="margin:0; color:#888;">Overall Bias</h4>
            <h2 style="margin:8px 0; color:{bias_color};">{overall['bias']}</h2>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.metric("Price", f"${current_price:,.6f}")
    
    with col3:
        change_pct = stats.get('percentage', 0)
        st.metric("24h Change", f"{change_pct:+.2f}%", delta_color="normal")
    
    with col4:
        st.metric("24h High", f"${stats.get('high', 0):,.6f}")
    
    with col5:
        st.metric("24h Low", f"${stats.get('low', 0):,.6f}")
    
    with col6:
        vol = stats.get('quote_volume', 0)
        st.metric("24h Volume", f"${vol:,.0f}")
    
    st.divider()
    
    # Main tabs for this symbol
    sub_tabs = st.tabs(["📊 Heatmap", "📈 Charts", "📋 Signals Table", "🎯 Category View", "⚖️ Risk Setup"])
    
    with sub_tabs[0]:
        render_heatmap_tab(result)
    
    with sub_tabs[1]:
        render_charts_tab(result, exchange, timeframes)
    
    with sub_tabs[2]:
        render_signals_table(result)
    
    with sub_tabs[3]:
        render_category_tab(result)
    
    with sub_tabs[4]:
        render_risk_tab(result)


def render_heatmap_tab(result):
    """Render signal heatmap."""
    col1, col2 = st.columns([2, 1])
    
    with col1:
        fig = create_signal_heatmap(result)
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.subheader("Signal Counts")
        
        # Aggregate counts
        total_buy = total_sell = total_hold = total_neutral = 0
        
        for tf, analysis in result.analyses.items():
            summary = analysis._get_summary()
            total_buy += summary['buy']
            total_sell += summary['sell']
            total_hold += summary['hold']
            total_neutral += summary['neutral']
        
        total = total_buy + total_sell + total_hold + total_neutral
        
        # Progress bars
        st.markdown(f"**Total Signals: {total}**")
        st.progress(total_buy / total if total else 0, text=f"🟢 BUY: {total_buy}")
        st.progress(total_sell / total if total else 0, text=f"🔴 SELL: {total_sell}")
        st.progress(total_hold / total if total else 0, text=f"🟡 HOLD: {total_hold}")
        st.progress(total_neutral / total if total else 0, text=f"⚪ NEUTRAL: {total_neutral}")
        
        # Net bias
        net = total_buy - total_sell
        bias_emoji = "🟢" if net > 2 else "🔴" if net < -2 else "🟡"
        st.metric("Net Bias", f"{net:+d}", delta=f"{bias_emoji}")


def render_charts_tab(result, exchange: str, timeframes: List[str]):
    """Render price charts for each timeframe."""
    fetcher = get_fetcher(exchange)
    
    for tf in timeframes:
        if tf not in result.analyses:
            continue
        
        analysis = result.analyses[tf]
        tf_label = TIMEFRAMES.get(tf, tf)
        
        with st.expander(f"📈 {tf_label} Chart", expanded=(tf == '1d')):
            # Fetch fresh data for chart
            df = fetcher.fetch_ohlcv(result.symbol, tf, limit=DASHBOARD_CONFIG['candles_to_show'])
            
            if len(df) == 0:
                st.warning(f"No data for {tf_label}")
                continue
            
            # Add indicator columns from analysis signals
            indicators = {}
            for signal in analysis.signals:
                if signal.metadata:
                    for k, v in signal.metadata.items():
                        if k in ['stop', 'bb_pct']:
                            indicators[k] = v
            
            fig = create_candlestick_chart(df, result.symbol, tf, indicators)
            st.plotly_chart(fig, use_container_width=True)
            
            # Key levels
            if analysis.signals:
                st.caption("Key Levels from Strategies:")
                levels = []
                for s in analysis.signals:
                    if s.metadata and 'stop' in s.metadata:
                        levels.append(f"{s.strategy}: Stop @ ${s.metadata['stop']:,.6f}")
                if levels:
                    st.write(" | ".join(levels[:5]))


def render_signals_table(result):
    """Render detailed signals table."""
    rows = []
    
    for tf, analysis in result.analyses.items():
        tf_label = TIMEFRAMES.get(tf, tf)
        for signal in analysis.signals:
            rows.append({
                'Timeframe': tf_label,
                'Strategy': signal.strategy,
                'Signal': signal.signal.value,
                'Strength': f"{signal.strength:.0%}",
                'Price': f"${signal.price:,.6f}",
                'Reason': signal.reason,
            })
    
    if not rows:
        st.info("No signals generated.")
        return
    
    df = pd.DataFrame(rows)
    
    # Color coding
    def color_signal(val):
        if val == 'BUY':
            return 'background-color: #1B5E20; color: white'
        elif val == 'SELL':
            return 'background-color: #B71C1C; color: white'
        elif val == 'HOLD':
            return 'background-color: #F57F17; color: black'
        else:
            return 'background-color: #1565C0; color: white'
    
    styled = df.style.applymap(color_signal, subset=['Signal'])
    st.dataframe(styled, use_container_width=True, height=600)
    
    # Download button
    csv = df.to_csv(index=False)
    st.download_button(
        "📥 Download Signals CSV",
        csv,
        f"{result.symbol}_signals_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
        "text/csv"
    )


def render_category_tab(result):
    """Render category analysis."""
    col1, col2 = st.columns([1, 1])
    
    with col1:
        # Radar chart
        fig = create_category_radar(result)
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Category breakdown table
        st.subheader("Category Breakdown")
        
        cat_rows = []
        for tf, analysis in result.analyses.items():
            tf_label = TIMEFRAMES.get(tf, tf)
            for cat, strat_names in STRATEGY_CATEGORIES.items():
                cat_signals = [s for s in analysis.signals if s.strategy in strat_names]
                
                if cat_signals:
                    buy = sum(1 for s in cat_signals if s.signal == SignalType.BUY)
                    sell = sum(1 for s in cat_signals if s.signal == SignalType.SELL)
                    hold = sum(1 for s in cat_signals if s.signal == SignalType.HOLD)
                    neutral = sum(1 for s in cat_signals if s.signal == SignalType.NEUTRAL)
                    total = len(cat_signals)
                    net = buy - sell
                    
                    bias = "🟢 Bullish" if net > 0 else "🔴 Bearish" if net < 0 else "🟡 Neutral"
                    
                    cat_rows.append({
                        'Timeframe': tf_label,
                        'Category': cat,
                        'Signals': total,
                        'BUY': buy,
                        'SELL': sell,
                        'HOLD': hold,
                        'NEUTRAL': neutral,
                        'Net': net,
                        'Bias': bias
                    })
        
        if cat_rows:
            cat_df = pd.DataFrame(cat_rows)
            st.dataframe(cat_df, use_container_width=True, hide_index=True)
    
    # Timeframe alignment
    st.subheader("Timeframe Alignment")
    
    align_rows = []
    for cat in STRATEGY_CATEGORIES.keys():
        row = {'Category': cat}
        for tf in ['1d', '4h', '1h', '15m']:
            if tf in result.analyses:
                tf_label = TIMEFRAMES[tf]
                analysis = result.analyses[tf]
                strat_names = STRATEGY_CATEGORIES[cat]
                cat_signals = [s for s in analysis.signals if s.strategy in strat_names]
                
                if cat_signals:
                    buy = sum(1 for s in cat_signals if s.signal == SignalType.BUY)
                    sell = sum(1 for s in cat_signals if s.signal == SignalType.SELL)
                    net = buy - sell
                    
                    if net > 1:
                        row[tf_label] = "🟢🟢"
                    elif net > 0:
                        row[tf_label] = "🟢"
                    elif net < -1:
                        row[tf_label] = "🔴🔴"
                    elif net < 0:
                        row[tf_label] = "🔴"
                    else:
                        row[tf_label] = "🟡"
                else:
                    row[tf_label] = "—"
        
        align_rows.append(row)
    
    align_df = pd.DataFrame(align_rows)
    st.dataframe(align_df, use_container_width=True, hide_index=True)


def render_risk_tab(result):
    """Render risk management setup."""
    st.subheader("📐 Position Sizing & Risk Management")
    
    # Get current price from primary timeframe
    primary_tf = '1d' if '1d' in result.analyses else list(result.analyses.keys())[0]
    current_price = result.analyses[primary_tf].current_price
    
    # Account settings
    col1, col2, col3 = st.columns(3)
    with col1:
        account_size = st.number_input("Account Size ($)", value=10000, step=1000)
    with col2:
        risk_pct = st.slider("Risk per Trade (%)", 0.5, 5.0, RISK_CONFIG['risk_per_trade']*100, 0.5) / 100
    with col3:
        max_pos = st.slider("Max Position Size (%)", 1, 20, int(RISK_CONFIG['max_position_size']*100)) / 100
    
    # Find ATR-based stops from strategies
    atr_stops = []
    for tf, analysis in result.analyses.items():
        for signal in analysis.signals:
            if signal.metadata and 'stop' in signal.metadata:
                atr_stops.append({
                    'timeframe': TIMEFRAMES.get(tf, tf),
                    'strategy': signal.strategy,
                    'stop': signal.metadata['stop'],
                    'signal': signal.signal.value
                })
    
    if atr_stops:
        st.subheader("🛑 Dynamic Stop Levels (ATR-based)")
        
        for stop_info in atr_stops[:5]:  # Show top 5
            stop_price = stop_info['stop']
            signal_type = stop_info['signal']
            
            if signal_type == 'BUY':
                risk_per_share = current_price - stop_price
                if risk_per_share > 0:
                    position_size = (account_size * risk_pct) / risk_per_share
                    max_shares = (account_size * max_pos) / current_price
                    actual_shares = min(position_size, max_shares)
                    
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric(f"{stop_info['timeframe']} - {stop_info['strategy']}", 
                                f"${stop_price:,.6f}", delta="Stop Loss")
                    with col2:
                        st.metric("Risk/Share", f"${risk_per_share:,.6f}")
                    with col3:
                        st.metric("Position Size", f"{actual_shares:,.4f}")
                    with col4:
                        st.metric("Position Value", f"${actual_shares * current_price:,.2f}")
                    
                    # Take profit levels
                    tp1 = current_price + risk_per_share * RISK_CONFIG['take_profit_atr_mult']
                    tp2 = current_price + risk_per_share * (RISK_CONFIG['take_profit_atr_mult'] * 1.5)
                    st.caption(f"TP1: ${tp1:,.6f} ({RISK_CONFIG['take_profit_atr_mult']}R) | TP2: ${tp2:,.6f} ({RISK_CONFIG['take_profit_atr_mult']*1.5}R)")
    
    # Risk summary
    st.divider()
    st.subheader("📊 Risk Summary")
    
    risk_cols = st.columns(4)
    with risk_cols[0]:
        st.metric("Account Risk", f"${account_size * risk_pct:,.2f}")
    with risk_cols[1]:
        st.metric("Max Position", f"${account_size * max_pos:,.2f}")
    with risk_cols[2]:
        st.metric("Current Price", f"${current_price:,.6f}")
    with risk_cols[3]:
        # Consensus direction
        overall = result._get_overall_summary()
        st.metric("Trade Direction", overall['bias'])


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()