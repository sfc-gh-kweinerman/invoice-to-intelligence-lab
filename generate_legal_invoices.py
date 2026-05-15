import os
import random
import zipfile
from datetime import date, timedelta
from fpdf import FPDF

LAW_FIRMS = [
    {
        "name": "Harrison, Cole & Partners LLP",
        "practice": "Securities Litigation",
        "address": "One Liberty Plaza, 46th Floor\nNew York, NY 10006",
        "contact": "billing@harrisoncole.com | (212) 555-0147",
        "bank": "JPMorgan Chase | IOLTA Acct: 7829103756 | Routing: 021000021",
        "attorneys": [
            ("Margaret Harrison", "Partner", 850),
            ("David Cole", "Partner", 825),
            ("Rachel Nguyen", "Senior Associate", 525),
            ("James Thornton", "Associate", 375),
            ("Lisa Park", "Paralegal", 225),
        ],
    },
    {
        "name": "Whitfield Regulatory Group PC",
        "practice": "SEC / OCC Compliance",
        "address": "1900 K Street NW, Suite 700\nWashington, DC 20006",
        "contact": "accounts@whitfieldreg.com | (202) 555-0283",
        "bank": "Capital One | IOLTA Acct: 3847291056 | Routing: 056073502",
        "attorneys": [
            ("Thomas Whitfield", "Partner", 795),
            ("Sandra Okafor", "Senior Associate", 490),
            ("Brian Kessler", "Associate", 350),
            ("Amy Delgado", "Paralegal", 210),
        ],
    },
    {
        "name": "Mercer & Blackstone LLP",
        "practice": "Commercial Disputes",
        "address": "200 South Wacker Drive, Suite 3100\nChicago, IL 60606",
        "contact": "invoices@mercerblackstone.com | (312) 555-0391",
        "bank": "Northern Trust | IOLTA Acct: 5920384751 | Routing: 071000152",
        "attorneys": [
            ("Catherine Mercer", "Partner", 775),
            ("Alan Blackstone", "Partner", 800),
            ("Kevin Rodriguez", "Senior Associate", 510),
            ("Sarah Mitchell", "Associate", 365),
            ("Diana Torres", "Paralegal", 200),
        ],
    },
    {
        "name": "Calloway Strauss Advisory PC",
        "practice": "AML / BSA Compliance",
        "address": "100 Federal Street, 20th Floor\nBoston, MA 02110",
        "contact": "billing@callowaystrauss.com | (617) 555-0418",
        "bank": "State Street | IOLTA Acct: 6103946527 | Routing: 011000028",
        "attorneys": [
            ("Patricia Calloway", "Partner", 760),
            ("Marcus Strauss", "Senior Associate", 485),
            ("Jennifer Wu", "Associate", 340),
            ("Robert Finley", "Paralegal", 195),
        ],
    },
    {
        "name": "Dunham Wright Corporate LLP",
        "practice": "M&A / Corporate Counsel",
        "address": "555 California Street, Suite 4200\nSan Francisco, CA 94104",
        "contact": "ar@dunhamwright.com | (415) 555-0529",
        "bank": "Wells Fargo | IOLTA Acct: 8291047365 | Routing: 121000248",
        "attorneys": [
            ("Elizabeth Dunham", "Partner", 900),
            ("Christopher Wright", "Partner", 875),
            ("Michael Chang", "Senior Associate", 545),
            ("Anna Petrov", "Associate", 390),
            ("Carlos Mendez", "Paralegal", 235),
        ],
    },
    {
        "name": "Aldridge IP Law PLLC",
        "practice": "Fintech Patent / IP",
        "address": "2001 Ross Avenue, Suite 3500\nDallas, TX 75201",
        "contact": "finance@aldridgeip.com | (214) 555-0637",
        "bank": "Comerica | IOLTA Acct: 4738201946 | Routing: 072000096",
        "attorneys": [
            ("Jonathan Aldridge", "Partner", 720),
            ("Priya Sharma", "Senior Associate", 475),
            ("Nathan Brooks", "Associate", 335),
            ("Emily Tran", "Patent Agent", 285),
        ],
    },
    {
        "name": "Sinclair Employment Law PC",
        "practice": "Employment / Labor",
        "address": "1201 Third Avenue, Suite 4800\nSeattle, WA 98101",
        "contact": "billing@sinclairlaw.com | (206) 555-0744",
        "bank": "US Bank | IOLTA Acct: 9384756201 | Routing: 123000220",
        "attorneys": [
            ("Karen Sinclair", "Partner", 695),
            ("Derek Hamilton", "Senior Associate", 450),
            ("Michelle Reeves", "Associate", 320),
            ("Jason Lee", "Paralegal", 185),
        ],
    },
    {
        "name": "Prescott Realty Counsel LLP",
        "practice": "Real Estate / Lease",
        "address": "401 North Tryon Street, Suite 2800\nCharlotte, NC 28202",
        "contact": "accounts@prescottrealty.com | (704) 555-0852",
        "bank": "Truist | IOLTA Acct: 2847391065 | Routing: 053101121",
        "attorneys": [
            ("William Prescott", "Partner", 680),
            ("Laura Chen", "Senior Associate", 435),
            ("Ryan O'Brien", "Associate", 310),
            ("Stephanie Moss", "Paralegal", 180),
        ],
    },
    {
        "name": "Thornton Pike Associates LLP",
        "practice": "Regulatory Investigations",
        "address": "601 Pennsylvania Avenue NW, Suite 900\nWashington, DC 20004",
        "contact": "invoices@thorntonpike.com | (202) 555-0968",
        "bank": "PNC Bank | IOLTA Acct: 7201938465 | Routing: 043000096",
        "attorneys": [
            ("Richard Thornton", "Partner", 880),
            ("Diane Pike", "Partner", 860),
            ("Andrew Foster", "Senior Associate", 535),
            ("Heather Collins", "Associate", 380),
            ("Mark Jensen", "Paralegal", 220),
        ],
    },
    {
        "name": "Baxter Monroe LLP",
        "practice": "Class Action Defense",
        "address": "350 South Grand Avenue, Suite 4600\nLos Angeles, CA 90071",
        "contact": "billing@baxtermonroe.com | (213) 555-1076",
        "bank": "City National | IOLTA Acct: 5647382910 | Routing: 122016066",
        "attorneys": [
            ("Gregory Baxter", "Partner", 830),
            ("Vanessa Monroe", "Partner", 815),
            ("Tyler Washington", "Senior Associate", 520),
            ("Olivia Grant", "Associate", 370),
            ("Daniel Kim", "Paralegal", 215),
        ],
    },
    {
        "name": "Graystone Advisory Group PC",
        "practice": "Internal Investigations",
        "address": "227 West Monroe Street, Suite 3600\nChicago, IL 60606",
        "contact": "ar@graystoneadvisory.com | (312) 555-1184",
        "bank": "BMO Harris | IOLTA Acct: 8920174653 | Routing: 071025661",
        "attorneys": [
            ("Victoria Graystone", "Partner", 810),
            ("Samuel Hayes", "Senior Associate", 500),
            ("Rebecca Lawson", "Associate", 355),
            ("Chris Nakamura", "Forensic Analyst", 295),
        ],
    },
]

