# PART 1 - TOPU V20 SMART MONEY
# pip install streamlit-autorefresh
import streamlit as st
import pandas as pd
import requests
import urllib.parse
from datetime import datetime, timedelta
import streamlit.components.v1 as components

st.set_page_config(page_title="Topu V20 SMART MONEY", layout="wide")

# --- SMART MONEY - ORDER BLOCK ---
def get_order_block(df):
    if df is None or len(df) < 10:
        return None, "OB nahi mila", "grey"
    try:
        dfc = df.iloc[:-1].copy()
        for i in range(len(dfc)-3, max(0, len(dfc)-16), -1):
            c = dfc.iloc[i]
            nxt = dfc.iloc[i+1:i+3]
            is_bear_candle = c['close'] < c['open']
            body = abs(c['close'] - c['open'])
            rng = c['high'] - c['low'] if c['high'] > c['low'] else 1
            if is_bear_candle and body / rng > 0.6 and len(nxt) > 0 and nxt['close'].max() > c['high']:
                return (c['low'], c['high']), f"BULLISH OB: {c['low']:.1f} - {c['high']:.1f}", "green"
            is_bull_candle = c['close'] > c['open']
            if is_bull_candle and body / rng > 0.6 and len(nxt) > 0 and nxt['close'].min() < c['low']:
                return (c['low'], c['high']), f"BEARISH OB: {c['low']:.1f} - {c['high']:.1f}", "red"
        return None, "Koi saaf OB nahi - WAIT", "grey"
    except:
        return None, "OB Error", "grey"

# --- SMART MONEY - FVG ---
def get_fvg(df):
    if df is None or len(df) < 5:
        return None, "FVG nahi", "grey"
    try:
        dfc = df.iloc[:-1].copy()
        for i in range(len(dfc)-3, max(0, len(dfc)-7), -1):
            c1 = dfc.iloc[i]
            c3 = dfc.iloc[i+2]
            if c1['high'] < c3['low']:
                return (c1['high'], c3['low']), f"BULLISH FVG: {c1['high']:.1f} - {c3['low']:.1f}", "green"
            if c1['low'] > c3['high']:
                return (c3['high'], c1['low']), f"BEARISH FVG: {c3['high']:.1f} - {c1['low']:.1f}", "red"
        return None, "Koi naya FVG nahi - WAIT", "grey"
    except:
        return None, "FVG Error", "grey"

# --- SMART MONEY DIRECTION ---
def get_smart_money(df, ltp, ob_zone, ob_color, fvg_zone, fvg_color, sweep_txt):
    bull_points = 0
    bear_points = 0
    reasons = []
    if ob_color == "green":
        bull_points += 1; reasons.append("OB Bullish")
    if ob_color == "red":
        bear_points += 1; reasons.append("OB Bearish")
    if fvg_color == "green":
        bull_points += 1; reasons.append("FVG Bullish")
    if fvg_color == "red":
        bear_points += 1; reasons.append("FVG Bearish")
    if "BULLISH SWEEP" in sweep_txt:
        bull_points += 1; reasons.append("Sweep Bullish")
    if "BEARISH SWEEP" in sweep_txt:
        bear_points += 1; reasons.append("Sweep Bearish")
    in_bull_zone = False
    in_bear_zone = False
    if ob_zone and ob_color == "green" and ob_zone[0]*0.999 <= ltp <= ob_zone[1]*1.001:
        in_bull_zone = True; bull_points += 1; reasons.append("Price Bullish OB me")
    if ob_zone and ob_color == "red" and ob_zone[0]*0.999 <= ltp <= ob_zone[1]*1.001:
        in_bear_zone = True; bear_points += 1; reasons.append("Price Bearish OB me")
    if fvg_zone and fvg_color == "green" and fvg_zone[0]*0.999 <= ltp <= fvg_zone[1]*1.001:
        in_bull_zone = True; bull_points += 1; reasons.append("Price Bullish FVG me")
    if fvg_zone and fvg_color == "red" and fvg_zone[0]*0.999 <= ltp <= fvg_zone[1]*1.001:
        in_bear_zone = True; bear_points += 1; reasons.append("Price Bearish FVG me")
    if bull_points >= 2 and bull_points > bear_points and (in_bull_zone or bull_points >= 3):
        return "SMART BUY", f"Bade log BUY me | {' + '.join(reasons)}", "green"
    if bear_points >= 2 and bear_points > bull_points and (in_bear_zone or bear_points >= 3):
        return "SMART SELL", f"Bade log SELL me | {' + '.join(reasons)}", "red"
    return "SMART WAIT", f"Smart Money saaf nahi - {' + '.join(reasons) if reasons else 'Koi confluence nahi'}", "grey"

