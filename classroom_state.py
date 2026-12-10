import json
import streamlit as st

class ClassroomRoom:
    def __init__(self):
        self.year = 1920
        self.quarter = 1
        self.active_event = "1920 Post-WWI Adjustment: Economy is steady."
        self.students = {}

    def advance_quarter(self):
        self.quarter += 1
        if self.quarter > 4:
            self.quarter = 1
            self.year += 1

    def export_state(self) -> str:
        return json.dumps({
            "year": self.year,
            "quarter": self.quarter,
            "active_event": self.active_event,
            "students": self.students
        }, indent=2)

    def import_state(self, json_str: str):
        data = json.loads(json_str)
        self.year = data["year"]
        self.quarter = data["quarter"]
        self.active_event = data["active_event"]
        self.students = data["students"]

@st.cache_resource
def get_room():
    return ClassroomRoom()
