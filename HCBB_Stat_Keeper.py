import gspread
import pandas as pd
import plotly.express as px
import streamlit as st
from google.oauth2.service_account import Credentials
from streamlit_gsheets import GSheetsConnection

st.set_page_config(layout="wide")

# Check query parameters to see if "Kolz" was clicked
query_params = st.query_params
if "admin" in query_params and query_params["admin"] == "true":
    st.session_state["show_admin_login"] = True

# Title with clickable "Kolz" word
st.markdown(
    """
    <h1>⚾ <a href="/?admin=true" target="_self" style="color: inherit; text-decoration: none;">Kolz</a> Custom HCBB Stats Tracker</h1>
    """,
    unsafe_allow_html=True,
)
st.subheader("Track Performance Trends, Streaks, and Time Splits")

# Initialize persistent session state
if "admin_logged_in" not in st.session_state:
    st.session_state["admin_logged_in"] = False
if "show_admin_login" not in st.session_state:
    st.session_state["show_admin_login"] = False
if "seasons" not in st.session_state:
    st.session_state["seasons"] = ["S15", "S14"]
if "finalized_seasons" not in st.session_state:
    st.session_state["finalized_seasons"] = ["S14"]  # S14 finalized by default

# Connect to Google Sheets
conn = st.connection("gsheets", type=GSheetsConnection)

columns = [
    "Game Date", "Game Time", "Opponent", "AB", "R", "H",
    "2B", "3B", "HR", "RBI", "BB", "SO"
]

# Reliably get the gspread spreadsheet object using secrets
def get_gspread_spreadsheet():
    gs_secrets = dict(st.secrets["connections"]["gsheets"])
    spreadsheet_url = gs_secrets.get("spreadsheet", "")

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds_dict = {
        k: v for k, v in gs_secrets.items()
        if k not in ["spreadsheet", "worksheet", "type"]
    }
    creds_dict["type"] = "service_account"
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    gc = gspread.authorize(creds)

    if spreadsheet_url.startswith("http"):
        return gc.open_by_url(spreadsheet_url)
    return gc.open_by_key(spreadsheet_url)

# Fetch all worksheet names from Google Sheets
@st.cache_data(ttl=15)
def get_all_worksheets():
    try:
        sh = get_gspread_spreadsheet()
        return [ws.title for ws in sh.worksheets()]
    except Exception as e:
        st.sidebar.error(f"Could not fetch tab list: {e}")
        return []

all_tabs = get_all_worksheets()

# Sidebar Season & Player Navigation
st.sidebar.header("📅 Season & Player Navigation")

season_options = ["-- Select Season --"] + st.session_state.seasons
selected_season = st.sidebar.selectbox(
    "1️⃣ Select Season",
    options=season_options,
    index=0,
)

player_tab = ""
selected_player_name = "-- Select Player --"

# Only search and display the Player dropdown AFTER a season is selected
if selected_season != "-- Select Season --":
    season_lower = selected_season.lower()
    tab_mapping = {}

    for tab in all_tabs:
        tab_clean = tab.strip()
        # Check formats like "S14 - Username", "S14-Username", or "S14 Username"
        if tab_clean.lower().startswith(f"{season_lower} - "):
            player_name = tab_clean.split(" - ", 1)[1].strip()
            tab_mapping[player_name] = tab
        elif tab_clean.lower().startswith(f"{season_lower}-"):
            player_name = tab_clean.split("-", 1)[1].strip()
            tab_mapping[player_name] = tab
        elif season_lower in tab_clean.lower():
            idx = tab_clean.lower().find(season_lower)
            remainder = tab_clean[:idx] + tab_clean[idx + len(selected_season):]
            player_name = remainder.lstrip(" -_:").strip()
            if player_name:
                tab_mapping[player_name] = tab

    player_names_in_season = sorted(tab_mapping.keys(), key=lambda s: s.lower())
    dropdown_options = ["-- Select Player --"] + player_names_in_season

    selected_player_name = st.sidebar.selectbox(
        f"2️⃣ Select Player ({len(player_names_in_season)} found):",
        options=dropdown_options,
        index=0,
    )

    if selected_player_name != "-- Select Player --":
        player_tab = tab_mapping[selected_player_name]
