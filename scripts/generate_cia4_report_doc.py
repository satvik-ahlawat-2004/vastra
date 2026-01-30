#!/usr/bin/env python3
"""
Generate CIA-4 Individual Report as Word document (.docx).
Includes: Sections 1-13 (no Section 14), architecture diagram, screenshot placeholders.
Run from project root: python scripts/generate_cia4_report_doc.py
"""
import os
import sys
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

DOCS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
DIAGRAM_PATH = os.path.join(DOCS_DIR, "architecture_diagram.png")
OUTPUT_PATH = os.path.join(DOCS_DIR, "CIA4_Individual_Report.docx")
# Screenshot paths: put real PNGs here to embed; otherwise placeholder images are generated
SCREENSHOT_PATHS = [
    os.path.join(DOCS_DIR, "screenshot1_db.png"),      # Database state
    os.path.join(DOCS_DIR, "screenshot2_dashboard.png"),  # Dashboard view
    os.path.join(DOCS_DIR, "screenshot3_bubble.png"),   # Bubble map / regional
]


def create_architecture_diagram():
    """Create a simple architecture diagram and save as PNG."""
    try:
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
    except ImportError:
        print("Matplotlib not installed. Skipping diagram generation. Install with: pip install matplotlib")
        return False
    os.makedirs(DOCS_DIR, exist_ok=True)
    fig, ax = plt.subplots(1, 1, figsize=(8, 4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")
    # Boxes: User -> Streamlit -> MySQL -> Analysis -> Dashboard
    boxes = [
        (0.5, 1.5, 1.4, 1.2, "User\n(Browser)"),
        (2.2, 1.5, 1.4, 1.2, "Streamlit\nApp"),
        (4.0, 1.5, 1.4, 1.2, "MySQL\nDatabase"),
        (5.8, 1.5, 1.4, 1.2, "Query &\nAnalysis"),
        (7.6, 1.5, 1.4, 1.2, "Control Tower\nDashboard"),
    ]
    for x, y, w, h, label in boxes:
        rect = mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02", facecolor="lightblue", edgecolor="black")
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=8)
    for i in range(len(boxes) - 1):
        ax.annotate("", xy=(boxes[i + 1][0], boxes[i + 1][1] + boxes[i + 1][3] / 2),
                    xytext=(boxes[i][0] + boxes[i][2], boxes[i][1] + boxes[i][3] / 2),
                    arrowprops=dict(arrowstyle="->", color="black"))
    ax.text(5, 0.5, "Live data only; no static datasets", ha="center", fontsize=9)
    plt.tight_layout()
    plt.savefig(DIAGRAM_PATH, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Diagram saved: {DIAGRAM_PATH}")
    return True


def ensure_screenshot_image(filepath, figure_num, title, description):
    """Create a placeholder screenshot image if file does not exist. Returns path to use."""
    if os.path.isfile(filepath):
        return filepath
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
    fig, ax = plt.subplots(1, 1, figsize=(8, 4.5))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5)
    ax.axis("off")
    ax.set_facecolor("#f0f4f8")
    fig.patch.set_facecolor("#f0f4f8")
    ax.text(5, 3, f"Figure {figure_num}: {title}", ha="center", va="center", fontsize=14, fontweight="bold")
    ax.text(5, 2, description, ha="center", va="center", fontsize=10, wrap=True)
    ax.text(5, 0.8, "(Replace with your actual screenshot in Word or add image file and re-run script)", ha="center", va="center", fontsize=8, style="italic")
    plt.tight_layout()
    plt.savefig(filepath, dpi=120, bbox_inches="tight", facecolor="#f0f4f8")
    plt.close()
    print(f"Placeholder saved: {filepath}")
    return filepath


def add_heading_and_para(doc, heading_text, level, para_text):
    doc.add_heading(heading_text, level=level)
    doc.add_paragraph(para_text)


def generate_report():
    os.makedirs(DOCS_DIR, exist_ok=True)
    doc = Document()

    # Title
    title = doc.add_heading("CIA-4 Individual Report: Data Analytics & Dashboard", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph("Vastra Fashion E-Commerce Platform")
    doc.add_paragraph("")
    doc.add_paragraph("Course: [Insert Course Name]")
    doc.add_paragraph("Student Name: [Insert Your Name]")
    doc.add_paragraph("Roll No. / ID: [Insert Your ID]")
    doc.add_paragraph(f"Date of Submission: {datetime.now().strftime('%d %B %Y')}")
    doc.add_paragraph("")

    # SECTION 1: Introduction
    doc.add_heading("Section 1: Introduction", 1)
    doc.add_heading("1.1 Recap of CIA-3", 2)
    doc.add_paragraph(
        "In CIA-3, the group delivered a working e-commerce platform (Vastra Fashion) with a Streamlit-based "
        "user interface and a live MySQL database. The system supported user roles (Customer, Seller, Admin, Delivery), "
        "product catalog, orders, payments, and basic workflows. Data was inserted and retrieved in real time through "
        "the interface, establishing the foundation for analytics.")
    doc.add_heading("1.2 Objective of CIA-4", 2)
    doc.add_paragraph(
        "CIA-4 builds on that foundation by adding analysis, dashboarding, and decision support. The focus is on "
        "turning live database data into clear KPIs, trends, and regional views so that managers and analysts can "
        "understand performance and take informed decisions. This report documents the analytical layer, KPI logic, "
        "interactive dashboard design, and the individual's contribution within the group.")
    doc.add_heading("1.3 Emphasis", 2)
    doc.add_paragraph(
        "This phase emphasises: (i) analysis—defining and computing business and operational metrics from the same "
        "database used in CIA-3; (ii) dashboard integration—a single Admin Control Tower where all visuals are driven "
        "by live queries; and (iii) decision support—executive summary, filters, and regional drill-down for "
        "performance and incentives.")
    doc.add_paragraph("")

    # SECTION 2: Project Overview & Scope
    doc.add_heading("Section 2: Project Overview & Scope", 1)
    doc.add_heading("2.1 Problem Domain and Data", 2)
    doc.add_paragraph(
        "The project operates in the e-commerce / fashion retail domain. Data handled includes: users (customers, "
        "admins), sellers, products, orders, payments, order status logs, and delivery-related data. All of this "
        "resides in a MySQL database and is accessed in real time by the Streamlit application.")
    doc.add_heading("2.2 Group vs Individual", 2)
    doc.add_paragraph(
        "The project (platform and database) was developed as a group in CIA-3. This report is individual: it "
        "describes the analytical design, KPI definitions, dashboard structure, and the specific KPIs and dashboard "
        "sections for which the author was responsible.")
    doc.add_heading("2.3 Analytical Focus of This Report", 2)
    doc.add_paragraph(
        "The report focuses on: (i) the subset of database tables used for analysis and KPIs; (ii) how data is "
        "prepared and aggregated for the dashboard; (iii) the design of the Admin Control Tower and its sections; "
        "(iv) the individual's KPI and dashboard contributions; and (v) validation using live database updates "
        "and screenshots.")
    doc.add_paragraph("")

    # SECTION 3: Updated System Architecture
    doc.add_heading("Section 3: Updated System Architecture", 1)
    doc.add_heading("3.1 End-to-End Flow", 2)
    doc.add_paragraph(
        "The flow is: Interface (Streamlit) → Database (MySQL) → Analysis (queries and aggregations) → Dashboard "
        "(Control Tower). Users (especially Admin) access the application via the browser; role-based menus direct "
        "them to the Analytics / Control Tower section. MySQL holds transactional and master data. On each load or "
        "filter change, the application runs parameterised SQL queries to compute KPIs and aggregated series. The "
        "Admin Control Tower displays Executive Summary KPIs, trend charts, regional performance views, operations, "
        "finance, sellers, products, data quality, and a bubble map. All visuals update dynamically from the database.")
    doc.add_heading("3.2 Live Data Interaction", 2)
    doc.add_paragraph(
        "Every KPI and chart is generated from live queries against the current database state. Global filters "
        "(date range, city/region) are applied in SQL so that all dependent widgets use the same filtered dataset.")
    doc.add_heading("3.3 Architecture Diagram", 2)
    if os.path.exists(DIAGRAM_PATH):
        doc.add_paragraph("Figure 1: System Architecture (Interface → Database → Analysis → Dashboard)")
        doc.add_picture(DIAGRAM_PATH, width=Inches(6))
    else:
        doc.add_paragraph(
            "[Figure 1: Insert architecture diagram here. Suggested: User → Streamlit App → MySQL Database → "
            "Query Layer → Control Tower Dashboard. Label: Live data only; no static datasets.]")
    doc.add_paragraph("")

    # SECTION 4: Database Schema Overview
    doc.add_heading("Section 4: Database Schema Overview (Analysis-Relevant Tables)", 1)
    doc.add_paragraph(
        "Only the tables used for analysis and KPIs in the dashboard are described below.")
    p = doc.add_paragraph()
    p.add_run("orders: ").bold = True
    p.add_run("order_id, created_at, customer_email, seller_email, product_name, quantity, total_price, address, "
              "payment_id, status. Purpose: Fact table for GMV, order count, AOV, status mix, regional breakdown.")
    p = doc.add_paragraph()
    p.add_run("payments: ").bold = True
    p.add_run("payment_id, order_id, amount, payment_method, payment_status, payment_date. Purpose: Payment success "
              "rate, payment method mix.")
    p = doc.add_paragraph()
    p.add_run("products: ").bold = True
    p.add_run("id, seller_email, name, category, price. Purpose: Category mix; joined with orders for category KPIs.")
    p = doc.add_paragraph()
    p.add_run("users: ").bold = True
    p.add_run("id, email, full_name, address. Purpose: Customer count for platform-level KPIs.")
    p = doc.add_paragraph()
    p.add_run("sellers: ").bold = True
    p.add_run("id, email, brand_name. Purpose: Seller count; joined with orders for seller-level analytics.")
    p = doc.add_paragraph()
    p.add_run("order_logs: ").bold = True
    p.add_run("order_id, status, updated_at. Purpose: Status history; supports time-in-status and funnel analysis.")
    doc.add_paragraph("")

    # SECTION 5: ER Diagram
    doc.add_heading("Section 5: ER Diagram (Analysis-Focused)", 1)
    doc.add_paragraph(
        "The ER diagram for CIA-4 is analysis-focused: it shows only the entities and relationships used to compute "
        "KPIs. Entities: orders (PK order_id), payments (PK payment_id), products (PK id), users (PK id), sellers "
        "(PK id). Relationships: orders.payment_id → payments; orders linked to products via product_name and "
        "seller_email. These relationships are used for GMV, fulfilment rate, payment success rate, regional metrics, "
        "and category mix.")
    doc.add_paragraph("[Figure 2: Insert ER diagram here showing orders, payments, products, users, sellers and keys.]")
    doc.add_paragraph("")

    # SECTION 6: Data Preparation & KPI Logic
    doc.add_heading("Section 6: Data Preparation & KPI Logic", 1)
    doc.add_paragraph(
        "The application uses a single database connection per request, with explicit selection of the database. "
        "Queries are parameterised (e.g. %s for date bounds and region). Transformations: DATE_FORMAT(created_at, "
        "'%Y-%m') for monthly trend; TRIM(SUBSTRING_INDEX(TRIM(address), ',', -1)) to derive region from address. "
        "Aggregations: SUM(total_price), COUNT(*), AVG(total_price), COUNT(CASE WHEN …) for rates.")
    doc.add_paragraph("KPI definitions:")
    doc.add_paragraph("• GMV (Delivered): Sum of order total_price where status = 'Delivered' in the selected period.", style="List Bullet")
    doc.add_paragraph("• Orders: Count of orders in the selected period.", style="List Bullet")
    doc.add_paragraph("• AOV: Average of order total_price in the period.", style="List Bullet")
    doc.add_paragraph("• Fulfilment %: Delivered orders / eligible orders (excluding Cancelled, RTO).", style="List Bullet")
    doc.add_paragraph("• Payment success %: Completed payments / total payments in period.", style="List Bullet")
    doc.add_paragraph("MoM comparison uses the same metrics over the previous period (same length) and computes % change.")
    doc.add_paragraph("")

    # SECTION 7: Interactive Dashboard Design
    doc.add_heading("Section 7: Interactive Dashboard Design", 1)
    doc.add_paragraph(
        "The Admin Control Tower is the main analytics dashboard. Global filters: Date range (From/To); City/Region "
        "dropdown (All or list of regions from order addresses). When a region is selected, the Performance & incentive "
        "view updates: line chart, pie (status mix), bar (top products), payment method mix, top sellers in region, "
        "category mix, orders by day of week, bubble map, and detailed order table all filter by that region.")
    doc.add_paragraph("Dashboard sections: Executive Summary (6 KPI cards, MoM, key insights); Trend analysis (line chart); "
                      "Performance & incentive view by region (line, pie, bars, bubble map, order table); Order pipeline; "
                      "Payments funnel; Orders by day of week; Operations tab; Finance tab; Sellers tab; Products tab; "
                      "Data Quality tab. All visuals update dynamically from the database.")
    doc.add_paragraph("")

    # SECTION 8: Individual KPI Contribution
    doc.add_heading("Section 8: Individual KPI Contribution", 1)
    doc.add_paragraph(
        "The author took primary responsibility for: (1) Executive Summary KPIs and MoM comparison—GMV, Orders, AOV, "
        "Fulfilment %, Payment success % with previous-period deltas; (2) Key insights bullets (e.g. GMV/Orders vs "
        "previous period, top category, fulfilment/payment alerts); (3) Performance & incentive view by region—region "
        "filter driving line, pie, bars, category mix, top sellers, day of week, and detailed order table; (4) Bubble "
        "map—orders by region with lat/lon lookup, bubble size = order count, hover for region/orders/revenue. Other "
        "KPIs (Operations, Finance, Sellers, Products, Data Quality) were covered by the group or shared work.")
    doc.add_paragraph("")

    # SECTION 9: Scenario Analysis & Insights
    doc.add_heading("Section 9: Scenario Analysis & Insights", 1)
    doc.add_paragraph(
        "Date range and region selection affect all KPIs. MoM deltas show growth or decline; day-of-week bars show "
        "ordering patterns. Operations tab (avg age by status) highlights bottlenecks; delivery failure reasons and "
        "RTO count point to last-mile issues. Findings are translated into actions: focus fulfilment where status mix "
        "is weak; prioritise high-RTO regions; use category and seller mix by region for assortment and incentives.")
    doc.add_paragraph("")

    # SECTION 10: Validation & Evidence
    doc.add_heading("Section 10: Validation & Evidence", 1)
    doc.add_paragraph(
        "Validation was done by changing data in the database (e.g. new orders, status updates) and refreshing the "
        "dashboard. KPIs and charts updated to match, confirming that the dashboard reads from the live database.")
    doc.add_paragraph("")
    # Figure 3 – Database state
    img_path_1 = ensure_screenshot_image(
        SCREENSHOT_PATHS[0], 3,
        "Screenshot – Database state",
        "Database query or table showing orders/payments data.")
    doc.add_paragraph("Figure 3: Screenshot – Database state (e.g. MySQL Workbench or query result).", style="List Bullet")
    if img_path_1 and os.path.isfile(img_path_1):
        doc.add_picture(img_path_1, width=Inches(5.5))
    doc.add_paragraph("")
    # Figure 4 – Dashboard view
    img_path_2 = ensure_screenshot_image(
        SCREENSHOT_PATHS[1], 4,
        "Screenshot – Dashboard view",
        "Admin Control Tower – Executive Summary or Regional view.")
    doc.add_paragraph("Figure 4: Screenshot – Dashboard view (same date/region filter).", style="List Bullet")
    if img_path_2 and os.path.isfile(img_path_2):
        doc.add_picture(img_path_2, width=Inches(5.5))
    doc.add_paragraph("")
    # Figure 5 – Bubble map
    img_path_3 = ensure_screenshot_image(
        SCREENSHOT_PATHS[2], 5,
        "Screenshot – Bubble map or regional performance",
        "Orders by region bubble map or Performance & incentive view.")
    doc.add_paragraph("Figure 5: Screenshot – Bubble map or regional performance.", style="List Bullet")
    if img_path_3 and os.path.isfile(img_path_3):
        doc.add_picture(img_path_3, width=Inches(5.5))
    doc.add_paragraph("")

    # SECTION 11: AI Tools Usage Declaration
    doc.add_heading("Section 11: AI Tools Usage Declaration", 1)
    doc.add_paragraph(
        "The following AI-assisted tools were used: Cursor (IDE-integrated assistant for code and documentation) "
        "and ChatGPT (for clarifying concepts and report structure). Sample prompts included: 'Add an interactive "
        "regional dashboard where selecting a city updates all visuals'; 'Explain why DATE_FORMAT is showing %Y-%m "
        "on the chart'; 'Suggest logical dashboard additions.' Outputs were validated against the codebase and database; "
        "report wording was revised for accuracy and to reflect the individual's actual contribution.")
    doc.add_paragraph("")

    # SECTION 12: Challenges Faced & Learnings
    doc.add_heading("Section 12: Challenges Faced & Learnings", 1)
    doc.add_paragraph(
        "Technical challenges: Ensuring correct database selection and DATE_FORMAT so charts showed real months; "
        "making the region filter drive all widgets; fixing Plotly deprecation; mapping address-derived regions to "
        "coordinates for the bubble map. Analytical challenges: Defining KPIs that serve both executives and operations; "
        "designing the regional view so one selection updates multiple charts consistently. Learnings: Live dashboards "
        "require consistent use of query parameters; deriving region from addresses is approximate; transparency "
        "(e.g. Show SQL, Workbench-ready query) helps validation and examiner understanding.")
    doc.add_paragraph("")

    # SECTION 13: Conclusion
    doc.add_heading("Section 13: Conclusion", 1)
    doc.add_paragraph(
        "CIA-4 extended the Vastra Fashion platform with an analytical layer and an interactive Admin Control Tower "
        "fed entirely by the live MySQL database. The report documented the analysis-focused schema, KPI definitions, "
        "data preparation logic, and dashboard design, with emphasis on the individual's contribution: Executive Summary "
        "KPIs and MoM comparison, key insights, Performance & incentive view by region, and the bubble map. The dashboard "
        "provides decision support through executive summary, trend analysis, regional performance, operations, finance, "
        "sellers, products, and data quality views, all updating dynamically with date and region. Validation via live "
        "DB updates and screenshots confirms that the implementation matches the design.")
    doc.add_paragraph("")
    doc.add_paragraph("End of Report.")

    doc.save(OUTPUT_PATH)
    print(f"Report saved: {OUTPUT_PATH}")


if __name__ == "__main__":
    create_architecture_diagram()
    generate_report()
