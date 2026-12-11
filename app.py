# ==============================================================================
# FILE: app.py
# PURPOSE: Builds the visual web interface for:
#          1. Teacher Master Dashboard (?role=master&key=1929)
#          2. Student Chromebook View (default URL embedded in Google Sites)
# ==============================================================================

import pandas as pd
import streamlit as st
from classroom_state import get_room

# Configure browser tab title and wide layout
st.set_page_config(page_title="1920s–1930s Financial Simulation", layout="wide")

# Connect to the single shared classroom room
room = get_room()
period = room.get_current_period()

# Check the web address (URL) to see if this browser is the Teacher Master Browser.
# Example Teacher URL: https://your-app.streamlit.app/?role=master&key=1929
params = st.query_params
is_master = (params.get("role") == "master") and (params.get("key") == "1929")


# ==============================================================================
# VIEW 1: TEACHER MASTER DASHBOARD
# ==============================================================================
if is_master:
    st.title("Teacher Master Dashboard")
    st.caption(
        f"Active Semi-Annual Period: **{period['Period']}** "
        f"(Period {room.current_period_index + 1} of {len(room.market_data)})"
    )

    # Create 4 organized tabs so the teacher screen stays clean and easy to navigate
    tab_controls, tab_students, tab_market, tab_save = st.tabs([
        "1. Period Controls",
        "2. Student Progress",
        "3. Market Data & CSV",
        "4. Save / Restore",
    ])

    # --------------------------------------------------------------------------
    # TEACHER TAB 1: CHANGE SEMI-ANNUAL PERIODS FOR ALL STUDENTS
    # --------------------------------------------------------------------------
    with tab_controls:
        st.subheader(f"Current Market Snapshot — {period['Period']}")

        # Display all 7 economic indicators from the active CSV row
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Pay Rate (6 mo)", f"${period['Pay_Rate']:.2f}")
        m2.metric("Cost of Living (6 mo)", f"${period['Cost_of_Living']:.2f}")
        m3.metric("Unemployment Rate", f"{period['Unemployment_Rate']:.1f}%")
        m4.metric("Loan Interest Rate", f"{period['Loan_InterestRate']:.1f}%")

        m5, m6, m7 = st.columns(3)
        m5.metric("Stock Yield", f"{period['Stock_Yields']:+.1f}%")
        m6.metric("Bond Yield", f"{period['Bond_Yields']:+.1f}%")
        m7.metric("Inflation / Deflation", f"{period['Inflation/Deflation']:+.1f}%")

        st.divider()
        st.subheader("Advance Semi-Annual Period")

        col_adv, col_jump = st.columns(2)

        # Main button to move everyone forward to the next period in the CSV
        with col_adv:
            st.write("Moves every student to the next semi-annual period and automatically calculates pay, jobs, yields, inflation, interest, and living costs.")
            if st.button("Advance to Next Semi-Annual Period", type="primary", use_container_width=True):
                ok, msg = room.advance_period()
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.warning(msg)

        # Manual selector in case the teacher wants to jump directly to a specific period
        with col_jump:
            period_labels = [f"{i + 1}. {row['Period']}" for i, row in enumerate(room.market_data)]
            chosen_label = st.selectbox("Or jump directly to a specific period:", period_labels, index=room.current_period_index)
            apply_on_jump = st.checkbox("Run economic calculations when jumping", value=False)
            if st.button("Set Active Period", use_container_width=True):
                chosen_index = period_labels.index(chosen_label)
                room.jump_to_period(chosen_index, apply_math=apply_on_jump)
                st.success(f"Switched active period to {room.get_current_period()['Period']}.")
                st.rerun()

    # --------------------------------------------------------------------------
    # TEACHER TAB 2: OBSERVE LIVE STUDENT PROGRESS
    # --------------------------------------------------------------------------
    with tab_students:
        st.subheader("Live Classroom Roster & Performance")
        if st.button("Refresh Student Data"):
            st.rerun()

        if not room.students:
            st.info("No students have joined yet. Once students type their names on Google Sites, they will appear here.")
        else:
            # Build a clean spreadsheet-style table of all students
            rows = []
            for student_name, s in room.students.items():
                rows.append({
                    "Student": student_name,
                    "Job Status": "Employed" if s["employed"] else "Unemployed",
                    "Cash ($)": s["cash"],
                    "Bank ($)": s["bank"],
                    "Bonds ($)": s["bonds"],
                    "Stocks ($)": s["stocks"],
                    "Loan Debt ($)": s["loan"],
                    "Net Worth ($)": room.get_net_worth(s),
                    "Last Turn Summary": s["last_note"],
                })
            df_students = pd.DataFrame(rows).sort_values(by="Net Worth ($)", ascending=False)

            # High-level class summary metrics
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Students Joined", len(df_students))
            c2.metric("Class Avg Net Worth", f"${df_students['Net Worth ($)'].mean():.2f}")
            c3.metric("Employed", int((df_students["Job Status"] == "Employed").sum()))
            c4.metric("Total Class Debt", f"${df_students['Loan Debt ($)'].sum():.2f}")

            # Interactive sortable table
            st.dataframe(df_students, use_container_width=True, hide_index=True)

            # Visual bar chart comparing each student's net worth
            st.write("#### Student Net Worth Comparison")
            st.bar_chart(df_students.set_index("Student")["Net Worth ($)"])

            # Historical line chart showing how class average net worth changed over periods
            if room.class_history:
                st.write("#### Class Average Net Worth Over Time")
                hist_df = pd.DataFrame(room.class_history).set_index("Period")
                st.line_chart(hist_df["Avg Net Worth ($)"])

    # --------------------------------------------------------------------------
    # TEACHER TAB 3: OBSERVE MARKET CHANGES & UPLOAD HISTORICAL CSV
    # --------------------------------------------------------------------------
    with tab_market:
        st.subheader("Upload Historical Economic CSV")
        st.write(
            "Upload a `.csv` file with these exact 8 columns: "
            "`Period`, `Pay_Rate`, `Inflation/Deflation`, `Bond_Yields`, "
            "`Stock_Yields`, `Unemployment_Rate`, `Cost_of_Living`, `Loan_InterestRate`."
        )

        # Let the teacher download a ready-to-edit template CSV
        st.download_button(
            label="Download Starter CSV Template",
            data=room.export_template_csv(),
            file_name="1920s_1930s_market_template.csv",
            mime="text/csv",
        )

        # File uploader for custom historical data
        csv_file = st.file_uploader("Choose your historical CSV file", type=["csv"])
        if csv_file is not None:
            if st.button("Load Uploaded CSV into Simulation", type="primary"):
                ok, msg = room.load_market_csv(csv_file)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        st.divider()
        st.subheader("Market Trends Across Uploaded Periods")
        market_df = pd.DataFrame(room.market_data)

        # Chart percentage rates across periods so the teacher can preview booms and crashes
        rate_cols = ["Stock_Yields", "Bond_Yields", "Inflation/Deflation", "Unemployment_Rate", "Loan_InterestRate"]
        st.line_chart(market_df.set_index("Period")[rate_cols])

        st.write("#### Full Period Data Table")
        st.dataframe(market_df, use_container_width=True, hide_index=True)

    # --------------------------------------------------------------------------
    # TEACHER TAB 4: SAVE & RESTORE CLASS PROGRESS
    # --------------------------------------------------------------------------
    with tab_save:
        st.subheader("Save Progress at End of Class")
        st.download_button(
            label="Download Full Class Save (.json)",
            data=room.export_state(),
            file_name=f"finance_sim_{period['Period'].replace(' ', '_')}.json",
            mime="application/json",
        )

        st.divider()
        st.subheader("Resume a Saved Class")
        save_upload = st.file_uploader("Upload a saved .json file", type=["json"])
        if save_upload is not None:
            if st.button("Restore Class Save File"):
                room.import_state(save_upload.read().decode("utf-8"))
                st.success(f"Restored class to {room.get_current_period()['Period']}!")
                st.rerun()


