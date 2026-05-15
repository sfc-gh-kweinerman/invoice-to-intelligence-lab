import json

cells = []

def md(source):
    cells.append({"cell_type": "markdown", "id": f"cell-{len(cells)}", "metadata": {"name": f"md_{len(cells)}", "collapsed": False}, "source": source})

def sql(source):
    cells.append({"cell_type": "code", "id": f"cell-{len(cells)}", "metadata": {"language": "sql", "name": f"sql_{len(cells)}"}, "outputs": [], "source": source, "execution_count": None})

# ============================================================
# INTRO
# ============================================================
md("""# Invoice to Intelligence: Hands-On Lab

**Summit Ridge Financial** -- Outside counsel invoice PDFs to structured intelligence, all on Snowflake.

| Step | What | Feature |
|---|---|---|
| 1 | Extract data from PDFs | `AI_EXTRACT` |
| 2 | Fine-tune for your format | `FINETUNE` (arctic-extract) |
| 3 | Flatten JSON into tables | `LATERAL FLATTEN` |
| 4 | Build a conversational agent | Semantic View + Cortex Search + Cortex Agent |""")

# ============================================================
# SECTION 0: SETUP
# ============================================================
md("---\n## Section 0: Setting Up the Environment")

sql("USE ROLE ACCOUNTADMIN;\n\nCREATE WAREHOUSE IF NOT EXISTS LEGAL_WH\n  WAREHOUSE_SIZE = 'MEDIUM'\n  AUTO_SUSPEND = 120\n  AUTO_RESUME = TRUE;\n\nUSE WAREHOUSE LEGAL_WH;")

sql("CREATE DATABASE IF NOT EXISTS LEGAL_SPEND_DB;\nUSE DATABASE LEGAL_SPEND_DB;\nCREATE SCHEMA IF NOT EXISTS LEGAL_SPEND_DB.PUBLIC;\nUSE SCHEMA LEGAL_SPEND_DB.PUBLIC;")

md("### Creating the stage and tables we need")

sql("CREATE STAGE IF NOT EXISTS LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE\n  DIRECTORY = (ENABLE = TRUE)\n  ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE');")

sql("""CREATE TABLE IF NOT EXISTS RAW_INVOICES (
    FILE_NAME VARCHAR,
    EXTRACTION_JSON VARIANT,
    EXTRACTED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS INVOICES (
    INVOICE_ID VARCHAR DEFAULT UUID_STRING(),
    INVOICE_NUMBER VARCHAR, FIRM_NAME VARCHAR, PRACTICE_AREA VARCHAR,
    FIRM_ADDRESS VARCHAR, FIRM_CONTACT VARCHAR,
    MATTER_NUMBER VARCHAR, MATTER_DESCRIPTION VARCHAR, BILLING_PERIOD VARCHAR,
    ISSUE_DATE DATE, DUE_DATE DATE, PO_NUMBER VARCHAR,
    SERVICES_TOTAL FLOAT, EXPENSES_TOTAL FLOAT, SUBTOTAL FLOAT,
    TAX_RATE FLOAT, TAX_AMOUNT FLOAT, TOTAL_DUE FLOAT,
    PAYMENT_TERMS VARCHAR, NOTES VARCHAR, RAW_TEXT VARCHAR,
    CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS TIME_ENTRIES (
    INVOICE_NUMBER VARCHAR, LINE_NUMBER INT, ATTORNEY_NAME VARCHAR,
    TITLE VARCHAR, WORK_DESCRIPTION VARCHAR,
    HOURS FLOAT, HOURLY_RATE FLOAT, AMOUNT FLOAT
);

CREATE TABLE IF NOT EXISTS EXPENSE_ITEMS (
    INVOICE_NUMBER VARCHAR, LINE_NUMBER INT,
    DESCRIPTION VARCHAR, AMOUNT FLOAT
);

CREATE TABLE IF NOT EXISTS TRAINING_DATA (
    F FILE, P VARCHAR, R VARCHAR
);""")

sql("GRANT DATABASE ROLE SNOWFLAKE.CORTEX_USER TO ROLE ACCOUNTADMIN;")

md("### Verify the invoice PDFs are on stage")

