import json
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

# ==================== LOOK & FEEL: fonts, airport styling, gentle animations ====================
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Inter:wght@400;600;700&family=Share+Tech+Mono&display=swap');
html, body, p, li, label, input, [data-testid="stMetricValue"], [data-testid="stMetricLabel"], [data-testid="stCaptionContainer"] {font-family:'Inter',sans-serif;}
h1, h2, h3 {font-family:'Barlow Condensed',sans-serif !important; letter-spacing:1px;}
@keyframes fadeUp{from{opacity:0;transform:translateY(10px);}to{opacity:1;transform:none;}}
@keyframes blink{50%{opacity:0.25;}}
.board,.pa,.pass{animation:fadeUp 0.7s ease-out;}
.board{background:#0B1F44;color:#FFC940;font-family:'Share Tech Mono',monospace;padding:20px 24px;border-radius:12px;letter-spacing:2px;}
.board .cols{display:flex;flex-wrap:wrap;gap:22px;justify-content:space-between;}
.board .label{color:#8FA8D8;font-size:0.8rem;}
.board .value{font-size:1.45rem;}
.board .notices{margin-top:14px;padding-top:12px;border-top:1px solid #23396B;display:flex;gap:28px;flex-wrap:wrap;font-size:1.05rem;}
.board .alert{animation:blink 0.6s steps(2) 3;}
.pa{background:#EAF0FF;border-left:6px solid #1E4FD8;padding:16px 20px;border-radius:10px;font-size:1.05rem;color:#0B1F44;font-family:'Inter',sans-serif;}
.pa .tag{color:#1E4FD8;font-weight:700;letter-spacing:2px;font-size:0.75rem;}
.pa .extra{margin-top:8px;}
.pass{border:2px dashed #1E4FD8;border-radius:16px;padding:20px 24px;background:#FFFFFF;color:#0B1F44;font-family:'Inter',sans-serif;}
.pass .top{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;color:#1E4FD8;font-weight:700;letter-spacing:2px;font-size:0.85rem;}
.pass .route{font-family:'Barlow Condensed',sans-serif;font-size:2.6rem;font-weight:800;margin:4px 0;letter-spacing:3px;}
.pass .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-top:14px;}
.pass .label{color:#6B7A99;font-size:0.75rem;letter-spacing:1px;}
.pass .value{font-size:1.15rem;font-weight:700;}
</style>""", unsafe_allow_html=True)


def board_html(cells, notices):
    # Departures board: main cells (label, value, colour, blink) + extra notices (text, colour, blink)
    parts = ['<div class="board"><div class="cols">']
    for label, value, colour, blink in cells:
        css = "value alert" if blink else "value"
        parts.append(f'<div><div class="label">{label}</div><div class="{css}" style="color:{colour}">{value}</div></div>')
    parts.append('</div>')
    if notices:
        parts.append('<div class="notices">')
        for text, colour, blink in notices:
            css = "alert" if blink else ""
            parts.append(f'<div class="{css}" style="color:{colour}">{text}</div>')
        parts.append('</div>')
    parts.append('</div>')
    return "".join(parts)


def pass_html(last):
    # Boarding pass showing last quarter's result
    profit_colour = "#1B8A3A" if last["profit"] > 0 else "#D62828"
    verdict = "PROFIT" if last["profit"] > 0 else "LOSS"
    items = [("QUARTER", last["season"]),
             ("PASSENGERS / FLIGHT", f"{last['passengers']}/{seats}"),
             ("REVENUE", money(last["revenue"])),
             ("COSTS (INCL. MARKETING)", money(last["costs"])),
             ("SUPPORT", money(last["support_cash"])),
             ("CASH NOW", money(last["cash"]))]
    parts = ['<div class="pass">',
             f'<div class="top"><span>MAHAL AIRWAYS · BOARDING PASS · FLIGHT MA{100 + last["round"]}</span>'
             f'<span style="color:{profit_colour}">{verdict}</span></div>',
             f'<div class="route">{origin} → {destination}</div>',
             f'<div class="label">QUARTER PROFIT</div><div class="value" style="font-size:1.8rem;color:{profit_colour}">{money(last["profit"])}</div>',
             '<div class="grid">']
    for label, value in items:
        parts.append(f'<div><div class="label">{label}</div><div class="value">{value}</div></div>')
    parts.append('</div></div>')
    return "".join(parts)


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
st.title(":material/flight: Mahal Airways")
st.caption("Airline CEO Simulation")

phase = st.session_state.phase
result = st.session_state.result

if result is not None:
    # ---------- End screen ----------
    if result == "bankrupt":
        st.error("Bankrupt. Mahal Airways ran out of cash and can no longer operate.")
    elif result == "survived":
        st.warning("You survived 6 rounds, but didn't grow enough to unlock the bonus rounds.")
    elif result == "bonus_finish":
        st.info("You made it through the bonus rounds, but missed the ultimate prize.")
    elif result == "ultimate":
        st.balloons()
        st.success(f"Ultimate victory! 10 rounds, {money(win_cash)}+, and no more than one losing bonus quarter.",
                   icon=":material/emoji_events:")
    st.metric("Final cash", money(st.session_state.cash), border=True)
    with st.expander("Your flight log", icon=":material/menu_book:"):
        flight_log()
    if st.button("Play again", type="primary", icon=":material/replay:"):
        new_game()
        st.rerun()

elif phase == "welcome":
    # ---------- Stage 0: terminal entrance ----------
    st.subheader("Welcome to the terminal")
    st.write(f"You are the new CEO of **Mahal Airways**, a startup airline with one {aircraft} "
             f"flying **{origin} ⇄ {destination}**.")
    st.markdown(
        "- **Each round is one quarter (3 months).** Check the departures board, listen to your captain, "
        "then set your fare and marketing budget.\n"
        "- **Forecasts are never exact.** You'll only see the real result after you fly.\n"
        f"- **Reach {money(unlock_cash)} by round 6** to unlock bonus rounds. **Reach {money(win_cash)} by round 10** to win."
    )
    if st.button("Enter the terminal", type="primary", icon=":material/badge:"):
        st.session_state.phase = "board"
        st.rerun()

elif phase == "board":
    # ---------- Stage 1: departures board ----------
    st.subheader("Departures")
    alert = event["status"] != "ON TIME"
    cells = [("FLIGHT", f"MA{100 + round_no}", "#FFC940", False),
             ("ROUTE", f"{origin} → {destination}", "#FFC940", False),
             ("QUARTER", season_name, "#FFC940", False),
             ("ROUND", f"{round_no}/{limit}{' BONUS' if bonus else ''}", "#FFC940", False),
             ("CASH", money(st.session_state.cash), "#FFC940", False),
             ("STATUS", event["status"], event["status_color"], alert)]
    notices = []
    if fog_on:
        notices.append((f"ADVISORY: {fog['status']}", "#FFB020", True))
    if support_on:
        notices.append((f"GOVT SUPPORT: {money(support_rule['cash'])}", "#7FB2FF", True))
    st.markdown(board_html(cells, notices), unsafe_allow_html=True)
    st.write("")
    st.progress((round_no - 1) / limit, text=f"{round_no - 1} of {limit} quarters flown")
    if st.button("Proceed to your gate", type="primary", icon=":material/directions_walk:"):
        st.session_state.phase = "gate"
        st.rerun()

elif phase == "gate":
    # ---------- Stage 2: gate, captain's announcement + decisions ----------
    st.subheader(f"Gate · {season_name} · Cash {money(st.session_state.cash)}")
    extra = ""
    if fog_on:
        extra += f'<div class="extra">{fog["text"]}</div>'
    if support_on:
        extra += f'<div class="extra">{support_rule["text"]}</div>'
    st.markdown(f'<div class="pa"><div class="tag">CAPTAIN\'S ANNOUNCEMENT</div>'
                f'<b>Ladies and gentlemen, this is your captain speaking.</b><br>{event["text"]}{extra}</div>',
                unsafe_allow_html=True)
    st.write("")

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
    fog_cut = fog["flights"] if fog_on else 1
    flights = round(flights_per_quarter * event["flights"] * fog_cut)

    f1, f2, f3 = st.columns(3)
    f1.metric("Forecast passengers per flight", f"{low}–{high} / {seats}", border=True)
    f2.metric("Marketing boost", f"+{(marketing_boost - 1) * 100:.1f}% demand", border=True)
    f3.metric("Flights this quarter", flights, border=True)
    st.caption("Forecasts are never exact. You'll see the real result after you fly.")

    with st.expander(f"Where does the money go? Cost per flight: {money(flight_cost)}", icon=":material/payments:"):
        cost_table = pd.DataFrame({"Cost per flight (₹)": flight_costs})
        st.bar_chart(cost_table, horizontal=True)
        st.caption("Cost shares from IndiGo's FY26 Consolidated Statement of Profit and Loss.")

    if st.button("Board and take off", type="primary", icon=":material/flight_takeoff:"):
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
                                 "marketing": ad_spend, "passengers": passengers,
                                 "revenue": revenue, "costs": costs, "support_cash": support_cash,
                                 "profit": quarter_profit, "cash": st.session_state.cash}
        st.session_state.history.append(
            {"Round": round_no, "Event": label, "Fare": new_fare, "Marketing": ad_spend,
             "Passengers": passengers, "Revenue": revenue, "Costs": costs, "Support": support_cash,
             "Profit": quarter_profit, "Cash": st.session_state.cash})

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
    # ---------- Stage 3: arrivals, boarding pass + why + flight log ----------
    last = st.session_state.last
    outcome = st.session_state.outcome
    st.subheader("Arrivals")
    st.markdown(pass_html(last), unsafe_allow_html=True)
    st.write("")

    reasons = explain(last)
    if reasons:
        st.markdown("**Why did this happen?**\n" + "\n".join(f"- {r}" for r in reasons))

    if round_no == normal_rounds and outcome is None:
        st.balloons()
        st.success(f"Bonus rounds unlocked! Can you reach {money(win_cash)} by round 10?", icon=":material/star:")

    with st.expander("Flight log: cash over time and every quarter", icon=":material/menu_book:"):
        flight_log()

    if outcome:
        clicked = st.button("See final results", type="primary", icon=":material/flag:")
    else:
        clicked = st.button("Next quarter", type="primary", icon=":material/luggage:")
    if clicked:
        if outcome:
            st.session_state.result = outcome
        else:
            st.session_state.round += 1
            roll_quarter(st.session_state.round)
            st.session_state.phase = "board"
        st.rerun()