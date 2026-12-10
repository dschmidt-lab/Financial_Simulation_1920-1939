import streamlit as st
from classroom_state import get_room

st.set_page_config(page_title="1920s–1930s Financial Sim", layout="wide")
room = get_room()

# Check if the URL has ?role=master&key=1929
params = st.query_params
is_master = (params.get("role") == "master") and (params.get("key") == "1929")

# ==========================================
# VIEW 1: TEACHER MASTER BROWSER
# ==========================================
if is_master:
    st.title("Teacher Master Control Panel")
    st.info(f"**Current Date:** Q{room.quarter} {room.year} | **Headline:** {room.active_event}")

    col1, col2, col3 = st.columns(3)
    
    if col1.button("Advance 1 Quarter", use_container_width=True):
        room.advance_quarter()
        # Give everyone $50 wages and 5% stock growth in normal times
        for s in room.students.values():
            s["cash"] += 50
            s["stocks"] = round(s["stocks"] * 1.05, 2)
        st.rerun()

    if col2.button("Trigger 1929 Stock Crash", use_container_width=True):
        room.year = 1929
        room.quarter = 4
        room.active_event = "BLACK TUESDAY! Stock market drops 40%."
        for s in room.students.values():
            s["stocks"] = round(s["stocks"] * 0.60, 2)
        st.rerun()

    if col3.button("Trigger 1931 Bank Run", use_container_width=True):
        room.year = 1931
        room.quarter = 2
        room.active_event = "BANK PANIC! Uninsured bank savings lose 50%."
        for s in room.students.values():
            s["bank"] = round(s["bank"] * 0.50, 2)
        st.rerun()

    st.divider()
    st.subheader("Live Classroom Leaderboard")
    if room.students:
        st.dataframe(room.students, use_container_width=True)
    else:
        st.write("Waiting for students to join...")

    st.divider()
    st.subheader("Save / Restore Class Progress")
    st.download_button(
        label="Download Class Save (.json)",
        data=room.export_state(),
        file_name=f"sim_Q{room.quarter}_{room.year}.json",
        mime="application/json"
    )
    uploaded = st.file_uploader("Upload a Save File to Resume", type=["json"])
    if uploaded and st.button("Load Save File"):
        room.import_state(uploaded.read().decode("utf-8"))
        st.success("Class progress restored!")
        st.rerun()

# ==========================================
# VIEW 2: STUDENT CHROMEBOOK VIEW
# ==========================================
else:
    @st.fragment(run_every="3s")
    def student_dashboard():
        st.title(f"Financial Simulation: Q{room.quarter} {room.year}")
        st.warning(f"**News Headline:** {room.active_event}")

        name = st.text_input("Enter your First Name & Last Initial (e.g., Alex M.):").strip()
        if not name:
            st.write("Type your name above to open your ledger.")
            return

        # Create account if new, or load existing if resuming
        if name not in room.students:
            room.students[name] = {"cash": 200.0, "bank": 0.0, "stocks": 0.0}

        me = room.students[name]
        net_worth = round(me["cash"] + me["bank"] + me["stocks"], 2)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Cash on Hand", f"${me['cash']:.2f}")
        c2.metric("Bank Savings", f"${me['bank']:.2f}")
        c3.metric("Stock Portfolio", f"${me['stocks']:.2f}")
        c4.metric("Total Net Worth", f"${net_worth:.2f}")

        st.divider()
        st.subheader("Make Financial Moves ($50 increments)")
        b1, b2, b3, b4 = st.columns(4)

        if b1.button("Deposit $50 to Bank") and me["cash"] >= 50:
            me["cash"] -= 50
            me["bank"] += 50
            st.rerun()

        if b2.button("Withdraw $50 from Bank") and me["bank"] >= 50:
            me["bank"] -= 50
            me["cash"] += 50
            st.rerun()

        if b3.button("Buy $50 of Stocks") and me["cash"] >= 50:
            me["cash"] -= 50
            me["stocks"] += 50
            st.rerun()

        if b4.button("Sell $50 of Stocks") and me["stocks"] >= 50:
            me["stocks"] -= 50
            me["cash"] += 50
            st.rerun()

    student_dashboard()