# --- LIQUIDITY SWEEP ---
def check_liquidity_sweep(df, ltp):
    if df is None or len(df) < 5 or not ltp:
        return "NO SWEEP", "Wait Karo - Data kam hai", "grey"
    try:
        prev_high = df['high'].iloc[:-1].max()
        prev_low = df['low'].iloc[:-1].min()
        last = df.iloc[-1]
        if last['high'] > prev_high and ltp < prev_high:
            return "BEARISH SWEEP - PE Sell", f"High {prev_high:.1f} sweep karke wapas {ltp:.1f}", "red"
        if last['low'] < prev_low and ltp > prev_low:
            return "BULLISH SWEEP - CE Buy", f"Low {prev_low:.1f} sweep karke wapas {ltp:.1f}", "green"
        if ltp > prev_high * 0.999:
            return "NEAR UPAR LIQUIDITY", f"Upar Liquidity {prev_high:.1f} paas hai", "orange"
        if ltp < prev_low * 1.001:
            return "NEAR NEECHE LIQUIDITY", f"Neeche Liquidity {prev_low:.1f} paas hai", "orange"
        return "NO SWEEP", f"Upar {prev_high:.1f} | Neeche {prev_low:.1f} | LTP {ltp:.1f}", "grey"
    except:
        return "NO SWEEP", "Wait Karo", "grey"
# --- RANGE BOARD - Sideways ke beech me NO TRADE ---
def get_range_status(df, ltp):
    if df is None or len(df) < 12 or not ltp:
        return "RANGE NAHI", "Data kam hai", "grey", 0, 0
    try:
        # Pichle 12 candle = 1 ghanta (5min x 12)
        last12 = df.iloc[-13:-1]
        range_high = last12['high'].max()
        range_low = last12['low'].min()
        range_size = range_high - range_low
        # Agar 1 ghante me Range LTP ka 0.15% se kam hai to Sideways hai
        # NIFTY ke liye ~38 Point, BANKNIFTY ke liye ~95 Point, SENSEX ke liye ~125 Point - sabke liye apne hisaab se
        if range_size <= (ltp * 0.0015):
            mid = (range_high + range_low) / 2
            # Beech me hai ya kinare pe?
            if range_low + range_size*0.25 < ltp < range_high - range_size*0.25:
                return "RANGE BEECH ME", f"⛔ BEECH ME HAI - NO TRADE | Range {range_low:.1f} - {range_high:.1f} | Beech {mid:.1f} | Upar {range_high:.1f} todne de ya Neeche {range_low:.1f} todne de", "red", range_high, range_low
            else:
                return "RANGE KINARE PE", f"Kinare pe hai | Range {range_low:.1f} - {range_high:.1f} | Break ka wait kar", "orange", range_high, range_low
        else:
            return "NO RANGE", f"Range bada hai {range_size:.1f} Point - Market chal rahi hai", "grey", range_high, range_low
    except:
        return "RANGE NAHI", "Error", "grey", 0, 0
# PART 2 - SETUP + API + SIGNAL
try:
    from streamlit_autorefresh import st_autorefresh
    auto_refresh = st.sidebar.checkbox("⚡ Auto-Refresh LIVE", value=True)
    refresh_sec = st.sidebar.slider("Refresh Sec", 2, 30, 5)
    if auto_refresh:
        st_autorefresh(interval=refresh_sec*1000, key="v20_autorefresh")
except:
    st.sidebar.warning("pip install streamlit-autorefresh")
    auto_refresh = False

if 'price_history' not in st.session_state:
    st.session_state.price_history = {}
if 'avg_entries' not in st.session_state:
    st.session_state.avg_entries = []

st.title("🔥 Topu V20 - SMART MONEY | 5min + OB + FVG + Liquidity + 3 Batti")
st.sidebar.header("Topu ka Upstox Setup")
token = st.sidebar.text_input("Naya Token Daal", type="password")
tf = st.sidebar.selectbox("Timeframe", ["1minute","3minute","5minute","15minute"], index=2)
beep_on = st.sidebar.checkbox("🔊 BEEP ON/OFF", value=True)

if not token:
    st.warning("Pehle Token daal bhai")
    st.stop()

