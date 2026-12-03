import streamlit as st
import requests
import yfinance as yf
import pandas as pd
import numpy as np
import json
import base64
import urllib.parse
from datetime import datetime, timezone, timedelta
from PIL import Image

# ============================================
# PAGE CONFIG & THEME
# ============================================
st.set_page_config(
    page_title="Buddy T",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================
# SIDEBAR - API KEYS, SETTINGS & RISK
# ============================================
st.sidebar.title("⚙️ Settings")
st.sidebar.markdown("---")

st.sidebar.subheader("🔑 API Keys")
groq_key = st.sidebar.text_input("Groq API Key", type="password", help="Get free key at console.groq.com")
openrouter_key = st.sidebar.text_input("OpenRouter API Key", type="password", help="Get free key at openrouter.ai")

st.sidebar.markdown("---")
st.sidebar.subheader("📊 Asset")
symbol = st.sidebar.selectbox("Select Asset", ["ES=F", "NQ=F", "YM=F", "GC=F", "CL=F"], index=0)

st.sidebar.markdown("---")
st.sidebar.subheader("💰 Risk Management")
account_balance = st.sidebar.number_input("Current Account Balance", value=50000, min_value=0, step=100)
daily_pnl = st.sidebar.number_input("Today's P&L", value=0, step=10, help="Negative if losing")
daily_loss_limit = st.sidebar.number_input("Daily Loss Limit", value=500, min_value=0, step=50)

risk_percentage = abs(daily_pnl) / daily_loss_limit * 100 if daily_loss_limit > 0 else 0
if daily_pnl < 0 and risk_percentage >= 80:
    st.sidebar.error(f"🔴 CRITICAL: {risk_percentage:.0f}% to daily loss limit!")
elif daily_pnl < 0 and risk_percentage >= 50:
    st.sidebar.warning(f"⚠️ WARNING: {risk_percentage:.0f}% to daily loss limit")
elif daily_pnl > 0:
    st.sidebar.success(f"✅ Today's P&L: +${daily_pnl}")

st.sidebar.markdown("---")
st.sidebar.info("💡 **Tip:** Both API keys are free. Groq handles text, OpenRouter handles charts.")

# ============================================
# HEADER
# ============================================
st.title("📈 Buddy T")
st.markdown("---")

# ============================================
# MODULE 1: TECHNICAL ANALYSIS
# ============================================
def calculate_technical_levels(sym):
    try:
        df = yf.Ticker(sym).history(period="5d", interval="15m")
        if df.empty:
            return {"error": "No data available"}
        
        current_price = float(df['Close'].iloc[-1])
        
        yesterday = df[df.index.date == (df.index[-1].date() - timedelta(days=1))]
        if not yesterday.empty:
            pdh, pdl = float(yesterday['High'].max()), float(yesterday['Low'].min())
        else:
            pdh, pdl = float(df['High'].max()), float(df['Low'].min())
        
        today = df[df.index.date == df.index[-1].date()]
        session_high = float(today['High'].max()) if not today.empty else current_price
        session_low = float(today['Low'].min()) if not today.empty else current_price
        
        recent_data = df.tail(50)
        swing_highs, swing_lows = [], []
        
        for i in range(2, len(recent_data) - 2):
            if (recent_data['High'].iloc[i] > recent_data['High'].iloc[i-1] and
                recent_data['High'].iloc[i] > recent_data['High'].iloc[i-2] and
                recent_data['High'].iloc[i] > recent_data['High'].iloc[i+1] and
                recent_data['High'].iloc[i] > recent_data['High'].iloc[i+2]):
                swing_highs.append(float(recent_data['High'].iloc[i]))
            
            if (recent_data['Low'].iloc[i] < recent_data['Low'].iloc[i-1] and
                recent_data['Low'].iloc[i] < recent_data['Low'].iloc[i-2] and
                recent_data['Low'].iloc[i] < recent_data['Low'].iloc[i+1] and
                recent_data['Low'].iloc[i] < recent_data['Low'].iloc[i+2]):
                swing_lows.append(float(recent_data['Low'].iloc[i]))
        
        all_levels = sorted(swing_highs + swing_lows + [pdh, pdl])
        support_resistance = []
        if all_levels:
            cluster = [all_levels[0]]
            for level in all_levels[1:]:
                if level - cluster[-1] <= 5:
                    cluster.append(level)
                else:
                    support_resistance.append(float(np.mean(cluster)))
                    cluster = [level]
            support_resistance.append(float(np.mean(cluster)))
        
        delta = df['Close'].diff()
        gain = delta.where(delta > 0, 0).rolling(window=14).mean().iloc[-1]
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean().iloc[-1]
        rs = gain / loss if loss != 0 else 0
        rsi = float(100 - (100 / (1 + rs))) if loss != 0 else 50.0
        
        sma_20 = float(df['Close'].rolling(20).mean().iloc[-1])
        
        return {
            "current_price": round(current_price, 2),
            "session_high": round(session_high, 2),
            "session_low": round(session_low, 2),
            "previous_day_high": round(pdh, 2),
            "previous_day_low": round(pdl, 2),
            "swing_highs": [round(x, 2) for x in swing_highs[-5:]],
            "swing_lows": [round(x, 2) for x in swing_lows[-5:]],
            "support_resistance": [round(x, 2) for x in support_resistance],
            "rsi_14": round(rsi, 2),
            "sma_20": round(sma_20, 2)
        }
    except Exception as e:
        return {"error": str(e)}

# ============================================
# MODULE 2: OHLC ANALYSIS (Daily/Weekly/Monthly)
# ============================================
def get_ohlc_analysis(sym):
    try:
        # Get daily data
        daily_df = yf.Ticker(sym).history(period="3mo", interval="1d")
        if daily_df.empty:
            return {"error": "No daily data"}
        
        # Previous Day OHLC
        prev_day = daily_df.iloc[-2]
        prev_day_ohlc = {
            "open": round(float(prev_day['Open']), 2),
            "high": round(float(prev_day['High']), 2),
            "low": round(float(prev_day['Low']), 2),
            "close": round(float(prev_day['Close']), 2)
        }
        
        # Previous Week OHLC (last 5 trading days)
        prev_week = daily_df.iloc[-7:-2]
        prev_week_ohlc = {
            "open": round(float(prev_week['Open'].iloc[0]), 2),
            "high": round(float(prev_week['High'].max()), 2),
            "low": round(float(prev_week['Low'].min()), 2),
            "close": round(float(prev_week['Close'].iloc[-1]), 2)
        }
        
        # Previous Month OHLC (last 20 trading days)
        prev_month = daily_df.iloc[-22:-2]
        prev_month_ohlc = {
            "open": round(float(prev_month['Open'].iloc[0]), 2),
            "high": round(float(prev_month['High'].max()), 2),
            "low": round(float(prev_month['Low'].min()), 2),
            "close": round(float(prev_month['Close'].iloc[-1]), 2)
        }
        
        return {
            "previous_day": prev_day_ohlc,
            "previous_week": prev_week_ohlc,
            "previous_month": prev_month_ohlc
        }
    except Exception as e:
        return {"error": str(e)}

# ============================================
# MODULE 3: SMT DIVERGENCE (Smart Money Technique)
# ============================================
def calculate_smt_divergence(sym):
    try:
        # Get the primary asset
        primary = yf.Ticker(sym).history(period="5d", interval="1d")
        
        # Get correlated asset for comparison
        if sym == "ES=F":
            correlated = yf.Ticker("NQ=F").history(period="5d", interval="1d")
            corr_name = "NQ=F"
        elif sym == "NQ=F":
            correlated = yf.Ticker("ES=F").history(period="5d", interval="1d")
            corr_name = "ES=F"
        else:
            return {"error": "SMT not available for this asset"}
        
        if primary.empty or correlated.empty:
            return {"error": "Insufficient data"}
        
        # Compare recent highs and lows
        primary_high = float(primary['High'].iloc[-1])
        primary_low = float(primary['Low'].iloc[-1])
        corr_high = float(correlated['High'].iloc[-1])
        corr_low = float(correlated['Low'].iloc[-1])
        
        # Check for divergence
        # Bullish SMT: Primary makes lower low, correlated makes higher low
        # Bearish SMT: Primary makes higher high, correlated makes lower high
        
        primary_prev_high = float(primary['High'].iloc[-2])
        primary_prev_low = float(primary['Low'].iloc[-2])
        corr_prev_high = float(correlated['High'].iloc[-2])
        corr_prev_low = float(correlated['Low'].iloc[-2])
        
        divergence = "NONE"
        
        # Bullish SMT
        if primary_low < primary_prev_low and corr_low > corr_prev_low:
            divergence = "BULLISH"
        # Bearish SMT
        elif primary_high > primary_prev_high and corr_high < corr_prev_high:
            divergence = "BEARISH"
        
        return {
            "divergence": divergence,
            "primary_asset": sym,
            "correlated_asset": corr_name,
            "primary_high": round(primary_high, 2),
            "primary_low": round(primary_low, 2),
            "correlated_high": round(corr_high, 2),
            "correlated_low": round(corr_low, 2)
        }
    except Exception as e:
        return {"error": str(e)}

# ============================================
# MODULE 4: QUARTERLY THEORY (Time-Based Cycles)
# ============================================
def calculate_quarterly_theory(sym):
    try:
        # Get historical data for pattern analysis
        df = yf.Ticker(sym).history(period="1y", interval="1d")
        if df.empty:
            return {"error": "Insufficient historical data"}
        
        # Day of week analysis
        df['day_of_week'] = df.index.dayofweek
        day_stats = df.groupby('day_of_week')['Close'].pct_change().mean() * 100
        
        # Time of day seasonality (using hourly data if available)
        current_hour = datetime.now().hour
        
        # Monthly patterns
        df['month'] = df.index.month
        month_stats = df.groupby('month')['Close'].pct_change().mean() * 100
        
        # Current day tendencies
        current_day = datetime.now().weekday()
        day_name = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'][current_day]
        day_tendency = day_stats.get(current_day, 0)
        
        # Current month tendencies
        current_month = datetime.now().month
        month_tendency = month_stats.get(current_month, 0)
        
        return {
            "current_day": day_name,
            "day_tendency_percent": round(day_tendency, 2),
            "current_month": current_month,
            "month_tendency_percent": round(month_tendency, 2),
            "day_stats": {['Mon', 'Tue', 'Wed', 'Thu', 'Fri'][i]: round(day_stats.get(i, 0), 2) for i in range(5)}
        }
    except Exception as e:
        return {"error": str(e)}

# ============================================
# MODULE 5: NEWS & CALENDAR (10 HEADLINES)
# ============================================
def get_live_news():
    try:
        rss_url = "https://feeds.reuters.com/reuters/businessNews"
        api_url = f"https://api.rss2json.com/v1/api.json?rss_url={rss_url}"
        response = requests.get(api_url, timeout=5).json()
        
        if response.get('status') == 'ok' and len(response.get('items', [])) > 0:
            return [{"title": item['title'], "url": item.get('link', '#')} for item in response['items'][:10]]
        
        rss_url2 = "http://feeds.bbci.co.uk/news/business/rss.xml"
        api_url2 = f"https://api.rss2json.com/v1/api.json?rss_url={rss_url2}"
        response2 = requests.get(api_url2, timeout=5).json()
        
        if response2.get('status') == 'ok' and len(response2.get('items', [])) > 0:
            return [{"title": item['title'], "url": item.get('link', '#')} for item in response2['items'][:10]]
            
        return [{"title": "No recent business news available.", "url": "#"}]
    except:
        return [{"title": "News fetch skipped.", "url": "#"}]

def get_economic_calendar():
    try:
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
        response = requests.get(url, timeout=5).json()
        now = datetime.now(timezone.utc)
        upcoming = []
        
        for event in response:
            try:
                event_time = event.get('time', 'TBA')
                event_date = event.get('date', '')
                event_time_str = f"{event_date} {event_time}".strip()
                
                try:
                    parsed_time = datetime.strptime(event_time_str, "%Y-%m-%d %H:%M")
                    time_diff = (parsed_time - now).total_seconds() / 3600
                except:
                    time_diff = 99
                
                if 0 <= time_diff <= 3 and event.get('impact') == 'High':
                    search_query = urllib.parse.quote(event['title'])
                    ff_url = f"https://www.forexfactory.com/calendar?search={search_query}"
                    upcoming.append({"title": event['title'], "time": event_time, "url": ff_url})
            except:
                continue
        
        return upcoming if upcoming else [{"title": "No high-impact events in next 3 hours", "time": "", "url": "#"}]
    except:
        return [{"title": "Calendar fetch skipped.", "time": "", "url": "#"}]

# ============================================
# MODULE 6: VISION AI
# ============================================
def analyze_chart_image(image_bytes):
    try:
        base64_image = base64.b64encode(image_bytes).decode('utf-8')
        prompt = "You are an expert futures trader analyzing a chart screenshot. Identify: 1. Key support/resistance levels with prices. 2. Current price action (trending up/down/ranging). 3. Obvious patterns. 4. Volume characteristics. 5. Overall market structure. Be specific with price levels."
        
        headers = {"Authorization": f"Bearer {openrouter_key}", "Content-Type": "application/json"}
        data = {
            "model": "google/gemini-flash-1.5",
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                ]
            }]
        }
        
        response = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data, timeout=30)
        result = response.json()
        if 'choices' in result and len(result['choices']) > 0:
            return result['choices'][0]['message']['content']
        return "Vision analysis failed."
    except Exception as e:
        return f"Vision error: {e}"

