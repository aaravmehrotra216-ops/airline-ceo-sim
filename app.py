import random
import pandas as pd
import streamlit as st
st.set_page_config(page_title="Airline CEO Simulation", layout="wide") 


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


# ==================== RESEARCH INPUTS ====================
route = "BLR-DEL"
seats = 232                # IndiGo A321neo, all-economy
base_fare = 9990           # avg fare from IndiGo FY26 RASK
base_load_factor = 0.85    # rounded from IndiGo FY26 load factor 84.6%
elasticity = -1.33         # InterVISTAS: route base -1.4 x Intra Asia 0.95
cost_per_flight = 1972000  # IndiGo CASK 5.00 x 232 seats x 1,700 km
flights_per_quarter = 360  # 1 A321neo x ~4 flights/day x 90 days

base_passengers = seats * base_load_factor

# ==================== GAME RULES (my design) ====================
starting_cash = 100_000_000   # ₹10 crore
normal_rounds = 6
max_rounds = 10
unlock_cash = 200_000_000     # 2x starting cash by round 6
unlock_profitable_rounds = 3
win_cash = 300_000_000        # 3x starting cash by round 10

# Seasonal demand, from DGCA domestic traffic 2025 (whole market, quarter ÷ average quarter)
seasons = [
    ("Jan–Mar", 1.04),
    ("Apr–Jun", 1.01),
    ("Jul–Sep", 0.92),   # monsoon
    ("Oct–Dec", 1.04),
]

# Random events (sources in my research table)
events = [
    {"icon": "⛽", "name": "Jet fuel price rise",
     "text": "A global oil shock pushes up jet fuel prices. Every flight costs more this quarter.",
     "demand": 1.00, "cost": 1.025, "flights": 1.00, "cash": 0},       # ATF April step x IndiGo fuel share 29.6%
    {"icon": "🔧", "name": "Engine defect groundings",
     "text": "Engine inspections ground your aircraft for part of the quarter.",
     "demand": 1.00, "cost": 1.00, "flights": 0.75, "cash": 0},       # PLACEHOLDER: to research
    {"icon": "⚠️", "name": "Operational disruption",
     "text": "Crew shortages force cancellations across your schedule.",
     "demand": 1.00, "cost": 1.00, "flights": 0.90, "cash": 0},       # DGCA Dec 2025: IndiGo 9.65% cancellations
    {"icon": "🏛️", "name": "Government support",
     "text": "A government relief package gives your airline a one-time cash boost.",
     "demand": 1.00, "cost": 1.00, "flights": 1.00, "cash": 20_000_000},  # Game design choice
    {"icon": "✈️", "name": "Calm skies",
     "text": "No major disruptions this quarter.",
     "demand": 1.00, "cost": 1.00, "flights": 1.00, "cash": 0},
]


# ==================== GAME STATE ====================
def new_game():
    st.session_state.round = 1
    st.session_state.cash = starting_cash
    st.session_state.history = []        # one row per finished round
    st.session_state.event = random.choice(events)
    st.session_state.result = None       # None = still playing


if "round" not in st.session_state:
    new_game()

# ==================== SCREEN ====================
st.title("Airline CEO Simulation")
st.caption(f"Route: {route}  |  Fleet: 1 × A321neo ({seats} seats)  |  {flights_per_quarter} flights per quarter")

result = st.session_state.result

if result is not None:
    # ---------- End screen ----------
    if result == "bankrupt":
        st.error("💥 Bankrupt! Your airline ran out of cash and can no longer operate.")
    elif result == "survived":
        st.warning("You survived 6 rounds, but didn't grow enough to unlock the bonus rounds.")
    elif result == "bonus_finish":
        st.info("You made it through the bonus rounds, but missed the ultimate prize.")
    elif result == "ultimate":
        st.success("🏆 Ultimate victory! 10 rounds, ₹15 crore+, profitable all the way.")
    st.metric("Final cash", money(st.session_state.cash), border=True)
    if st.button("Play again"):
        new_game()
        st.rerun()

else:
    # ---------- Playing screen ----------
    round_no = st.session_state.round
    season_name, season_demand = seasons[(round_no - 1) % 4]
    event = st.session_state.event

    if round_no <= normal_rounds:
        round_title = "Round"
        round_label = f"{round_no} / {normal_rounds}"
    else:
        round_title = "⭐ Bonus round"
        round_label = f"{round_no} / {max_rounds}"

    top1, top2, top3 = st.columns(3)
    top1.metric(round_title, round_label, border=True)
    top2.metric("Quarter", season_name, border=True)
    top3.metric("Cash", money(st.session_state.cash), border=True)

    st.info(f"{event['icon']} **{event['name']}**: {event['text']}")

    new_fare = st.slider("Set your fare (₹)", min_value=5000, max_value=15000,
                         value=base_fare, step=100)

    # ---------- My pricing model ----------
    demand = season_demand * event["demand"]
    price_change = (new_fare - base_fare) / base_fare
    passenger_change = elasticity * price_change
    passengers = base_passengers * demand * (1 + passenger_change)
    passengers = round(max(0, min(passengers, seats)))

    flight_cost = cost_per_flight * event["cost"]
    flights = round(flights_per_quarter * event["flights"])
    profit_per_flight = passengers * new_fare - flight_cost
    quarter_profit = profit_per_flight * flights + event["cash"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Passengers", f"{passengers} / {seats}", border=True)
    m2.metric("Load factor", f"{passengers / seats * 100:.1f}%", border=True)
    m3.metric("Profit per flight", money(profit_per_flight), border=True)
    m4.metric("Quarter profit", money(quarter_profit), border=True)

    if st.button("Fly this quarter ✈️"):
        st.session_state.cash += quarter_profit
        st.session_state.history.append(
            {"Round": round_no, "Cash": st.session_state.cash, "Profit": quarter_profit})

        cash = st.session_state.cash
        history = st.session_state.history
        profitable_rounds = sum(1 for row in history if row["Profit"] > 0)

        if cash <= 0:
            st.session_state.result = "bankrupt"
        elif round_no == normal_rounds:
            if not (cash >= unlock_cash and profitable_rounds >= unlock_profitable_rounds):
                st.session_state.result = "survived"
        elif round_no == max_rounds:
            bonus_rows = [row for row in history if row["Round"] > normal_rounds]
            losing_bonus_rounds = sum(1 for row in bonus_rows if row["Profit"] <= 0)
            bonus_ok = losing_bonus_rounds <= 1   # MY RULE: at most one losing bonus round
            if cash >= win_cash and bonus_ok:
                st.session_state.result = "ultimate"
            else:
                st.session_state.result = "bonus_finish"

        st.session_state.round += 1
        st.session_state.event = random.choice(events)
        st.rerun()

# ---------- Cash chart ----------
if st.session_state.history:
    st.subheader("Cash over time")
    st.line_chart(pd.DataFrame(st.session_state.history), x="Round", y="Cash")