sql("ALTER STAGE INVOICE_STAGE REFRESH;\n\nSELECT relative_path AS FILE_NAME, SIZE AS FILE_SIZE_BYTES, LAST_MODIFIED\nFROM DIRECTORY(@INVOICE_STAGE)\nWHERE relative_path ILIKE '%.pdf'\nORDER BY relative_path\nLIMIT 10;")

# ============================================================
# SECTION 1: AI_EXTRACT
# ============================================================
md("---\n## Section 1: Extracting Data from PDFs with AI_EXTRACT")

md("### Extract a single invoice -- entity extraction + table extraction in one call")

sql("""SELECT
    'SRF-INV-0001.pdf' AS file_name,
    AI_EXTRACT(
        file => TO_FILE('@INVOICE_STAGE', 'SRF-INV-0001.pdf'),
        responseFormat => {
            'schema': {
                'type': 'object',
                'properties': {
                    'invoice_number':     { 'type': 'string', 'description': 'The invoice number (e.g. SRF-INV-0001).' },
                    'firm_name':          { 'type': 'string', 'description': 'Name of the law firm issuing the invoice.' },
                    'practice_area':      { 'type': 'string', 'description': 'Practice area of the firm.' },
                    'matter_number':      { 'type': 'string', 'description': 'Client matter number.' },
                    'matter_description': { 'type': 'string', 'description': 'Description of the legal matter.' },
                    'billing_period':     { 'type': 'string', 'description': 'Billing period (e.g. July 2025).' },
                    'issue_date':         { 'type': 'string', 'description': 'Invoice issue date in YYYY-MM-DD.' },
                    'due_date':           { 'type': 'string', 'description': 'Payment due date in YYYY-MM-DD.' },
                    'po_number':          { 'type': 'string', 'description': 'Purchase order number.' },
                    'services_total':     { 'type': 'string', 'description': 'Total for professional services. Number only, no $ or commas.' },
                    'expenses_total':     { 'type': 'string', 'description': 'Total for costs and expenses. Number only. Return 0 if none.' },
                    'subtotal':           { 'type': 'string', 'description': 'Subtotal before tax. Number only.' },
                    'tax_rate':           { 'type': 'string', 'description': 'Tax rate as a percentage number (e.g. 5.8).' },
                    'tax_amount':         { 'type': 'string', 'description': 'Tax amount. Number only.' },
                    'total_due':          { 'type': 'string', 'description': 'Total amount due. Number only.' },
                    'payment_terms':      { 'type': 'string', 'description': 'Payment terms (e.g. Net 30).' },
                    'raw_text':           { 'type': 'string', 'description': 'Full text content of the invoice.' },
                    'time_entries': {
                        'type': 'object',
                        'description': 'Professional services time entries.',
                        'column_ordering': ['attorney_name', 'title', 'work_description', 'hours', 'hourly_rate', 'amount'],
                        'properties': {
                            'attorney_name':    { 'description': 'Attorney or staff name', 'type': 'array' },
                            'title':            { 'description': 'Title (Partner, Associate, Paralegal)', 'type': 'array' },
                            'work_description': { 'description': 'Work performed', 'type': 'array' },
                            'hours':            { 'description': 'Hours billed, number only', 'type': 'array' },
                            'hourly_rate':      { 'description': 'Hourly rate, number only', 'type': 'array' },
                            'amount':           { 'description': 'Line total, number only', 'type': 'array' }
                        }
                    },
                    'expense_items': {
                        'type': 'object',
                        'description': 'Costs and expenses.',
                        'column_ordering': ['expense_description', 'expense_amount'],
                        'properties': {
                            'expense_description': { 'description': 'Expense description', 'type': 'array' },
                            'expense_amount':      { 'description': 'Expense amount, number only', 'type': 'array' }
                        }
                    }
                }
            }
        }
    ) AS extraction_json;""")

md("### Extraction with confidence scores")

sql("""SELECT
    'SRF-INV-0001.pdf' AS file_name,
    AI_EXTRACT(
        file => TO_FILE('@INVOICE_STAGE', 'SRF-INV-0001.pdf'),
        responseFormat => {
            'invoice_number': 'What is the invoice number?',
            'firm_name': 'What is the name of the law firm?',
            'total_due': 'What is the total amount due? Number only.',
            'matter_number': 'What is the client matter number?'
        },
        scores => TRUE
    ) AS scored_extraction;""")

