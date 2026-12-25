# SPDX-License-Identifier: AGPL-3.0-only

"""What people write and meet about: docs, notes, meetings, personal tasks, and the client."""

# Project, who, day, title, paragraphs. A line that starts with "- " is a point of a list, one with "# " a heading.
DOCS = (
    (
        "CAFE",
        "nour",
        -38,
        ("Corniche café: what it should be", "مقهى الكورنيش: كيف نريده"),
        (
            (
                "A quiet place by the sea for people who stay an hour, not five minutes.",
                "مكان هادئ على البحر لمن يبقى ساعة لا خمس دقائق.",
            ),
            ("# What matters", "# ما يهمنا"),
            ("- 38 seats, a third of them outside", "- 38 مقعدًا، ثلثها في الخارج"),
            ("- One bar, open on both sides", "- بار واحد مفتوح من الجهتين"),
            ("- Everything reachable with a pram", "- كل شيء متاح لعربات الأطفال"),
            ("# What we leave out", "# ما نتركه"),
            ("No screens, no loud music, no hot kitchen.", "لا شاشات ولا موسيقى عالية ولا مطبخ ساخن."),
        ),
    ),
    (
        "CAFE",
        "hana",
        -8,
        ("Training week, day by day", "أسبوع التدريب يومًا بيوم"),
        (
            ("Six new baristas, two trainers.", "ستة من معدّي القهوة الجدد ومدربان."),
            ("- Day 1: the beans and the grinder", "- اليوم الأول: الحبوب والمطحنة"),
            ("- Day 2: espresso, fifty times", "- اليوم الثاني: الإسبريسو خمسين مرة"),
            ("- Day 3: milk", "- اليوم الثالث: الحليب"),
            ("- Day 4: till and guests", "- اليوم الرابع: الصندوق والضيوف"),
            ("- Day 5: a full day with friends", "- اليوم الخامس: يوم كامل مع الأصدقاء"),
        ),
    ),
    (
        "MENU",
        "tariq",
        -22,
        ("Cardamom latte", "لاتيه بالهيل"),
        (
            (
                "Eighteen grams of coffee, two crushed cardamom pods, milk at 60 degrees.",
                "ثمانية عشر غرامًا من القهوة وحبتا هيل مطحونتان وحليب بحرارة 60 درجة.",
            ),
            ("Guests liked it less sweet than we did.", "فضّله الضيوف أقل حلاوة مما فضّلناه."),
        ),
    ),
    (
        "SHOP",
        "adam",
        -15,
        ("How a new version goes live", "طريقة نشر نسخة جديدة"),
        (
            ("- Ask one person to look at it", "- عرضها على شخص آخر"),
            (
                "- Publish before noon, never on the last day of the week",
                "- النشر قبل الظهر، وليس في آخر يوم من الأسبوع",
            ),
            ("- Buy one bag of beans yourself", "- شراء كيس حبوب للتجربة"),
        ),
    ),
    (
        "CLOSE",
        "yusuf",
        -30,
        ("Who signs what", "من يوقّع ماذا"),
        (("Up to 1,000: the manager. Above that: finance too.", "حتى 1,000: المدير. وما زاد: المالية أيضًا."),),
    ),
)

# Who and what.
NOTES = (
    ("nour", ("Ask the harbour office about the terrace lights", "سؤال إدارة الميناء عن أضواء الشرفة")),
    ("nour", ("Taste the pistachio cake again, less sugar", "تذوق كعكة الفستق مجددًا بسكر أقل")),
    ("nour", ("Birthday of Hana on Thursday", "عيد ميلاد هناء يوم الخميس")),
    ("layla", ("Seats outside: permit until May", "المقاعد الخارجية: الرخصة حتى مايو")),
    ("layla", ("Thank the building team", "شكر فريق البناء")),
)

# Project, who, day, hour, minutes, title, where, participants.
MEETINGS = (
    (
        "CAFE",
        "nour",
        -14,
        10,
        45,
        ("Weekly round on site", "الجولة الأسبوعية في الموقع"),
        ("Corniche café", "مقهى الكورنيش"),
        ("karim", "tariq"),
    ),
    (
        "CAFE",
        "nour",
        0,
        14,
        45,
        ("Weekly round on site", "الجولة الأسبوعية في الموقع"),
        ("Corniche café", "مقهى الكورنيش"),
        ("karim", "tariq"),
    ),
    (
        "CAFE",
        "sara",
        1,
        9,
        30,
        ("Contracts: open questions", "العقود: أسئلة مفتوحة"),
        ("Meeting room", "غرفة الاجتماعات"),
        ("bilal", "nour"),
    ),
    (
        "MENU",
        "maya",
        1,
        11,
        60,
        ("Taste the winter menu", "تذوق قائمة الشتاء"),
        ("Roastery", "المحمصة"),
        ("tariq", "hana", "salma", "nour"),
    ),
    (
        "SHOP",
        "adam",
        2,
        10,
        30,
        ("What goes live this week", "ما يُنشر هذا الأسبوع"),
        ("Online", "عبر الإنترنت"),
        ("omar", "dina"),
    ),
    (
        "DUNE",
        "tariq",
        3,
        13,
        60,
        ("Blue Dune: machines and training", "الكثيب الأزرق: الآلات والتدريب"),
        ("Hotel lobby", "بهو الفندق"),
        ("layla", "karim"),
    ),
)

# Who, title, day due, done.
PERSONAL = (
    ("nour", ("Call the health office", "الاتصال بإدارة الصحة"), 0, False),
    ("nour", ("Write the first shift plan by hand", "كتابة أول جدول مناوبات يدويًا"), 1, False),
    ("nour", ("Book the photographer", "حجز المصوّر"), 3, False),
    ("nour", ("Return the borrowed drill", "إعادة المثقاب المستعار"), -1, True),
    ("layla", ("Read the hotel contract once more", "قراءة عقد الفنادق مرة أخرى"), 0, False),
)

# Place, who, day, example it begins with, the people it tells or asks. The first one is the longest ago.
AUTOMATIONS = (
    (("project", "CAFE"), "nour", -34, "tell_when_done", ()),
    (("project", "CAFE"), "nour", -33, "due_tomorrow", ()),
    (("project", "CAFE"), "nour", -33, "urgent_first", ("karim",)),
    (("department", "it"), "omar", -30, "sort_requests", ("dina",)),
    (("project", "MENU"), "maya", -25, "nobody_took_it", ("salma",)),
    (("project", "SHOP"), "adam", -20, "sign_off", ("omar",)),
)
SIGNS_OFF = "omar"

CLIENT = {
    "name": ("Blue Dune Hotels", "فنادق الكثيب الأزرق"),
    "notes": (
        "Four hotels on the coast. Invoices go to the head office.",
        "أربعة فنادق على الساحل. تُرسل الفواتير إلى المكتب الرئيسي.",
    ),
    "contacts": (
        (("Lina Farouk", "لينا فاروق"), ("Purchasing", "المشتريات"), "lina@bluedune.example"),
        (("Samir Haddad", "سمير حداد"), ("Hotel manager", "مدير فندق"), "samir@bluedune.example"),
    ),
    "project": "DUNE",
}