else:
    st.sidebar.info("👆 Pick a season first to load players from the sheet.")

# Visual Feedback & Data Loading logic for Player Tab
df_raw = pd.DataFrame(columns=columns)
tab_found = False

if player_tab:
    try:
        df_raw = conn.read(worksheet=player_tab, ttl=0)

        if df_raw is not None:
            df_raw.columns = df_raw.columns.str.strip()
            df_raw = df_raw.dropna(how="all")
            tab_found = True

            if not df_raw.empty:
                st.sidebar.success(f"✅ Loaded **{selected_player_name}** ({selected_season}) — {len(df_raw)} games")
            else:
                st.sidebar.info(f"ℹ️ Found **{player_tab}**, but no games logged yet.")

    except Exception:
        st.sidebar.error(f"❌ Tab **'{player_tab}'** could not be read from Google Sheets.")
elif selected_season != "-- Select Season --":
    st.sidebar.info("👆 Select a player from the dropdown above to display stats.")

# Hidden Admin Entrance Section
if st.session_state["show_admin_login"] or st.session_state["admin_logged_in"]:
    st.sidebar.markdown("---")
    st.sidebar.header("🔒 Statkeeper Portal")

    if not st.session_state["admin_logged_in"]:
        admin_pass_input = st.sidebar.text_input(
            "Enter Admin Password:",
            type="password",
            key="pass_input",
            placeholder="Type password here...",
        )

        if admin_pass_input:
            st.sidebar.caption(f"🔑 Password length: **{len(admin_pass_input)}** characters")

        if st.sidebar.button("Unlock Admin Access", use_container_width=True):
            entered_pass = admin_pass_input.strip()
            stored_pass = str(st.secrets.get("ADMIN_PASSWORD", "change_this_password_123")).strip().strip("'\"")

            if entered_pass and entered_pass == stored_pass:
                st.session_state["admin_logged_in"] = True
                st.sidebar.success("✅ Access Granted! Admin mode unlocked.")
                st.toast("🔓 Admin Portal Unlocked Successfully!", icon="🎉")
                st.rerun()
            else:
                st.sidebar.error("❌ Access Denied: Incorrect password.")
                st.toast("❌ Login Failed: Invalid Credentials", icon="⚠️")

    else:
        st.sidebar.success("🔓 Authenticated as Admin")
        st.sidebar.info("Full permissions granted.")

        if st.sidebar.button("🔒 Lock & Hide Portal", type="secondary", use_container_width=True):
            st.session_state["admin_logged_in"] = False
            st.session_state["show_admin_login"] = False
            st.query_params.clear()
            st.toast("🔒 Admin Portal Locked & Hidden", icon="ℹ️")
            st.rerun()

is_admin = st.session_state["admin_logged_in"]

# ADMIN ONLY: Season Management & Tab Creation/Deletion
if is_admin:
    st.sidebar.markdown("---")
    st.sidebar.markdown("### ⚙️ Manage Seasons")
    new_season_name = st.sidebar.text_input("New Season (e.g., S16):").strip()
    if st.sidebar.button("Add New Season", use_container_width=True):
        if new_season_name and new_season_name not in st.session_state.seasons:
            st.session_state.seasons.insert(0, new_season_name)
            st.sidebar.success(f"Added season {new_season_name}!")
            st.rerun()
        elif new_season_name in st.session_state.seasons:
            st.sidebar.warning("Season already exists.")

    if selected_season != "-- Select Season --":
        st.sidebar.markdown("---")
        st.sidebar.markdown(f"### ➕ Create Player Tab ({selected_season})")
        new_player_input = st.sidebar.text_input("New Player Name:").strip()
        if new_player_input:
            target_new_tab = f"{selected_season} - {new_player_input}"
            if st.sidebar.button(f"Create Tab: '{target_new_tab}'", use_container_width=True):
                empty_df = pd.DataFrame(columns=columns)
                try:
                    conn.create(worksheet=target_new_tab, data=empty_df)
                    st.sidebar.success(f"Worksheet tab '{target_new_tab}' created!")
                except Exception:
                    conn.update(worksheet=target_new_tab, data=empty_df)
                    st.sidebar.success(f"Worksheet tab '{target_new_tab}' reset/updated!")

                st.cache_data.clear()
                st.rerun()

    st.sidebar.markdown("### 🗑️ Delete Player Tab")
    delete_tab_name = st.sidebar.text_input(
        "Exact Tab Name to Delete:", key="del_tab_input", placeholder="e.g. S14 - XxCHEESEnWlNExX"
    )
    if st.sidebar.button("Delete Worksheet Tab", type="primary", use_container_width=True):
        clean_del_name = delete_tab_name.strip()
        if clean_del_name:
            try:
                sh = get_gspread_spreadsheet()
                worksheet_to_del = sh.worksheet(clean_del_name)
                sh.del_worksheet(worksheet_to_del)

                st.sidebar.success(f"Worksheet tab '{clean_del_name}' deleted permanently!")
                st.cache_data.clear()
                st.rerun()
            except Exception:
                st.sidebar.error(f"Failed to delete tab '{clean_del_name}'. Ensure tab exists.")