md("### Quick extract across multiple invoices -- spot the formatting issues")

sql("""SELECT
    relative_path AS file_name,
    AI_EXTRACT(
        file => TO_FILE('@INVOICE_STAGE', relative_path),
        responseFormat => {
            'invoice_number': 'Invoice number',
            'total_due': 'Total amount due, number only no $ or commas',
            'firm_name': 'Law firm name',
            'matter_number': 'Client matter number'
        }
    ) AS quick_extract
FROM DIRECTORY(@INVOICE_STAGE)
WHERE relative_path ILIKE '%.pdf'
ORDER BY relative_path
LIMIT 5;""")

md("### Bulk extract all 40 invoices into RAW_INVOICES (~3-5 min)")

sql("""INSERT INTO RAW_INVOICES (FILE_NAME, EXTRACTION_JSON)
SELECT
    SPLIT_PART(relative_path, '/', -1) AS file_name,
    AI_EXTRACT(
        file => TO_FILE('@INVOICE_STAGE', SPLIT_PART(relative_path, '/', -1)),
        responseFormat => {
            'schema': {
                'type': 'object',
                'properties': {
                    'invoice_number':     { 'type': 'string', 'description': 'The invoice number.' },
                    'firm_name':          { 'type': 'string', 'description': 'Law firm name.' },
                    'practice_area':      { 'type': 'string', 'description': 'Practice area.' },
                    'firm_address':       { 'type': 'string', 'description': 'Firm address.' },
                    'firm_contact':       { 'type': 'string', 'description': 'Firm contact.' },
                    'matter_number':      { 'type': 'string', 'description': 'Client matter number.' },
                    'matter_description': { 'type': 'string', 'description': 'Matter description.' },
                    'billing_period':     { 'type': 'string', 'description': 'Billing period.' },
                    'issue_date':         { 'type': 'string', 'description': 'Issue date YYYY-MM-DD.' },
                    'due_date':           { 'type': 'string', 'description': 'Due date YYYY-MM-DD.' },
                    'po_number':          { 'type': 'string', 'description': 'PO number.' },
                    'services_total':     { 'type': 'string', 'description': 'Services total, number only.' },
                    'expenses_total':     { 'type': 'string', 'description': 'Expenses total, number only. 0 if none.' },
                    'subtotal':           { 'type': 'string', 'description': 'Subtotal, number only.' },
                    'tax_rate':           { 'type': 'string', 'description': 'Tax rate percentage.' },
                    'tax_amount':         { 'type': 'string', 'description': 'Tax amount, number only.' },
                    'total_due':          { 'type': 'string', 'description': 'Total due, number only.' },
                    'payment_terms':      { 'type': 'string', 'description': 'Payment terms.' },
                    'raw_text':           { 'type': 'string', 'description': 'Full invoice text.' },
                    'time_entries': {
                        'type': 'object', 'description': 'Time entries.',
                        'column_ordering': ['attorney_name', 'title', 'work_description', 'hours', 'hourly_rate', 'amount'],
                        'properties': {
                            'attorney_name': { 'description': 'Attorney name', 'type': 'array' },
                            'title': { 'description': 'Title', 'type': 'array' },
                            'work_description': { 'description': 'Work description', 'type': 'array' },
                            'hours': { 'description': 'Hours', 'type': 'array' },
                            'hourly_rate': { 'description': 'Rate', 'type': 'array' },
                            'amount': { 'description': 'Amount', 'type': 'array' }
                        }
                    },
                    'expense_items': {
                        'type': 'object', 'description': 'Expenses.',
                        'column_ordering': ['expense_description', 'expense_amount'],
                        'properties': {
                            'expense_description': { 'description': 'Description', 'type': 'array' },
                            'expense_amount': { 'description': 'Amount', 'type': 'array' }
                        }
                    }
                }
            }
        }
    ) AS extraction_json
FROM DIRECTORY(@INVOICE_STAGE)
WHERE relative_path ILIKE '%.pdf'
  AND SPLIT_PART(relative_path, '/', -1) NOT IN (SELECT FILE_NAME FROM RAW_INVOICES);""")

md("### Verify the extraction")

