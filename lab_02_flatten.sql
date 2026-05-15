-- =============================================================
-- INVOICE TO INTELLIGENCE: Hands-On Lab
-- Section 2: Flatten JSON to BI-Ready Tables
-- Time: ~15 minutes
-- =============================================================
-- AI_EXTRACT gave us raw JSON. Now we clean it up and turn it
-- into typed relational tables that any BI tool can query.
-- =============================================================

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE LEGAL_WH;
USE DATABASE LEGAL_SPEND_DB;
USE SCHEMA PUBLIC;

-- =============================================================
-- STEP 1: Inspect the raw JSON
-- =============================================================

SELECT
    FILE_NAME,
    EXTRACTION_JSON:response:invoice_number::VARCHAR  AS inv_num,
    EXTRACTION_JSON:response:firm_name::VARCHAR        AS firm,
    EXTRACTION_JSON:response:matter_number::VARCHAR    AS matter,
    EXTRACTION_JSON:response:total_due::VARCHAR        AS total_raw
FROM RAW_INVOICES
ORDER BY FILE_NAME
LIMIT 10;

-- Notice total_due might be "$46,244.25" instead of 46244.25.
-- AI output is messy. We handle it with defensive casting.


-- =============================================================
-- STEP 2: Flatten invoice headers into the INVOICES table
-- =============================================================
-- Key pattern: TRY_TO_DOUBLE(REPLACE(REPLACE(value, '$', ''), ',', ''))
-- This safely strips currency formatting and converts to a number.

