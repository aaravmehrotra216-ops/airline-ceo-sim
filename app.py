import json
import math
import random
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Mahal Airways: Airline CEO Simulation", page_icon=":material/flight:", layout="wide")


def money(amount):
    # Shows money in crore / lakh so it fits in the boxes
    sign = "-" if amount < 0 else ""
    amount = abs(amount)
    if amount >= 10_000_000:
        return f"{sign}₹{amount / 10_000_000:.2f} Cr"
    elif amount >= 100_000:
        return f"{sign}₹{amount / 100_000:.2f} L"
    else:
        return f"{sign}₹{amount:,.0f}"


def pct(multiplier):
    # 1.0858 -> "8.6%", 0.84 -> "16%"
    return f"{abs(multiplier - 1) * 100:.1f}".rstrip("0").rstrip(".") + "%"


# ==================== LOAD PRESET DATA (route, fleet, events) ====================
# All researched numbers live in data.json, not in the code (Size + Durability criteria)
with open("data.json", encoding="utf-8") as f:
    data = json.load(f)

route = data["route"]
aircraft = data["aircraft"]
seats = data["seats"]
base_fare = data["base_fare"]
base_load_factor = data["base_load_factor"]
elasticity = data["elasticity"]
flights_per_quarter = data["flights_per_quarter"]
demand_variation = data["demand_variation"]
ad_elasticity = data["ad_elasticity"]
optimal_ad_share = data["optimal_ad_share"]
cost_shares = data["cost_shares"]
seasons = data["seasons"]
events = data["events"]
fog = data["fog"]
support_rule = data["support"]

# Worked out from the data, so a different route or aircraft changes them automatically
cost_per_flight = data["cask"] * seats * data["distance_km"]   # CASK x seats x km
base_passengers = seats * base_load_factor
base_quarter_revenue = base_passengers * base_fare * flights_per_quarter
reference_ad_budget = optimal_ad_share * base_quarter_revenue

# Split the cost per flight into my named categories (shares add to 0.999 from rounding, so scale to 1)
share_total = sum(cost_shares.values())
cost_split = {name: share / share_total * cost_per_flight for name, share in cost_shares.items()}

origin, destination = route.split("-")

# ==================== GAME RULES (my design) ====================
starting_cash = 100_000_000   # ₹10 crore
normal_rounds = 6
max_rounds = 10
unlock_cash = 180_000_000     # MY CHOICE: based on 3 playtests (₹14.51 / 17.23 / 19.99 Cr)
unlock_profitable_rounds = 3
win_cash = 270_000_000        # MY CHOICE: the same step up again for the bonus rounds
flight_scene_long = 3.0      # seconds of in-flight scene in rounds 1-2
flight_scene_short = 1.2     # MY CHOICE: shorter from round 3, so 10 rounds don't drag

# ==================== ARTWORK: simple one-colour line drawings ====================
PLANE_SVG = ('<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M21 16v-2l-8-5V3.5c0-.83-.67-1.5-1.5-1.5'
             'S10 2.67 10 3.5V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5z"/></svg>')

# Intro horizon: control tower, curved terminal roof, temple tower, trees
SKYLINE_SVG = ('<svg viewBox="0 0 1200 160" preserveAspectRatio="xMidYMax meet" xmlns="http://www.w3.org/2000/svg">'
               '<path d="M0 150 H1200"/>'
               '<path d="M170 150 V62 H190 V150 M155 62 H205 L197 40 H163 Z M180 40 V18 M172 22 H188"/>'
               '<path d="M290 150 V112 Q500 66 710 112 V150 M330 150 V118 M380 150 V108 M430 150 V101 M480 150 V97'
               ' M530 150 V97 M580 150 V100 M630 150 V105 M680 150 V112"/>'
               '<path d="M780 150 L790 112 H850 L860 150 M795 112 L802 86 H838 L845 112 M806 86 L811 66 H829 L834 86'
               ' M814 66 L820 48 L826 66 M820 48 V38"/>'
               '<path d="M930 150 V122 M930 122 m-16 0 a16 16 0 1 0 32 0 a16 16 0 1 0 -32 0'
               ' M975 150 V128 M975 128 m-12 0 a12 12 0 1 0 24 0 a12 12 0 1 0 -24 0"/>'
               '<path d="M1040 150 V96 H1110 V150 M1050 96 V86 H1100 V96 M1062 86 Q1075 66 1088 86"/>'
               '</svg>')

TOWER_SVG = ('<svg viewBox="0 0 120 230" xmlns="http://www.w3.org/2000/svg">'
             '<path d="M50 225 V80 H70 V225 M30 225 H90 M35 80 H85 L78 52 H42 Z M42 66 H78 M60 52 V20 M52 26 H68"/>'
             '<path d="M50 120 H70 M50 160 H70 M50 200 H70"/></svg>')

# Hanging bells and leaves, in the spirit of Indian airport art installations
BELLS_SVG = ('<svg viewBox="0 0 320 120" xmlns="http://www.w3.org/2000/svg"><path d="M0 4 H320"/>'
             '<path d="M30 4 V50 M22 50 Q30 34 38 50 Z M30 50 V56"/>'
             '<path d="M80 4 V78 M72 78 Q80 62 88 78 Z M80 78 V84"/>'
             '<path d="M130 4 V36 M130 36 q-10 8 0 22 q10 -14 0 -22"/>'
             '<path d="M180 4 V92 M172 92 Q180 76 188 92 Z M180 92 V98"/>'
             '<path d="M230 4 V58 M230 58 q-10 8 0 22 q10 -14 0 -22"/>'
             '<path d="M280 4 V70 M272 70 Q280 54 288 70 Z M280 70 V76"/></svg>')

# Gate window with an aircraft tail outside
WINDOW_SVG = ('<svg viewBox="0 0 400 170" xmlns="http://www.w3.org/2000/svg">'
              '<path d="M10 160 V20 Q200 0 390 20 V160 Z M140 12 V160 M260 12 V160 M10 120 H390"/>'
              '<path d="M150 120 L205 40 H235 L225 120 Z M205 40 L196 52 M160 120 H300"/></svg>')

# Delhi: Qutub Minar, India Gate, a dome
DELHI_SVG = ('<svg viewBox="0 0 320 150" xmlns="http://www.w3.org/2000/svg"><path d="M0 145 H320"/>'
             '<path d="M40 145 L52 20 H62 L74 145 M44 110 H70 M47 75 H67 M50 45 H64"/>'
             '<path d="M110 145 V70 H200 V145 H175 V110 Q155 85 135 110 V145 Z M104 70 H206 M110 62 H200 V70'
             ' M140 62 V52 H170 V62"/>'
             '<path d="M240 145 V110 H300 V145 M244 110 Q270 70 296 110 M270 78 V68"/></svg>')

INDIA_GATE_SVG = ('<svg viewBox="0 0 200 170" xmlns="http://www.w3.org/2000/svg">'
                  '<path d="M20 165 V50 H180 V165 H128 V100 Q100 64 72 100 V165 Z M12 50 H188 M18 40 H182 V50'
                  ' M72 40 V28 H128 V40 M90 28 Q100 14 110 28 M10 165 H190"/></svg>')

# Runway at dusk for the end screen
DUSK_SVG = ('<svg viewBox="0 0 1200 160" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">'
            '<circle cx="900" cy="78" r="34" fill="rgba(255,201,64,0.55)" stroke="none"/>'
            '<path d="M0 80 H1200" stroke="rgba(255,255,255,0.35)"/>'
            '<path d="M560 160 L594 80 H606 L640 160 Z" fill="rgba(11,31,68,0.45)" stroke="none"/>'
            '<path d="M600 88 V96 M600 104 V114 M600 124 V138 M600 148 V160" stroke="rgba(255,201,64,0.8)"/></svg>')