headers = {'Authorization': f'Bearer {token}', 'Accept': 'application/json'}
#Prev Close
                ltp = d.get('last_price', 0)
                prev = d.get('prev_close_price', 0) or d.get('close_price', 0)
                if ltp and prev:
                    if ltp > prev: adv += 1
                    elif ltp < prev: dec += 1
            except: pass
        # 12 share ko 50 ke hisab se badha do
        if adv + dec > 0:
            adv50 = int(adv / 12 * 50)
            dec50 = int(dec / 12 * 50)
            return {"adv": adv50, "dec": dec50, "total": 50, "sample": f"{adv}/{dec} (12 bade share se)"}
        return {"adv": 0, "dec": 0, "total": 0}
    except:
        return {"adv": 0, "dec": 0, "total": 0}

def get_option_chain_oi(underlying="NSE_INDEX|Nifty 50"):
    try:
        enc = urllib.parse.quote(underlying, safe='')
        url = f"https://api.upstox.com/v2/option/chain?instrument_key={enc}"
        r = requests.get(url, headers=headers, timeout=15).json()
        data = r.get('data', [])
        if not data: return None
        spot = get_ltp(underlying) or 0
        atm = round(spot/50)*50 if spot else 0
        minus_ce, minus_pe = [], []
        total_ce_oi, total_pe_oi, total_ce_chg, total_pe_chg = 0,0,0,0
        for item in data:
            strike = item.get('strike_price', 0)
            if atm and abs(strike - atm) > 500: continue
            ce = item.get('call_options', {}); pe = item.get('put_options', {})
            ce_chg = ce.get('oi_change', 0) or ce.get('change_oi', 0)
            pe_chg = pe.get('oi_change', 0) or pe.get('change_oi', 0)
            total_ce_oi+=ce.get('oi',0); total_pe_oi+=pe.get('oi',0)
            total_ce_chg+=ce_chg; total_pe_chg+=pe_chg
            if ce_chg < -100000: minus_ce.append(f"{strike}CE {ce_chg/100000:.1f}L")
            if pe_chg < -100000: minus_pe.append(f"{strike}PE {pe_chg/100000:.1f}L")
        pcr = total_pe_oi / total_ce_oi if total_ce_oi>0 else 0
        # --- NAYA: PCR KA COLOUR ---
        if pcr >= 1.10: pcr_txt = f"PCR {pcr:.2f} 🟢 CALL POSITIVE"
        elif pcr <= 0.90: pcr_txt = f"PCR {pcr:.2f} 🔴 PUT POSITIVE"
        else: pcr_txt = f"PCR {pcr:.2f} 🟡 CONFUSED / DOJI"
        return {"pcr": pcr, "pcr_txt": pcr_txt, "ce_chg": total_ce_chg, "pe_chg": total_pe_chg, "minus_ce": minus_ce, "minus_pe": minus_pe, "atm": atm, "total_ce": total_ce_oi, "total_pe": total_pe_oi}
    except: return None

def get_3batti_5min(df, df15, ltp):
    if df is None or len(df) < 6:
        return (False,"Data kam"), (False,"Data kam"), (False,"Data kam")
    c1 = df.iloc[-4]; c2 = df.iloc[-3]; c3 = df.iloc[-2]
    b1 = (c1['close'] < c2['close'] < c3['close']) and (c1['close'] > c1['open'] and c2['close'] > c2['open'] and c3['close'] > c3['open'])
    b1_txt = f"3 Band Hari: {c1['close']:.1f} < {c2['close']:.1f} < {c3['close']:.1f}" if b1 else f"3 Batti fail - {c3['close']:.1f}"
    prev_low = df['low'].iloc[-12:-2].min()
    body = abs(c3['close'] - c3['open'])
    total_range = c3['high'] - c3['low'] if c3['high'] > c3['low'] else 1
    body_pct = body / total_range * 100
    b2 = (c3['low'] >= prev_low) and (body_pct >= 60)
    b2_txt = f"Low Bacha {c3['low']:.1f} >= {prev_low:.1f} | Body {body_pct:.0f}%" if b2 else f"Low Toota / Wick Lambi - Body {body_pct:.0f}%"
    if df15 is not None and len(df15) >= 3:
        last15 = df15.iloc[-2]
        b3 = last15['close'] > last15['open']
        b3_txt = f"15min Band Hari {last15['close']:.1f}" if b3 else f"15min Band Laal {last15['close']:.1f}"
    else:
        b3, b3_txt = False, "15min Data nahi"
    return (b1, b1_txt), (b2, b2_txt), (b3, b3_txt)
# PART 3 - SIGNAL + UI
# Nayi - Market band hai to PCR -- dikhayega, Nakli 1.00 nahi:
    pcr = oi_data.get('pcr', 0) if oi_data else 0
    if pcr == 0:
        pcr_txt = "PCR -- (Market Band)"
    else:
        pcr_txt = oi_data.get('pcr_txt', f"PCR {pcr:.2f}")