sql("SELECT COUNT(*) AS invoices_extracted FROM RAW_INVOICES;\n\nSELECT FILE_NAME,\n    EXTRACTION_JSON:response:invoice_number::VARCHAR AS inv_num,\n    EXTRACTION_JSON:response:firm_name::VARCHAR      AS firm,\n    EXTRACTION_JSON:response:total_due::VARCHAR      AS total_raw\nFROM RAW_INVOICES\nORDER BY FILE_NAME\nLIMIT 10;")

# ============================================================
# SECTION 2: FINE-TUNING
# ============================================================
md("---\n## Section 2: Fine-Tuning arctic-extract (Walkthrough)\n\nShowing how to build a training dataset and kick off fine-tuning. We won't execute the training job here (~15-20 min), but this is the full production workflow.")

md("### Building the training dataset from our extractions")

sql("""SET EXTRACTION_PROMPT = '{
    "invoice_number": "What is the invoice number?",
    "firm_name": "What is the name of the law firm?",
    "practice_area": "What is the practice area?",
    "matter_number": "What is the client matter number?",
    "matter_description": "What is the matter description?",
    "billing_period": "What is the billing period?",
    "issue_date": "What is the invoice date in YYYY-MM-DD?",
    "due_date": "What is the due date in YYYY-MM-DD?",
    "po_number": "What is the PO number?",
    "services_total": "What is the professional services total? Number only.",
    "expenses_total": "What is the expenses total? Number only, 0 if none.",
    "subtotal": "What is the subtotal? Number only.",
    "tax_rate": "What is the tax rate percentage? Number only.",
    "tax_amount": "What is the tax amount? Number only.",
    "total_due": "What is the total due? Number only."
}';""")

md("### Populate training data with corrected responses")

sql("""INSERT INTO TRAINING_DATA (F, P, R)
SELECT
    TO_FILE('@INVOICE_STAGE', FILE_NAME) AS F,
    $EXTRACTION_PROMPT AS P,
    OBJECT_CONSTRUCT(
        'invoice_number', EXTRACTION_JSON:response:invoice_number::VARCHAR,
        'firm_name',      EXTRACTION_JSON:response:firm_name::VARCHAR,
        'practice_area',  EXTRACTION_JSON:response:practice_area::VARCHAR,
        'matter_number',  EXTRACTION_JSON:response:matter_number::VARCHAR,
        'matter_description', EXTRACTION_JSON:response:matter_description::VARCHAR,
        'billing_period', EXTRACTION_JSON:response:billing_period::VARCHAR,
        'issue_date',     EXTRACTION_JSON:response:issue_date::VARCHAR,
        'due_date',       EXTRACTION_JSON:response:due_date::VARCHAR,
        'po_number',      EXTRACTION_JSON:response:po_number::VARCHAR,
        'services_total', REPLACE(REPLACE(EXTRACTION_JSON:response:services_total::VARCHAR, '$', ''), ',', ''),
        'expenses_total', REPLACE(REPLACE(COALESCE(EXTRACTION_JSON:response:expenses_total::VARCHAR, '0'), '$', ''), ',', ''),
        'subtotal',       REPLACE(REPLACE(EXTRACTION_JSON:response:subtotal::VARCHAR, '$', ''), ',', ''),
        'tax_rate',       REPLACE(EXTRACTION_JSON:response:tax_rate::VARCHAR, '%', ''),
        'tax_amount',     REPLACE(REPLACE(EXTRACTION_JSON:response:tax_amount::VARCHAR, '$', ''), ',', ''),
        'total_due',      REPLACE(REPLACE(EXTRACTION_JSON:response:total_due::VARCHAR, '$', ''), ',', '')
    )::VARCHAR AS R
FROM RAW_INVOICES;

SELECT COUNT(*) AS training_rows FROM TRAINING_DATA;""")

md("""### Fine-tuning syntax reference (not executed)

```sql
CREATE OR REPLACE DATASET LEGAL_SPEND_DB.PUBLIC.INVOICE_TRAINING_DS;

ALTER DATASET LEGAL_SPEND_DB.PUBLIC.INVOICE_TRAINING_DS
ADD VERSION 'v1' FROM (
    SELECT FL_GET_STAGE(F) || '/' || FL_GET_RELATIVE_PATH(F) AS "file",
           P AS "prompt", R AS "response"
    FROM TRAINING_DATA
);

SELECT SNOWFLAKE.CORTEX.FINETUNE(
    'CREATE', '@LEGAL_SPEND_DB.PUBLIC.INVOICE_TUNED_MODEL',
    'arctic-extract',
    'snow://dataset/LEGAL_SPEND_DB.PUBLIC.INVOICE_TRAINING_DS/versions/v1'
);

-- Then use it: AI_EXTRACT(model => 'LEGAL_SPEND_DB.PUBLIC.INVOICE_TUNED_MODEL', file => ...)
```""")