# Gold corner flourish (used only on special cards: intro, boarding pass, upgrade, final screen)
CORNER_SVG = ('<svg viewBox="0 0 60 60" xmlns="http://www.w3.org/2000/svg">'
              '<path d="M4 56 V22 Q4 4 22 4 H56"/>'
              '<path d="M12 46 C12 26 26 12 46 12"/>'
              '<path d="M24 24 m0 -6 a6 6 0 1 1 -6 6 a3.5 3.5 0 1 1 3.5 3.5"/>'
              '<path d="M46 12 q5 -5 10 -1 q-4 5 -10 1 Z"/>'
              '<path d="M12 46 q-5 5 -1 10 q5 -4 1 -10 Z"/>'
              '<circle cx="31" cy="31" r="1.8"/></svg>')


def ornaments():
    return "".join(f'<div class="orn {corner}">{CORNER_SVG}</div>' for corner in ("tl", "tr", "bl", "br"))


def art(svg, css_class):
    return f'<div class="art {css_class}">{svg}</div>'


# ==================== LOOK & FEEL: fonts, airport styling, animations ====================
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Inter:wght@400;600;700&family=Share+Tech+Mono&display=swap');
html, body, p, li, label, input, [data-testid="stMetricValue"], [data-testid="stMetricLabel"], [data-testid="stCaptionContainer"] {font-family:'Inter',sans-serif;}
h1, h2, h3 {font-family:'Barlow Condensed',sans-serif !important; letter-spacing:1px;}