def get_signal_v19(df, ltp, oi_data, ad_data=None):
    if df is None or len(df) < 10: return "💤 WAIT", "Data kam hai", 0, 0, 0, 0, 0
    dfc = df.iloc[:-1].copy()
    dfc['typ'] = (dfc['high'] + dfc['low'] + dfc['close'])/3
    dfc['pv'] = dfc['typ'] * dfc['volume']
def play_beep(t="FIRE"):
    try:
        if "TRAP" in t or "TORTURE" in t:
            js = """<script>try{var c=new(window.AudioContext||window.webkitAudioContext)();function b(f,t){var o=c.createOscillator();var g=c.createGain();o.connect(g);g.connect(c.destination);o.frequency.value=f;g.gain.value=1;o.start(c.currentTime+t);o.stop(c.currentTime+t+0.3);}b(900,0);b(900,0.4);b(900,0.8);b(400,1.2);}catch(e){}</script>"""
        else:
            js = """<script>try{var c=new(window.AudioContext||window.webkitAudioContext)();var o=c.createOscillator();var g=c.createGain();o.connect(g);g.connect(c.destination);o.frequency.value=800;g.gain.value=1;o.start();o.stop(c.currentTime+0.5);}catch(e){}</script>"""
        components.html(js, height=0, width=0)
    except: pass

def get_ltp(k):
    try:
        enc = urllib.parse.quote(k, safe='')
        url = f"https://api.upstox.com/v2/market-quote/ltp?instrument_key={enc}"
        r = requests.get(url, headers=headers, timeout=10)
        data = r.json().get('data', {})
        if k in data: return data[k].get('last_price')
        for v in data.values():
            if isinstance(v, dict) and 'last_price' in v: return v['last_price']
        return None
    except: return None

def get_candles(k, timeframe):
    try:
        enc = urllib.parse.quote(k, safe='')
        url1 = f"https://api.upstox.com/v2/historical-candle/intraday/{enc}/{timeframe}"
        r1 = requests.get(url1, headers=headers, timeout=10)
        if r1.status_code == 200:
            candles = r1.json().get('data', {}).get('candles', [])
            if candles and len(candles) > 5:
                df = pd.DataFrame(candles, columns=['time','open','high','low','close','volume','oi'])
                df['time']=pd.to_datetime(df['time'])
                df=df.sort_values('time').set_index('time')
                return df.reset_index()
        url_1 = f"https://api.upstox.com/v2/historical-candle/intraday/{enc}/1minute"
        r2 = requests.get(url_1, headers=headers, timeout=10)
        if r2.status_code == 200:
            candles = r2.json().get('data', {}).get('candles', [])
            if candles and len(candles) > 2:
                df = pd.DataFrame(candles, columns=['time','open','high','low','close','volume','oi'])
                df['time']=pd.to_datetime(df['time'])
                df=df.sort_values('time').set_index('time')
                if timeframe != "1minute":
                    mins = {"3minute":3, "5minute":5, "15minute":15}.get(timeframe, 5)
                    df=df.resample(f'{mins}min').agg({'open':'first','high':'max','low':'min','close':'last','volume':'sum','oi':'last'}).dropna()
                return df.reset_index()
        return None
    except: return None

# --- FIXED: ADVANCE / DECLINE - Upstox se, NSE Block nahi karega ---
def get_advance_decline():
    try:
        test_keys = [
            "NSE_EQ|RELIANCE", "NSE_EQ|HDFCBANK", "NSE_EQ|INFY",
            "NSE_EQ|TCS", "NSE_EQ|ICICIBANK", "NSE_EQ|SBIN",
            "NSE_EQ|BHARTIARTL", "NSE_EQ|ITC", "NSE_EQ|LT",
            "NSE_EQ|TITAN", "NSE_EQ|AXISBANK", "NSE_EQ|KOTAKBANK"
        ]
        adv, dec = 0, 0
        for k in test_keys:
            try:
                enc = urllib.parse.quote(k, safe='')
                url = f"https://api.upstox.com/v2/market-quote/quotes?instrument_key={enc}"
                r = requests.get(url, headers=headers, timeout=5).json()
                d = r.get('data', {}).get(k, {})
                ltp = d.get('last_price', 0)
                prev = d.get('prev_close_price', 0) or d.get('close_price', 0)
                if ltp and prev:
                    if ltp > prev: adv += 1
                    elif ltp < prev: dec += 1
            except: pass
        if adv + dec > 0:
            adv50 = int(adv / 12 * 50)
            dec50 = int(dec / 12 * 50)
            return {"adv": adv50, "dec": dec50, "total": 50}
        return {"adv": 0, "dec": 0, "total": 0}
    except:
        return {"adv": 0, "dec": 0, "total": 0}

