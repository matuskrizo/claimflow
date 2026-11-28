"""Generate the register of fictional insurance policies (one PDF per policy number).

Every policy number that appears in the golden dataset or in demo-pdf/ gets a policy document, so
a claims handler can open the policy next to the claim and compare: who is insured, which product,
since when, limits and deductibles. Data is consistent with the claims (holder, line of business,
licence plate); for claims with fraud signals the policy starts a few days before the incident,
exactly as the claim text says.

Run:  python -m evals.generate_policies        (writes backend/policies/)
All people, companies and numbers are fictional.
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [ROOT / "evals" / "dataset", ROOT.parent / "demo-pdf"]
OUT = ROOT / "policies"

FONTS = {
    "Doc": ["/Library/Fonts/Arial Unicode.ttf",
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "DocBold": ["/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
}  # fmt: skip

# Days between policy start and incident, as stated in the claim text (fraud signals).
START_OVERRIDES: dict[str, int | date] = {
    "case_07": 5,
    "case_15": 9,
    "demo_10": 3,
    "demo_11": date(2026, 11, 1),
}
HOLDER_OVERRIDES = {"demo_14": "STAVMONT Slovakia s.r.o."}  # company policy, claim by its director

PRODUCTS = {
    "motor": {
        "name": "AUTO Plus – havarijné poistenie a PZP",
        "premium": 640,
        "cover": [
            ("PZP – škoda na zdraví", "5 240 000 €"),
            ("PZP – vecná škoda", "1 050 000 €"),
            ("Havarijné poistenie", "do všeobecnej hodnoty vozidla"),
            ("Poistenie skiel", "1 000 €"),
        ],
        "deductible": "5 %, najmenej 150 € (sklá bez spoluúčasti)",
        "exclusions": [
            "jazda pod vplyvom alkoholu alebo návykových látok",
            "vozidlo bez platnej technickej kontroly",
        ],
    },
    "property": {
        "name": "DOMOV – poistenie nehnuteľnosti a domácnosti",
        "premium": 290,
        "cover": [
            ("Nehnuteľnosť", "180 000 €"),
            ("Domácnosť", "40 000 €"),
            ("Cennosti, šperky a hotovosť (sublimit)", "2 000 €"),
            ("Zodpovednosť z bývania", "50 000 €"),
        ],
        "deductible": "100 €",
        "exclusions": [
            "krádež bez stôp násilného vniknutia",
            "škody spôsobené postupným pôsobením vlhkosti",
        ],
    },
    "liability": {
        "name": "ISTOTA – poistenie zodpovednosti za škodu",
        "premium": 120,
        "cover": [("Limit plnenia", "100 000 €"), ("Škody na prenajatých veciach", "5 000 €")],
        "deductible": "10 %, najmenej 200 €",
        "exclusions": ["úmyselne spôsobená škoda", "škoda na veciach v užívaní poisteného"],
    },
    "travel": {
        "name": "SVET – cestovné poistenie (ročné)",
        "premium": 95,
        "cover": [
            ("Liečebné náklady v zahraničí", "150 000 €"),
            ("Batožina", "1 500 €"),
            ("Stornovanie zájazdu", "2 000 €"),
            ("Zodpovednosť v zahraničí", "50 000 €"),
        ],
        "deductible": "bez spoluúčasti, batožina 30 €",
        "exclusions": ["rizikové športy bez pripoistenia", "cesty do krajín s varovaním MZV"],
    },
    "health": {
        "name": "ISTOTA – úrazové poistenie",
        "premium": 180,
        "cover": [
            ("Trvalé následky úrazu", "30 000 €"),
            ("Denné odškodné počas liečenia", "15 € / deň"),
            ("Smrť následkom úrazu", "15 000 €"),
        ],
        "deductible": "bez spoluúčasti",
        "exclusions": ["úraz pod vplyvom alkoholu", "profesionálny šport"],
    },
}

COMPANY_LIABILITY = {
    "name": "ISTOTA Firma – poistenie zodpovednosti podnikateľa",
    "premium": 2400,
    "cover": [("Limit plnenia", "500 000 €"), ("Škody pri stavebných prácach", "300 000 €")],
    "deductible": "10 %, najmenej 1 000 €",
    "exclusions": ["úmyselne spôsobená škoda", "zmluvné pokuty"],
}

STREETS = ["Hlavná", "Štúrova", "Mierová", "Hviezdoslavova", "Školská", "Záhradná", "Lipová"]


def _fonts() -> None:
    for name, paths in FONTS.items():
        path = next((p for p in paths if Path(p).exists()), None)
        if path is None:
            raise SystemExit(f"Font for {name} not found.")
        pdfmetrics.registerFont(TTFont(name, path))
    pdfmetrics.registerFontFamily("Doc", normal="Doc", bold="DocBold")


def _sk_date(d: date) -> str:
    return f"{d.day}. {d.month}. {d.year}"


def build_register() -> list[dict]:
    rng = random.Random(4040)
    policies: dict[str, dict] = {}
    for source in SOURCES:
        for case_file in sorted(source.glob("*.json")):
            truth = json.loads(case_file.read_text(encoding="utf-8"))
            ext = truth["extraction"]
            number = ext["policy_number"]
            if not number or number in policies:
                continue
            case_id = truth["id"]
            lob = truth["classification"]["line_of_business"]
            incident = date.fromisoformat(ext["incident_date"]) if ext["incident_date"] else None
            override = START_OVERRIDES.get(case_id)
            if isinstance(override, date):
                start = override
            elif override is not None and incident:
                start = incident - timedelta(days=override)
            else:
                start = (incident or date(2026, 6, 1)) - timedelta(days=rng.randint(200, 1100))
            city = ext["incident_location"] or "Bratislava"
            holder = HOLDER_OVERRIDES.get(case_id) or ext["claimant_name"] or "Ivana Kostková"
            policies[number] = {
                "number": number,
                "case": case_id,
                "holder": holder,
                "address": f"{rng.choice(STREETS)} {rng.randint(1, 60)}, {city}",
                "line_of_business": lob,
                "valid_from": start.isoformat(),
                "vehicle_registration": ext.get("vehicle_registration"),
                "company": case_id in HOLDER_OVERRIDES,
            }
    return list(policies.values())


def write_pdf(policy: dict, path: Path) -> None:
    product = COMPANY_LIABILITY if policy["company"] else PRODUCTS[policy["line_of_business"]]
    body = ParagraphStyle("b", fontName="Doc", fontSize=10, leading=14, spaceAfter=4)
    small = ParagraphStyle("s", parent=body, fontSize=8, leading=11, textColor=colors.grey)
    title = ParagraphStyle("t", parent=body, fontName="DocBold", fontSize=15, leading=19)
    h2 = ParagraphStyle("h", parent=body, fontName="DocBold", fontSize=11, spaceBefore=8)
    cell = ParagraphStyle("c", parent=body, fontSize=9.5, leading=12, spaceAfter=0)

    def table(rows: list[list[str]], widths: list[int]) -> Table:
        t = Table(
            [[Paragraph(c, cell) for c in r] for r in rows], colWidths=[w * mm for w in widths]
        )
        t.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f5fa")),
        ]))  # fmt: skip
        return t

    start = date.fromisoformat(policy["valid_from"])
    subject = [["Poistník", policy["holder"]], ["Adresa", policy["address"]]]
    if policy["vehicle_registration"]:
        subject.append(["Poistené vozidlo (EČV)", policy["vehicle_registration"]])
    if policy["line_of_business"] == "property":
        subject.append(["Miesto poistenia", policy["address"]])

    story = [
        Paragraph("Demo Poisťovňa, a.s.", small),
        Paragraph("POISTNÁ ZMLUVA", title),
        Paragraph(f"č. {policy['number']} &nbsp;·&nbsp; {product['name']}", body),
        Spacer(1, 6),
        Paragraph("Zmluvné strany a predmet poistenia", h2),
        table(subject, [55, 115]),
        Paragraph("Poistné obdobie", h2),
        table(
            [
                ["Začiatok poistenia", _sk_date(start)],
                ["Doba poistenia", "na dobu neurčitú, poistné obdobie 1 rok"],
                ["Ročné poistné", f"{product['premium']} €"],
            ],
            [55, 115],
        ),  # fmt: skip
        Paragraph("Rozsah krytia a limity plnenia", h2),
        table([["Riziko", "Limit"], *[[a, b] for a, b in product["cover"]]], [110, 60]),
        Paragraph(f"Spoluúčasť: {product['deductible']}", body),
        Paragraph("Vybrané výluky", h2),
        *[Paragraph(f"• {e}", body) for e in product["exclusions"]],
        Spacer(1, 10),
        Paragraph(
            "Poistná udalosť sa hlási bez zbytočného odkladu. Poisťovňa je oprávnená vyžiadať "
            "si doklady o vlastníctve a hodnote poškodených vecí a policajný záznam pri "
            "trestnom čine.",
            body,
        ),
        Spacer(1, 14),
        Paragraph(f"Podpísané {_sk_date(start)} &nbsp;·&nbsp; {policy['holder']}", body),
        Spacer(1, 18),
        Paragraph("Fiktívny dokument vytvorený pre demo aplikácie ClaimFlow.", small),
    ]
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm).build(story)


def main() -> None:
    _fonts()
    OUT.mkdir(exist_ok=True)
    register = build_register()
    for policy in register:
        write_pdf(policy, OUT / f"{policy['number']}.pdf")
    (OUT / "register.json").write_text(
        json.dumps(register, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Wrote {len(register)} policies to {OUT}")


if __name__ == "__main__":
    main()
