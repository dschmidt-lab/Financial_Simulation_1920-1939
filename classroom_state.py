# ==============================================================================
# FILE: classroom_state.py
# PURPOSE: Stores the shared classroom world, runs economic calculations,
#          evaluates student loan eligibility, and handles CSV + Save/Load files.
# ==============================================================================

import io
import json
import random
import pandas as pd
import streamlit as st

# These are the exact 8 column names your CSV file must have.
REQUIRED_CSV_COLUMNS = [
    "Period",
    "Pay_Rate",
    "Inflation/Deflation",
    "Bond_Yields",
    "Stock_Yields",
    "Unemployment_Rate",
    "Cost_of_Living",
    "Loan_InterestRate",
]

# Default starter data so the app works immediately before you upload your own CSV.
# Note: Rates (Inflation, Yields, Unemployment, Loan Interest) are percentages (e.g., 5.0 = 5%).
# Pay_Rate and Cost_of_Living are dollar amounts for a 6-month (semi-annual) period.
DEFAULT_MARKET_DATA = [
    {"Period": "1928 H1", "Pay_Rate": 600.0, "Inflation/Deflation": -1.0, "Bond_Yields": 2.2, "Stock_Yields": 12.0, "Unemployment_Rate": 4.2, "Cost_of_Living": 450.0, "Loan_InterestRate": 5.5},
    {"Period": "1928 H2", "Pay_Rate": 620.0, "Inflation/Deflation": 0.5,  "Bond_Yields": 2.3, "Stock_Yields": 15.0, "Unemployment_Rate": 4.0, "Cost_of_Living": 460.0, "Loan_InterestRate": 6.0},
    {"Period": "1929 H1", "Pay_Rate": 630.0, "Inflation/Deflation": 0.0,  "Bond_Yields": 2.4, "Stock_Yields": 10.0, "Unemployment_Rate": 3.2, "Cost_of_Living": 460.0, "Loan_InterestRate": 7.5},
    {"Period": "1929 H2", "Pay_Rate": 550.0, "Inflation/Deflation": -2.5, "Bond_Yields": 2.5, "Stock_Yields": -35.0,"Unemployment_Rate": 9.0, "Cost_of_Living": 440.0, "Loan_InterestRate": 8.0},
    {"Period": "1930 H1", "Pay_Rate": 500.0, "Inflation/Deflation": -4.0, "Bond_Yields": 2.0, "Stock_Yields": -18.0,"Unemployment_Rate": 14.0,"Cost_of_Living": 410.0, "Loan_InterestRate": 6.5},
    {"Period": "1931 H1", "Pay_Rate": 420.0, "Inflation/Deflation": -8.0, "Bond_Yields": 1.8, "Stock_Yields": -25.0,"Unemployment_Rate": 20.0,"Cost_of_Living": 370.0, "Loan_InterestRate": 6.0},
]


def clean_number(value) -> float:
    """
    Helper function that cleans numbers from Excel/Google Sheets CSV exports.
    Example: turns '$1,200.50' or '8.5%' into the plain number 1200.50 or 8.5.
    """
    if pd.isna(value):
        return 0.0
    text = str(value).replace("$", "").replace(",", "").replace("%", "").strip()
    return float(text)