def get_option_chain_oi(underlying="NSE_INDEX|Nifty 50"):
    try:
        enc = urllib.parse.quote(underlying, safe='')
        url = f"https://api.upstox.com/v2/option/chain?instrument_key={enc}"
        r = requests.get(url, headers=headers, timeout=15).json()
        data = r.get('data', [])
        if not data: return None
        spot = get_ltp(underlying) or 0
        atm = round(spot/50)*50 if spot else 0
        minus_ce, minus_pe = [], []
        total_ce_oi, total_pe_oi, total_ce_chg, total_pe_chg = 0,0,0,0
        for item in data:
            strike = item.get('strike_price', 0)
            if atm and abs(strike - atm) > 500: continue
            ce = item.get('call_options', {}); pe = item.get('put_options', {})
            ce_chg = ce.get('oi_change', 0) or ce.get('change_oi', 0)
            pe_chg = pe.get('oi_change', 0) or pe.get('change_oi', 0)
            total_ce_oi+=ce.get('oi',0); total_pe_oi+=pe.get('oi',0)
            total_ce_chg+=ce_chg; total_pe_chg+=pe_chg
            if ce_chg < -100000: minus_ce.append(f"{strike}CE {ce_chg/100000:.1f}L")
            if pe_chg < -100000: minus_pe.append(f"{strike}PE {pe_chg/100000:.1f}L")
        pcr = total_pe_oi / total_ce_oi if total_ce_oi>0 else 0
        if pcr == 0: pcr_txt = "PCR -- (Market Band)"
        elif pcr >= 1.10: pcr_txt = f"PCR {pcr:.2f} 🟢 CALL POSITIVE"
        elif pcr <= 0.90: pcr_txt = f"PCR {pcr:.2f} 🔴 PUT POSITIVE"
        else: pcr_txt = f"PCR {pcr:.2f} 🟡 CONFUSED / DOJI"
        return {"pcr": pcr, "pcr_txt": pcr_txt, "ce_chg": total_ce_chg, "pe_chg": total_pe_chg, "minus_ce": minus_ce, "minus_pe": minus_pe, "atm": atm, "total_ce": total_ce_oi, "total_pe": total_pe_oi}
    except: return None

def get_3batti_5min(df, df15, ltp):
    if df is None or len(df) < 6:
        return (False,"Data kam"), (False,"Data kam"), (False,"Data kam")
    c1 = df.iloc[-4]; c2 = df.iloc[-3]; c3 = df.iloc[-2]
    b1 = (c1['close'] < c2['close'] < c3['close']) and (c1['close'] > c1['open'] and c2['close'] > c2['open'] and c3['close'] > c3['open'])
    b1_txt = f"3 Band Hari: {c1['close']:.1f} < {c2['close']:.1f} < {c3['close']:.1f}" if b1 else f"3 Batti fail - {c3['close']:.1f}"
    prev_low = df['low'].iloc[-12:-2].min()
    body = abs(c3['close'] - c3['open'])
    total_range = c3['high'] - c3['low'] if c3['high'] > c3['low'] else 1
    body_pct = body / total_range * 100
    b2 = (c3['low'] >= prev_low) and (body_pct >= 60)
    b2_txt = f"Low Bacha {c3['low']:.1f} >= {prev_low:.1f} | Body {body_pct:.0f}%" if b2 else f"Low Toota / Wick Lambi - Body {body_pct:.0f}%"
    if df15 is not None and len(df15) >= 3:
        last15 = df15.iloc[-2]
        b3 = last15['close'] > last15['open']
        b3_txt = f"15min Band Hari {last15['close']:.1f}" if b3 else f"15min Band Laal {last15['close']:.1f}"
    else:
        b3, b3_txt = False, "15min Data nahi"
    return (b1, b1_txt), (b2, b2_txt), (b3, b3_txt)
