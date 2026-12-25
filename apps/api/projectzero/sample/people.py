# SPDX-License-Identifier: AGPL-3.0-only

"""Who works at the made-up company. All of them are invented, and `.example` is no address that mail can reach."""

COMPANY = ("Marsa Coffee", "مرسى للقهوة")
DOMAIN = "marsa.example"

# Name for this code -> first and last name in English and Arabic, department, manager.
PEOPLE = {
    "layla": (("Layla", "Haddad"), ("ليلى", "حداد"), "OPS", None),
    "omar": (("Omar", "Nasser"), ("عمر", "ناصر"), "IT", "layla"),
    "sara": (("Sara", "Khalil"), ("سارة", "خليل"), "HR", "layla"),
    "yusuf": (("Yusuf", "Amin"), ("يوسف", "أمين"), "FIN", "layla"),
    "maya": (("Maya", "Rahman"), ("مايا", "رحمن"), "MKT", "layla"),
    "tariq": (("Tariq", "Saleh"), ("طارق", "صالح"), "OPS", "layla"),
    "nour": (("Nour", "Ibrahim"), ("نور", "إبراهيم"), "OPS", "layla"),
    "hana": (("Hana", "Suleiman"), ("هناء", "سليمان"), "OPS", "nour"),
    "karim": (("Karim", "Fawzi"), ("كريم", "فوزي"), "OPS", "layla"),
    "dina": (("Dina", "Mansour"), ("دينا", "منصور"), "IT", "omar"),
    "adam": (("Adam", "Reed"), ("آدم", "ريد"), "IT", "omar"),
    "rana": (("Rana", "Yousef"), ("رنا", "يوسف"), "FIN", "yusuf"),
    "salma": (("Salma", "Idris"), ("سلمى", "إدريس"), "MKT", "maya"),
    "bilal": (("Bilal", "Osman"), ("بلال", "عثمان"), "HR", "sara"),
}
OWNER = "layla"
ADMIN = "omar"

# Key of the ready-made department in the setup guide -> its code and who manages it.
DEPARTMENTS = {
    "operations": ("OPS", "layla"),
    "it": ("IT", "omar"),
    "hr": ("HR", "sara"),
    "finance": ("FIN", "yusuf"),
    "marketing": ("MKT", "maya"),
}
# Name, department, members. The first one leads it.
TEAMS = (
    (("Baristas", "معدّو القهوة"), "OPS", ("nour", "hana", "tariq")),
    (("Support desk", "مكتب الدعم"), "IT", ("dina", "adam")),
    (("Payments", "المدفوعات"), "FIN", ("rana", "yusuf")),
)