INSERT INTO INVOICES (
    INVOICE_NUMBER, FIRM_NAME, PRACTICE_AREA, FIRM_ADDRESS, FIRM_CONTACT,
    MATTER_NUMBER, MATTER_DESCRIPTION, BILLING_PERIOD,
    ISSUE_DATE, DUE_DATE, PO_NUMBER,
    SERVICES_TOTAL, EXPENSES_TOTAL, SUBTOTAL,
    TAX_RATE, TAX_AMOUNT, TOTAL_DUE,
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
    EXTRACTION_JSON:response:payment_terms::VARCHAR,
    NULL,
    EXTRACTION_JSON:response:raw_text::VARCHAR
FROM RAW_INVOICES
WHERE EXTRACTION_JSON:response:invoice_number::VARCHAR NOT IN (
    SELECT INVOICE_NUMBER FROM INVOICES WHERE INVOICE_NUMBER IS NOT NULL
);

SELECT COUNT(*) AS invoice_count FROM INVOICES;


-- =============================================================
-- STEP 3: Flatten time entries with LATERAL FLATTEN
-- =============================================================
-- Time entries come back as parallel arrays:
--   attorney_name: ["Margaret Harrison", "Lisa Park", ...]
--   hours: ["16.0", "10.2", ...]
-- LATERAL FLATTEN on one array gives us an index per row,
-- which we use to index into the other arrays.

INSERT INTO TIME_ENTRIES (INVOICE_NUMBER, LINE_NUMBER, ATTORNEY_NAME, TITLE, WORK_DESCRIPTION, HOURS, HOURLY_RATE, AMOUNT)
SELECT
    r.EXTRACTION_JSON:response:invoice_number::VARCHAR AS inv_num,
    idx.INDEX + 1 AS line_number,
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

SELECT COUNT(*) AS time_entry_count FROM TIME_ENTRIES;


-- =============================================================
-- STEP 4: Flatten expense items
-- =============================================================

INSERT INTO EXPENSE_ITEMS (INVOICE_NUMBER, LINE_NUMBER, DESCRIPTION, AMOUNT)
SELECT
    r.EXTRACTION_JSON:response:invoice_number::VARCHAR AS inv_num,
    idx.INDEX + 1 AS line_number,
    r.EXTRACTION_JSON:response:expense_items:expense_description[idx.INDEX]::VARCHAR,
    TRY_TO_DOUBLE(REPLACE(REPLACE(r.EXTRACTION_JSON:response:expense_items:expense_amount[idx.INDEX]::VARCHAR, '$', ''), ',', ''))
FROM RAW_INVOICES r,
    LATERAL FLATTEN(input => r.EXTRACTION_JSON:response:expense_items:expense_description) idx
WHERE r.EXTRACTION_JSON:response:invoice_number::VARCHAR NOT IN (
    SELECT DISTINCT INVOICE_NUMBER FROM EXPENSE_ITEMS WHERE INVOICE_NUMBER IS NOT NULL
)
  AND r.EXTRACTION_JSON:response:expense_items:expense_description IS NOT NULL;

SELECT COUNT(*) AS expense_item_count FROM EXPENSE_ITEMS;


-- =============================================================
-- STEP 5: Verify the clean tables
-- =============================================================

SELECT INVOICE_NUMBER, FIRM_NAME, PRACTICE_AREA, MATTER_NUMBER,
       ISSUE_DATE, SERVICES_TOTAL, EXPENSES_TOTAL, TOTAL_DUE
FROM INVOICES
ORDER BY ISSUE_DATE DESC
LIMIT 15;

SELECT INVOICE_NUMBER, LINE_NUMBER, ATTORNEY_NAME, TITLE,
       WORK_DESCRIPTION, HOURS, HOURLY_RATE, AMOUNT
FROM TIME_ENTRIES
ORDER BY INVOICE_NUMBER, LINE_NUMBER
LIMIT 20;

SELECT INVOICE_NUMBER, LINE_NUMBER, DESCRIPTION, AMOUNT
FROM EXPENSE_ITEMS
ORDER BY INVOICE_NUMBER, LINE_NUMBER
LIMIT 15;


-- =============================================================
-- STEP 6: Analytics on your legal spend
-- =============================================================

-- Portfolio overview
SELECT
    COUNT(*)                          AS total_invoices,
    COUNT(DISTINCT FIRM_NAME)         AS unique_firms,
    COUNT(DISTINCT MATTER_NUMBER)     AS unique_matters,
    COUNT(DISTINCT PRACTICE_AREA)     AS practice_areas,
    SUM(TOTAL_DUE)                    AS total_legal_spend,
    AVG(TOTAL_DUE)                    AS avg_invoice_value,
    MIN(ISSUE_DATE)                   AS earliest_invoice,
    MAX(ISSUE_DATE)                   AS latest_invoice
FROM INVOICES;

-- Spend by practice area
SELECT PRACTICE_AREA,
       COUNT(*) AS invoice_count,
       SUM(TOTAL_DUE) AS total_spend,
       AVG(TOTAL_DUE) AS avg_invoice
FROM INVOICES
GROUP BY PRACTICE_AREA
ORDER BY total_spend DESC;

-- Spend by firm
SELECT FIRM_NAME,
       PRACTICE_AREA,
       COUNT(*) AS invoice_count,
       SUM(TOTAL_DUE) AS total_spend
FROM INVOICES
GROUP BY FIRM_NAME, PRACTICE_AREA
ORDER BY total_spend DESC;

-- Attorney hourly rate analysis
SELECT ATTORNEY_NAME, TITLE,
       COUNT(*) AS entries,
       ROUND(AVG(HOURLY_RATE), 0) AS avg_rate,
       ROUND(SUM(HOURS), 1) AS total_hours,
       ROUND(SUM(AMOUNT), 2) AS total_billed
FROM TIME_ENTRIES
GROUP BY ATTORNEY_NAME, TITLE
ORDER BY total_billed DESC
LIMIT 15;

-- Top expense categories
SELECT DESCRIPTION,
       COUNT(*) AS frequency,
       SUM(AMOUNT) AS total_amount,
       AVG(AMOUNT) AS avg_amount
FROM EXPENSE_ITEMS
GROUP BY DESCRIPTION
ORDER BY total_amount DESC
LIMIT 10;

-- Monthly spend trend
SELECT BILLING_PERIOD,
       COUNT(*) AS invoices,
       SUM(TOTAL_DUE) AS monthly_spend
FROM INVOICES
GROUP BY BILLING_PERIOD
ORDER BY BILLING_PERIOD;


-- =============================================================
-- STEP 7: Create the pipeline stored procedure
-- =============================================================
-- This wraps the full flow: unzip, extract, flatten.

CREATE OR REPLACE PROCEDURE LEGAL_SPEND_DB.PUBLIC.UNZIP_TO_STAGE(ZIP_FILENAME VARCHAR)
RETURNS VARCHAR
LANGUAGE PYTHON
RUNTIME_VERSION = '3.11'
PACKAGES = ('snowflake-snowpark-python')
HANDLER = 'run'
AS
$$
import zipfile
import io
import os
from snowflake.snowpark.files import SnowflakeFile

def run(session, zip_filename):
    scoped_url = session.sql(
        f"SELECT BUILD_SCOPED_FILE_URL(@LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE, '{zip_filename}')"
    ).collect()[0][0]

    with SnowflakeFile.open(scoped_url, 'rb') as f:
        zip_bytes = f.read()

    zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    pdf_names = [n for n in zf.namelist() if n.lower().endswith('.pdf') and not n.startswith('__MACOSX')]

    for pdf_name in pdf_names:
        pdf_bytes = zf.read(pdf_name)
        base_name = os.path.basename(pdf_name)
        tmp_path = f"/tmp/{base_name}"
        with open(tmp_path, 'wb') as out:
            out.write(pdf_bytes)
        session.file.put(
            tmp_path,
            "@LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE",
            auto_compress=False,
            overwrite=True
        )
        os.remove(tmp_path)

    return f"Extracted {len(pdf_names)} PDF files from {zip_filename}"
$$;


CREATE OR REPLACE PROCEDURE LEGAL_SPEND_DB.PUBLIC.PROCESS_INVOICE_ZIP(ZIP_FILENAME VARCHAR)
RETURNS TABLE(INVOICE_NUMBER VARCHAR, FIRM_NAME VARCHAR, MATTER_NUMBER VARCHAR, TOTAL_DUE FLOAT, STATUS VARCHAR)
LANGUAGE SQL
AS
$$
BEGIN
    CALL LEGAL_SPEND_DB.PUBLIC.UNZIP_TO_STAGE(:ZIP_FILENAME);
    ALTER STAGE LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE REFRESH;

    INSERT INTO LEGAL_SPEND_DB.PUBLIC.RAW_INVOICES (FILE_NAME, EXTRACTION_JSON)
    SELECT
        SPLIT_PART(relative_path, '/', -1) AS file_name,
        AI_EXTRACT(
            file => TO_FILE('@LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE', SPLIT_PART(relative_path, '/', -1)),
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
                        'expenses_total':     { 'type': 'string', 'description': 'Expenses total, number only.' },
                        'subtotal':           { 'type': 'string', 'description': 'Subtotal, number only.' },
                        'tax_rate':           { 'type': 'string', 'description': 'Tax rate percentage.' },
                        'tax_amount':         { 'type': 'string', 'description': 'Tax amount, number only.' },
                        'total_due':          { 'type': 'string', 'description': 'Total due, number only.' },
                        'payment_terms':      { 'type': 'string', 'description': 'Payment terms.' },
                        'raw_text':           { 'type': 'string', 'description': 'Full invoice text.' },
                        'time_entries': {
                            'type': 'object',
                            'description': 'Time entries.',
                            'column_ordering': ['attorney_name', 'title', 'work_description', 'hours', 'hourly_rate', 'amount'],
                            'properties': {
                                'attorney_name':    { 'description': 'Attorney name', 'type': 'array' },
                                'title':            { 'description': 'Title', 'type': 'array' },
                                'work_description': { 'description': 'Work description', 'type': 'array' },
                                'hours':            { 'description': 'Hours', 'type': 'array' },
                                'hourly_rate':      { 'description': 'Rate', 'type': 'array' },
                                'amount':           { 'description': 'Amount', 'type': 'array' }
                            }
                        },
                        'expense_items': {
                            'type': 'object',
                            'description': 'Expenses.',
                            'column_ordering': ['expense_description', 'expense_amount'],
                            'properties': {
                                'expense_description': { 'description': 'Description', 'type': 'array' },
                                'expense_amount':      { 'description': 'Amount', 'type': 'array' }
                            }
                        }
                    }
                }
            }
        ) AS extraction_json
    FROM DIRECTORY(@LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE)
    WHERE relative_path ILIKE '%.pdf'
      AND SPLIT_PART(relative_path, '/', -1) NOT IN (SELECT FILE_NAME FROM LEGAL_SPEND_DB.PUBLIC.RAW_INVOICES);

    INSERT INTO LEGAL_SPEND_DB.PUBLIC.INVOICES (
        INVOICE_NUMBER, FIRM_NAME, PRACTICE_AREA, FIRM_ADDRESS, FIRM_CONTACT,
        MATTER_NUMBER, MATTER_DESCRIPTION, BILLING_PERIOD,
        ISSUE_DATE, DUE_DATE, PO_NUMBER,
        SERVICES_TOTAL, EXPENSES_TOTAL, SUBTOTAL,
        TAX_RATE, TAX_AMOUNT, TOTAL_DUE,
        PAYMENT_TERMS, RAW_TEXT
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
        EXTRACTION_JSON:response:payment_terms::VARCHAR,
        EXTRACTION_JSON:response:raw_text::VARCHAR
    FROM LEGAL_SPEND_DB.PUBLIC.RAW_INVOICES
    WHERE EXTRACTION_JSON:response:invoice_number::VARCHAR NOT IN (
        SELECT INVOICE_NUMBER FROM LEGAL_SPEND_DB.PUBLIC.INVOICES WHERE INVOICE_NUMBER IS NOT NULL
    );

    INSERT INTO LEGAL_SPEND_DB.PUBLIC.TIME_ENTRIES (INVOICE_NUMBER, LINE_NUMBER, ATTORNEY_NAME, TITLE, WORK_DESCRIPTION, HOURS, HOURLY_RATE, AMOUNT)
    SELECT
        r.EXTRACTION_JSON:response:invoice_number::VARCHAR,
        idx.INDEX + 1,
        r.EXTRACTION_JSON:response:time_entries:attorney_name[idx.INDEX]::VARCHAR,
        r.EXTRACTION_JSON:response:time_entries:title[idx.INDEX]::VARCHAR,
        r.EXTRACTION_JSON:response:time_entries:work_description[idx.INDEX]::VARCHAR,
        TRY_TO_DOUBLE(REPLACE(r.EXTRACTION_JSON:response:time_entries:hours[idx.INDEX]::VARCHAR, ',', '')),
        TRY_TO_DOUBLE(REPLACE(REPLACE(r.EXTRACTION_JSON:response:time_entries:hourly_rate[idx.INDEX]::VARCHAR, '$', ''), ',', '')),
        TRY_TO_DOUBLE(REPLACE(REPLACE(r.EXTRACTION_JSON:response:time_entries:amount[idx.INDEX]::VARCHAR, '$', ''), ',', ''))
    FROM LEGAL_SPEND_DB.PUBLIC.RAW_INVOICES r,
        LATERAL FLATTEN(input => r.EXTRACTION_JSON:response:time_entries:attorney_name) idx
    WHERE r.EXTRACTION_JSON:response:invoice_number::VARCHAR NOT IN (
        SELECT DISTINCT INVOICE_NUMBER FROM LEGAL_SPEND_DB.PUBLIC.TIME_ENTRIES WHERE INVOICE_NUMBER IS NOT NULL
    );

    INSERT INTO LEGAL_SPEND_DB.PUBLIC.EXPENSE_ITEMS (INVOICE_NUMBER, LINE_NUMBER, DESCRIPTION, AMOUNT)
    SELECT
        r.EXTRACTION_JSON:response:invoice_number::VARCHAR,
        idx.INDEX + 1,
        r.EXTRACTION_JSON:response:expense_items:expense_description[idx.INDEX]::VARCHAR,
        TRY_TO_DOUBLE(REPLACE(REPLACE(r.EXTRACTION_JSON:response:expense_items:expense_amount[idx.INDEX]::VARCHAR, '$', ''), ',', ''))
    FROM LEGAL_SPEND_DB.PUBLIC.RAW_INVOICES r,
        LATERAL FLATTEN(input => r.EXTRACTION_JSON:response:expense_items:expense_description) idx
    WHERE r.EXTRACTION_JSON:response:invoice_number::VARCHAR NOT IN (
        SELECT DISTINCT INVOICE_NUMBER FROM LEGAL_SPEND_DB.PUBLIC.EXPENSE_ITEMS WHERE INVOICE_NUMBER IS NOT NULL
    )
      AND r.EXTRACTION_JSON:response:expense_items:expense_description IS NOT NULL;

    LET rs RESULTSET := (
        SELECT INVOICE_NUMBER, FIRM_NAME, MATTER_NUMBER, TOTAL_DUE, 'Processed' AS STATUS
        FROM LEGAL_SPEND_DB.PUBLIC.INVOICES
        ORDER BY CREATED_AT DESC
        LIMIT 20
    );
    RETURN TABLE(rs);
END;
$$;


-- =============================================================
-- RECAP
-- =============================================================
--  PDF on Stage
--       |
--       v
--  AI_EXTRACT(file, schema) --> Raw JSON in RAW_INVOICES
--       |
--       v
--  REPLACE + TRY_TO_DOUBLE  --> Clean headers in INVOICES
--       |
--       v
--  LATERAL FLATTEN           --> TIME_ENTRIES + EXPENSE_ITEMS
--       |
--       v
--  Ready for dashboards, semantic views, and agents!
-- =============================================================
