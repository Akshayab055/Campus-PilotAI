"""Print a TechNova Gmail demo announcement using concrete local dates."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


if __name__ == "__main__":
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    print(f"""Subject: Campus Recruitment Drive - TechNova Solutions

Dear Placement Officer,

TechNova Solutions is conducting a campus recruitment drive for 2027 graduates.
Role: Associate Software Engineer
Package: 5 LPA
Eligible departments: CSE, IT and AI&DS
Minimum CGPA: 7.5
Active backlogs: Not permitted
Registration deadline: {today + timedelta(days=3)} at 17:00 IST
Recruitment date: {today + timedelta(days=5)}
Venue: College Placement Cell

Regards,
TechNova Recruitment Team""")