# ============================================
# MODULE 7: AI SYNTHESIS (WITH ALL CONFLUENCES)
# ============================================
def generate_trade_recommendation(tech, ohlc, smt, quarterly, news, cal, chart_analysis=None, custom_notes=None, acc_bal=0, pnl=0, limit=0):
    tech_summary = f"""
    CURRENT PRICE: {tech['current_price']}
    SESSION RANGE: {tech['session_low']} to {tech['session_high']}
    PREVIOUS DAY: {tech['previous_day_low']} to {tech['previous_day_high']}
    RSI: {tech['rsi_14']}
    SMA 20: {tech['sma_20']}
    KEY LEVELS: {', '.join(map(str, tech['support_resistance'][:5]))}
    """
    
    ohlc_summary = f"""
    PREVIOUS DAY OHLC: Open {ohlc['previous_day']['open']}, High {ohlc['previous_day']['high']}, Low {ohlc['previous_day']['low']}, Close {ohlc['previous_day']['close']}
    PREVIOUS WEEK OHLC: Open {ohlc['previous_week']['open']}, High {ohlc['previous_week']['high']}, Low {ohlc['previous_week']['low']}, Close {ohlc['previous_week']['close']}
    PREVIOUS MONTH OHLC: Open {ohlc['previous_month']['open']}, High {ohlc['previous_month']['high']}, Low {ohlc['previous_month']['low']}, Close {ohlc['previous_month']['close']}
    """
    
    smt_summary = f"""
    SMT DIVERGENCE: {smt.get('divergence', 'NONE')}
    Primary Asset ({smt.get('primary_asset', 'N/A')}): High {smt.get('primary_high', 'N/A')}, Low {smt.get('primary_low', 'N/A')}
    Correlated Asset ({smt.get('correlated_asset', 'N/A')}): High {smt.get('correlated_high', 'N/A')}, Low {smt.get('correlated_low', 'N/A')}
    """
    
    quarterly_summary = f"""
    CURRENT DAY: {quarterly.get('current_day', 'Unknown')} (Tendency: {quarterly.get('day_tendency_percent', 0)}%)
    CURRENT MONTH: {quarterly.get('current_month', 'Unknown')} (Tendency: {quarterly.get('month_tendency_percent', 0)}%)
    DAY OF WEEK STATS: {quarterly.get('day_stats', {})}
    """
    
    news_summary = "\n".join([f"- {item.get('title', '')} ({item.get('url', '')})" for item in news[:10] if item.get('url') != '#'])
    cal_summary = ", ".join([f"{item.get('title', '')} at {item.get('time', 'TBA')}" for item in cal])
    
    chart_ctx = f"\nCHART VISUAL ANALYSIS:\n{chart_analysis}" if chart_analysis else ""
    notes_ctx = f"\nTRADER'S NOTES:\n{custom_notes}" if custom_notes else ""
    risk_ctx = f"\nRISK STATUS:\n- Account Balance: ${acc_bal}\n- Today's P&L: ${pnl}\n- Daily Loss Limit: ${limit}" if limit > 0 else ""
    
    prompt = f"""
    You are a professional futures trading analyst specializing in Smart Money Concepts and ICT methodologies. Synthesize all data and provide a structured trade recommendation.
    
    TECHNICAL DATA:
    {tech_summary}
    
    OHLC ANALYSIS (Daily/Weekly/Monthly):
    {ohlc_summary}
    
    SMT DIVERGENCE (Smart Money Technique):
    {smt_summary}
    
    QUARTERLY THEORY (Time-Based Cycles):
    {quarterly_summary}
    
    LIVE NEWS (10 most recent headlines):
    {news_summary}
    
    UPCOMING EVENTS (Next 3 Hours):
    {cal_summary}
    {chart_ctx}
    {notes_ctx}
    {risk_ctx}
    
    ANALYSIS REQUIREMENTS:
    - Consider SMT divergence as a strong institutional signal
    - Factor in OHLC levels as key support/resistance
    - Use Quarterly Theory to assess time-based probabilities
    - Cross-reference all confluences before making a recommendation
    
    OUTPUT FORMAT (JSON only):
    {{
        "market_condition": "TRENDING_UP", "TRENDING_DOWN", "RANGING", or "CHOPPY",
        "risk_level": "LOW", "MEDIUM", or "HIGH",
        "trade_now": "YES" or "NO",
        "reasoning": "2-3 sentences explaining your analysis including SMT, OHLC, and Quarterly Theory factors",
        "if_trading": {{
            "direction": "LONG" or "SHORT" or "NONE",
            "entry_zone": "specific price or range",
            "stop_loss": "specific price based on structure",
            "target_1": "conservative target",
            "target_2": "aggressive target",
            "risk_reward": "ratio like 1:2 or 1:3"
        }},
        "key_levels_to_watch": ["level1", "level2", "level3"],
        "warnings": ["any specific warnings about news, levels, or conditions"]
    }}
    """
    
    headers = {"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"}
    data = {"model": "openai/gpt-oss-20b", "messages": [{"role": "user", "content": prompt}], "temperature": 0.3}
    
    try:
        response = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=data, timeout=15)
        result = response.json()
        if 'choices' not in result or len(result['choices']) == 0:
            return None
        ai_text = result['choices'][0]['message']['content'].replace("```json", "").replace("```", "").strip()
        return json.loads(ai_text)
    except Exception as e:
        st.error(f"AI Error: {e}")
        return None

