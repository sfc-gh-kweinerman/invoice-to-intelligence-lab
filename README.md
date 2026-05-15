# Invoice to Intelligence: Hands-On Lab

**Turn raw PDF invoices into structured, queryable, AI-enriched intelligence -- entirely on Snowflake.**

A hands-on lab for Snowflake that takes 50 legal invoices from outside counsel and builds an end-to-end intelligence pipeline: PDF extraction, data flattening, analytics, and a conversational agent -- all using native Snowflake AI features.

---

## Scenario

You are a data engineer at **Summit Ridge Financial**, a mid-size regional bank. The legal department works with 11 outside law firms across securities litigation, regulatory compliance, corporate M&A, IP, employment, and more.

The General Counsel asks: *"How much are we spending on litigation vs. compliance? Which firms are the most expensive? Can we find every invoice related to the SEC examination?"*

This lab builds the answer in ~45 minutes.

---

## What You'll Build

| Step | What | Snowflake Feature |
|---|---|---|
| 1 | Extract data from PDF invoices | `AI_EXTRACT` |
| 2 | Fine-tune for your invoice format | `FINETUNE` (arctic-extract) |
| 3 | Flatten JSON into relational tables | `LATERAL FLATTEN`, `TRY_TO_DOUBLE` |
| 4 | Build a conversational agent | Semantic View + Cortex Search + Cortex Agent |

---

## Quick Start

### Prerequisites

- Snowflake account with `ACCOUNTADMIN` role
- Snowflake CLI (`snow`) installed
- AI_EXTRACT available in your region ([check availability](https://docs.snowflake.com/en/sql-reference/functions/ai_extract))

### Setup

1. **Create the database and objects** -- run the setup cells in the notebook (Section 0), or run `lab_00_setup.sql` in a worksheet.

2. **Upload invoice PDFs to stage:**
   ```bash
   snow stage copy batch_preloaded/*.pdf @LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE --overwrite
   ALTER STAGE LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE REFRESH;
   ```

3. **Upload the semantic view YAML** (needed for Section 4):
   ```bash
   snow stage copy lab_04_semantic_view.yaml @LEGAL_SPEND_DB.PUBLIC.SEMANTIC_STAGE --overwrite
   ```

4. **Open the notebook** -- import `invoice_to_intelligence_lab.ipynb` into Snowsight and run cells top-to-bottom.

---

## File Manifest

### Primary

| File | Description |
|---|---|
| `invoice_to_intelligence_lab.ipynb` | The hands-on lab notebook (import into Snowsight) |
| `lab_04_semantic_view.yaml` | Semantic view YAML (upload to stage for Section 4) |
| `batch_preloaded/` | 40 pre-generated legal invoice PDFs |
| `batch_demo.zip` | 10 additional invoices for live extraction demo |
| `PRESENTER_GUIDE.md` | Cell-by-cell talking points for presenters |

### Reference SQL (same content as the notebook, as standalone files)

| File | Description |
|---|---|
| `lab_00_setup.sql` | Database, warehouse, stage, table DDL |
| `lab_01_extraction.sql` | AI_EXTRACT, scores, fine-tuning workflow |
| `lab_02_flatten.sql` | JSON flattening, stored procedures, analytics |
| `lab_03_streamlit/` | Optional Streamlit dashboard app |
| `lab_04_agent.sql` | Cortex Search + Cortex Agent DDL |
| `lab_cleanup.sql` | Drop all objects |

### Utilities

| File | Description |
|---|---|
| `generate_legal_invoices.py` | PDF generator (regenerate invoices if needed, requires `fpdf2`) |
| `build_notebook.py` | Rebuilds the .ipynb from Python (for modifying the notebook) |

---

## Architecture

```
PDF on Stage
     |
     v
AI_EXTRACT(file, schema)  -->  Raw JSON in RAW_INVOICES
     |
     v
REPLACE + TRY_TO_DOUBLE   -->  Clean headers in INVOICES
     |
     v
LATERAL FLATTEN            -->  TIME_ENTRIES + EXPENSE_ITEMS
     |
     v
Semantic View + Cortex Search + Cortex Agent = Intelligence!
```

---

## Data

- **50 invoices** from 11 law firms (Harrison Cole, Whitfield Regulatory, Mercer & Blackstone, etc.)
- **11 practice areas**: Securities Litigation, SEC/OCC Compliance, Commercial Disputes, AML/BSA, M&A, IP/Patent, Employment/Labor, Real Estate, Regulatory Investigations, Class Action Defense, Internal Investigations
- **Billing period**: July - December 2025
- **Line items**: Attorney time entries (partner $680-$900/hr, associate $310-$545/hr, paralegal $180-$235/hr) + expenses (filing fees, expert witnesses, e-discovery, travel)

---

## Cleanup

```sql
DROP DATABASE IF EXISTS LEGAL_SPEND_DB;
DROP WAREHOUSE IF EXISTS LEGAL_WH;
```