# Ensure required columns exist
for col in columns:
    if col not in df_raw.columns:
        df_raw[col] = None

numeric_cols = ["AB", "R", "H", "2B", "3B", "HR", "RBI", "BB", "SO"]
for col in numeric_cols:
    df_raw[col] = pd.to_numeric(df_raw[col].astype(str).str.strip(), errors="coerce").fillna(0).astype(int)

df_user = df_raw.copy().reset_index(drop=True)

# Helper functions
def get_default_game_time(date_val):
    try:
        dt = pd.to_datetime(date_val)
        day_name = dt.strftime("%A")
        if day_name in ["Monday", "Thursday"]:
            return "8:00 PM EST"
        elif day_name in ["Friday", "Saturday", "Sunday"]:
            return "6:00 PM EST"
        else:
            return "8:00 PM EST"
    except Exception:
        return "8:00 PM EST"

def get_active_hit_streak(df):
    if df.empty:
        return 0
    df_chrono = df.copy()
    df_chrono["Game Date"] = pd.to_datetime(df_chrono["Game Date"])
    df_chrono = df_chrono.sort_values(by="Game Date", ascending=True).reset_index(drop=True)

    streak = 0
    for i in range(len(df_chrono) - 1, -1, -1):
        if df_chrono.loc[i, "H"] > 0:
            streak += 1
        else:
            break
    return streak

is_season_finalized = selected_season in st.session_state.finalized_seasons

# ADMIN ONLY: Log Game Form
if is_admin and player_tab and not is_season_finalized:
    st.sidebar.markdown("---")
    st.sidebar.header(f"📝 Log Game for {player_tab}")
    with st.sidebar.form(key="game_entry_form", clear_on_submit=True):
        g_date = st.date_input("Game Date")
        auto_time = get_default_game_time(g_date)
        day_name = pd.to_datetime(g_date).strftime("%A")

        g_time = st.text_input(f"Game Time ({day_name})", value=auto_time)
        g_opp = st.text_input("Opponent Team Name", "Opponent")

        ab = st.number_input("At Bats (AB)", min_value=0, max_value=20, value=4)
        h = st.number_input("Hits (H)", min_value=0, max_value=20, value=1)
        r = st.number_input("Runs Scored (R)", min_value=0, max_value=20, value=0)
        rbi = st.number_input("RBIs", min_value=0, max_value=20, value=0)
        hr = st.number_input("Home Runs (HR)", min_value=0, max_value=10, value=0)
        double = st.number_input("Doubles (2B)", min_value=0, max_value=10, value=0)
        triple = st.number_input("Triples (3B)", min_value=0, max_value=10, value=0)
        bb = st.number_input("Walks (BB)", min_value=0, max_value=10, value=0)
        so = st.number_input("Strikeouts (SO)", min_value=0, max_value=10, value=0)

        submit_button = st.form_submit_button(label="💾 Save Game Data", use_container_width=True)

    if submit_button:
        new_game = pd.DataFrame([{
            "Game Date": str(g_date),
            "Game Time": g_time,
            "Opponent": g_opp,
            "AB": int(ab),
            "R": int(r),
            "H": int(h),
            "2B": int(double),
            "3B": int(triple),
            "HR": int(hr),
            "RBI": int(rbi),
            "BB": int(bb),
            "SO": int(so)
        }])
        updated_df = pd.concat([df_raw, new_game], ignore_index=True)
        conn.update(worksheet=player_tab, data=updated_df)
        st.cache_data.clear()
        st.sidebar.success(f"Saved to '{player_tab}' tab!")
        st.rerun()

    # ADMIN ONLY: Delete Game Section
    if not df_user.empty:
        st.sidebar.markdown("---")
        st.sidebar.header("🗑️ Delete a Past Game")

        game_options = []
        for idx, row in df_user.iterrows():
            day_str = pd.to_datetime(row["Game Date"]).strftime("%A")
            g_time_str = f" @ {row['Game Time']}" if "Game Time" in row and pd.notna(row["Game Time"]) else ""
            game_options.append(f"Game {idx+1}: {row['Game Date']} ({day_str}){g_time_str} vs {row['Opponent']}")

        selected_game = st.sidebar.selectbox("Select game to remove:", game_options)
        game_number_str = selected_game.split(":")[0].replace("Game ", "").strip()
        row_idx_to_delete = int(game_number_str) - 1

        if st.sidebar.button("❌ Confirm Delete Game", type="primary", use_container_width=True):
            df_raw = df_raw.drop(df_raw.index[row_idx_to_delete]).reset_index(drop=True)
            conn.update(worksheet=player_tab, data=df_raw)
            st.cache_data.clear()
            st.sidebar.success("Game entry removed!")
            st.rerun()