# ============================================================
# SECTION 3: FLATTEN
# ============================================================
md("---\n## Section 3: Flattening JSON into BI-Ready Tables")

md("### Inspect the raw JSON output")

sql("SELECT FILE_NAME,\n    EXTRACTION_JSON:response:invoice_number::VARCHAR AS inv_num,\n    EXTRACTION_JSON:response:firm_name::VARCHAR      AS firm,\n    EXTRACTION_JSON:response:matter_number::VARCHAR  AS matter,\n    EXTRACTION_JSON:response:total_due::VARCHAR      AS total_raw\nFROM RAW_INVOICES\nORDER BY FILE_NAME LIMIT 10;")

md("### Flatten invoice headers -- cleaning messy AI output with REPLACE + TRY_TO_DOUBLE")

sql("""INSERT INTO INVOICES (
    INVOICE_NUMBER, FIRM_NAME, PRACTICE_AREA, FIRM_ADDRESS, FIRM_CONTACT,
    MATTER_NUMBER, MATTER_DESCRIPTION, BILLING_PERIOD,
    ISSUE_DATE, DUE_DATE, PO_NUMBER,
    SERVICES_TOTAL, EXPENSES_TOTAL, SUBTOTAL, TAX_RATE, TAX_AMOUNT, TOTAL_DUE,
    PAYMENT_TERMS, NOTES, RAW_TEXT
)
SELECT
    EXTRACTION_JSON:response:invoice_number::VARCHAR,
    EXTRACTION_JSON:response:firm_name::VARCHAR,
    EXTRACTION_JSON:response:practice_area::VARCHAR,
    EXTRACTION_JSON:response:firm_address::VARCHAR,
    EXTRACTION_JSON:response:firm_contact::VARCHAR,
    EXTRACTION_JSON:response:matter_number::VARCHAR,
    EXTRACTION_JSON:response:matter_description::VARCHAR,
    EXTRACTION_JSON:response:billing_period::VARCHAR,
    TRY_TO_DATE(EXTRACTION_JSON:response:issue_date::VARCHAR),
    TRY_TO_DATE(EXTRACTION_JSON:response:due_date::VARCHAR),
    EXTRACTION_JSON:response:po_number::VARCHAR,
    TRY_TO_DOUBLE(REPLACE(REPLACE(EXTRACTION_JSON:response:services_total::VARCHAR, '$', ''), ',', '')),
    TRY_TO_DOUBLE(REPLACE(REPLACE(COALESCE(EXTRACTION_JSON:response:expenses_total::VARCHAR, '0'), '$', ''), ',', '')),
    TRY_TO_DOUBLE(REPLACE(REPLACE(EXTRACTION_JSON:response:subtotal::VARCHAR, '$', ''), ',', '')),
    TRY_TO_DOUBLE(REPLACE(EXTRACTION_JSON:response:tax_rate::VARCHAR, '%', '')),
    TRY_TO_DOUBLE(REPLACE(REPLACE(EXTRACTION_JSON:response:tax_amount::VARCHAR, '$', ''), ',', '')),
    TRY_TO_DOUBLE(REPLACE(REPLACE(EXTRACTION_JSON:response:total_due::VARCHAR, '$', ''), ',', '')),
    EXTRACTION_JSON:response:payment_terms::VARCHAR, NULL,
    EXTRACTION_JSON:response:raw_text::VARCHAR
FROM RAW_INVOICES
WHERE EXTRACTION_JSON:response:invoice_number::VARCHAR NOT IN (
    SELECT INVOICE_NUMBER FROM INVOICES WHERE INVOICE_NUMBER IS NOT NULL
);

SELECT COUNT(*) AS invoice_count FROM INVOICES;""")

md("### Flatten time entries using LATERAL FLATTEN on parallel arrays")