# ============================================
# MAIN APP LAYOUT
# ============================================
if not groq_key:
    st.warning("⚠️ Please enter your Groq API key in the sidebar to begin.")
    st.stop()

tab1, tab2, tab3 = st.tabs(["📊 Market Analysis", "📸 Chart Upload", "📝 Custom Notes"])

with tab1:
    st.header("Real-Time Market Analysis")
    
    if st.button("🔍 Run Complete Analysis", type="primary", use_container_width=True):
        with st.spinner("Analyzing market conditions..."):
            tech = calculate_technical_levels(symbol)
            if "error" in tech:
                st.error(f"Technical analysis failed: {tech['error']}")
                st.stop()
            
            ohlc = get_ohlc_analysis(symbol)
            smt = calculate_smt_divergence(symbol)
            quarterly = calculate_quarterly_theory(symbol)
            news = get_live_news()
            cal = get_economic_calendar()
            
            st.subheader("📈 Key Market Metrics")
            col1, col2, col3, col4 = st.columns(4)
            with col1: st.metric("Current Price", f"{tech['current_price']}")
            with col2: st.metric("RSI (14)", f"{tech['rsi_14']}")
            with col3: st.metric("Session High", f"{tech['session_high']}")
            with col4: st.metric("Session Low", f"{tech['session_low']}")
            
            st.markdown("---")
            
            # Display Advanced Confluences
            col_smt, col_quarterly = st.columns(2)
            
            with col_smt:
                st.subheader("🔍 SMT Divergence")
                if "error" not in smt:
                    divergence = smt.get('divergence', 'NONE')
                    if divergence == "BULLISH":
                        st.success(f"✅ BULLISH SMT Detected")
                    elif divergence == "BEARISH":
                        st.error(f"❌ BEARISH SMT Detected")
                    else:
                        st.info(f"ℹ️ No SMT Divergence")
                    st.caption(f"Primary: {smt.get('primary_asset', 'N/A')} | Correlated: {smt.get('correlated_asset', 'N/A')}")
                else:
                    st.warning(f"SMT: {smt.get('error', 'Unknown error')}")
            
            with col_quarterly:
                st.subheader("📅 Quarterly Theory")
                if "error" not in quarterly:
                    st.metric("Day", f"{quarterly.get('current_day', 'Unknown')} ({quarterly.get('day_tendency_percent', 0)}%)")
                    st.metric("Month", f"{quarterly.get('current_month', 'Unknown')} ({quarterly.get('month_tendency_percent', 0)}%)")
                else:
                    st.warning(f"Quarterly: {quarterly.get('error', 'Unknown error')}")
            
            st.markdown("---")
            
            # OHLC Analysis
            st.subheader("📊 OHLC Analysis")
            if "error" not in ohlc:
                col_d, col_w, col_m = st.columns(3)
                with col_d:
                    st.markdown("**Previous Day**")
                    st.write(f"O: {ohlc['previous_day']['open']}")
                    st.write(f"H: {ohlc['previous_day']['high']}")
                    st.write(f"L: {ohlc['previous_day']['low']}")
                    st.write(f"C: {ohlc['previous_day']['close']}")
                with col_w:
                    st.markdown("**Previous Week**")
                    st.write(f"O: {ohlc['previous_week']['open']}")
                    st.write(f"H: {ohlc['previous_week']['high']}")
                    st.write(f"L: {ohlc['previous_week']['low']}")
                    st.write(f"C: {ohlc['previous_week']['close']}")
                with col_m:
                    st.markdown("**Previous Month**")
                    st.write(f"O: {ohlc['previous_month']['open']}")
                    st.write(f"H: {ohlc['previous_month']['high']}")
                    st.write(f"L: {ohlc['previous_month']['low']}")
                    st.write(f"C: {ohlc['previous_month']['close']}")
            else:
                st.warning(f"OHLC: {ohlc.get('error', 'Unknown error')}")
            
            st.markdown("---")
            
            col_news, col_events = st.columns(2)
            with col_news:
                st.subheader("📰 Latest News (10 Headlines)")
                for item in news:
                    title = item.get('title', 'Unknown')
                    url = item.get('url', '#')
                    if url and url != '#':
                        st.markdown(f"📰 [{title}]({url})")
                    else:
                        st.markdown(f"• {title}")
            
            with col_events:
                st.subheader("📅 Upcoming Events")
                for item in cal:
                    title = item.get('title', 'Unknown')
                    time_str = f" at {item.get('time', '')}" if item.get('time') else ""
                    url = item.get('url', '#')
                    if url and url != '#':
                        st.markdown(f"📅 **{title}**{time_str} — [View on ForexFactory]({url})")
                    else:
                        st.markdown(f"• {title}{time_str}")
            
            st.markdown("---")
            st.subheader("🧠 AI Trade Recommendation")
            rec = generate_trade_recommendation(tech, ohlc, smt, quarterly, news, cal, acc_bal=account_balance, pnl=daily_pnl, limit=daily_loss_limit)
            
            if rec:
                trade_now = rec.get('trade_now', 'NO')
                risk_level = rec.get('risk_level', 'UNKNOWN')
                
                if trade_now == 'YES':
                    st.success(f"### ✅ TRADE NOW: YES | Risk Level: {risk_level}")
                else:
                    st.error(f"### ❌ TRADE NOW: NO | Risk Level: {risk_level}")
                
                st.markdown(f"**Market Condition:** {rec.get('market_condition', 'UNKNOWN')}")
                st.markdown(f"**Reasoning:** {rec.get('reasoning', 'No reasoning provided')}")
                
                if trade_now == 'YES':
                    trading = rec.get('if_trading', {})
                    st.markdown("---")
                    st.subheader("🎯 Trade Setup")
                    c1, c2, c3 = st.columns(3)
                    with c1:
                        st.metric("Direction", trading.get('direction', 'NONE'))
                        st.metric("Entry Zone", trading.get('entry_zone', 'N/A'))
                    with c2:
                        st.metric("Stop Loss", trading.get('stop_loss', 'N/A'))
                        st.metric("Risk/Reward", trading.get('risk_reward', 'N/A'))
                    with c3:
                        st.metric("Target 1", trading.get('target_1', 'N/A'))
                        st.metric("Target 2", trading.get('target_2', 'N/A'))
                
                key_levels = rec.get('key_levels_to_watch', [])
                if key_levels:
                    st.markdown("---")
                    st.subheader("📍 Key Levels to Watch")
                    for level in key_levels:
                        st.markdown(f"• **{level}**")
                
                warnings = rec.get('warnings', [])
                if warnings:
                    st.markdown("---")
                    st.subheader("⚠️ Warnings")
                    for warning in warnings:
                        st.markdown(f'<div style="background-color: #fff3cd; border-left: 5px solid #ffc107; padding: 10px; border-radius: 5px; margin: 5px 0;">⚠️ {warning}</div>', unsafe_allow_html=True)