MATTER_POOL = {
    "Securities Litigation": [
        ("SRF-2025-LIT-001", "Shareholder Derivative Action - Q3 Restatement"),
        ("SRF-2025-LIT-002", "SEC Enforcement Response - Trading Practices"),
        ("SRF-2025-LIT-003", "Securities Fraud Class Action Defense"),
        ("SRF-2025-LIT-004", "Insider Trading Investigation - Board Members"),
    ],
    "SEC / OCC Compliance": [
        ("SRF-2025-REG-001", "SEC Examination Preparation - Annual Review"),
        ("SRF-2025-REG-002", "OCC Consent Order Compliance Monitoring"),
        ("SRF-2025-REG-003", "Dodd-Frank Compliance Assessment"),
        ("SRF-2025-REG-004", "CFPB Inquiry Response - Consumer Lending"),
    ],
    "Commercial Disputes": [
        ("SRF-2025-COM-001", "Vendor Contract Dispute - Core Banking Platform"),
        ("SRF-2025-COM-002", "Commercial Lease Dispute - Downtown Branch"),
        ("SRF-2025-COM-003", "Service Agreement Arbitration - IT Services"),
        ("SRF-2025-COM-004", "Insurance Coverage Dispute - Cyber Policy"),
    ],
    "AML / BSA Compliance": [
        ("SRF-2025-AML-001", "BSA/AML Program Audit and Enhancement"),
        ("SRF-2025-AML-002", "SAR Filing Review and Remediation"),
        ("SRF-2025-AML-003", "FinCEN CDD Rule Compliance Update"),
        ("SRF-2025-AML-004", "Sanctions Screening Program Review"),
    ],
    "M&A / Corporate Counsel": [
        ("SRF-2025-MAA-001", "Acquisition Due Diligence - Westbrook Savings"),
        ("SRF-2025-MAA-002", "Branch Divestiture - Southeast Region"),
        ("SRF-2025-MAA-003", "Joint Venture Agreement - Fintech Partnership"),
        ("SRF-2025-MAA-004", "Corporate Restructuring Advisory"),
    ],
    "Fintech Patent / IP": [
        ("SRF-2025-IPP-001", "Mobile Banking Patent Portfolio Prosecution"),
        ("SRF-2025-IPP-002", "Blockchain Payment IP Due Diligence"),
        ("SRF-2025-IPP-003", "Trade Secret Protection - Algorithm Suite"),
        ("SRF-2025-IPP-004", "Patent Infringement Defense - Digital Wallet"),
    ],
    "Employment / Labor": [
        ("SRF-2025-EMP-001", "EEOC Discrimination Charge Response"),
        ("SRF-2025-EMP-002", "Wage and Hour Class Action - Loan Officers"),
        ("SRF-2025-EMP-003", "Executive Separation Agreement Negotiation"),
        ("SRF-2025-EMP-004", "Whistleblower Complaint Investigation"),
    ],
    "Real Estate / Lease": [
        ("SRF-2025-REA-001", "New Branch Lease Negotiation - Midtown"),
        ("SRF-2025-REA-002", "Headquarters Lease Renewal and Amendment"),
        ("SRF-2025-REA-003", "Branch Closure - Environmental Compliance"),
        ("SRF-2025-REA-004", "Title Review - Data Center Acquisition"),
    ],
    "Regulatory Investigations": [
        ("SRF-2025-INV-001", "DOJ Investigation Response - Mortgage Practices"),
        ("SRF-2025-INV-002", "OCC Enforcement Action Defense"),
        ("SRF-2025-INV-003", "State AG Multi-State Investigation - Fees"),
        ("SRF-2025-INV-004", "Congressional Inquiry Response - Data Breach"),
    ],
    "Class Action Defense": [
        ("SRF-2025-CLA-001", "Consumer Class Action - Overdraft Fee Practices"),
        ("SRF-2025-CLA-002", "Data Breach Class Action Defense"),
        ("SRF-2025-CLA-003", "TCPA Class Action - Marketing Calls"),
        ("SRF-2025-CLA-004", "Fair Lending Class Action Defense"),
    ],
    "Internal Investigations": [
        ("SRF-2025-INT-001", "Internal Fraud Investigation - Wire Transfers"),
        ("SRF-2025-INT-002", "Whistleblower Allegation Review - Compliance"),
        ("SRF-2025-INT-003", "Board Special Committee Investigation"),
        ("SRF-2025-INT-004", "Forensic Accounting Review - Expense Reports"),
    ],
}