sql("""INSERT INTO TIME_ENTRIES (INVOICE_NUMBER, LINE_NUMBER, ATTORNEY_NAME, TITLE, WORK_DESCRIPTION, HOURS, HOURLY_RATE, AMOUNT)
SELECT
    r.EXTRACTION_JSON:response:invoice_number::VARCHAR,
    idx.INDEX + 1,
    r.EXTRACTION_JSON:response:time_entries:attorney_name[idx.INDEX]::VARCHAR,
    r.EXTRACTION_JSON:response:time_entries:title[idx.INDEX]::VARCHAR,
    r.EXTRACTION_JSON:response:time_entries:work_description[idx.INDEX]::VARCHAR,
    TRY_TO_DOUBLE(REPLACE(r.EXTRACTION_JSON:response:time_entries:hours[idx.INDEX]::VARCHAR, ',', '')),
    TRY_TO_DOUBLE(REPLACE(REPLACE(r.EXTRACTION_JSON:response:time_entries:hourly_rate[idx.INDEX]::VARCHAR, '$', ''), ',', '')),
    TRY_TO_DOUBLE(REPLACE(REPLACE(r.EXTRACTION_JSON:response:time_entries:amount[idx.INDEX]::VARCHAR, '$', ''), ',', ''))
FROM RAW_INVOICES r,
    LATERAL FLATTEN(input => r.EXTRACTION_JSON:response:time_entries:attorney_name) idx
WHERE r.EXTRACTION_JSON:response:invoice_number::VARCHAR NOT IN (
    SELECT DISTINCT INVOICE_NUMBER FROM TIME_ENTRIES WHERE INVOICE_NUMBER IS NOT NULL
);

SELECT COUNT(*) AS time_entry_count FROM TIME_ENTRIES;""")

md("### Flatten expense items")

sql("""INSERT INTO EXPENSE_ITEMS (INVOICE_NUMBER, LINE_NUMBER, DESCRIPTION, AMOUNT)
SELECT
    r.EXTRACTION_JSON:response:invoice_number::VARCHAR,
    idx.INDEX + 1,
    r.EXTRACTION_JSON:response:expense_items:expense_description[idx.INDEX]::VARCHAR,
    TRY_TO_DOUBLE(REPLACE(REPLACE(r.EXTRACTION_JSON:response:expense_items:expense_amount[idx.INDEX]::VARCHAR, '$', ''), ',', ''))
FROM RAW_INVOICES r,
    LATERAL FLATTEN(input => r.EXTRACTION_JSON:response:expense_items:expense_description) idx
WHERE r.EXTRACTION_JSON:response:invoice_number::VARCHAR NOT IN (
    SELECT DISTINCT INVOICE_NUMBER FROM EXPENSE_ITEMS WHERE INVOICE_NUMBER IS NOT NULL
)
  AND r.EXTRACTION_JSON:response:expense_items:expense_description IS NOT NULL;

SELECT COUNT(*) AS expense_item_count FROM EXPENSE_ITEMS;""")

md("### Legal spend analytics -- answering the General Counsel's questions")

sql("SELECT\n    COUNT(*) AS total_invoices, COUNT(DISTINCT FIRM_NAME) AS unique_firms,\n    COUNT(DISTINCT MATTER_NUMBER) AS unique_matters,\n    SUM(TOTAL_DUE) AS total_legal_spend, AVG(TOTAL_DUE) AS avg_invoice_value\nFROM INVOICES;")

md("### Spend by practice area")

sql("SELECT PRACTICE_AREA, COUNT(*) AS invoice_count,\n       SUM(TOTAL_DUE) AS total_spend, AVG(TOTAL_DUE) AS avg_invoice\nFROM INVOICES GROUP BY PRACTICE_AREA ORDER BY total_spend DESC;")

md("### Top billing attorneys by total billed")

sql("SELECT ATTORNEY_NAME, TITLE, COUNT(*) AS entries,\n       ROUND(AVG(HOURLY_RATE), 0) AS avg_rate,\n       ROUND(SUM(HOURS), 1) AS total_hours,\n       ROUND(SUM(AMOUNT), 2) AS total_billed\nFROM TIME_ENTRIES GROUP BY ATTORNEY_NAME, TITLE ORDER BY total_billed DESC LIMIT 15;")

