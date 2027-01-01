"""Fixed choices for the registration form. The website reads these from
GET /reference/options, and the API rejects anything not listed.

data/banks.json is a snapshot of https://api.paystack.co/bank?country=nigeria
(taken January 2027). Refresh it when banks are added or renamed.
"""

import json
from pathlib import Path

BANKS: list[str] = json.loads((Path(__file__).parent / "data" / "banks.json").read_text(encoding="utf-8"))

_COMMON = [
    "Access Bank", "Citibank Nigeria", "Ecobank Nigeria", "Fidelity Bank", "First Bank of Nigeria",
    "First City Monument Bank", "Globus Bank", "Guaranty Trust Bank", "Jaiz Bank", "Keystone Bank",
    "Kuda Bank", "Lotus Bank", "Moniepoint MFB", "OPay Digital Services Limited (OPay)", "PalmPay",
    "Parallex Bank", "Polaris Bank", "PremiumTrust Bank", "Providus Bank", "Stanbic IBTC Bank",
    "Standard Chartered Bank", "Sterling Bank", "Suntrust Bank", "TAJ Bank", "Titan Bank",
    "Union Bank of Nigeria", "United Bank For Africa", "Unity Bank", "Wema Bank", "Zenith Bank",
]
COMMON_BANKS = [name for name in _COMMON if name in BANKS]
OTHER_BANKS = [name for name in BANKS if name not in COMMON_BANKS]

# The requirement documents don't give a list; confirm this one with the client.
OCCUPATIONS = [
    "Accountant / Auditor", "Administrator / Office staff", "Artisan (carpenter, welder, plumber, etc.)",
    "Banker / Finance professional", "Business owner", "Civil servant", "Clergy / Religious worker",
    "Driver / Transport worker", "Engineer", "Farmer", "Fashion designer / Tailor",
    "Hairdresser / Beautician", "Health worker (doctor, nurse, pharmacist, etc.)", "IT / Technology professional",
    "Lawyer", "Military / Police / Security", "Private sector employee", "Retired", "Student",
    "Teacher / Lecturer", "Trader", "Unemployed", "Other",
]