EXPENSE_POOL = [
    ("Court Filing Fees", 150, 2500),
    ("Expert Witness Fees - Financial Analyst", 2500, 15000),
    ("Expert Witness Fees - Industry Specialist", 3000, 12000),
    ("Deposition Transcription Services", 800, 3500),
    ("Document Production and E-Discovery", 1500, 8000),
    ("Mediation Fees", 2000, 7500),
    ("Travel - Client Meetings", 500, 2500),
    ("Travel - Deposition / Hearing", 800, 4000),
    ("Overnight Courier / Process Service", 50, 350),
    ("Regulatory Filing Fees", 500, 5000),
    ("Patent Office Filing Fees", 1000, 4000),
    ("Background Check / Investigation Services", 500, 3000),
    ("Forensic Analysis - Digital Evidence", 2000, 10000),
    ("Court Reporter Fees", 600, 2500),
    ("Photocopying and Document Reproduction", 100, 800),
    ("Online Legal Research (Westlaw/LexisNexis)", 200, 1500),
    ("Title Search and Recording Fees", 300, 2000),
    ("Environmental Assessment Fees", 1500, 6000),
    ("Arbitration Panel Fees", 3000, 12000),
    ("Translation Services", 400, 2500),
]

NOTES_POOL = [
    "Payment is due within 30 days of invoice date. Please reference the matter number with your remittance. Trust account balances are maintained in accordance with state bar requirements.",
    "This invoice reflects professional services and costs advanced on your behalf. A 1.5% monthly late charge applies to balances outstanding beyond 30 days.",
    "Please remit payment to the IOLTA account referenced above. For billing inquiries, contact our accounts receivable department at the number listed.",
    "Fees are billed in accordance with our engagement letter dated {date}. Expenses are billed at cost. Early payment discount of 2% available if paid within 10 days.",
    "This statement covers services rendered during the referenced billing period. Detailed time entries are available upon request. Thank you for your continued confidence in our firm.",
    "All fees and expenses are in accordance with our agreed-upon fee schedule. Please direct any questions regarding this invoice to your primary contact at the firm.",
]