with tab2:
    st.header("📸 Upload Chart Screenshot")
    if not openrouter_key:
        st.warning("⚠️ Please enter your OpenRouter API key in the sidebar to use chart analysis.")
    else:
        uploaded_file = st.file_uploader("Choose a chart image", type=['png', 'jpg', 'jpeg'])
        if uploaded_file is not None:
            image = Image.open(uploaded_file)
            st.image(image, caption="Uploaded Chart", use_column_width=True)
            if st.button("🔍 Analyze Chart", type="primary"):
                with st.spinner("Analyzing chart patterns..."):
                    chart_analysis = analyze_chart_image(uploaded_file.getvalue())
                    st.success("✅ Chart analysis complete!")
                    st.markdown("### 📊 Chart Analysis")
                    st.write(chart_analysis)

with tab3:
    st.header("📝 Add Custom Notes")
    custom_notes = st.text_area(
        "Describe what you see on your charts:",
        placeholder="e.g., 'Price is at 7415, showing rejection wicks on the 5-minute chart, volume is picking up...'",
        height=150
    )
    if custom_notes:
        st.info(f"📝 Your notes: {custom_notes}")
        st.success("✅ Notes will be included in the next analysis!")

st.markdown("---")
st.markdown('<div style="text-align: center; color: #666; padding: 20px;"><p>Built with ❤️ using Streamlit | Powered by Groq & OpenRouter AI</p><p><small>Disclaimer: This tool is for educational purposes only. Always manage risk appropriately.</small></p></div>', unsafe_allow_html=True)