# PART 3 - SIGNAL + UI
def get_signal_v19(df, ltp, oi_data, ad_data=None):
    if df is None or len(df) < 10: return "💤 WAIT", "Data kam hai", 0, 0, 0, 0, 0
    dfc = df.iloc[:-1].copy()
    dfc['typ'] = (dfc['high'] + dfc['low'] + dfc['close'])/3
    dfc['pv'] = dfc['typ'] * dfc['volume']
    vwap = dfc['pv'].cumsum().iloc[-1] / dfc['volume'].cumsum().iloc[-1] if dfc['volume'].sum() > 0 else dfc['close'].iloc[-1]
    dfc['EMA9']=dfc['close'].ewm(span=9, adjust=False).mean()
    dfc['EMA21']=dfc['close'].ewm(span=21, adjust=False).mean()
    dfc['EMA50']=dfc['close'].ewm(span=50, adjust=False).mean()
    delta = dfc['close'].diff(); gain = delta.where(delta>0, 0).rolling(14).mean(); loss = -delta.where(delta<0, 0).rolling(14).mean()
    rs = gain / loss.replace(0, 0.001); dfc['RSI'] = 100 - (100/(1+rs)); dfc['RSI'] = dfc['RSI'].fillna(50)
    dfc['TR']=pd.concat([dfc['high']-dfc['low'], (dfc['high']-dfc['close'].shift()).abs(), (dfc['low']-dfc['close'].shift()).abs()], axis=1).max(axis=1)
    dfc['ATR']=dfc['TR'].rolling(10).mean().fillna(dfc['close']*0.002)
    avg_vol = dfc['volume'].iloc[-6:-1].mean() if len(dfc) >= 6 else 0
    last_vol = dfc['volume'].iloc[-1]
    vol_spike = last_vol / avg_vol if avg_vol > 0 else 0
    last=dfc.iloc[-1]
    e9, e21, e50 = last['EMA9'], last['EMA21'], last['EMA50']
    rsi_val = last['RSI']; atr_val = last['ATR']
    res_val = dfc['high'].rolling(5).max().iloc[-1]; sup_val = dfc['low'].rolling(5).min().iloc[-1]
    diff = (ltp - last['close']) if ltp else 0
    top_break = (ltp > dfc['high'].iloc[-4:-1].max()) if ltp else False
    now = datetime.now(); mins_now = now.hour*60 + now.minute
    if 555 <= mins_now <= 570 or mins_now >= 915:
        return f"💤 {0}/6 WAIT - TIME", f"9:30 se pehle / 3:15 ke baad NO TRADE", res_val, sup_val, 0, diff, vwap
    if ltp and 25950 <= ltp <= 26050:
        return f"💤 WAIT - 26000 Resistance", f"LTP {ltp:.1f} Resistance pe hai - Skip", res_val, sup_val, 0, diff, vwap
    if oi_data:
        ce_chg=oi_data.get('ce_chg',0); pe_chg=oi_data.get('pe_chg',0)
        if ce_chg < -500000 and top_break: return f"🔴 MINUS OI TRAP", f"SL HUNT! CE OI {ce_chg/100000:.1f}L MINUS", res_val, sup_val, 0, diff, vwap
        if pe_chg < -500000 and ltp and ltp < sup_val*1.002: return f"🟢 MINUS OI BULL", f"BULL REVERSAL! PE OI {pe_chg/100000:.1f}L MINUS", res_val, sup_val, 0, diff, vwap
    # --- TOTAL DATA BOX ---
    pcr = oi_data.get('pcr', 0) if oi_data else 0
    if pcr == 0:
        pcr_txt = "PCR -- (Market Band)"
    else:
        pcr_txt = oi_data.get('pcr_txt', f"PCR {pcr:.2f}") if oi_data else "PCR --"
    adv = ad_data.get('adv', 0) if ad_data else 0
    dec = ad_data.get('dec', 0) if ad_data else 0
    ad_txt = f"ADV {adv} / DEC {dec} {'🟢' if adv >= 30 else '🔴' if dec >= 30 else '🟡'}"
    data_box = f"{pcr_txt} | {ad_txt}"
    score = 0
    if e9 > e21 > e50: score += 1
    if ltp and ltp > e9: score += 1
    if 52 <= rsi_val <= 68: score += 1
    if ltp and ltp > vwap: score += 1
    if vol_spike >= 1.5: score += 1
    if top_break: score += 1
    if score >= 5 and pcr > 1:
        return f"🔥 {score}/6 FIRE BUY", f"BUY OK | RSI {rsi_val:.0f} | VWAP {vwap:.1f} | Vol {vol_spike:.1f}x | TGT {(ltp if ltp else last['close'])+atr_val*1.5:.1f} | {data_box}", res_val, sup_val, score, diff, vwap
    elif score >= 3 and top_break:
        return f"⚡ {score}/6 SCALP BUY", f"SCALP FAST | RSI {rsi_val:.0f} | Vol {vol_spike:.1f}x | {data_box}", res_val, sup_val, score, diff, vwap
    elif e9 < e21:
        return f"🔻 {score}/6 SELL