def generate_legal_invoice_pdf(invoice_num, firm, matter_num, matter_desc, billing_period, issue_date, due_date, po_number, attorney_entries, expense_entries, tax_rate, notes):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    pdf.set_fill_color(26, 35, 63)
    pdf.rect(0, 0, 210, 42, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 24)
    pdf.set_xy(15, 8)
    pdf.cell(100, 12, "LEGAL INVOICE", ln=False)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(130, 8)
    pdf.cell(65, 6, f"Invoice #: {invoice_num}", ln=True, align="R")
    pdf.set_xy(130, 15)
    pdf.cell(65, 6, f"Date: {issue_date.strftime('%B %d, %Y')}", ln=True, align="R")
    pdf.set_xy(130, 22)
    pdf.cell(65, 6, f"Due: {due_date.strftime('%B %d, %Y')}", ln=True, align="R")
    pdf.set_xy(130, 29)
    pdf.cell(65, 6, f"Period: {billing_period}", ln=True, align="R")

    pdf.set_text_color(0, 0, 0)
    y = 50

    pdf.set_font("Helvetica", "B", 9)
    pdf.set_xy(15, y)
    pdf.cell(90, 5, "FROM:", ln=True)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_xy(15, y + 6)
    pdf.cell(90, 5, firm["name"], ln=True)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_xy(15, y + 12)
    pdf.cell(90, 4.5, f"Practice: {firm['practice']}", ln=True)
    for line in firm["address"].split("\n"):
        pdf.set_x(15)
        pdf.cell(90, 4.5, line, ln=True)
    pdf.set_x(15)
    pdf.cell(90, 4.5, firm["contact"], ln=True)

    pdf.set_font("Helvetica", "B", 9)
    pdf.set_xy(115, y)
    pdf.cell(80, 5, "BILL TO:", ln=True)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_xy(115, y + 6)
    pdf.cell(80, 5, "Summit Ridge Financial", ln=True)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_xy(115, y + 12)
    pdf.cell(80, 4.5, "Office of General Counsel", ln=True)
    pdf.set_x(115)
    pdf.cell(80, 4.5, "300 Summit Boulevard, 12th Floor", ln=True)
    pdf.set_x(115)
    pdf.cell(80, 4.5, "Denver, CO 80202", ln=True)
    pdf.set_x(115)
    pdf.cell(80, 4.5, "ap-legal@summitridgefinancial.com", ln=True)

    y = pdf.get_y() + 6
    pdf.set_xy(15, y)
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_fill_color(235, 235, 235)
    pdf.cell(46, 6, f"  Matter: {matter_num}", border=1, fill=True)
    pdf.cell(60, 6, f"  Re: {matter_desc[:45]}", border=1, fill=True)
    pdf.cell(40, 6, f"  PO: {po_number}", border=1, fill=True)
    pdf.cell(39, 6, f"  Terms: Net 30", border=1, fill=True, ln=True)

    y = pdf.get_y() + 5
    pdf.set_xy(15, y)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(180, 6, "PROFESSIONAL SERVICES", ln=True)

    pdf.set_xy(15, pdf.get_y() + 1)
    pdf.set_fill_color(26, 35, 63)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(50, 6, "  Attorney / Staff", border=1, fill=True)
    pdf.cell(30, 6, "Title", border=1, fill=True, align="C")
    pdf.cell(35, 6, "Description", border=1, fill=True, align="C")
    pdf.cell(18, 6, "Hours", border=1, fill=True, align="C")
    pdf.cell(22, 6, "Rate", border=1, fill=True, align="C")
    pdf.cell(30, 6, "Amount", border=1, fill=True, align="C")
    pdf.ln()

    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "", 8)
    services_total = 0.0
    for i, (name, title, desc, hours, rate) in enumerate(attorney_entries):
        amount = round(hours * rate, 2)
        services_total += amount
        fill = i % 2 == 0
        if fill:
            pdf.set_fill_color(248, 248, 248)
        pdf.set_x(15)
        pdf.cell(50, 5.5, f"  {name}", border=1, fill=fill)
        pdf.cell(30, 5.5, title, border=1, fill=fill, align="C")
        desc_short = desc[:28] if len(desc) > 28 else desc
        pdf.cell(35, 5.5, f" {desc_short}", border=1, fill=fill)
        pdf.cell(18, 5.5, f"{hours:.1f}", border=1, fill=fill, align="C")
        pdf.cell(22, 5.5, f"${rate:,.0f}", border=1, fill=fill, align="R")
        pdf.cell(30, 5.5, f"${amount:,.2f}", border=1, fill=fill, align="R")
        pdf.ln()

    if expense_entries:
        y = pdf.get_y() + 4
        pdf.set_xy(15, y)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(180, 6, "COSTS AND EXPENSES", ln=True)

        pdf.set_xy(15, pdf.get_y() + 1)
        pdf.set_fill_color(26, 35, 63)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(120, 6, "  Expense Description", border=1, fill=True)
        pdf.cell(65, 6, "Amount", border=1, fill=True, align="C")
        pdf.ln()

        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Helvetica", "", 8)
        expenses_total = 0.0
        for i, (desc, amount) in enumerate(expense_entries):
            expenses_total += amount
            fill = i % 2 == 0
            if fill:
                pdf.set_fill_color(248, 248, 248)
            pdf.set_x(15)
            pdf.cell(120, 5.5, f"  {desc}", border=1, fill=fill)
            pdf.cell(65, 5.5, f"${amount:,.2f}", border=1, fill=fill, align="R")
            pdf.ln()
    else:
        expenses_total = 0.0

    subtotal = services_total + expenses_total
    tax_amount = round(subtotal * (tax_rate / 100), 2)
    total_due = subtotal + tax_amount

    y = pdf.get_y() + 4
    pdf.set_font("Helvetica", "", 9)
    pdf.set_xy(115, y)
    pdf.cell(45, 6, "Professional Services:", align="R")
    pdf.cell(35, 6, f"${services_total:,.2f}", align="R", ln=True)
    if expenses_total > 0:
        pdf.set_x(115)
        pdf.cell(45, 6, "Costs & Expenses:", align="R")
        pdf.cell(35, 6, f"${expenses_total:,.2f}", align="R", ln=True)
    pdf.set_x(115)
    pdf.cell(45, 6, "Subtotal:", align="R")
    pdf.cell(35, 6, f"${subtotal:,.2f}", align="R", ln=True)
    pdf.set_x(115)
    pdf.cell(45, 6, f"Tax ({tax_rate:.1f}%):", align="R")
    pdf.cell(35, 6, f"${tax_amount:,.2f}", align="R", ln=True)

    pdf.set_x(115)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_fill_color(26, 35, 63)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(45, 8, "TOTAL DUE:", align="R", fill=True)
    pdf.cell(35, 8, f"${total_due:,.2f}", align="R", fill=True, ln=True)

    pdf.set_text_color(0, 0, 0)
    y = pdf.get_y() + 8
    if y < 260:
        pdf.set_xy(15, y)
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(180, 5, "Payment Information", ln=True)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_x(15)
        pdf.cell(180, 4.5, firm["bank"], ln=True)
        pdf.set_x(15)
        pdf.cell(180, 4.5, f"Reference: {invoice_num} / {matter_num}", ln=True)

        y = pdf.get_y() + 4
        pdf.set_draw_color(200, 200, 200)
        pdf.line(15, y, 195, y)
        pdf.set_xy(15, y + 2)
        pdf.set_font("Helvetica", "I", 8)
        pdf.multi_cell(180, 4, notes)

    return pdf, services_total, expenses_total, subtotal, tax_amount, total_due