class ClassroomRoom:
    """
    Holds all live data for the entire classroom in one shared place.
    Every student Chromebook and the Teacher Master Browser read from this object.
    """

    def __init__(self):
        # List of dictionaries, where each dictionary is one semi-annual period from the CSV
        self.market_data = list(DEFAULT_MARKET_DATA)
        # Tracks which row of market_data is currently active (starts at row 0)
        self.current_period_index = 0
        # Dictionary storing every student's finances: {"Alex M.": {...}, "Sam T.": {...}}
        self.students = {}
        # Tracks class averages after each period so the teacher can view a progress chart
        self.class_history = []
        # Version number increases every time the teacher changes the period or loads data.
        # Student browsers watch this number to know when to auto-refresh their screens.
        self.state_version = 1

    # --------------------------------------------------------------------------
    # SECTION 1: READING CURRENT MARKET DATA & CSV UPLOADS
    # --------------------------------------------------------------------------
    def get_current_period(self) -> dict:
        """Returns the economic numbers for the currently active semi-annual period."""
        if not self.market_data:
            return DEFAULT_MARKET_DATA[0]
        safe_index = min(self.current_period_index, len(self.market_data) - 1)
        return self.market_data[safe_index]

    def load_market_csv(self, uploaded_file) -> tuple[bool, str]:
        """
        Reads a CSV uploaded by the teacher, checks that all 8 required columns exist,
        cleans formatting symbols ($, %, commas), and replaces the simulation's market data.
        Returns: (True/False for success, status message)
        """
        try:
            df = pd.read_csv(uploaded_file)
            # Remove accidental leading/trailing spaces from column names
            df.columns = [col.strip() for col in df.columns]

            # Check if any required column is missing
            missing = [col for col in REQUIRED_CSV_COLUMNS if col not in df.columns]
            if missing:
                return False, f"CSV is missing these required columns: {', '.join(missing)}"

            if len(df) == 0:
                return False, "The uploaded CSV file has no data rows."

            # Convert each row into a clean Python dictionary
            cleaned_rows = []
            for _, row in df.iterrows():
                cleaned_rows.append({
                    "Period": str(row["Period"]).strip(),
                    "Pay_Rate": clean_number(row["Pay_Rate"]),
                    "Inflation/Deflation": clean_number(row["Inflation/Deflation"]),
                    "Bond_Yields": clean_number(row["Bond_Yields"]),
                    "Stock_Yields": clean_number(row["Stock_Yields"]),
                    "Unemployment_Rate": clean_number(row["Unemployment_Rate"]),
                    "Cost_of_Living": clean_number(row["Cost_of_Living"]),
                    "Loan_InterestRate": clean_number(row["Loan_InterestRate"]),
                })

            self.market_data = cleaned_rows
            self.current_period_index = 0
            self.state_version += 1
            return True, f"Loaded {len(cleaned_rows)} semi-annual periods successfully! Reset to Period 1 ({cleaned_rows[0]['Period']})."

        except Exception as err:
            return False, f"Could not read CSV file. Details: {err}"

    def export_template_csv(self) -> str:
        """Converts the current market data into CSV text so the teacher can download a template."""
        df = pd.DataFrame(self.market_data, columns=REQUIRED_CSV_COLUMNS)
        return df.to_csv(index=False)

    # --------------------------------------------------------------------------
    # SECTION 2: STUDENT ACCOUNTS & LOAN ELIGIBILITY ALGORITHM
    # --------------------------------------------------------------------------
    def get_or_create_student(self, name: str) -> dict:
        """Finds an existing student ledger or creates a new one with starting cash."""
        if name not in self.students:
            self.students[name] = {
                "cash": 200.0,       # Money on hand (affected by inflation/deflation)
                "bank": 0.0,         # Money stored safely in bank savings
                "bonds": 0.0,        # Money invested in bonds (earns Bond_Yields)
                "stocks": 0.0,       # Money invested in stocks (earns Stock_Yields)
                "loan": 0.0,         # Current money owed to the bank
                "employed": True,    # Job status (True = Employed, False = Unemployed)
                "last_note": "Joined simulation with $200.00 cash.",
            }
        return self.students[name]

    def get_total_assets(self, student: dict) -> float:
        """Adds up everything a student owns (excluding debt)."""
        return round(student["cash"] + student["bank"] + student["bonds"] + student["stocks"], 2)

    def get_net_worth(self, student: dict) -> float:
        """Calculates Net Worth = Total Assets minus Loan Debt."""
        return round(self.get_total_assets(student) - student["loan"], 2)

    def calculate_loan_eligibility(self, student: dict) -> dict:
        """
        Simple banking algorithm to decide if a student qualifies for a loan
        and how much more they are allowed to borrow.

        RULES (you can adjust these numbers anytime):
        1. Employed students qualify for: $200 base credit + 50% of their total assets.
        2. Unemployed students with at least $200 in assets qualify for a
           collateral-backed loan of: 40% of their total assets.
        3. Unemployed students with less than $200 in assets are NOT eligible ($0 limit).
        """
        assets = self.get_total_assets(student)
        current_loan = student["loan"]

        if student["employed"]:
            max_credit = round(200.0 + (assets * 0.50), 2)
            reason = "Approved (Employed: $200 base + 50% of total assets)."
            eligible = True
        elif assets >= 200.0:
            max_credit = round(assets * 0.40, 2)
            reason = "Approved with Collateral (Unemployed, but assets are at least $200: 40% of assets)."
            eligible = True
        else:
            max_credit = 0.0
            reason = "Denied (Unemployed with less than $200.00 in total assets)."
            eligible = False

        # Subtract any loan they already owe to find how much MORE they can borrow right now
        available_to_borrow = round(max(0.0, max_credit - current_loan), 2)

        if eligible and available_to_borrow <= 0:
            eligible = False
            reason = f"Credit limit reached (Current loan of ${current_loan:.2f} meets max limit of ${max_credit:.2f})."

        return {
            "eligible": eligible,
            "max_credit": max_credit,
            "available_to_borrow": available_to_borrow,
            "reason": reason,
        }

    # --------------------------------------------------------------------------
    # SECTION 3: ADVANCING THE SEMI-ANNUAL PERIOD (ECONOMIC ENGINE)
    # --------------------------------------------------------------------------
    def apply_period_to_students(self):
        """
        Runs all economic calculations from the active CSV period for every student:
        1. Random unemployment roll based on Unemployment_Rate
        2. Pay_Rate income for employed students
        3. Bond_Yields and Stock_Yields applied to investments
        4. Loan_InterestRate applied to existing debt
        5. Inflation/Deflation applied to cash assets
        6. Cost_of_Living deducted (pulls from Cash -> Bank -> Emergency Loan if short)
        """
        period = self.get_current_period()

        for name, s in self.students.items():
            notes = []

            # 1. JOB STATUS CHECK (Random roll between 0 and 100)
            # Example: If Unemployment_Rate is 20%, a roll below 20 means the student loses their job.
            roll = random.uniform(0, 100)
            s["employed"] = roll >= period["Unemployment_Rate"]

            # 2. PAY RATE (Only employed students get paid)
            if s["employed"]:
                pay = period["Pay_Rate"]
                s["cash"] = round(s["cash"] + pay, 2)
                notes.append(f"Employed (+${pay:.2f} pay)")
            else:
                notes.append("Unemployed ($0 pay)")

            # 3. BOND & STOCK INVESTMENT RETURNS
            bond_rate = period["Bond_Yields"] / 100.0
            stock_rate = period["Stock_Yields"] / 100.0
            s["bonds"] = round(max(0.0, s["bonds"] * (1.0 + bond_rate)), 2)
            s["stocks"] = round(max(0.0, s["stocks"] * (1.0 + stock_rate)), 2)

            # 4. VARIABLE LOAN INTEREST (Applied to any unpaid loan balance)
            if s["loan"] > 0:
                loan_rate = period["Loan_InterestRate"] / 100.0
                interest_added = round(s["loan"] * loan_rate, 2)
                s["loan"] = round(s["loan"] + interest_added, 2)
                notes.append(f"Loan interest (+${interest_added:.2f})")

            # 5. INFLATION / DEFLATION ON CASH ASSETS
            # Positive inflation (+5%) reduces cash's real value by 5%.
            # Negative deflation (-5%) increases cash's real purchasing power by 5%.
            infl_rate = period["Inflation/Deflation"] / 100.0
            s["cash"] = round(max(0.0, s["cash"] * (1.0 - infl_rate)), 2)

            # 6. COST OF LIVING DEDUCTION
            # Paid from Cash first. If Cash runs out, pulls from Bank.
            # If Bank also runs out, unpaid living costs are added to Loan Debt.
            living_cost = period["Cost_of_Living"]
            if s["cash"] >= living_cost:
                s["cash"] = round(s["cash"] - living_cost, 2)
                notes.append(f"Living costs (-${living_cost:.2f})")
            else:
                remainder = round(living_cost - s["cash"], 2)
                s["cash"] = 0.0
                if s["bank"] >= remainder:
                    s["bank"] = round(s["bank"] - remainder, 2)
                    notes.append(f"Living costs (-${living_cost:.2f}; used Bank)")
                else:
                    unpaid = round(remainder - s["bank"], 2)
                    s["bank"] = 0.0
                    s["loan"] = round(s["loan"] + unpaid, 2)
                    notes.append(f"Short on living costs! +${unpaid:.2f} added to Loan")

            # Save a readable summary so the student sees what happened during the turn
            s["last_note"] = f"[{period['Period']}] " + " | ".join(notes)

        # Record class snapshot for the teacher's progress chart
        self._record_class_snapshot(period["Period"])

    def _record_class_snapshot(self, period_label: str):
        """Saves average class net worth and employment count for the teacher chart."""
        if not self.students:
            return
        net_worths = [self.get_net_worth(s) for s in self.students.values()]
        avg_nw = round(sum(net_worths) / len(net_worths), 2)
        employed_count = sum(1 for s in self.students.values() if s["employed"])
        self.class_history.append({
            "Period": period_label,
            "Avg Net Worth ($)": avg_nw,
            "Employed Students": employed_count,
        })

    def advance_period(self) -> tuple[bool, str]:
        """Moves the entire class to the next semi-annual period and runs all calculations."""
        if self.current_period_index + 1 >= len(self.market_data):
            return False, "You are already on the final period of your CSV data."
        self.current_period_index += 1
        self.apply_period_to_students()
        self.state_version += 1
        return True, f"Advanced class to {self.get_current_period()['Period']}!"

    def jump_to_period(self, new_index: int, apply_math: bool = False):
        """Lets the teacher switch directly to any semi-annual period in the CSV."""
        self.current_period_index = max(0, min(new_index, len(self.market_data) - 1))
        if apply_math:
            self.apply_period_to_students()
        self.state_version += 1

    # --------------------------------------------------------------------------
    # SECTION 4: SAVE & RESTORE CLASS PROGRESS (.json)
    # --------------------------------------------------------------------------
    def export_state(self) -> str:
        """Packages the entire simulation (students, market CSV, history) into a JSON save file."""
        return json.dumps({
            "market_data": self.market_data,
            "current_period_index": self.current_period_index,
            "students": self.students,
            "class_history": self.class_history,
        }, indent=2)

    def import_state(self, json_str: str):
        """Restores a previously downloaded JSON save file into the live classroom."""
        data = json.loads(json_str)
        self.market_data = data.get("market_data", list(DEFAULT_MARKET_DATA))
        self.current_period_index = data.get("current_period_index", 0)
        self.students = data.get("students", {})
        self.class_history = data.get("class_history", [])
        self.state_version += 1


# @st.cache_resource ensures ONLY ONE ClassroomRoom exists on the server,
# so the teacher and all students share the exact same live data.
@st.cache_resource
def get_room() -> ClassroomRoom:
    return ClassroomRoom()