def check_torture(symbol, ltp):
    now = datetime.now()
    if symbol not in st.session_state.price_history: st.session_state.price_history[symbol] = []
    st.session_state.price_history[symbol].append((now, ltp))
    st.session_state.price_history[symbol] = [(t,p) for t,p in st.session_state.price_history[symbol] if (now-t).seconds < 1200]
    if len(st.session_state.price_history[symbol]) < 3: return False, 0
    prices = [p for _,p in st.session_state.price_history[symbol]]
    if max(prices) - min(prices) < (ltp * 0.001):
        duration = (now - st.session_state.price_history[symbol][0][0]).seconds // 60
        if duration >= 12: return True, duration
    return False, 0

SYMBOLS = {"NIFTY 50": "NSE_INDEX|Nifty 50","BANKNIFTY": "NSE_INDEX|Nifty Bank","FINNIFTY": "NSE_INDEX|Nifty Fin Service","SENSEX": "BSE_INDEX|SENSEX","MIDCAP 100": "NSE_INDEX|Nifty Midcap 100","RELIANCE": "NSE_EQ|INE002A01018","HDFCBANK": "NSE_EQ|INE040A01034","ICICIBANK": "NSE_EQ|INE090A01021","TCS": "NSE_EQ|INE467B01029","INFY": "NSE_EQ|INE009A01021","SBIN": "NSE_EQ|INE062A01020","BHARTIARTL": "NSE_EQ|INE397D01024","ITC": "NSE_EQ|INE154A01025","LT": "NSE_EQ|INE018A01030","BAJFINANCE": "NSE_EQ|INE296A01024"}
st.subheader("📊 OI LIVE METER - V20")
oi_info = get_option_chain_oi("NSE_INDEX|Nifty 50")
if oi_info:
    c1,c2,c3,c4,c5 = st.columns(5)
    c1.metric("PCR", f"{oi_info['pcr']:.2f}", delta=f"{'BULL' if oi_info['pcr']>1 else 'BEAR'}")
    c2.metric("CE OI", f"{oi_info['total_ce']/10000000:.2f}Cr"); c3.metric("PE OI", f"{oi_info['total_pe']/10000000:.2f}Cr")
    c4.metric("CE Chg", f"{oi_info['ce_chg']/100000:.1f}L", delta_color="inverse"); c5.metric("PE Chg", f"{oi_info['pe_chg']/100000:.1f}L")
    total = oi_info['total_ce'] + oi_info['total_pe']
    if total>0:
        pe_pct = oi_info['total_pe']/total*100; ce_pct = oi_info['total_ce']/total*100
        st.progress(int(pe_pct), text=f"PE OI {pe_pct:.1f}% | CE OI {ce_pct:.1f}% | PCR {oi_info['pcr']:.2f}")
    col1, col2 = st.columns(2)
    with col1:
        if oi_info['minus_ce']: st.error(f"🔴 CE MINUS: {', '.join(oi_info['minus_ce'][:4])}")
    with col2:
        if oi_info['minus_pe']: st.success(f"🟢 PE MINUS: {', '.join(oi_info['minus_pe'][:4])}")

with st.expander("🧮 Auto Average Calculator - V20"):
    c1,c2,c3 = st.columns(3)
    with c1: qty = st.number_input("Quantity", min_value=1, value=15)
    with c2: price = st.number_input("Entry Price", min_value=0.0, value=0.0)
    with c3:
        if st.button("Add Entry"):
            if price>0: st.session_state.avg_entries.append((qty, price))
    if st.session_state.avg_entries:
        df_avg = pd.DataFrame(st.session_state.avg_entries, columns=['Qty','Price'])
        df_avg['Total'] = df_avg['Qty']*df_avg['Price']
        total_qty = df_avg['Qty'].sum()
        avg_price = df_avg['Total'].sum()/total_qty if total_qty>0 else 0
        st.dataframe(df_avg, use_container_width=True)
        st.metric("Average Price", f"{avg_price:.2f}", f"Total Qty {total_qty}")
        if st.button("Clear All"): st.session_state.avg_entries = []

