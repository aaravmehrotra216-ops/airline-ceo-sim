import json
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

# Worked out from the data, so a different route or aircraft changes them automatically
cost_per_flight = data["cask"] * seats * data["distance_km"]   # CASK x seats x km
base_passengers = seats * base_load_factor
base_quarter_revenue = base_passengers * base_fare * flights_per_quarter
reference_ad_budget = optimal_ad_share * base_quarter_revenue

# Split the cost per flight into my named categories (shares add to 0.999 from rounding, so scale to 1)
share_total = sum(cost_shares.values())
cost_split = {name: share / share_total * cost_per_flight for name, share in cost_shares.items()}

# ==================== GAME RULES (my design) ====================
starting_cash = 100_000_000   # ₹10 crore
normal_rounds = 6
max_rounds = 10
unlock_cash = 200_000_000     # 2x starting cash by round 6
unlock_profitable_rounds = 3
win_cash = 300_000_000        # 3x starting cash by round 10


# ==================== GAME STATE ====================
def new_game():
    st.session_state.round = 1
    st.session_state.cash = starting_cash
    st.session_state.history = []        # one row per finished round
    st.session_state.event = random.choice(events)
    st.session_state.last = None         # last quarter's actual result
    st.session_state.result = None       # None = still playing


if "round" not in st.session_state:
    new_game()

# ==================== SCREEN ====================
st.title("Airline CEO Simulation")
st.caption(f"Route: {route}  |  Fleet: 1 × {aircraft} ({seats} seats)  |  {flights_per_quarter} flights per quarter")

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
        st.success("🏆 Ultimate victory! 10 rounds, ₹30 crore+, and no more than one losing quarter.")
    st.metric("Final cash", money(st.session_state.cash), border=True)
    if st.button("Play again"):
        new_game()
        st.rerun()

else:
    # ---------- Playing screen ----------
    round_no = st.session_state.round
    season = seasons[(round_no - 1) % 4]
    season_name = season["name"]
    season_demand = season["demand"]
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

    # ---------- Last quarter's actual result (only shown after flying) ----------
    last = st.session_state.last
    if last is not None:
        st.subheader(f"Last quarter's result ({last['season']})")
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Actual passengers", f"{last['passengers']} / {seats}", border=True)
        r2.metric("Revenue", money(last["revenue"]), border=True)
        r3.metric("Costs (incl. marketing)", money(last["costs"]), border=True)
        r4.metric("Quarter profit", money(last["profit"]), border=True)
        if last["profit"] > 0:
            st.success(f"Profit of {money(last['profit'])} last quarter.")
        else:
            st.error(f"Loss of {money(-last['profit'])} last quarter.")

    st.divider()
    st.subheader(f"This quarter: {season_name}")
    st.info(f"{event['icon']} **{event['name']}**: {event['text']}")

    # ---------- Player decisions ----------
    new_fare = st.slider("Set your fare (₹)", min_value=5000, max_value=15000,
                         value=base_fare, step=100)
    ad_crore = st.slider("Marketing budget this quarter (₹ crore)", min_value=0.0, max_value=10.0,
                         value=0.0, step=0.25)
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
    flights = round(flights_per_quarter * event["flights"])

    f1, f2, f3 = st.columns(3)
    f1.metric("Forecast passengers per flight", f"{low}–{high} / {seats}", border=True)
    f2.metric("Marketing boost", f"+{(marketing_boost - 1) * 100:.1f}% demand", border=True)
    f3.metric("Flights this quarter", flights, border=True)
    st.caption("Forecasts are never exact. You'll see the real result after you fly.")

    with st.expander(f"💸 Where does the money go? Cost per flight: {money(flight_cost)}"):
        cost_table = pd.DataFrame({"Cost per flight (₹)": flight_costs})
        st.bar_chart(cost_table, horizontal=True)
        st.caption("Cost shares from IndiGo's FY26 Consolidated Statement of Profit and Loss.")

    if st.button("Fly this quarter ✈️"):
        # Actual demand lands somewhere inside the forecast range
        actual = forecast * random.uniform(1 - demand_variation, 1 + demand_variation)
        passengers = round(max(0, min(actual, seats)))

        revenue = passengers * new_fare * flights
        costs = flight_cost * flights + ad_spend
        support = event["cash"]
        quarter_profit = revenue - costs + support

        st.session_state.cash += quarter_profit
        st.session_state.last = {"season": season_name, "passengers": passengers,
                                 "revenue": revenue, "costs": costs, "profit": quarter_profit}
        st.session_state.history.append(
            {"Round": round_no, "Fare": new_fare, "Marketing": ad_spend, "Passengers": passengers,
             "Revenue": revenue, "Costs": costs, "Support": support,
             "Profit": quarter_profit, "Cash": st.session_state.cash})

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

# ---------- Round-by-round results ----------
if st.session_state.history:
    st.subheader("Round results")
    table = pd.DataFrame(st.session_state.history)
    for col in ["Marketing", "Revenue", "Costs", "Support", "Profit", "Cash"]:
        table[col] = table[col].apply(money)
    st.dataframe(table, hide_index=True)