elif is_admin and selected_season != "-- Select Season --" and is_season_finalized:
    st.sidebar.warning(f"🔒 Season {selected_season} is finalized and locked from edits.")

# Admin option to toggle season finalization
if is_admin and selected_season != "-- Select Season --":
    st.sidebar.markdown("---")
    st.sidebar.markdown(f"### 🛡️ Finalize {selected_season}")
    if selected_season not in st.session_state.finalized_seasons:
        if st.sidebar.button(f"Finalize Season {selected_season}", use_container_width=True):
            st.session_state.finalized_seasons.append(selected_season)
            st.success(f"Season {selected_season} has been finalized!")
            st.rerun()
    else:
        if st.sidebar.button(f"Un-finalize Season {selected_season}", use_container_width=True):
            st.session_state.finalized_seasons.remove(selected_season)
            st.rerun()

# Compute Stats
def compute_stats_row(sub_df):
    games = len(sub_df)
    tot_ab = sub_df["AB"].sum()
    tot_h = sub_df["H"].sum()
    tot_bb = sub_df["BB"].sum()
    tot_r = sub_df["R"].sum()
    tot_hr = sub_df["HR"].sum()
    tot_rbi = sub_df["RBI"].sum()
    tot_so = sub_df["SO"].sum()

    avg = tot_h / tot_ab if tot_ab > 0 else 0.0
    obp = (tot_h + tot_bb) / (tot_ab + tot_bb) if (tot_ab + tot_bb) > 0 else 0.0
    singles = tot_h - sub_df["2B"].sum() - sub_df["3B"].sum() - tot_hr
    tot_tb = (singles * 1) + (sub_df["2B"].sum() * 2) + (sub_df["3B"].sum() * 3) + (tot_hr * 4)
    slg = tot_tb / tot_ab if tot_ab > 0 else 0.0
    ops = obp + slg

    return {
        "Games": games,
        "AB": tot_ab,
        "Hits": tot_h,
        "Runs": tot_r,
        "HR": tot_hr,
        "RBI": tot_rbi,
        "BB": tot_bb,
        "SO": tot_so,
        "AVG": avg,
        "OBP": obp,
        "SLG": slg,
        "OPS": ops,
    }