/* Soft sky background instead of flat white */
.stApp {background:linear-gradient(180deg,#E4EDFF 0%,#F4F8FF 35%,#FFFFFF 70%);}
header[data-testid="stHeader"] {background:transparent;}
.block-container, [data-testid="stMainBlockContainer"] {padding-top:2.2rem;}

@keyframes fadeUp{from{opacity:0;transform:translateY(10px);}to{opacity:1;transform:none;}}
@keyframes veil{from{opacity:1;}to{opacity:0;visibility:hidden;}}
@keyframes blink{50%{opacity:0.25;}}
@keyframes flipin{0%{transform:perspective(300px) rotateX(90deg);opacity:0;}60%{transform:perspective(300px) rotateX(-20deg);opacity:1;}100%{transform:perspective(300px) rotateX(0);}}
@keyframes takeoff{0%{transform:translate(0,0) rotate(90deg);}45%{transform:translate(45vw,0) rotate(90deg);}100%{transform:translate(110vw,-220px) rotate(72deg);}}
@keyframes drift{from{transform:translateX(30vw);}to{transform:translateX(-80vw);}}
@keyframes cruise{from{left:0%;}to{left:100%;}}
@keyframes stamp{0%{opacity:0;transform:rotate(-12deg) scale(2.6);}100%{opacity:0.9;transform:rotate(-12deg) scale(1);}}
@keyframes pop{from{transform:scale(0);}to{transform:scale(1);}}

/* Hide Streamlit's own buttons so the game feels like its own world */
header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer {display:none !important;}

/* Seasons: monsoon rain and fog haze */
@keyframes rain{from{background-position:0 0;}to{background-position:0 200px;}}
@keyframes haze{from{background-position:0 0;}to{background-position:100% 0;}}
.rain{position:fixed;inset:0;pointer-events:none;z-index:1;background:repeating-linear-gradient(105deg,rgba(80,100,130,0.07) 0 1px,transparent 1px 16px);background-size:200px 200px;animation:rain 2.5s linear infinite;}
.board{position:relative;overflow:hidden;}
.board.fog::after{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(90deg,rgba(230,236,245,0) 0%,rgba(230,236,245,0.22) 30%,rgba(230,236,245,0.06) 60%,rgba(230,236,245,0.26) 100%);background-size:200% 100%;animation:haze 14s linear infinite alternate;}
.season-chip{font-family:'Share Tech Mono',monospace;font-size:0.75rem;letter-spacing:2px;color:#4A5A7A;background:rgba(255,255,255,0.7);border:1px solid #C9D6F2;border-radius:20px;padding:3px 10px;margin-left:10px;}

/* Gate: decision card and branded metric boxes */
.st-key-decisions{background:#FFFFFF;border-radius:14px;}
[data-testid="stMetric"]{background:#FFFFFF;border-radius:12px;}
[data-testid="stMetricLabel"] p{font-family:'Share Tech Mono',monospace !important;letter-spacing:2px;text-transform:uppercase;font-size:0.72rem !important;color:#6B7A99;}
[data-testid="stMetricValue"]{font-family:'Barlow Condensed',sans-serif !important;font-weight:700;color:#0B1F44;}
[data-testid="stSliderThumbValue"]{font-family:'Share Tech Mono',monospace !important;}

/* Bonus unlock: an on-brand "upgraded" moment instead of balloons */
.upgrade{position:relative;overflow:hidden;margin:14px 0 4px;border-radius:14px;padding:20px 60px;background:linear-gradient(135deg,#0B1F44,#1E4FD8);color:#FFFFFF;opacity:0;animation:fadeUp 0.6s ease-out forwards;}
.upgrade .label{font-family:'Share Tech Mono',monospace;letter-spacing:3px;font-size:0.8rem;color:#FFC940;}
.upgrade .big{font-family:'Barlow Condensed',sans-serif;font-size:2.2rem;font-weight:800;}
.upgrade .msg{color:#EAF0FF;}
.upgrade .stamp, .dusk .stamp{top:50%;margin-top:-28px;color:#FFC940;border-color:#FFC940;}

/* Gold corner flourishes */
.orn{position:absolute;width:46px;height:46px;pointer-events:none;z-index:1;}
.orn svg{width:100%;height:100%;fill:none;stroke:#C9A227;stroke-width:1.6;stroke-linecap:round;}
.orn circle{fill:#C9A227;stroke:none;}
.orn.tl{top:6px;left:6px;}
.orn.tr{top:6px;right:6px;transform:scaleX(-1);}
.orn.bl{bottom:6px;left:6px;transform:scaleY(-1);}
.orn.br{bottom:6px;right:6px;transform:scale(-1,-1);}
.intro{position:relative;}
.intro .orn svg{stroke:#FFC940;}
.intro .orn circle, .upgrade .orn circle, .dusk .orn circle{fill:#FFC940;}
.upgrade .orn svg, .dusk .orn svg{stroke:#FFC940;}

.breakeven{border-radius:10px;padding:10px 14px;margin:6px 0 12px;font-size:0.95rem;color:#0B1F44;border-left:6px solid;}
.breakeven b.n{font-family:'Barlow Condensed',sans-serif;font-size:1.25rem;}

/* Fade between screens: each new screen starts under a sky-coloured veil */
.veil{position:fixed;inset:0;background:#E4EDFF;z-index:999990;pointer-events:none;animation:veil 0.5s ease-out forwards;}

/* Artwork: faint, static, one colour */
.art svg{width:100%;height:auto;fill:none;stroke:#1E4FD8;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;}
.art{opacity:0.16;}
.art.tower{max-width:120px;margin:18px auto 0;}
.art.bells{max-width:320px;margin:0 auto 6px;}
.art.window{max-width:420px;margin:22px auto 0;}
.art.gate-ig{max-width:220px;margin:16px 0 0 auto;}

/* Top bar: brand + journey tracker */
.topbar{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:14px;margin-bottom:22px;animation:fadeUp 0.5s ease-out;}
.brand{display:flex;align-items:center;gap:10px;}
.brand svg{width:30px;height:30px;fill:#0B1F44;transform:rotate(45deg);}
.brand .name{font-family:'Barlow Condensed',sans-serif;font-weight:800;font-size:1.9rem;letter-spacing:2px;color:#0B1F44;}
.brand .sub{color:#6B7A99;font-size:0.85rem;margin-left:4px;}
.journey{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-family:'Share Tech Mono',monospace;font-size:0.8rem;letter-spacing:2px;color:#A9B6D3;}
.journey .done{color:#1E4FD8;}
.journey .now{color:#FFFFFF;background:#1E4FD8;padding:4px 12px;border-radius:20px;}
.journey .sep{width:18px;height:1px;background:#C9D6F2;}

/* Intro scene (full screen) */
.intro{min-height:calc(100vh - 170px);display:flex;flex-direction:column;border-radius:18px;overflow:hidden;background:linear-gradient(180deg,#0B1F44 0%,#1E4FD8 62%,#7FB2FF 100%);color:#FFFFFF;}
.sky{flex:1;min-height:240px;position:relative;}
.cloud{position:absolute;background:rgba(255,255,255,0.18);border-radius:40px;height:18px;animation:drift 16s linear infinite;}
.c1{top:50px;left:60%;width:140px;}
.c2{top:110px;left:20%;width:90px;animation-duration:22s;}
.c3{top:170px;left:78%;width:70px;animation-duration:26s;}
.skyline{position:absolute;left:0;right:0;bottom:0;}
.skyline svg{width:100%;height:auto;display:block;fill:none;stroke:rgba(255,255,255,0.35);stroke-width:2;stroke-linecap:round;stroke-linejoin:round;}
.jet{position:absolute;bottom:14px;left:-60px;width:56px;height:56px;animation:takeoff 3.2s ease-in 0.3s forwards;z-index:2;}
.jet svg{width:100%;height:100%;fill:#FFFFFF;}
.lines{padding:18px 60px 4px;}
.lines div, .rules div{opacity:0;animation:fadeUp 0.8s ease-out forwards;}
.lines .l1{font-family:'Share Tech Mono',monospace;letter-spacing:3px;font-size:0.85rem;color:#FFC940;animation-delay:1.2s;}
.lines .l2{font-family:'Barlow Condensed',sans-serif;font-size:3.2rem;font-weight:800;letter-spacing:1px;animation-delay:2.0s;}
.lines .l3{font-size:1.1rem;color:#EAF0FF;animation-delay:2.7s;}
.rules{padding:8px 60px 34px;color:#FFFFFF;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;}
.rules div{background:rgba(255,255,255,0.10);border-radius:12px;padding:12px 14px;}
.rules div:nth-child(1){animation-delay:3.3s;}
.rules div:nth-child(2){animation-delay:3.6s;}
.rules div:nth-child(3){animation-delay:3.9s;}

/* Departures board */
.board,.pa,.pass,.cabin,.goal,.lastq,.flight,.dusk,.report{animation:fadeUp 0.7s ease-out;}
.board{background:#0B1F44;color:#FFC940;font-family:'Share Tech Mono',monospace;padding:18px 22px;border-radius:14px;letter-spacing:2px;}
.board .head{color:#8FA8D8;font-size:0.85rem;margin-bottom:10px;}
.dep{display:grid;grid-template-columns:1fr 1.1fr 0.9fr 1.6fr;gap:10px;padding:10px 10px;border-bottom:1px solid #1C3366;font-size:1.3rem;}
.dep.labels{font-size:0.78rem;color:#8FA8D8;border-bottom:1px solid #23396B;padding-top:2px;}
.dep.mine{background:#13295A;border-radius:8px;}
.dep.rival{opacity:0;animation:fadeUp 0.5s ease-out forwards;color:#C9D6F2;font-size:1.05rem;}
.board .notices{margin-top:14px;display:flex;gap:28px;flex-wrap:wrap;font-size:1.05rem;}
.flip span{display:inline-block;animation:flipin 0.45s ease-out both;}
.board .alert{animation:blink 0.6s steps(2) 1.4s 3;}

/* Goal tracker */
.goal{background:#FFFFFF;border:1px solid #C9D6F2;border-radius:14px;padding:16px 18px;color:#0B1F44;}
.goal .label{font-family:'Share Tech Mono',monospace;font-size:0.75rem;letter-spacing:2px;color:#6B7A99;}
.goal .big{font-family:'Barlow Condensed',sans-serif;font-size:2.3rem;font-weight:800;line-height:1.1;}
.goal .bar{height:8px;background:#E3E9F7;border-radius:4px;margin:8px 0 4px;}
.goal .bar span{display:block;height:100%;background:#1E4FD8;border-radius:4px;}
.goal .small{font-size:0.85rem;color:#4A5A7A;}
.goal .dots{margin:6px 0 2px;}
.goal .dots span{display:inline-block;width:13px;height:13px;border-radius:50%;border:2px solid #1E4FD8;margin-right:6px;}
.goal .dots span.on{background:#1E4FD8;}
.goal .dots.red span{border-color:#D62828;}
.goal .dots.red span.on{background:#D62828;}
.goal hr{border:none;border-top:1px solid #E3E9F7;margin:12px 0;}

/* Gate */
.pa{background:#EAF0FF;border-left:6px solid #1E4FD8;padding:16px 20px;border-radius:10px;font-size:1.05rem;color:#0B1F44;font-family:'Inter',sans-serif;}
.pa .tag{color:#1E4FD8;font-weight:700;letter-spacing:2px;font-size:0.75rem;}
.pa .extra{margin-top:8px;}
.brief{background:#FFF8E6;border-left:6px solid #FFB020;border-radius:10px;padding:12px 16px;margin-bottom:14px;color:#0B1F44;font-size:0.95rem;}
.brief .tag{font-family:'Share Tech Mono',monospace;letter-spacing:2px;font-size:0.75rem;color:#9A6A00;}
.brief ul{margin:6px 0 0 0;padding-left:18px;}
.lastq{background:#FFFFFF;border:1px solid #C9D6F2;border-radius:10px;padding:10px 14px;font-size:0.92rem;color:#0B1F44;margin-bottom:12px;}
.lastq b{font-family:'Share Tech Mono',monospace;letter-spacing:2px;font-size:0.75rem;color:#6B7A99;font-weight:400;}

/* In flight */
@keyframes overlayout{to{opacity:0;visibility:hidden;}}
.flight-overlay{position:fixed;inset:0;z-index:999991;background:linear-gradient(180deg,#E4EDFF 0%,#FFFFFF 100%);display:flex;align-items:center;justify-content:center;padding:40px;animation:overlayout 0.6s ease-in 3.0s forwards;}
.flight-overlay .flight{width:min(1100px,100%);}
.flight{position:relative;overflow:hidden;background:#0B1F44;color:#FFFFFF;border-radius:16px;padding:44px 32px 150px;}
.flight .row{display:flex;align-items:center;gap:18px;position:relative;z-index:2;}
.flight .code{font-family:'Barlow Condensed',sans-serif;font-size:3rem;font-weight:800;letter-spacing:3px;}
.flight .track{flex:1;position:relative;height:44px;}
.flight .dash{position:absolute;top:50%;left:0;right:0;border-top:2px dashed #8FA8D8;}
.flight .mini{position:absolute;top:50%;left:0;width:38px;height:38px;transform:translate(-50%,-50%) rotate(90deg);animation:cruise 2.6s ease-in-out forwards;}
.flight .mini svg{width:100%;height:100%;fill:#FFC940;}
.flight .status{margin-top:20px;font-family:'Share Tech Mono',monospace;letter-spacing:3px;color:#FFC940;position:relative;z-index:2;}
.flight .sub{margin-top:6px;color:#8FA8D8;position:relative;z-index:2;}
.flight .city{position:absolute;bottom:0;width:300px;}
.flight .city svg{width:100%;height:auto;display:block;fill:none;stroke:rgba(255,255,255,0.22);stroke-width:2;stroke-linecap:round;stroke-linejoin:round;}
.flight .city.left{left:24px;width:90px;}
.flight .city.right{right:24px;}

/* Boarding pass + stamp + arrows */
.pass{position:relative;border:2px dashed #1E4FD8;border-radius:16px;padding:26px 56px;background:#FFFFFF;color:#0B1F44;font-family:'Inter',sans-serif;}
.pass .top{color:#1E4FD8;font-weight:700;letter-spacing:2px;font-size:0.85rem;font-family:'Share Tech Mono',monospace;}
.pass .route{font-family:'Barlow Condensed',sans-serif;font-size:2.6rem;font-weight:800;margin:4px 0;letter-spacing:3px;}
.pass .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-top:14px;}
.pass .label{color:#6B7A99;font-size:0.75rem;letter-spacing:1px;font-family:'Share Tech Mono',monospace;}
.pass .value{font-size:1.15rem;font-weight:700;}
.pass .delta{display:block;font-size:0.8rem;font-weight:600;margin-top:2px;}
.pass .note{margin-top:10px;font-size:0.75rem;color:#6B7A99;}
.stamp{position:absolute;top:52px;right:60px;font-family:'Barlow Condensed',sans-serif;font-weight:800;font-size:2.3rem;letter-spacing:4px;border:4px solid;border-radius:8px;padding:0 14px;opacity:0;animation:stamp 0.35s cubic-bezier(.2,1.6,.4,1) 3.9s forwards;}

/* Seat maps */
.cabin{display:inline-block;max-width:100%;overflow-x:auto;background:#FFFFFF;border:2px solid #C9D6F2;border-radius:70px 18px 18px 70px;padding:14px 20px 14px 44px;}
.seats{display:grid;grid-auto-flow:column;grid-template-rows:repeat(7,11px);grid-auto-columns:11px;gap:3px;}
.cabin.small{border-radius:40px 12px 12px 40px;padding:8px 12px 8px 26px;}
.cabin.small .seats{grid-template-rows:repeat(7,7px);grid-auto-columns:7px;gap:2px;}
.seat{border-radius:3px;background:#E3E9F7;}
.cabin.small .seat{border-radius:2px;}
.seat.on{background:#1E4FD8;}
.seat.pop{animation:pop 0.25s ease-out both;}
.seat.maybe{background:#9DB5EE;}
.gap{background:transparent;}

/* End screen */
.dusk{position:relative;overflow:hidden;border-radius:16px;background:linear-gradient(180deg,#0B1F44 0%,#5B3E8C 55%,#F08A4B 100%);color:#FFFFFF;padding:30px 60px 120px;}
.dusk .label{font-family:'Share Tech Mono',monospace;letter-spacing:3px;font-size:0.8rem;color:#FFC940;}
.dusk .big{font-family:'Barlow Condensed',sans-serif;font-size:3.4rem;font-weight:800;}
.dusk .msg{font-size:1.1rem;color:#EAF0FF;}
.dusk .ground{position:absolute;left:0;right:0;bottom:0;}
.dusk .ground svg{width:100%;height:110px;display:block;}
.report{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:16px;}
.report > div{background:#FFFFFF;border:1px solid #C9D6F2;border-radius:12px;padding:12px 14px;color:#0B1F44;}
.report .label{font-family:'Share Tech Mono',monospace;font-size:0.72rem;letter-spacing:2px;color:#6B7A99;}
.report .value{font-size:1.2rem;font-weight:700;margin-top:2px;}
.lesson{margin-top:14px;background:#EAF0FF;border-left:6px solid #1E4FD8;border-radius:10px;padding:14px 18px;color:#0B1F44;}
</style>""", unsafe_allow_html=True)


# ==================== SCREEN PIECES ====================
# MY DESIGN: each quarter has its own time of day, so the player feels the season before reading numbers
SEASON_LOOKS = {"jan-mar": {"label": "DAWN", "top": "#FFE3D1",
                            "sky": "linear-gradient(180deg,#FFE3D1 0%,#F3EEFF 30%,#FFFFFF 70%)", "rain": False},
                "apr-jun": {"label": "MIDDAY", "top": "#CFE6FF",
                            "sky": "linear-gradient(180deg,#CFE6FF 0%,#EEF6FF 35%,#FFFFFF 70%)", "rain": False},
                "jul-sep": {"label": "MONSOON", "top": "#CBD3DF",
                            "sky": "linear-gradient(180deg,#CBD3DF 0%,#E8ECF2 35%,#F7F8FA 70%)", "rain": True},
                "oct-dec": {"label": "EVENING", "top": "#F3D3C4",
                            "sky": "linear-gradient(180deg,#F3D3C4 0%,#E6DDF3 30%,#FFFFFF 70%)", "rain": False}}
DEFAULT_LOOK = {"label": "", "top": "#E4EDFF", "sky": "linear-gradient(180deg,#E4EDFF 0%,#F4F8FF 35%,#FFFFFF 70%)",
                "rain": False}


def season_look(name):
    return SEASON_LOOKS.get(name.replace("–", "-").strip().lower(), DEFAULT_LOOK)


def scene(look):
    # Paints this quarter's sky behind the page, plus gentle rain in the monsoon
    html = f"<style>.stApp{{background:{look['sky']};}}</style>"
    if look["rain"]:
        html += '<div class="rain"></div>'
    st.markdown(html, unsafe_allow_html=True)


def veil(colour):
    # A new key each screen makes the veil play again, so every screen fades in
    key = f"{st.session_state.phase}-{st.session_state.round}-{st.session_state.result}"
    st.markdown(f'<div class="veil" data-k="{key}" style="background:{colour}"></div>', unsafe_allow_html=True)


def topbar(step, chip=""):
    # Brand on the left, journey tracker on the right (step: 1 Departures ... 4 Arrivals, 5 all done)
    names = ["TERMINAL", "DEPARTURES", "GATE", "IN FLIGHT", "ARRIVALS"]
    chip_html = f'<span class="season-chip">{chip}</span>' if chip else ""
    parts = [f'<div class="topbar"><div class="brand">{PLANE_SVG}<span class="name">MAHAL AIRWAYS</span>'
             f'<span class="sub">Airline CEO Simulation</span>{chip_html}</div><div class="journey">']
    for i, name in enumerate(names):
        css = "done" if i < step else ("now" if i == step else "")
        if i > 0:
            parts.append('<span class="sep"></span>')
        parts.append(f'<span class="{css}">{name}</span>')
    parts.append('</div></div>')
    st.markdown("".join(parts), unsafe_allow_html=True)


def flip_text(text, start_ms):
    # Each character flips in one after another, like a split-flap board
    out = []
    for j, ch in enumerate(text):
        shown = "&nbsp;" if ch == " " else ch
        out.append(f'<span style="animation-delay:{start_ms + j * 35}ms">{shown}</span>')
    return "".join(out)


def rival_flights(event, fog_on):
    # Fictional rival flights so the board feels like a real airport; they react to the same events
    rivals = [["SL 204", "BOM", "06:10", "ON TIME", "#3DDC84"],
              ["VR 318", destination, "06:35", "ON TIME", "#3DDC84"],
              ["AQ 512", "MAA", "07:05", "ON TIME", "#3DDC84"],
              ["SL 611", "CCU", "07:40", "ON TIME", "#3DDC84"]]
    rivals = [r for r in rivals if r[1] != origin][:3]
    for r in rivals:
        if r[1] == destination and fog_on:
            r[3], r[4] = "FOG DELAY", "#FFB020"
        elif r[1] == destination and event["name"] == "Rival price war":
            r[3], r[4] = "SALE FARE", "#FF5A5A"
    if event["name"] == "Operational disruption":
        rivals[-1][3], rivals[-1][4] = "CANCELLED", "#FF5A5A"
    elif event["name"] == "Engine defect groundings":
        rivals[-1][3], rivals[-1][4] = "DELAYED", "#FFB020"
    return rivals


def board_html(round_no, limit, bonus, season_name, event, fog_on, support_on):
    # Departures board: my flight on top (flips in), rival flights below, notices at the bottom
    alert = event["status"] != "ON TIME"
    head = f"DEPARTURES · {origin} · {season_name.upper()} · ROUND {round_no}/{limit}{' · BONUS' if bonus else ''}"
    parts = [f'<div class="board{" fog" if fog_on else ""}"><div class="head">{head}</div>',
             '<div class="dep labels"><span>FLIGHT</span><span>TO</span><span>TIME</span><span>STATUS</span></div>',
             '<div class="dep mine">',
             f'<span class="flip">{flip_text(f"MA{100 + round_no}", 0)}</span>',
             f'<span class="flip">{flip_text(destination, 150)}</span>',
             f'<span class="flip">{flip_text("05:40", 300)}</span>',
             f'<span class="flip{" alert" if alert else ""}" style="color:{event["status_color"]}">'
             f'{flip_text(event["status"], 450)}</span></div>']
    for i, (code, to, dep_time, status, colour) in enumerate(rival_flights(event, fog_on)):
        parts.append(f'<div class="dep rival" style="animation-delay:{0.9 + i * 0.15}s"><span>{code}</span>'
                     f'<span>{to}</span><span>{dep_time}</span><span style="color:{colour}">{status}</span></div>')
    notices = []
    if fog_on:
        notices.append(f'<span class="flip alert" style="color:#FFB020">{flip_text(fog["status"], 1200)}</span>')
    if support_on:
        notices.append(f'<span class="flip alert" style="color:#7FB2FF">'
                       f'{flip_text("GOVT SUPPORT: " + money(support_rule["cash"]), 1200)}</span>')
    if notices:
        parts.append(f'<div class="notices">{"".join(notices)}</div>')
    parts.append('</div>')
    return "".join(parts)


def goal_html(round_no, limit, bonus):
    # Shows what the player is aiming for, including the "3 profitable quarters" rule
    cash = st.session_state.cash
    history = st.session_state.history
    target = win_cash if bonus else unlock_cash
    by_round = max_rounds if bonus else normal_rounds
    progress = max(0, min(1, cash / target)) * 100
    parts = ['<div class="goal">',
             '<div class="label">CASH</div>',
             f'<div class="big">{money(cash)}</div>',
             f'<div class="bar"><span style="width:{progress:.0f}%"></span></div>',
             f'<div class="small">Target: <b>{money(target)}</b> by round {by_round}</div><hr>']
    if not bonus:
        profitable = sum(1 for row in history if row["Profit"] > 0)
        dots = "".join(f'<span class="{"on" if i < profitable else ""}"></span>' for i in range(unlock_profitable_rounds))
        parts.append(f'<div class="label">PROFITABLE QUARTERS</div><div class="dots">{dots}</div>'
                     f'<div class="small">{min(profitable, unlock_profitable_rounds)} of {unlock_profitable_rounds} needed '
                     f'to unlock the bonus rounds</div>')
    else:
        losing = sum(1 for row in history if row["Round"] > normal_rounds and row["Profit"] <= 0)
        dots = f'<span class="{"on" if losing >= 1 else ""}"></span>'
        parts.append(f'<div class="label">LOSING BONUS QUARTERS</div><div class="dots red">{dots}</div>'
                     f'<div class="small">{losing} used of 1 allowed</div>')
    parts.append(f'<hr><div class="label">QUARTERS FLOWN</div><div class="small">{round_no - 1} of {limit}</div></div>')
    return "".join(parts)


def intro_html():
    # Opening scene: plane takes off over the airport, greeting appears line by line, then the rules
    return (f'<div class="intro">{ornaments()}<div class="sky"><div class="cloud c1"></div><div class="cloud c2"></div>'
            f'<div class="cloud c3"></div><div class="skyline">{SKYLINE_SVG}</div>'
            f'<div class="jet">{PLANE_SVG}</div></div>'
            '<div class="lines">'
            f'<div class="l1">{origin} · GATE A1 · 05:40 · FLIGHT MA101</div>'
            '<div class="l2">Welcome aboard, CEO.</div>'
            f'<div class="l3">Mahal Airways has one {aircraft}, one route ({origin} to {destination}) '
            f'and {money(starting_cash)} in the bank. The rest is up to you.</div></div>'
            '<div class="rules">'
            '<div><b>Each round is one quarter.</b> Read the departures board, listen to your captain, '
            'then set your fare and marketing budget.</div>'
            '<div><b>Forecasts are never exact.</b> You only see the real result after you land.</div>'
            f'<div><b>Reach {money(unlock_cash)} by round 6</b> to unlock bonus rounds. '
            f'<b>Reach {money(win_cash)} by round 10</b> to win.</div>'
            '</div></div>')


def flight_html(round_no, reveal):
    # Full-screen in-flight scene that covers arrivals for `reveal` seconds, then fades away
    return (f'<div class="flight-overlay" style="animation-delay:{reveal}s"><div class="flight"><div class="row">'
            f'<div class="code">{origin}</div>'
            f'<div class="track"><div class="dash"></div>'
            f'<div class="mini" style="animation-duration:{max(reveal - 0.4, 0.8)}s">{PLANE_SVG}</div></div>'
            f'<div class="code">{destination}</div></div>'
            f'<div class="status">IN FLIGHT · MA{100 + round_no} · CRUISING AT 37,000 FT</div>'
            '<div class="sub">Counting passengers and adding up the quarter...</div>'
            f'<div class="city left">{TOWER_SVG}</div><div class="city right">{DELHI_SVG}</div></div></div>')


def delta_html(now, before, good_when_up=True, as_money=True):
    # Up/down arrow compared with last quarter
    diff = now - before
    if abs(diff) < 1:
        return '<span class="delta" style="color:#6B7A99">no change</span>'
    up = diff > 0
    colour = "#1B8A3A" if up == good_when_up else "#D62828"
    text = money(abs(diff)) if as_money else f"{abs(diff):,.0f}"
    return f'<span class="delta" style="color:{colour}">{"▲" if up else "▼"} {text}</span>'


def pass_html(last, prev, reveal):
    # Boarding pass with a PROFIT / LOSS stamp and arrows compared with last quarter
    profit_colour = "#1B8A3A" if last["profit"] > 0 else "#D62828"
    verdict = "PROFIT" if last["profit"] > 0 else "LOSS"

    def arrow(key, history_key, good_when_up=True, as_money=True):
        return delta_html(last[key], prev[history_key], good_when_up, as_money) if prev else ""

    items = [("QUARTER", last["season"], ""),
             ("PASSENGERS / FLIGHT", f"{last['passengers']}/{seats}", arrow("passengers", "Passengers", True, False)),
             ("REVENUE", money(last["revenue"]), arrow("revenue", "Revenue")),
             ("COSTS (INCL. MARKETING)", money(last["costs"]), arrow("costs", "Costs", good_when_up=False)),
             ("SUPPORT", money(last["support_cash"]), ""),
             ("CASH NOW", money(last["cash"]), "")]
    parts = [f'<div class="pass">{ornaments()}',
             f'<div class="stamp" style="color:{profit_colour};border-color:{profit_colour};'
             f'animation-delay:{reveal + 0.9}s">{verdict}</div>',
             f'<div class="top">MAHAL AIRWAYS · BOARDING PASS · FLIGHT MA{100 + last["round"]}</div>',
             f'<div class="route">{origin} → {destination}</div>',
             f'<div class="label">QUARTER PROFIT</div><div class="value" style="font-size:1.8rem;color:{profit_colour}">'
             f'{money(last["profit"])}</div>{arrow("profit", "Profit")}',
             '<div class="grid">']
    for label, value, change in items:
        parts.append(f'<div><div class="label">{label}</div><div class="value">{value}</div>{change}</div>')
    parts.append('</div>')
    if prev:
        parts.append('<div class="note">Arrows compare with last quarter.</div>')
    parts.append('</div>')
    return "".join(parts)


def seat_map_html(filled, maybe_to=0, small=False, start_ms=0):
    # Mini cabin: 6 seats per row (3 + aisle + 3), filled front to back
    rows = math.ceil(seats / 6)
    parts = [f'<div class="cabin{" small" if small else ""}"><div class="seats">']
    for r in range(rows):
        for position in range(7):
            if position == 3:
                parts.append('<span class="gap"></span>')     # the aisle
                continue
            n = r * 6 + (position if position < 3 else position - 1)
            if n >= seats:
                parts.append('<span class="gap"></span>')     # no seat here (last row)
            elif n < filled:
                if small:
                    parts.append('<span class="seat on"></span>')
                else:
                    parts.append(f'<span class="seat on pop" style="animation-delay:{start_ms + n * 4}ms"></span>')
            elif n < maybe_to:
                parts.append('<span class="seat maybe"></span>')
            else:
                parts.append('<span class="seat"></span>')
    parts.append('</div></div>')
    return "".join(parts)


def upgrade_html(delay):
    # On-brand moment for unlocking the bonus rounds
    return (f'<div class="upgrade" style="animation-delay:{delay}s">{ornaments()}'
            f'<div class="stamp" style="animation-delay:{delay + 0.5}s">UPGRADED</div>'
            '<div class="label">BONUS ROUNDS UNLOCKED</div>'
            '<div class="big">Four more quarters.</div>'
            f'<div class="msg">Reach {money(win_cash)} by round 10, with no more than one losing bonus quarter.</div>'
            '</div>')


def dusk_html(result):
    messages = {"bankrupt": "Mahal Airways ran out of cash and can no longer operate.",
                "survived": "You survived 6 rounds, but didn't grow enough to unlock the bonus rounds.",
                "bonus_finish": "You made it through the bonus rounds, but missed the ultimate prize.",
                "ultimate": f"Ultimate victory! 10 rounds, {money(win_cash)}+, and no more than one losing bonus quarter."}
    titles = {"bankrupt": "BANKRUPT", "survived": "LANDED", "bonus_finish": "LANDED", "ultimate": "ULTIMATE VICTORY"}
    return (f'<div class="dusk">{ornaments()}'
            + (f'<div class="stamp" style="animation-delay:0.6s">WINNER</div>' if result == "ultimate" else '')
            + f'<div class="label">FINAL ARRIVAL · {titles[result]}</div>'
            f'<div class="big">{money(st.session_state.cash)}</div>'
            f'<div class="msg">{messages[result]}</div>'
            f'<div class="ground">{DUSK_SVG}</div></div>')


def report_html():
    # "Annual report": the whole game in a few numbers, plus one lesson
    history = st.session_state.history
    best = max(history, key=lambda row: row["Profit"])
    worst = min(history, key=lambda row: row["Profit"])
    total_pax = sum(row["Passengers"] * row["Flights"] for row in history)
    avg_fill = sum(row["Passengers"] for row in history) / len(history) / seats
    profitable = [row for row in history if row["Profit"] > 0]
    losing = [row for row in history if row["Profit"] <= 0]
    cells = [("QUARTERS FLOWN", str(len(history))),
             ("PROFITABLE QUARTERS", f"{len(profitable)} of {len(history)}"),
             ("BEST QUARTER", f"Round {best['Round']}: {money(best['Profit'])}"),
             ("WORST QUARTER", f"Round {worst['Round']}: {money(worst['Profit'])}"),
             ("AVERAGE SEATS FILLED", f"{avg_fill:.0%}"),
             ("PASSENGERS CARRIED", f"{total_pax:,}")]
    parts = ['<div class="report">']
    for label, value in cells:
        parts.append(f'<div><div class="label">{label}</div><div class="value">{value}</div></div>')
    parts.append('</div>')
    # One lesson, worked out from the player's own flight log
    full_plane_fare = cost_per_flight / seats   # lowest fare that pays for a completely full flight
    lesson = None
    quiet = min(seasons, key=lambda q: q["demand"])     # the quietest season in data.json
    losing_seasons = [seasons[(row["Round"] - 1) % 4]["name"] for row in losing]
    if losing and all(same_season(name, quiet["name"]) for name in losing_seasons):
        lesson = (f"Every one of your losing quarters was in {quiet['name']}, the quietest season "
                  f"(demand {abs(quiet['demand'] - 1) * 100:.0f}% below average). Even a full plane struggles "
                  f"to cover {money(cost_per_flight)} per flight then, so aim to lose as little as possible.")
    if lesson is None and profitable and losing:
        win_pax = sum(row["Passengers"] for row in profitable) / len(profitable)
        lose_pax = sum(row["Passengers"] for row in losing) / len(losing)
        if win_pax > lose_pax:
            lesson = (f"Your profitable quarters averaged {win_pax:.0f} passengers per flight; your losing quarters "
                      f"averaged {lose_pax:.0f}. Every flight costs {money(cost_per_flight)} to fly, full or empty.")
    cheap = [row for row in losing if row["Fare"] < full_plane_fare]
    if lesson is None and cheap:
        lesson = (f"Even a completely full plane only pays for itself if the fare is at least ₹{full_plane_fare:,.0f} "
                  f"({money(cost_per_flight)} per flight ÷ {seats} seats). Losing quarters priced below that: {len(cheap)}.")
    if lesson:
        parts.append(f'<div class="lesson"><b>Lesson from your flight log:</b> {lesson}</div>')
    return "".join(parts)


def breakeven_html(fare, flight_cost, ad_spend, flights, low, high):
    # How many passengers each flight needs to pay for itself at this fare (marketing spread over the flights)
    cost_each = flight_cost + (ad_spend / flights if flights else 0)
    needed = math.ceil(cost_each / fare)
    if needed > seats:
        colour, bg = "#D62828", "#FDECEC"
        text = (f"At ₹{fare:,}, even a completely full plane can't pay for a flight "
                f"({money(cost_each)} per flight, including marketing).")
    else:
        if low >= needed:
            colour, bg, verdict = "#1B8A3A", "#EAF7EE", "Your forecast is above this line."
        elif high >= needed:
            colour, bg, verdict = "#B7791F", "#FFF6E5", "Your forecast is close to this line: it could go either way."
        else:
            colour, bg, verdict = "#D62828", "#FDECEC", "Your forecast is below this line."
        text = (f"At ₹{fare:,} you need <b class='n'>{needed} passengers</b> per flight to cover its "
                f"{money(cost_each)} cost (including marketing). {verdict}")
    return f'<div class="breakeven" style="border-color:{colour};background:{bg}">{text}</div>'


def briefing_html():
    # First-flight briefing: shown in round 1 only, worked out from the model's own numbers
    break_even = cost_per_flight / base_fare           # passengers needed at the usual fare
    return ('<div class="brief"><div class="tag">FIRST FLIGHT BRIEFING</div><ul>'
            f'<li>Every flight costs <b>{money(cost_per_flight)}</b> to fly, whether it is full or half empty.</li>'
            f'<li>At the usual fare of ₹{base_fare:,}, you need about <b>{math.ceil(break_even)} passengers</b> per flight '
            'just to break even.</li>'
            '<li>Lower fares fill more seats; higher fares earn more per seat. Watch the cabin on the right as you '
            'move the slider.</li>'
            '<li>Marketing brings in extra travellers, but it costs money before you see any back.</li>'
            '</ul></div>')


# ==================== EVENT LOGIC (my design) ====================
def same_season(a, b):
    # Treats "Jan–Mar" and "Jan-Mar" as the same name
    return a.replace("–", "-").strip().lower() == b.replace("–", "-").strip().lower()


def allowed_in(item, season_name):
    # An event with a "seasons" list can only happen in those quarters
    if "seasons" not in item:
        return True
    return any(same_season(s, season_name) for s in item["seasons"])


def roll_quarter(round_no):
    # Picks this quarter's event, fog and government support
    season_name = seasons[(round_no - 1) % 4]["name"]
    previous = st.session_state.event["name"] if st.session_state.event else None

    # MY RULE: no same event twice in a row, and seasonal events only in their seasons
    options = [e for e in events if e["name"] != previous and allowed_in(e, season_name)]
    weights = [e["weight"] for e in options]
    st.session_state.event = random.choices(options, weights=weights)[0]

    # MY RULE: winter fog can stack on top of any event (repeats allowed)
    st.session_state.fog = allowed_in(fog, season_name) and random.random() < fog["chance"]

    # MY RULE: government support arrives after a run of losing quarters (once per run)
    n = support_rule["losing_quarters_in_a_row"]
    recent = st.session_state.history[-n:]
    st.session_state.support = (len(recent) == n
                                and all(row["Profit"] <= 0 for row in recent)
                                and all(row["Support"] == 0 for row in recent))


def effects(item):
    # Turns an event's multipliers into plain words, straight from data.json
    parts = []
    if item["demand"] != 1:
        parts.append(f"{'cut' if item['demand'] < 1 else 'raised'} demand by {pct(item['demand'])}")
    if item["fuel"] != 1:
        parts.append(f"raised fuel costs by {pct(item['fuel'])}")
    if item["cost"] != 1:
        parts.append(f"{'raised' if item['cost'] > 1 else 'cut'} costs per flight by {pct(item['cost'])}")
    if item["flights"] != 1:
        parts.append(f"cut your flights by {pct(item['flights'])}")
    if item["cash"] > 0:
        parts.append(f"added {money(item['cash'])} to your cash")
    return " and ".join(parts)


def explain(last):
    # "Why did this happen?": plain-language reasons from my model
    reasons = []
    change = (last["season_demand"] - 1) * 100
    if abs(change) <= 2:
        reasons.append(f"{last['season']} is a normal season for travel.")
    elif change > 0:
        reasons.append(f"{last['season']} is a busy season: demand was {change:.0f}% above average.")
    else:
        reasons.append(f"{last['season']} is a quiet season: demand was {abs(change):.0f}% below average.")
    ev = last["event"]
    if effects(ev):
        reasons.append(f"**{ev['name']}** {effects(ev)}.")
    if last["fog"]:
        reasons.append(f"**Winter fog** over Delhi cut your flights by {pct(fog['flights'])}.")
    if last["support"]:
        reasons.append(f"**Government support** added {money(support_rule['cash'])} after "
                       f"{support_rule['losing_quarters_in_a_row']} losing quarters in a row.")
    load = last["passengers"] / seats
    if last["passengers"] >= seats:
        reasons.append("Your plane was completely full, so some travellers couldn't get a seat. "
                       "A higher fare might have earned more (**spill**).")
    elif load < 0.80:
        reasons.append(f"Only {load:.0%} of seats were filled. A lower fare might have filled more of them (**spoilage**).")
    if last["marketing"] > 1.5 * reference_ad_budget:
        reasons.append("Your marketing spend was well above the reference budget, so each extra rupee "
                       "brought back less (**diminishing returns**).")
    return reasons


def flight_log():
    # Charts and the full table, tucked away for players who want the detail
    if st.session_state.history:
        st.markdown("**Cash over time**")
        st.line_chart(pd.DataFrame(st.session_state.history), x="Round", y="Cash")
        table = pd.DataFrame(st.session_state.history)
        for col in ["Marketing", "Revenue", "Costs", "Support", "Profit", "Cash"]:
            table[col] = table[col].apply(money)
        st.dataframe(table, hide_index=True)


# ==================== GAME STATE ====================
def new_game(first_time=False):
    st.session_state.round = 1
    st.session_state.cash = starting_cash
    st.session_state.history = []        # one row per finished round
    st.session_state.event = None
    st.session_state.last = None         # last quarter's actual result
    st.session_state.outcome = None      # decided when flying, shown after arrival
    st.session_state.result = None       # None = still playing
    st.session_state.phase = "welcome" if first_time else "board"
    roll_quarter(1)


if "round" not in st.session_state:
    new_game(first_time=True)

round_no = st.session_state.round
season = seasons[(round_no - 1) % 4]
season_name = season["name"]
season_demand = season["demand"]
event = st.session_state.event
fog_on = st.session_state.fog
support_on = st.session_state.support
limit = normal_rounds if round_no <= normal_rounds else max_rounds
bonus = round_no > normal_rounds

# ==================== SCREEN ====================
phase = st.session_state.phase
result = st.session_state.result
look = season_look(season_name)
in_play = result is None and phase in ("board", "gate", "arrival")
veil(look["top"] if in_play else DEFAULT_LOOK["top"])
if in_play:
    scene(look)
chip = f"{season_name.upper()} · {look['label']}" if look["label"] else season_name.upper()

if result is not None:
    # ---------- End screen: runway at dusk + annual report ----------
    topbar(5)
    st.markdown(dusk_html(result), unsafe_allow_html=True)
    st.markdown(report_html(), unsafe_allow_html=True)
    st.write("")
    with st.expander("Your flight log", icon=":material/menu_book:"):
        flight_log()
    if st.button("Play again", type="primary", icon=":material/replay:"):
        new_game()
        st.rerun()

elif phase == "welcome":
    # ---------- Stage 0: full-screen intro scene ----------
    st.markdown("<style>.block-container, [data-testid='stMainBlockContainer'] {padding-top:1rem;}"
                ".stButton{opacity:0;animation:fadeUp 0.6s ease-out 4.3s forwards;}</style>",
                unsafe_allow_html=True)
    st.markdown(intro_html(), unsafe_allow_html=True)
    st.write("")
    if st.button("Enter the terminal", type="primary", icon=":material/badge:"):
        st.session_state.phase = "board"
        st.rerun()

elif phase == "board":
    # ---------- Stage 1: departures board + goal tracker ----------
    topbar(1, chip)
    left, right = st.columns([2.3, 1], gap="large")
    with left:
        st.markdown(board_html(round_no, limit, bonus, season_name, event, fog_on, support_on),
                    unsafe_allow_html=True)
        st.write("")
        if st.button("Proceed to your gate", type="primary", icon=":material/directions_walk:"):
            st.session_state.phase = "gate"
            st.rerun()
    with right:
        st.markdown(art(BELLS_SVG, "bells") + goal_html(round_no, limit, bonus) + art(TOWER_SVG, "tower"),
                    unsafe_allow_html=True)

elif phase == "gate":
    # ---------- Stage 2: gate, captain's announcement + decisions ----------
    topbar(2, chip)
    extra = ""
    if fog_on:
        extra += f'<div class="extra">{fog["text"]}</div>'
    if support_on:
        extra += f'<div class="extra">{support_rule["text"]}</div>'
    st.markdown(f'<div class="pa"><div class="tag">CAPTAIN\'S ANNOUNCEMENT · {season_name.upper()} · '
                f'CASH {money(st.session_state.cash)}</div>'
                f'<b>Ladies and gentlemen, this is your captain speaking.</b><br>{event["text"]}{extra}</div>',
                unsafe_allow_html=True)
    st.write("")
    left, right = st.columns([1, 1.1], gap="large")

    decisions = left.container(border=True, key="decisions")
    with decisions:
        st.markdown("**Your decisions**")
        if round_no == 1:
            st.markdown(briefing_html(), unsafe_allow_html=True)
        if st.session_state.history:
            prev = st.session_state.history[-1]
            outcome_word = "profit" if prev["Profit"] > 0 else "loss"
            st.markdown(f'<div class="lastq"><b>LAST QUARTER</b><br>Fare ₹{prev["Fare"]:,} · '
                        f'{prev["Passengers"]}/{seats} passengers · {outcome_word} {money(prev["Profit"])}</div>',
                        unsafe_allow_html=True)
        new_fare = st.slider("Set your fare (₹)", min_value=5000, max_value=15000,
                             value=base_fare, step=100,
                             help=f"Your ticket price. The usual fare on this route is ₹{base_fare:,}. "
                                  "Lower fares fill more seats; higher fares earn more from each seat.")
        ad_crore = st.slider("Marketing budget this quarter (₹ crore)", min_value=0.0, max_value=10.0,
                             value=0.0, step=0.25,
                             help=f"Advertising for this quarter. It brings in extra travellers, but each extra "
                                  f"crore brings back less than the one before. A typical airline budget here is "
                                  f"about {money(reference_ad_budget)}.")
    ad_spend = ad_crore * 10_000_000   # crore → rupees; the slider can't go below 0

    # ---------- My marketing model ----------
    marketing_boost = (1 + ad_spend / reference_ad_budget) ** ad_elasticity   # ₹0 → exactly 1.0

    # ---------- My pricing model: FORECAST only ----------
    demand = season_demand * event["demand"] * marketing_boost
    price_change = (new_fare - base_fare) / base_fare
    passenger_change = elasticity * price_change
    forecast = base_passengers * demand * (1 + passenger_change)

    low = round(max(0, min(forecast * (1 - demand_variation), seats)))
    high = round(max(0, min(forecast * (1 + demand_variation), seats)))

    # ---------- My cost model: named costs per flight ----------
    flight_costs = {}
    for name, amount in cost_split.items():
        if name == "Fuel":
            amount = amount * event["fuel"]      # fuel events hit only the fuel slice
        flight_costs[name] = amount * event["cost"]
    flight_cost = sum(flight_costs.values())
    fog_cut = fog["flights"] if fog_on else 1
    flights = round(flights_per_quarter * event["flights"] * fog_cut)

    with right:
        st.markdown("**Forecast**")
        st.metric("Passengers per flight", f"{low}–{high} / {seats}", border=True,
                  help=f"How many of the {seats} seats should be filled on each flight. "
                       "The real number can land anywhere in this range.")
        st.markdown(seat_map_html(low, high, small=True), unsafe_allow_html=True)
        st.caption("Dark blue: seats you expect to fill. Light blue: might fill. Grey: likely empty.")
        st.markdown(breakeven_html(new_fare, flight_cost, ad_spend, flights, low, high), unsafe_allow_html=True)
        m1, m2 = st.columns(2)
        m1.metric("Marketing boost", f"+{(marketing_boost - 1) * 100:.1f}%", border=True,
                  help="How much extra demand your marketing creates this quarter.")
        m2.metric("Flights this quarter", flights, border=True,
                  help="How many flights you can operate. Groundings, crew disruption and fog cut this number.")
        with st.expander(f"Where does the money go? Cost per flight: {money(flight_cost)}",
                         icon=":material/payments:"):
            cost_table = pd.DataFrame({"Cost per flight (₹)": flight_costs})
            st.bar_chart(cost_table, horizontal=True)
            st.caption("Cost shares from IndiGo's FY26 Consolidated Statement of Profit and Loss.")

    with decisions:
        st.caption("Forecasts are never exact. You'll see the real result after you fly.")
        clicked = st.button("Board and take off", type="primary", icon=":material/flight_takeoff:")
    with left:
        st.markdown(art(WINDOW_SVG, "window"), unsafe_allow_html=True)

    if clicked:
        # Actual demand lands somewhere inside the forecast range
        actual = forecast * random.uniform(1 - demand_variation, 1 + demand_variation)
        passengers = round(max(0, min(actual, seats)))

        revenue = passengers * new_fare * flights
        costs = flight_cost * flights + ad_spend
        support_cash = event["cash"] + (support_rule["cash"] if support_on else 0)
        quarter_profit = revenue - costs + support_cash

        label = event["name"] + (" + fog" if fog_on else "") + (" + support" if support_on else "")
        st.session_state.cash += quarter_profit
        st.session_state.last = {"round": round_no, "season": season_name, "season_demand": season_demand,
                                 "event": event, "fog": fog_on, "support": support_on,
                                 "fare": new_fare, "flights": flights,
                                 "marketing": ad_spend, "passengers": passengers,
                                 "revenue": revenue, "costs": costs, "support_cash": support_cash,
                                 "profit": quarter_profit, "cash": st.session_state.cash}
        st.session_state.history.append(
            {"Round": round_no, "Event": label, "Fare": new_fare, "Marketing": ad_spend,
             "Passengers": passengers, "Flights": flights, "Revenue": revenue, "Costs": costs,
             "Support": support_cash, "Profit": quarter_profit, "Cash": st.session_state.cash})

        cash = st.session_state.cash
        history = st.session_state.history
        profitable_rounds = sum(1 for row in history if row["Profit"] > 0)

        outcome = None
        if cash <= 0:
            outcome = "bankrupt"
        elif round_no == normal_rounds:
            if not (cash >= unlock_cash and profitable_rounds >= unlock_profitable_rounds):
                outcome = "survived"
        elif round_no == max_rounds:
            bonus_rows = [row for row in history if row["Round"] > normal_rounds]
            losing_bonus_rounds = sum(1 for row in bonus_rows if row["Profit"] <= 0)
            bonus_ok = losing_bonus_rounds <= 1   # MY RULE: at most one losing bonus round
            outcome = "ultimate" if (cash >= win_cash and bonus_ok) else "bonus_finish"

        st.session_state.outcome = outcome
        st.session_state.phase = "arrival"
        st.rerun()

elif phase == "arrival":
    # ---------- Stage 3 + 4: in-flight scene, then arrivals (boarding pass + cabin + why) ----------
    reveal = flight_scene_long if round_no <= 2 else flight_scene_short
    st.markdown(flight_html(round_no, reveal), unsafe_allow_html=True)
    topbar(4, chip)
    last = st.session_state.last
    outcome = st.session_state.outcome
    history = st.session_state.history
    prev = history[-2] if len(history) >= 2 else None
    st.markdown(pass_html(last, prev, reveal), unsafe_allow_html=True)
    if round_no == normal_rounds and outcome is None:
        st.markdown(upgrade_html(reveal + 1.2), unsafe_allow_html=True)
    st.write("")

    left, right = st.columns([1.15, 1], gap="large")
    with left:
        st.markdown("**Your cabin this quarter**")
        st.markdown(seat_map_html(last["passengers"], start_ms=int(reveal * 1000) + 300), unsafe_allow_html=True)
        empty = seats - last["passengers"]
        if empty > 0:
            st.caption(f"{empty} empty seats on every one of your {last['flights']} flights. At your fare, "
                       f"those seats were worth {money(empty * last['fare'] * last['flights'])} this quarter.")
        else:
            st.caption("Every seat was filled. Some travellers were turned away.")
    with right:
        reasons = explain(last)
        if reasons:
            st.markdown("**Why did this happen?**\n" + "\n".join(f"- {r}" for r in reasons))
        st.markdown(art(INDIA_GATE_SVG, "gate-ig"), unsafe_allow_html=True)

    if outcome:
        clicked = st.button("See final results", type="primary", icon=":material/flag:")
    else:
        clicked = st.button("Next quarter", type="primary", icon=":material/luggage:")
    with st.expander("Flight log: cash over time and every quarter", icon=":material/menu_book:"):
        flight_log()
    if clicked:
        if outcome:
            st.session_state.result = outcome
        else:
            st.session_state.round += 1
            roll_quarter(st.session_state.round)
            st.session_state.phase = "board"
        st.rerun()