WORK_DESCRIPTIONS = [
    "Legal research",
    "Document review",
    "Draft motion",
    "Client conference",
    "Deposition prep",
    "Court appearance",
    "Regulatory filing",
    "Contract review",
    "Witness interview",
    "Settlement analysis",
    "Compliance review",
    "Due diligence",
    "Brief drafting",
    "Mediation prep",
    "Discovery review",
    "Hearing prep",
    "Policy analysis",
    "Filing preparation",
    "Negotiation",
    "Board memo draft",
    "Investigation review",
    "Patent analysis",
    "Lease review",
    "Risk assessment",
]


def build_attorney_entries(firm, rng):
    n_entries = rng.randint(3, 8)
    entries = []
    attorneys = firm["attorneys"]
    for _ in range(n_entries):
        atty = rng.choice(attorneys)
        name, title, rate = atty
        hours = round(rng.uniform(0.5, 18.0), 1)
        desc = rng.choice(WORK_DESCRIPTIONS)
        entries.append((name, title, desc, hours, rate))
    return entries


def build_expense_entries(rng):
    if rng.random() < 0.15:
        return []
    n = rng.randint(1, 4)
    chosen = rng.sample(EXPENSE_POOL, n)
    entries = []
    for desc, low, high in chosen:
        amount = round(rng.uniform(low, high), 2)
        entries.append((desc, amount))
    return entries