def calculate_all_splits(df):
    if df.empty:
        return None, None

    df_sorted = df.copy()
    df_sorted["Game Date"] = pd.to_datetime(df_sorted["Game Date"])
    df_sorted = df_sorted.sort_values(by="Game Date", ascending=False).reset_index(drop=True)

    rolling_rows = {}
    for lookback in [3, 5, 10]:
        sub_df = df_sorted.head(min(lookback, len(df_sorted)))
        rolling_rows[f"Last {lookback} Games"] = compute_stats_row(sub_df)
    rolling_rows["Season Totals"] = compute_stats_row(df_sorted)

    time_rows = {}
    df_6pm = df_sorted[df_sorted["Game Time"].astype(str).str.contains("6:00|5:00", case=False, na=False)]
    df_8pm = df_sorted[df_sorted["Game Time"].astype(str).str.contains("8:00|7:00", case=False, na=False)]

    time_rows["6:00 PM Games (Fri-Sun)"] = compute_stats_row(df_6pm)
    time_rows["8:00 PM Games (Mon/Thu)"] = compute_stats_row(df_8pm)

    return pd.DataFrame(rolling_rows).T, pd.DataFrame(time_rows).T

# Main Dashboard View
if player_tab:
    st.subheader(f"📊 Dashboard for: **{selected_player_name}** ({selected_season})")

    if not df_user.empty:
        active_streak = get_active_hit_streak(df_user)
        splits_data, time_splits_data = calculate_all_splits(df_user)

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            if active_streak >= 3:
                st.success(f"🔥 Hot Streak: {active_streak} Game Hit Streak!")
            elif active_streak == 0 and len(df_user) >= 3:
                st.error("❄️ Cold Spell: Looking for a Hit")
            else:
                st.metric("Active Hit Streak", f"{active_streak} Games")

        l3_ops = splits_data.loc["Last 3 Games", "OPS"]
        season_ops = splits_data.loc["Season Totals", "OPS"]
        ops_delta = l3_ops - season_ops

        with col2:
            st.metric(
                "Current OPS Trend",
                f"{l3_ops:.3f}",
                delta=f"{ops_delta:.3f} vs Season",
            )
        with col3:
            st.metric(
                "Season Batting AVG",
                f"{splits_data.loc['Season Totals', 'AVG']:.3f}",
            )
        with col4:
            st.metric(
                "Season Home Runs", int(splits_data.loc["Season Totals", "HR"])
            )

        # Rolling Splits
        st.subheader("📋 Rolling Performance Splitting Metrics")
        formatted_splits = splits_data.copy()
        for rate in ["AVG", "OBP", "SLG", "OPS"]:
            formatted_splits[rate] = formatted_splits[rate].map(lambda x: f"{x:.3f}")
        st.dataframe(formatted_splits, use_container_width=True)

        # Game Time Splits Section
        st.subheader("⏰ Game Time Splits (6:00 PM vs 8:00 PM)")
        formatted_time_splits = time_splits_data.copy()
        for rate in ["AVG", "OBP", "SLG", "OPS"]:
            formatted_time_splits[rate] = formatted_time_splits[rate].map(lambda x: f"{x:.3f}")
        st.dataframe(formatted_time_splits, use_container_width=True)

        # Visual Charts
        st.markdown("---")
        st.subheader("📈 Performance Visualizations")
        chart_col1, chart_col2 = st.columns(2)

        df_chrono = df_user.copy()
        df_chrono["Game Date"] = pd.to_datetime(df_chrono["Game Date"])
        df_chrono = df_chrono.sort_values(by="Game Date", ascending=True).reset_index(drop=True)

        df_chrono["Cumulative H"] = df_chrono["H"].cumsum()
        df_chrono["Cumulative AB"] = df_chrono["AB"].cumsum()
        df_chrono["Batting Average"] = df_chrono["Cumulative H"] / df_chrono["Cumulative AB"]
        df_chrono["Game Number"] = df_chrono.index + 1

        with chart_col1:
            st.markdown("**Season Batting Average Progression**")
            max_ba = max(df_chrono["Batting Average"].max() + 0.05, 0.500)
            max_game = max(df_chrono["Game Number"].max() + 0.5, 5)

            fig_ba = px.line(
                df_chrono,
                x="Game Number",
                y="Batting Average",
                markers=True,
                range_y=[0.0, max_ba],
                range_x=[1, max_game],
            )
            fig_ba.update_layout(
                margin=dict(t=10, b=10, l=10, r=10),
                height=260,
                yaxis_tickformat=".3f",
                dragmode="pan",
            )
            fig_ba.update_xaxes(dtick=1)
            st.plotly_chart(
                fig_ba,
                use_container_width=True,
                config={"scrollZoom": True, "displayModeBar": True},
            )

        with chart_col2:
            st.markdown("**Hit Type Distribution Map**")
            tot_hr = int(df_user["HR"].sum())
            tot_3b = int(df_user["3B"].sum())
            tot_2b = int(df_user["2B"].sum())
            tot_1b = int(df_user["H"].sum() - tot_2b - tot_3b - tot_hr)

            hit_data = pd.DataFrame({
                "Hit Type": ["Singles", "Doubles", "Triples", "Home Runs"],
                "Count": [max(0, tot_1b), tot_2b, tot_3b, tot_hr],
            })
            fig = px.pie(
                hit_data,
                names="Hit Type",
                values="Count",
                hole=0.3,
                color_discrete_sequence=px.colors.sequential.YlOrRd,
            )
            fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=260)
            st.plotly_chart(fig, use_container_width=True)

        # Opponent Matrix
        st.markdown("---")
        st.subheader("⚔️ Opponent Performance Matrix Grid")
        opp_group = df_user.groupby("Opponent").sum(numeric_only=True)
        opp_group["AVG"] = opp_group["H"] / opp_group["AB"]
        opp_group["OBP"] = (opp_group["H"] + opp_group["BB"]) / (opp_group["AB"] + opp_group["BB"])
        opp_singles = opp_group["H"] - opp_group["2B"] - opp_group["3B"] - opp_group["HR"]
        opp_tb = (opp_singles * 1) + (opp_group["2B"] * 2) + (opp_group["3B"] * 3) + (opp_group["HR"] * 4)
        opp_group["SLG"] = opp_tb / opp_group["AB"]
        opp_group["OPS"] = opp_group["OBP"] + opp_group["SLG"]

        opp_display = opp_group[["AB", "H", "HR", "RBI", "AVG", "OPS"]].copy()
        for rate in ["AVG", "OPS"]:
            opp_display[rate] = opp_display[rate].map(lambda x: f"{x:.3f}")
        st.dataframe(
            opp_display.sort_values(by="OPS", ascending=False),
            use_container_width=True,
        )

        # CONDITIONAL SECTION: Milestone Benchmarks vs. AI Season Overview
        st.markdown("---")
        if is_season_finalized:
            st.subheader(f"🤖 AI-Generated Season Overview ({selected_season})")

            total_g = len(df_user)
            season_avg = splits_data.loc["Season Totals", "AVG"]
            season_obp = splits_data.loc["Season Totals", "OBP"]
            season_slg = splits_data.loc["Season Totals", "SLG"]
            season_ops = splits_data.loc["Season Totals", "OPS"]
            total_hr = int(splits_data.loc["Season Totals", "HR"])
            total_2b = int(df_user["2B"].sum())
            total_3b = int(df_user["3B"].sum())
            total_rbi = int(splits_data.loc["Season Totals", "RBI"])
            total_h = int(splits_data.loc["Season Totals", "Hits"])
            total_bb = int(splits_data.loc["Season Totals", "BB"])
            total_so = int(splits_data.loc["Season Totals", "SO"])
            hr_per_game = total_hr / total_g if total_g > 0 else 0.0

            # Determine best opponent
            best_opp = opp_group["OPS"].idxmax() if not opp_group.empty else "N/A"
            best_opp_ops = opp_group["OPS"].max() if not opp_group.empty else 0.0

            # Determine better time split
            ops_6pm = time_splits_data.loc["6:00 PM Games (Fri-Sun)", "OPS"]
            ops_8pm = time_splits_data.loc["8:00 PM Games (Mon/Thu)", "OPS"]
            if ops_6pm > ops_8pm and time_splits_data.loc["6:00 PM Games (Fri-Sun)", "Games"] > 0:
                time_note = f"did their best damage in **6:00 PM** weekend games ({ops_6pm:.3f} OPS)"
            elif ops_8pm > ops_6pm and time_splits_data.loc["8:00 PM Games (Mon/Thu)", "Games"] > 0:
                time_note = f"locked in during **8:00 PM** weeknight games ({ops_8pm:.3f} OPS)"
            else:
                time_note = "kept steady production across both 6:00 PM and 8:00 PM start times"

            # HCBB-calibrated performance tiers
            if season_avg >= 0.580 and (hr_per_game >= 0.75 or season_ops >= 1.650):
                tier = "a true HCBB MVP-caliber slugger, completely dominating pitching"
            elif season_avg >= 0.450 or season_ops >= 1.300:
                tier = "a great, high-impact All-Star bat and reliable top-of-the-order threat"
            elif season_avg >= 0.330 or season_ops >= 0.950:
                tier = "a solid everyday lineup contributor who held their own at the plate"
            else:
                tier = "a bat still adjusting to HCBB pitching speeds and PCI placement"

            # Power & plate discipline scouting note tailored to HCBB
            if hr_per_game >= 0.8:
                power_note = f"Mashed **{total_hr} HRs** ({hr_per_game:.2f} per game) alongside **{total_2b} 2Bs** and **{total_3b} 3Bs**, punishing anything left over the plate"
            elif total_hr >= 3 or (total_2b + total_3b) >= 5:
                power_note = f"Showed solid gap-to-gap and home run pop (**{total_hr} HRs**, **{total_2b} 2Bs**, **{total_3b} 3Bs**) to drive in **{total_rbi} RBIs**"
            else:
                power_note = f"Relied mostly on base knocks (**{total_h} hits**, **{total_hr} HRs**) rather than consistent over-the-fence power"

            if total_so > total_h * 0.6:
                discipline_note = f"struck out **{total_so} times** (vs. **{total_bb} BBs**), showing room to lay off tough pitches outside the zone"
            else:
                discipline_note = f"kept strikeouts low (**{total_so} SOs**, **{total_bb} BBs**) with strong PCI control and pitch recognition"

            ai_summary_text = f"""
            **{selected_season} Final HCBB Scouting Report — {selected_player_name}:**
            * **Overall Tier:** Across **{total_g} games**, {selected_player_name} proved to be **{tier}**, posting a **{season_avg:.3f} AVG / {season_obp:.3f} OBP / {season_slg:.3f} SLG** (**{season_ops:.3f} OPS**) with **{total_h} hits** and **{total_rbi} RBIs**.
            * **Power & Plate Approach:** {power_note}, and {discipline_note}.
            * **Matchup & Time Splits:** {selected_player_name} {time_note} and teed off hardest against **{best_opp}** (**{best_opp_ops:.3f} OPS**).
            """
            st.info(ai_summary_text)
        else:
            # Dynamic Goal Tracker (Active Season)
            st.subheader("🎯 Season Milestone Benchmarks")
            goal_col1, goal_col2 = st.columns(2)
            current_hits = int(df_user["H"].sum())
            current_hrs = int(df_user["HR"].sum())

            if current_hits < 20:
                hit_goal = 20
            else:
                hit_goal = ((current_hits // 10) + 1) * 10

            hr_goal = current_hrs + 1

            hit_progress = min(1.0, current_hits / hit_goal)
            hr_progress = min(1.0, current_hrs / hr_goal)

            with goal_col1:
                st.markdown(f"**Hits Target:** {current_hits} / {hit_goal} Hits")
                st.progress(hit_progress)
            with goal_col2:
                st.markdown(f"**Power Target:** {current_hrs} / {hr_goal} Home Runs")
                st.progress(hr_progress)

        # Historical Log View
        st.markdown("---")
        st.subheader(f"📜 All Logged Historical Games for {player_tab}")
        df_display = df_user.sort_values(by="Game Date", ascending=False).copy()
        df_display["Day of Week"] = pd.to_datetime(df_display["Game Date"]).dt.strftime("%A")

        ordered_cols = [
            "Game Date", "Day of Week", "Game Time", "Opponent",
            "AB", "R", "H", "2B", "3B", "HR", "RBI", "BB", "SO"
        ]
        df_display = df_display[ordered_cols]
        df_display.index = df_display.index + 1
        st.dataframe(df_display, use_container_width=True)
    else:
        st.info(f"No data logged yet in the '{player_tab}' tab.")
else:
    st.info("👈 Select a season and a player from the dropdowns in the sidebar to load stats.")