cols = st.columns(3)
beep_triggered=False; torture_alerts = []
for i, (name, key) in enumerate(SYMBOLS.items()):
    df = get_candles(key, tf); ltp = get_ltp(key)
    df15 = get_candles(key, "15minute")
    with cols[i % 3]:
        st.subheader(name)
        if df is not None and ltp:
            is_torture, mins = check_torture(name, ltp)
            if is_torture:
                torture_alerts.append(f"{name} {mins}min"); st.warning(f"😫 TORTURE {mins}min - Range me atka!")
                if beep_on and not beep_triggered: play_beep("TORTURE"); beep_triggered=True
            sig, reason, res, sup, score, diff, vwap = get_signal_v19(df, ltp, oi_info)
            st.metric(f"{name} LIVE", f"{ltp:.2f}", f"{diff:+.2f}")
            st.caption(f"VWAP: {vwap:.1f} | Res: {res:.1f} | Sup: {sup:.1f}")
            if "TRAP" in sig: st.error(f"{sig} - {reason}")
            elif "FIRE" in sig: st.success(f"{sig} - {reason}")
            elif "SCALP" in sig: st.info(f"{sig} - {reason}")
            elif "SELL" in sig: st.error(f"{sig} - {reason}")
            else: st.warning(f"{sig} - {reason}")
            (b1, b1_txt), (b2, b2_txt), (b3, b3_txt) = get_3batti_5min(df, df15, ltp)
            st.markdown(f"**🚦 3 Batti Checklist - {tf} + 15min Band**")
            c_b1, c_b2, c_b3 = st.columns(3)
            c_b1.markdown(f"{'🟢' if b1 else '🔴'} **Upar Uth?**"); c_b1.caption(b1_txt)
            c_b2.markdown(f"{'🟢' if b2 else '🔴'} **Low Bacha?**"); c_b2.caption(b2_txt)
            c_b3.markdown(f"{'🟢' if b3 else '🔴'} **15min Hari?**"); c_b3.caption(b3_txt)
            sweep_txt, sweep_detail, sweep_color = check_liquidity_sweep(df, ltp)
            st.markdown("**💧 Liquidity Sweep**")
            if sweep_color == "green":
                st.success(f"🟢 {sweep_txt} - {sweep_detail}")
            elif sweep_color == "red":
                st.error(f"🔴 {sweep_txt} - {sweep_detail}")
                if beep_on and not beep_triggered: play_beep("TRAP"); beep_triggered=True
            elif sweep_color == "orange":
                st.warning(f"🟡 {sweep_txt} - {sweep_detail}")
            else:
                st.info(f"⚪ {sweep_txt} - {sweep_detail}")
            ob_zone, ob_txt, ob_color = get_order_block(df)
            fvg_zone, fvg_txt, fvg_color = get_fvg(df)
            sm_txt, sm_detail, sm_color = get_smart_money(df, ltp, ob_zone, ob_color, fvg_zone, fvg_color, sweep_txt)
            st.markdown("**🧠 SMART MONEY - V20**")
            if sm_color == "green":
                st.success(f"🟢 {sm_txt} - {sm_detail}")
            elif sm_color == "red":
                st.error(f"🔴 {sm_txt} - {sm_detail}")
            else:
                st.info(f"⚪ {sm_txt} - {sm_detail}")
            st.caption(f"OB: {ob_txt}")
            st.caption(f"FVG: {fvg_txt}")
            # --- V20 RANGE BOARD ---
            range_txt, range_detail, range_color, r_high, r_low = get_range_status(df, ltp)
            st.markdown("**📦 RANGE BOARD - V20**")
            if range_color == "red":
                st.error(f"⛔ {range_txt} - {range_detail}")
            elif range_color == "orange":
                st.warning(f"🟡 {range_txt} - {range_detail}")
            else:
                st.info(f"⚪ {range_txt} - {range_detail}")
            if b1 and b2 and b3 and "FIRE" in sig and sm_txt == "SMART BUY":
                st.success("✅ PERFECT ENTRY - 3 Batti + FIRE + SMART BUY")
                if beep_on and not beep_triggered: play_beep("FIRE"); beep_triggered=True
            elif b1 and b2 and b3 and "FIRE" in sig and sm_txt != "SMART BUY":
                st.warning("⚠️ 3 Batti + FIRE GREEN, par SMART MONEY ne mana kiya - WAIT KAR")
            elif b1 and b2 and b3:
                st.warning("⚠️ 3 Batti GREEN, par FIRE / SMART nahi - WAIT KAR")
            else:
                st.error(f"❌ NO ENTRY - {3 - sum([b1,b2,b3])} Batti RED hai - WAIT KAR")
if torture_alerts: st.error(f"🚨 TORTURE ALERT: {', '.join(torture_alerts)}")
st.divider()
c1,c2,c3 = st.columns(3)
with c1:
    if st.button("🔔 TEST BEEP"): play_beep("FIRE"); st.success("Beep baja?")
with c2:
    if st.button("🔄 Refresh Now"): st.rerun()
with c3:
    if st.button("🗑️ Clear Torture History"): st.session_state.price_history = {}; st.success("Cleared!")
st.caption(f"Update: {datetime.now().strftime('%H:%M:%S')} | V20 SMART MONEY - {tf} + OB + FVG + Liquidity + 3 Batti")