def main():
    lab_dir = os.path.dirname(os.path.abspath(__file__))
    preload_dir = os.path.join(lab_dir, "batch_preloaded")
    demo_dir = os.path.join(lab_dir, "invoices_demo_tmp")
    os.makedirs(preload_dir, exist_ok=True)
    os.makedirs(demo_dir, exist_ok=True)

    rng = random.Random(2026)
    base_date = date(2025, 7, 1)

    all_invoices = []
    for i in range(1, 51):
        inv_num = f"SRF-INV-{i:04d}"

        firm = LAW_FIRMS[(i - 1) % len(LAW_FIRMS)]
        matters = MATTER_POOL[firm["practice"]]
        matter_num, matter_desc = matters[(i - 1) // len(LAW_FIRMS) % len(matters)]

        month_offset = (i - 1) % 6
        period_start = date(2025, 7 + month_offset, 1)
        if month_offset < 5:
            period_end = date(2025, 7 + month_offset + 1, 1) - timedelta(days=1)
        else:
            period_end = date(2025, 12, 31)
        billing_period = f"{period_start.strftime('%B %Y')}"

        days_after = rng.randint(5, 20)
        issue = period_end + timedelta(days=days_after)
        due = issue + timedelta(days=30)
        po = f"PO-SRF-{rng.randint(10000, 99999)}"
        tax_rate = round(rng.uniform(3.0, 8.5), 1)

        attorney_entries = build_attorney_entries(firm, rng)
        expense_entries = build_expense_entries(rng)

        note_template = rng.choice(NOTES_POOL)
        notes = note_template.replace("{date}", base_date.strftime("%B %d, %Y"))

        pdf, svc, exp, sub, tax, total = generate_legal_invoice_pdf(
            inv_num, firm, matter_num, matter_desc, billing_period,
            issue, due, po, attorney_entries, expense_entries, tax_rate, notes,
        )

        fname = f"{inv_num}.pdf"
        if i <= 40:
            pdf.output(os.path.join(preload_dir, fname))
        else:
            pdf.output(os.path.join(demo_dir, fname))
        all_invoices.append((fname, i))
        print(f"Generated {fname} | {firm['name'][:30]} | {matter_desc[:35]}... | ${total:,.2f}")

    demo_zip_path = os.path.join(lab_dir, "batch_demo.zip")
    with zipfile.ZipFile(demo_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, idx in all_invoices:
            if idx > 40:
                zf.write(os.path.join(demo_dir, fname), fname)
    print(f"\nCreated {demo_zip_path} with 10 demo invoices")

    import shutil
    shutil.rmtree(demo_dir)
    print(f"Pre-loaded 40 invoices in {preload_dir}/")
    print("Done!")


if __name__ == "__main__":
    main()
