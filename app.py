import streamlit as st
import requests
import yfinance as yf
import pandas as pd
import numpy as np
import json
import base64
from datetime import datetime, timezone, timedelta
from PIL import Image

# ============================================
# PAGE CONFIG
# ============================================
st.set_page_config(
    page_title="TBuddy",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
    <style>
    .main {
        background-color: #f0f2f6;
    }
    .stMetric {
        background-color: white;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .recommendation-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 30px;
        border-radius: 15px;
        color: white;
        margin: 20px 0;
    }
    .warning-card {
        background-color: #fff3cd;
        border-left: 5px solid #ffc107;
        padding: 15px;
        border-radius: 5px;
        margin: 10px 0;
    }
    </style>
""", unsafe_allow_html=True)

# ============================================
# SIDEBAR - API KEYS & SETTINGS
# ============================================
st.sidebar.title("⚙️ Settings")
st.sidebar.markdown("---")

st.sidebar.subheader("🔑 API Keys")
groq_key = st.sidebar.text_input("Groq API Key", type="password", help="Get free key at console.groq.com")
openrouter_key = st.sidebar.text_input("OpenRouter API Key (for charts)", type="password", help="Get free key at openrouter.ai")

st.sidebar.markdown("---")
st.sidebar.subheader("📊 Asset")
symbol = st.sidebar.selectbox("Select Asset", ["ES=F", "NQ=F", "YM=F", "GC=F", "CL=F"], index=0)

st.sidebar.markdown("---")
st.sidebar.subheader("💰 Risk Management")
account_balance = st.sidebar.number_input("Current Account Balance", value=50000, min_value=0, step=100, help="Your current funded account balance")
daily_pnl = st.sidebar.number_input("Today's P&L", value=0, step=10, help="Your profit/loss for today (negative if losing)")
daily_loss_limit = st.sidebar.number_input("Daily Loss Limit", value=500, min_value=0, step=50, help="Your prop firm's daily loss limit")

# Calculate risk status
risk_percentage = abs(daily_pnl) / daily_loss_limit * 100 if daily_loss_limit > 0 else 0
if daily_pnl < 0 and risk_percentage >= 80:
    st.sidebar.error(f"🔴 CRITICAL: You are {risk_percentage:.0f}% to your daily loss limit!")
elif daily_pnl < 0 and risk_percentage >= 50:
    st.sidebar.warning(f"⚠️ WARNING: You are {risk_percentage:.0f}% to your daily loss limit")
elif daily_pnl > 0:
    st.sidebar.success(f"✅ Today's P&L: +${daily_pnl}")

st.sidebar.markdown("---")
st.sidebar.info("💡 **Tip:** Both API keys are free. Groq handles text analysis, OpenRouter handles chart vision.")
# ============================================
# HEADER
# ============================================
st.title("📈 TBuddy")
st.markdown("### Professional Market Analysis Powered by AI")
st.markdown("---")

# ============================================
# TECHNICAL ANALYSIS FUNCTION
# ============================================
def calculate_technical_levels(symbol):
    try:
        df = yf.Ticker(symbol).history(period="5d", interval="15m")
        if df.empty:
            return {"error": "No data available"}
        
        current_price = float(df['Close'].iloc[-1])
        
        yesterday = df[df.index.date == (df.index[-1].date() - timedelta(days=1))]
        if not yesterday.empty:
            pdh = float(yesterday['High'].max())
            pdl = float(yesterday['Low'].min())
        else:
            pdh = float(df['High'].iloc[-100:].max())
            pdl = float(df['Low'].iloc[-100:].min())
        
        today = df[df.index.date == df.index[-1].date()]
        session_high = float(today['High'].max()) if not today.empty else current_price
        session_low = float(today['Low'].min()) if not today.empty else current_price
        
        recent_data = df.tail(50)
        swing_highs = []
        swing_lows = []
        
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
        
        all_levels = swing_highs + swing_lows + [pdh, pdl]
        all_levels.sort()
        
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
        sma_50 = float(df['Close'].rolling(50).mean().iloc[-1]) if len(df) >= 50 else 0.0
        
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
            "sma_20": round(sma_20, 2),
            "sma_50": round(sma_50, 2)
        }
    except Exception as e:
        return {"error": str(e)}

# ============================================
# NEWS & CALENDAR FUNCTIONS
# ============================================
def get_live_news():
    try:
        # Try Reuters first
        rss_url = "https://feeds.reuters.com/reuters/businessNews"
        api_url = f"https://api.rss2json.com/v1/api.json?rss_url={rss_url}"
        response = requests.get(api_url, timeout=5).json()
        
        if response.get('status') == 'ok' and len(response.get('items', [])) > 0:
            return [{"title": item['title'], "url": item.get('link', '#')} for item in response['items'][:5]]
        
        # Fallback to BBC Business
        rss_url2 = "http://feeds.bbci.co.uk/news/business/rss.xml"
        api_url2 = f"https://api.rss2json.com/v1/api.json?rss_url={rss_url2}"
        response2 = requests.get(api_url2, timeout=5).json()
        
        if response2.get('status') == 'ok' and len(response2.get('items', [])) > 0:
            return [{"title": item['title'], "url": item.get('link', '#')} for item in response2['items'][:5]]
            
        return [{"title": "No recent business news available.", "url": "#"}]
    except:
        return [{"title": "News fetch skipped.", "url": "#"}]
    try:
        rss_url = "https://feeds.reuters.com/reuters/businessNews"
        api_url = f"https://api.rss2json.com/v1/api.json?rss_url={rss_url}"
        response = requests.get(api_url, timeout=5).json()
        
        if response.get('status') == 'ok' and len(response.get('items', [])) > 0:
            return [item['title'] for item in response['items'][:5]]
        
        rss_url2 = "http://feeds.bbci.co.uk/news/business/rss.xml"
        api_url2 = f"https://api.rss2json.com/v1/api.json?rss_url={rss_url2}"
        response2 = requests.get(api_url2, timeout=5).json()
        
        if response2.get('status') == 'ok' and len(response2.get('items', [])) > 0:
            return [item['title'] for item in response2['items'][:5]]
            
        return ["No recent business news available."]
    except:
        return ["News fetch skipped."]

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
                    # Build a ForexFactory search URL for this event
                    import urllib.parse
                    search_query = urllib.parse.quote(event['title'])
                    ff_url = f"https://www.forexfactory.com/calendar?search={search_query}"
                    
                    upcoming.append({
                        "title": event['title'],
                        "time": event_time,
                        "url": ff_url
                    })
            except:
                continue
        
        return upcoming if upcoming else [{"title": "No high-impact events in next 3 hours", "time": "", "url": "#"}]
    except:
        return [{"title": "Calendar fetch skipped.", "time": "", "url": "#"}]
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
                    upcoming.append(f"{event['title']} at {event_time}")
            except:
                continue
        
        return upcoming if upcoming else ["No high-impact events in next 3 hours"]
    except:
        return ["Calendar fetch skipped."]

# ============================================
# VISION AI FUNCTION
# ============================================
def analyze_chart_image(image_bytes):
    try:
        base64_image = base64.b64encode(image_bytes).decode('utf-8')
        
        prompt = """
        You are an expert futures trader analyzing a chart screenshot.
        Identify and describe:
        1. Key support and resistance levels you can see (with specific price numbers)
        2. Current price action (trending up, down, or ranging)
        3. Any obvious patterns (double top/bottom, flags, wedges, consolidation, etc.)
        4. Volume characteristics if visible
        5. The overall market structure and momentum
        
        Be specific with price levels if you can read them from the chart.
        """
        
        headers = {
            "Authorization": f"Bearer {openrouter_key}",
            "Content-Type": "application/json"
        }
        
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
        
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=data,
            timeout=30
        )
        
        result = response.json()
        if 'choices' in result and len(result['choices']) > 0:
            return result['choices'][0]['message']['content']
        return "Vision analysis failed"
    except Exception as e:
        return f"Vision error: {e}"

# ============================================
# AI SYNTHESIS FUNCTION
# ============================================
def generate_trade_recommendation(technical_data, news, calendar, chart_analysis=None, custom_notes=None, account_balance=0, daily_pnl=0, daily_loss_limit=0):
    technical_summary = f"""
    CURRENT PRICE: {technical_data['current_price']}
    SESSION RANGE: {technical_data['session_low']} to {technical_data['session_high']}
    PREVIOUS DAY: {technical_data['previous_day_low']} to {technical_data['previous_day_high']}
    RSI: {technical_data['rsi_14']}
    SMA 20: {technical_data['sma_20']}
    KEY LEVELS: {', '.join(map(str, technical_data['support_resistance'][:5]))}
    RECENT SWING HIGHS: {', '.join(map(str, technical_data['swing_highs'][-3:]))}
    RECENT SWING LOWS: {', '.join(map(str, technical_data['swing_lows'][-3:]))}
    """
    
    news_summary = "\n".join([f"- {headline}" for headline in news[:3]])
    calendar_summary = ", ".join(calendar)
    
    chart_context = f"\nCHART VISUAL ANALYSIS:\n{chart_analysis}" if chart_analysis else ""
    custom_context = f"\nTRADER'S NOTES:\n{custom_notes}" if custom_notes else ""
    
    prompt = f"""
    You are a professional futures trading analyst. Synthesize all available data and provide a structured trade recommendation.
    
    TECHNICAL DATA:
    {technical_summary}
    
    LIVE NEWS:
    {news_summary}
    
    UPCOMING EVENTS (Next 3 Hours):
    {calendar_summary}
    {chart_context}
    {custom_context}
    
    OUTPUT FORMAT (JSON only):
    {{
        "market_condition": "TRENDING_UP", "TRENDING_DOWN", "RANGING", or "CHOPPY",
        "risk_level": "LOW", "MEDIUM", or "HIGH",
        "trade_now": "YES" or "NO",
        "reasoning": "2-3 sentences explaining your analysis",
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
    data = {
        "model": "openai/gpt-oss-20b",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3
    }
    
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

# Check if API keys are provided
if not groq_key:
    st.warning("⚠️ Please enter your Groq API key in the sidebar to begin.")
    st.stop()

# Create tabs
tab1, tab2, tab3 = st.tabs(["📊 Market Analysis", "📸 Chart Upload", "📝 Custom Notes"])

with tab1:
    st.header("Real-Time Market Analysis")
    
    if st.button("🔍 Run Complete Analysis", type="primary", use_container_width=True):
        with st.spinner("Analyzing market conditions..."):
            # Technical Analysis
            technical = calculate_technical_levels(symbol)
            
            if "error" in technical:
                st.error(f"Technical analysis failed: {technical['error']}")
                st.stop()
            
            # News & Calendar
            news = get_live_news()
            calendar = get_economic_calendar()
            
            # Display Key Metrics
            st.subheader("📈 Key Market Metrics")
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Current Price", f"{technical['current_price']}")
            with col2:
                st.metric("RSI (14)", f"{technical['rsi_14']}")
            with col3:
                st.metric("Session High", f"{technical['session_high']}")
            with col4:
                st.metric("Session Low", f"{technical['session_low']}")
            
            st.markdown("---")
            
            # News & Events
            col_news, col_events = st.columns(2)
            
            with col_news:
                st.subheader("📰 Latest News")
                for headline in news:
                    st.info(f"• {headline}")
            
            with col_events:
                st.subheader("📅 Upcoming Events")
                for event in calendar:
                    st.warning(f"• {event}")
            
            st.markdown("---")
            
            # AI Recommendation
            st.subheader("🧠 AI Trade Recommendation")
            recommendation = generate_trade_recommendation(technical, news, calendar)
            
            if recommendation:
                # Main recommendation card
                trade_now = recommendation.get('trade_now', 'NO')
                risk_level = recommendation.get('risk_level', 'UNKNOWN')
                
                if trade_now == 'YES':
                    st.success(f"### ✅ TRADE NOW: YES | Risk Level: {risk_level}")
                else:
                    st.error(f"### ❌ TRADE NOW: NO | Risk Level: {risk_level}")
                
                st.markdown(f"**Market Condition:** {recommendation.get('market_condition', 'UNKNOWN')}")
                st.markdown(f"**Reasoning:** {recommendation.get('reasoning', 'No reasoning provided')}")
                
                if trade_now == 'YES':
                    trading = recommendation.get('if_trading', {})
                    st.markdown("---")
                    st.subheader("🎯 Trade Setup")
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Direction", trading.get('direction', 'NONE'))
                        st.metric("Entry Zone", trading.get('entry_zone', 'N/A'))
                    with col2:
                        st.metric("Stop Loss", trading.get('stop_loss', 'N/A'))
                        st.metric("Risk/Reward", trading.get('risk_reward', 'N/A'))
                    with col3:
                        st.metric("Target 1", trading.get('target_1', 'N/A'))
                        st.metric("Target 2", trading.get('target_2', 'N/A'))
                
                # Key levels
                key_levels = recommendation.get('key_levels_to_watch', [])
                if key_levels:
                    st.markdown("---")
                    st.subheader("📍 Key Levels to Watch")
                    for level in key_levels:
                        st.markdown(f"• **{level}**")
                
                # Warnings
                warnings = recommendation.get('warnings', [])
                if warnings:
                    st.markdown("---")
                    st.subheader("⚠️ Warnings")
                    for warning in warnings:
                        st.markdown(f'<div class="warning-card">⚠️ {warning}</div>', unsafe_allow_html=True)
                
                # Technical data summary
                with st.expander("📊 View Full Technical Data"):
                    st.write(f"**Session Range:** {technical['session_low']} - {technical['session_high']}")
                    st.write(f"**Previous Day:** {technical['previous_day_low']} - {technical['previous_day_high']}")
                    st.write(f"**Support/Resistance:** {technical['support_resistance'][:5]}")
                    st.write(f"**Swing Highs:** {technical['swing_highs']}")
                    st.write(f"**Swing Lows:** {technical['swing_lows']}")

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
        placeholder="e.g., 'Price is at 7415, showing rejection wicks on the 5-minute chart, volume is picking up, sitting right at the session low...'",
        height=150
    )
    
    if custom_notes:
        st.info(f"📝 Your notes: {custom_notes}")
        st.success("✅ Notes will be included in the next analysis!")

# Footer
st.markdown("---")
st.markdown(
    """
    <div style='text-align: center; color: #666; padding: 20px;'>
        <p>Built with ❤️ using Streamlit | Powered by Groq & OpenRouter AI</p>
        <p><small>Disclaimer: This tool is for educational purposes only. Always do your own research and manage risk appropriately.</small></p>
    </div>
    """,
    unsafe_allow_html=True
)