# ==============================================================================
# VIEW 2: STUDENT CHROMEBOOK VIEW (EMBEDDED IN GOOGLE SITES)
# ==============================================================================
else:
    # --------------------------------------------------------------------------
    # BACKGROUND AUTO-SYNC WATCHER
    # Checks every 3 seconds if the teacher changed the period.
    # Only refreshes the student's screen when the teacher makes a change,
    # so students can type dollar amounts without being interrupted!
    # --------------------------------------------------------------------------
    if "last_seen_version" not in st.session_state:
        st.session_state["last_seen_version"] = room.state_version

    @st.fragment(run_every="3s")
    def watch_for_teacher_updates():
        if st.session_state["last_seen_version"] != room.state_version:
            st.session_state["last_seen_version"] = room.state_version
            # Clear any unconfirmed transaction since the market period just changed
            st.session_state.pop("pending_tx", None)
            st.rerun(scope="app")

    watch_for_teacher_updates()

    # Header showing the current semi-annual period
    st.title(f"Financial Ledger — {period['Period']}")

    # Student login box (matching their exact name resumes their saved ledger)
    name = st.text_input("Enter your First Name & Last Initial (e.g., Alex M.):").strip()
    if not name:
        st.info("Type your name above to open your account.")
        st.stop()

    # Load this student's balances and calculate their loan eligibility
    me = room.get_or_create_student(name)
    net_worth = room.get_net_worth(me)
    loan_info = room.calculate_loan_eligibility(me)

    # Show what happened to this student on the most recent turn
    if me["employed"]:
        st.success(f"**Job Status:** Employed | **Last Update:** {me['last_note']}")
    else:
        st.error(f"**Job Status:** Unemployed | **Last Update:** {me['last_note']}")

    # Display student's 6 financial metrics
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Cash", f"${me['cash']:.2f}")
    c2.metric("Bank Savings", f"${me['bank']:.2f}")
    c3.metric("Bonds", f"${me['bonds']:.2f}")
    c4.metric("Stocks", f"${me['stocks']:.2f}")
    c5.metric("Loan Debt", f"${me['loan']:.2f}")
    c6.metric("Net Worth", f"${net_worth:.2f}")

    # Display key economic rates for this period so students can make informed choices
    st.info(
        f"**Current Period Rates ({period['Period']}):** "
        f"Loan Interest: **{period['Loan_InterestRate']:.1f}%** | "
        f"Cost of Living: **${period['Cost_of_Living']:.2f}** | "
        f"Pay Rate (if employed): **${period['Pay_Rate']:.2f}**"
    )

    # Display loan eligibility status
    with st.expander("Check My Bank Loan Eligibility", expanded=True):
        if loan_info["eligible"]:
            st.write(
                f"**Status:** {loan_info['reason']}  \n"
                f"**Available to Borrow Right Now:** `${loan_info['available_to_borrow']:.2f}` "
                f"(Max Credit Limit: `${loan_info['max_credit']:.2f}` at **{period['Loan_InterestRate']:.1f}%** interest)"
            )
        else:
            st.warning(f"**Status:** {loan_info['reason']}")

    st.divider()

    # Show feedback message from a just-completed transaction
    if "tx_feedback" in st.session_state:
        st.success(st.session_state.pop("tx_feedback"))

    # --------------------------------------------------------------------------
    # TRANSACTION BUILDER (CUSTOM DOLLAR AMOUNTS + VALIDATION + CONFIRMATION)
    # --------------------------------------------------------------------------
    st.subheader("Make a Financial Move")

    action = st.selectbox(
        "1. Choose an action:",
        [
            "Deposit Cash to Bank",
            "Withdraw Cash from Bank",
            "Buy Bonds (using Cash)",
            "Sell Bonds (to Cash)",
            "Buy Stocks (using Cash)",
            "Sell Stocks (to Cash)",
            "Take Out a Bank Loan",
            "Repay Bank Loan (using Cash)",
        ],
    )

    amount = st.number_input(
        "2. Enter dollar amount ($):",
        min_value=0.0,
        step=10.0,
        format="%.2f",
    )

    # Helper function that verifies a student is not spending more than they have
    def validate_transaction(act: str, amt: float) -> tuple[bool, str]:
        if amt <= 0:
            return False, "Please enter a dollar amount greater than $0.00."
        if act in ["Deposit Cash to Bank", "Buy Bonds (using Cash)", "Buy Stocks (using Cash)"]:
            if amt > me["cash"]:
                return False, f"Denied: You tried to use ${amt:.2f}, but you only have ${me['cash']:.2f} in Cash."
        elif act == "Withdraw Cash from Bank":
            if amt > me["bank"]:
                return False, f"Denied: You only have ${me['bank']:.2f} in Bank Savings."
        elif act == "Sell Bonds (to Cash)":
            if amt > me["bonds"]:
                return False, f"Denied: You only have ${me['bonds']:.2f} invested in Bonds."
        elif act == "Sell Stocks (to Cash)":
            if amt > me["stocks"]:
                return False, f"Denied: You only have ${me['stocks']:.2f} invested in Stocks."
        elif act == "Take Out a Bank Loan":
            if not loan_info["eligible"]:
                return False, f"Loan Denied: {loan_info['reason']}"
            if amt > loan_info["available_to_borrow"]:
                return False, f"Loan Denied: Your maximum available credit right now is ${loan_info['available_to_borrow']:.2f}."
        elif act == "Repay Bank Loan (using Cash)":
            if amt > me["cash"]:
                return False, f"Denied: You only have ${me['cash']:.2f} in Cash."
            if amt > me["loan"]:
                return False, f"Denied: Your loan balance is only ${me['loan']:.2f}. You cannot overpay."
        return True, "OK"

    # STEP A: Student clicks Review Transaction -> Validates balance before asking for confirmation
    if st.button("Review Transaction", type="primary"):
        valid, error_msg = validate_transaction(action, round(amount, 2))
        if not valid:
            st.session_state.pop("pending_tx", None)
            st.error(error_msg)
        else:
            st.session_state["pending_tx"] = {
                "action": action,
                "amount": round(amount, 2),
                "student": name,
            }

    # STEP B: Confirmation Box -> Student must confirm before balances actually change
    pending = st.session_state.get("pending_tx")
    if pending and pending.get("student") == name:
        p_act = pending["action"]
        p_amt = pending["amount"]

        confirm_text = f"**Please confirm your move:** `{p_act}` for **${p_amt:.2f}**?"
        if p_act == "Take Out a Bank Loan":
            confirm_text += f" (Variable interest rate this period: **{period['Loan_InterestRate']:.1f}%**)"

        st.warning(confirm_text)

        col_yes, col_no = st.columns(2)

        if col_yes.button("Confirm & Execute", type="primary", use_container_width=True):
            # Re-check balance right before executing for maximum safety
            valid, error_msg = validate_transaction(p_act, p_amt)
            if not valid:
                st.session_state.pop("pending_tx", None)
                st.error(error_msg)
            else:
                if p_act == "Deposit Cash to Bank":
                    me["cash"] = round(me["cash"] - p_amt, 2)
                    me["bank"] = round(me["bank"] + p_amt, 2)
                elif p_act == "Withdraw Cash from Bank":
                    me["bank"] = round(me["bank"] - p_amt, 2)
                    me["cash"] = round(me["cash"] + p_amt, 2)
                elif p_act == "Buy Bonds (using Cash)":
                    me["cash"] = round(me["cash"] - p_amt, 2)
                    me["bonds"] = round(me["bonds"] + p_amt, 2)
                elif p_act == "Sell Bonds (to Cash)":
                    me["bonds"] = round(me["bonds"] - p_amt, 2)
                    me["cash"] = round(me["cash"] + p_amt, 2)
                elif p_act == "Buy Stocks (using Cash)":
                    me["cash"] = round(me["cash"] - p_amt, 2)
                    me["stocks"] = round(me["stocks"] + p_amt, 2)
                elif p_act == "Sell Stocks (to Cash)":
                    me["stocks"] = round(me["stocks"] - p_amt, 2)
                    me["cash"] = round(me["cash"] + p_amt, 2)
                elif p_act == "Take Out a Bank Loan":
                    me["loan"] = round(me["loan"] + p_amt, 2)
                    me["cash"] = round(me["cash"] + p_amt, 2)
                elif p_act == "Repay Bank Loan (using Cash)":
                    me["cash"] = round(me["cash"] - p_amt, 2)
                    me["loan"] = round(me["loan"] - p_amt, 2)

                st.session_state.pop("pending_tx", None)
                st.session_state["tx_feedback"] = f"Confirmed: {p_act} (${p_amt:.2f}) completed!"
                st.rerun()

        if col_no.button("Cancel", use_container_width=True):
            st.session_state.pop("pending_tx", None)
            st.rerun()