# ============================================================
# SECTION 4: AGENT
# ============================================================
md("---\n## Section 4: Building the Intelligence Layer with Cortex Agent")

md("### Create the Semantic View for Cortex Analyst")

sql("CREATE STAGE IF NOT EXISTS LEGAL_SPEND_DB.PUBLIC.SEMANTIC_STAGE\n  DIRECTORY = (ENABLE = TRUE) ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE');")

md("Upload `lab_04_semantic_view.yaml` to SEMANTIC_STAGE before running the next cell.")

sql("CREATE OR REPLACE SEMANTIC VIEW LEGAL_SPEND_DB.PUBLIC.LEGAL_SPEND_SEMANTIC_VIEW\n  FROM '@LEGAL_SPEND_DB.PUBLIC.SEMANTIC_STAGE/lab_04_semantic_view.yaml';")

md("### Create the Cortex Search Service for text-based lookups")

sql("""CREATE OR REPLACE CORTEX SEARCH SERVICE LEGAL_SPEND_DB.PUBLIC.LEGAL_INVOICE_SEARCH
  ON RAW_TEXT
  ATTRIBUTES INVOICE_NUMBER, FIRM_NAME, PRACTICE_AREA, MATTER_NUMBER, MATTER_DESCRIPTION
  WAREHOUSE = LEGAL_WH
  TARGET_LAG = '1 hour'
  AS (
    SELECT INVOICE_NUMBER, FIRM_NAME, PRACTICE_AREA, MATTER_NUMBER, MATTER_DESCRIPTION, RAW_TEXT
    FROM LEGAL_SPEND_DB.PUBLIC.INVOICES
    WHERE RAW_TEXT IS NOT NULL
  );""")

md("### Create the Cortex Agent -- combining Analyst + Search")

sql("""CREATE OR REPLACE AGENT LEGAL_SPEND_DB.PUBLIC.LEGAL_SPEND_AGENT
  COMMENT = 'Legal Spend Intelligence Agent for Summit Ridge Financial'
  PROFILE = '{"display_name": "Legal Spend Intelligence"}'
  FROM SPECIFICATION $$
  {
    "models": {"orchestration": "claude-4-sonnet"},
    "instructions": {
      "orchestration": "You are a legal spend intelligence assistant for Summit Ridge Financial. Use legal_analyst for quantitative questions about legal invoices -- totals, averages, breakdowns by firm, practice area, matter, attorney rates, monthly trends. Use legal_search for finding specific invoices by content, searching for mentions of specific matters, cases, parties, or terms in the invoice text.",
      "response": "Be concise and data-driven. Format currency with $ and 2 decimal places. When showing tables, include relevant context."
    },
    "tools": [
      {"tool_spec": {"type": "cortex_analyst_text_to_sql", "name": "legal_analyst", "description": "Query structured legal spend data."}},
      {"tool_spec": {"type": "cortex_search", "name": "legal_search", "description": "Search invoice text content."}}
    ],
    "tool_resources": {
      "legal_analyst": {
        "semantic_view": "LEGAL_SPEND_DB.PUBLIC.LEGAL_SPEND_SEMANTIC_VIEW",
        "execution_environment": {"type": "warehouse", "warehouse": "LEGAL_WH"}
      },
      "legal_search": {
        "search_service": "LEGAL_SPEND_DB.PUBLIC.LEGAL_INVOICE_SEARCH",
        "max_results": 10
      }
    }
  }
  $$;

GRANT USAGE ON AGENT LEGAL_SPEND_DB.PUBLIC.LEGAL_SPEND_AGENT TO ROLE PUBLIC;""")

md("### Try it -- open Snowflake Intelligence and select Legal Spend Intelligence")

md("""---
## Cleanup
```sql
DROP DATABASE IF EXISTS LEGAL_SPEND_DB;
DROP WAREHOUSE IF EXISTS LEGAL_WH;
```""")

# ============================================================
nb = {
    "metadata": {"language_info": {"name": "python"}},
    "nbformat": 4,
    "nbformat_minor": 5,
    "cells": cells
}

with open('/Users/kweinerman/coco/end_to_end_extraction/hands_on_lab/invoice_to_intelligence_lab.ipynb', 'w') as f:
    json.dump(nb, f, indent=1)

print(f"Notebook created with {len(cells)} cells")
