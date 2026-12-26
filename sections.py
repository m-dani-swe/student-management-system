"""What each section stores. Edit this file to add or remove fields.

Each field is: (name, label, type, required, choices)
Types: text, number, date, time, email, tel, textarea, select, student, teacher
"""


def F(name, label, kind="text", required=False, choices=None):
    return {"name": name, "label": label, "type": kind, "required": required,
            "choices": choices or []}


def S(name, label, choices, required=False):
    return F(name, label, "select", required, choices)


CLASSES = ["KG"] + [str(n) for n in range(1, 11)]  # KG to 10th grade


def class_order(name):
    """Sort key so classes list as KG, 1, 2 ... 10 (anything else goes last)."""
    return CLASSES.index(name) if name in CLASSES else len(CLASSES)


def next_class(name):
    """The class after this one. 10th grade becomes Alumni."""
    if name not in CLASSES:
        return name
    position = CLASSES.index(name) + 1
    return CLASSES[position] if position < len(CLASSES) else "Alumni"

SECTIONS = ["A", "B", "C", "D"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# key: (title, fields)
PAGES = {
    "books": ("Library Books", [
        F("title", "Book Title", required=True), F("author", "Author", required=True),
        F("isbn", "ISBN"), F("publisher", "Publisher"), F("category", "Category"),
        F("copies", "Total Copies", "number", True), F("shelf", "Shelf Number"),
        F("notes", "Notes", "textarea")]),
    "issues": ("Book Issues", [
        F("student", "Student", "student", True), F("book", "Book Title", required=True),
        F("issue_date", "Issue Date", "date", True), F("due_date", "Due Date", "date", True),
        F("return_date", "Return Date", "date"), F("fine", "Fine", "number"),
        S("status", "Status", ["Issued", "Returned", "Lost"], True)]),
    "account": ("Account", [
        S("kind", "Type", ["Income", "Expense"], True),
        S("category", "Category", ["Tuition Fee", "Admission Fee", "Exam Fee", "Transport Fee",
                                   "Dormitory Fee", "Salary", "Utilities", "Supplies", "Other"], True),
        F("amount", "Amount", "number", True), F("date", "Date", "date", True),
        F("student", "Student", "student"), F("teacher", "Teacher", "teacher"),
        S("method", "Payment Method", ["Cash", "Bank Transfer", "Card", "Cheque"]),
        S("status", "Status", ["Paid", "Pending"], True),
        F("reference", "Receipt Number"), F("notes", "Notes", "textarea")]),
    "classes": ("Class", [
        S("class_name", "Class", CLASSES, True), S("section", "Section", SECTIONS, True),
        F("teacher", "Class Teacher", "teacher"), F("room", "Room Number"),
        F("capacity", "Capacity", "number"), F("year", "Academic Year"),
        F("notes", "Notes", "textarea")]),
    "subjects": ("Subject", [
        F("name", "Subject Name", required=True), F("code", "Subject Code", required=True),
        S("class_name", "Class", CLASSES, True), F("teacher", "Teacher", "teacher"),
        S("kind", "Type", ["Theory", "Practical", "Both"]),
        F("full_marks", "Full Marks", "number"), F("pass_marks", "Pass Marks", "number"),
        F("description", "Description", "textarea")]),
    "routine": ("Routine", [
        S("class_name", "Class", CLASSES, True), S("section", "Section", SECTIONS, True),
        S("day", "Day", DAYS, True), F("subject", "Subject", required=True),
        F("teacher", "Teacher", "teacher"), F("start", "Start Time", "time", True),
        F("end", "End Time", "time", True), F("room", "Room Number")]),
    "attendance": ("Attendance", [
        F("student", "Student", "student", True), F("date", "Date", "date", True),
        S("status", "Status", ["Present", "Absent", "Late", "Leave"], True),
        F("remarks", "Remarks", "textarea")]),
    "exams": ("Exam Schedule", [
        F("name", "Exam Name", required=True), S("class_name", "Class", CLASSES, True),
        F("subject", "Subject", required=True), F("date", "Date", "date", True),
        F("start", "Start Time", "time"), F("end", "End Time", "time"),
        F("room", "Room Number"), F("total", "Total Marks", "number"),
        F("instructions", "Instructions", "textarea")]),
    "results": ("Exam Results", [
        F("student", "Student", "student", True), F("exam", "Exam Name", required=True),
        F("subject", "Subject", required=True), F("obtained", "Marks Obtained", "number", True),
        F("total", "Total Marks", "number", True), F("remarks", "Remarks", "textarea")]),
    "notices": ("Notice", [
        F("title", "Title", required=True), F("date", "Publish Date", "date", True),
        S("audience", "Audience", ["Everyone", "Students", "Teachers", "Parents"], True),
        S("priority", "Priority", ["Normal", "Important", "Urgent"]),
        F("expiry", "Expiry Date", "date"), F("author", "Posted By"),
        F("message", "Message", "textarea", True)]),
    "routes": ("Transport Routes", [
        F("route", "Route Name", required=True), F("vehicle", "Vehicle Number", required=True),
        F("driver", "Driver Name", required=True), F("phone", "Driver Phone", "tel"),
        F("licence", "Licence Number"), F("seats", "Seats", "number"),
        F("pickup", "Pickup Time", "time"), F("drop", "Drop Time", "time"),
        F("fare", "Monthly Fare", "number"), F("stops", "Stops", "textarea")]),
    "riders": ("Transport Students", [
        F("student", "Student", "student", True), F("route", "Route Name", required=True),
        F("stop", "Pickup Stop", required=True), F("start_date", "Start Date", "date"),
        S("status", "Status", ["Active", "Stopped"], True)]),
    "dormitory": ("Dormitory", [
        F("student", "Student", "student", True), F("building", "Building", required=True),
        F("room", "Room Number", required=True), F("bed", "Bed Number"),
        S("room_type", "Room Type", ["Single", "Double", "Shared"]),
        F("check_in", "Check-in Date", "date", True), F("check_out", "Check-out Date", "date"),
        F("fee", "Monthly Fee", "number"), F("warden", "Warden Name"),
        F("guardian_phone", "Guardian Phone", "tel"), F("notes", "Notes", "textarea")]),
}

# Sidebar: (label, main page, second page or None)
MENU = [
    ("Library", "books", "issues"), ("Account", "account", None), ("Class", "classes", None),
    ("Subject", "subjects", None), ("Routine", "routine", None),
    ("Attendance", "attendance", None), ("Exam", "exams", "results"),
    ("Notice", "notices", None), ("Transport", "routes", "riders"),
    ("Dormitory", "dormitory", None),
]
