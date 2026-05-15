-- =============================================================
-- INVOICE TO INTELLIGENCE: Hands-On Lab
-- Section 1: AI_EXTRACT + Fine-Tuning
-- Time: ~25 minutes
-- =============================================================
-- In this section you will:
--   1. Run AI_EXTRACT on a single legal invoice
--   2. See extraction scores (confidence per field)
--   3. Bulk extract all 40 pre-loaded invoices
--   4. Build a training dataset from corrected extractions
--   5. Fine-tune arctic-extract for your invoice format
--   6. Compare zero-shot vs fine-tuned output
-- =============================================================

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE LEGAL_WH;
USE DATABASE LEGAL_SPEND_DB;
USE SCHEMA PUBLIC;

-- =============================================================
-- STEP 1: See what's on stage
-- =============================================================

ALTER STAGE INVOICE_STAGE REFRESH;

SELECT
    relative_path   AS FILE_NAME,
    SIZE            AS FILE_SIZE_BYTES,
    LAST_MODIFIED
FROM DIRECTORY(@INVOICE_STAGE)
WHERE relative_path ILIKE '%.pdf'
ORDER BY relative_path
LIMIT 10;


-- =============================================================
-- STEP 2: Zero-shot AI_EXTRACT on a single invoice
-- =============================================================
-- One function call reads the PDF and returns structured JSON.
-- No OCR setup, no templates, no training data. Define a schema
-- and Snowflake figures out how to extract from the document.

SELECT
    'SRF-INV-0001.pdf' AS file_name,
    AI_EXTRACT(
        file => TO_FILE('@INVOICE_STAGE', 'SRF-INV-0001.pdf'),
        responseFormat => {
            'schema': {
                'type': 'object',
                'properties': {
                    'invoice_number':     { 'type': 'string', 'description': 'The invoice number (e.g. SRF-INV-0001).' },
                    'firm_name':          { 'type': 'string', 'description': 'Name of the law firm issuing the invoice (FROM section).' },
                    'practice_area':      { 'type': 'string', 'description': 'Practice area of the firm (e.g. Securities Litigation).' },
                    'firm_address':       { 'type': 'string', 'description': 'Full address of the law firm.' },
                    'firm_contact':       { 'type': 'string', 'description': 'Contact info (email, phone) of the firm.' },
                    'matter_number':      { 'type': 'string', 'description': 'Client matter number (e.g. SRF-2025-LIT-001).' },
                    'matter_description': { 'type': 'string', 'description': 'Description of the legal matter.' },
                    'billing_period':     { 'type': 'string', 'description': 'Billing period (e.g. July 2025).' },
                    'issue_date':         { 'type': 'string', 'description': 'Invoice issue date in YYYY-MM-DD format.' },
                    'due_date':           { 'type': 'string', 'description': 'Payment due date in YYYY-MM-DD format.' },
                    'po_number':          { 'type': 'string', 'description': 'Purchase order number.' },
                    'services_total':     { 'type': 'string', 'description': 'Total for professional services. Number only, no $ or commas.' },
                    'expenses_total':     { 'type': 'string', 'description': 'Total for costs and expenses. Number only. Return 0 if none.' },
                    'subtotal':           { 'type': 'string', 'description': 'Subtotal before tax. Number only.' },
                    'tax_rate':           { 'type': 'string', 'description': 'Tax rate as a percentage number (e.g. 5.8).' },
                    'tax_amount':         { 'type': 'string', 'description': 'Tax amount. Number only.' },
                    'total_due':          { 'type': 'string', 'description': 'Total amount due. Number only.' },
                    'payment_terms':      { 'type': 'string', 'description': 'Payment terms (e.g. Net 30).' },
                    'raw_text':           { 'type': 'string', 'description': 'The full text content of the invoice as a single string.' },
                    'time_entries': {
                        'type': 'object',
                        'description': 'Professional services time entries billed on this invoice.',
                        'column_ordering': ['attorney_name', 'title', 'work_description', 'hours', 'hourly_rate', 'amount'],
                        'properties': {
                            'attorney_name':    { 'description': 'Name of the attorney or staff member', 'type': 'array' },
                            'title':            { 'description': 'Title (Partner, Senior Associate, Associate, Paralegal, etc.)', 'type': 'array' },
                            'work_description': { 'description': 'Description of work performed', 'type': 'array' },
                            'hours':            { 'description': 'Hours billed, number only', 'type': 'array' },
                            'hourly_rate':      { 'description': 'Hourly rate in dollars, number only', 'type': 'array' },
                            'amount':           { 'description': 'Line total amount, number only', 'type': 'array' }
                        }
                    },
                    'expense_items': {
                        'type': 'object',
                        'description': 'Costs and expenses advanced on behalf of the client.',
                        'column_ordering': ['expense_description', 'expense_amount'],
                        'properties': {
                            'expense_description': { 'description': 'Description of the expense', 'type': 'array' },
                            'expense_amount':      { 'description': 'Dollar amount of the expense, number only', 'type': 'array' }
                        }
                    }
                }
            }
        }
    ) AS extraction_json;


-- =============================================================
-- STEP 3: Extraction Scores -- how confident is the model?
-- =============================================================
-- The scores parameter returns a confidence score (0-1) per field.
-- Use this to flag low-confidence extractions for human review.

SELECT
    'SRF-INV-0001.pdf' AS file_name,
    AI_EXTRACT(
        file => TO_FILE('@INVOICE_STAGE', 'SRF-INV-0001.pdf'),
        responseFormat => {
            'invoice_number': 'What is the invoice number?',
            'firm_name': 'What is the name of the law firm issuing this invoice?',
            'total_due': 'What is the total amount due? Number only, no $ or commas.',
            'matter_number': 'What is the client matter number?'
        },
        scores => TRUE
    ) AS scored_extraction;

-- Look at the scoring object:
-- scoring.scores.invoice_number.score = 0.99 (high confidence)
-- scoring.scores.total_due.score = 0.85 (watch for formatting issues)


-- =============================================================
-- STEP 4: Spot the problems -- why fine-tuning matters
-- =============================================================
-- Run AI_EXTRACT on a few invoices and look at the raw output.
-- Common issues with legal invoices:
--   - "$46,244.25" instead of 46244.25 (formatting)
--   - Attorney names merged or truncated
--   - Expense items mixed into time entries
--   - Matter descriptions cut off

SELECT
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
LIMIT 5;

-- Check: does total_due come back as "46,244.25" or "46244.25"?
-- Does firm_name match exactly? These inconsistencies are what fine-tuning fixes.


-- =============================================================
-- STEP 5: Bulk extract all 40 invoices into RAW_INVOICES
-- =============================================================
-- This takes ~3-5 minutes for 40 PDFs. Each PDF is one AI_EXTRACT call.

INSERT INTO RAW_INVOICES (FILE_NAME, EXTRACTION_JSON)
SELECT
    SPLIT_PART(relative_path, '/', -1) AS file_name,
    AI_EXTRACT(
        file => TO_FILE('@INVOICE_STAGE', SPLIT_PART(relative_path, '/', -1)),
        responseFormat => {
            'schema': {
                'type': 'object',
                'properties': {
                    'invoice_number':     { 'type': 'string', 'description': 'The invoice number (e.g. SRF-INV-0001).' },
                    'firm_name':          { 'type': 'string', 'description': 'Name of the law firm issuing the invoice.' },
                    'practice_area':      { 'type': 'string', 'description': 'Practice area of the firm.' },
                    'firm_address':       { 'type': 'string', 'description': 'Full address of the law firm.' },
                    'firm_contact':       { 'type': 'string', 'description': 'Contact info of the firm.' },
                    'matter_number':      { 'type': 'string', 'description': 'Client matter number.' },
                    'matter_description': { 'type': 'string', 'description': 'Description of the legal matter.' },
                    'billing_period':     { 'type': 'string', 'description': 'Billing period.' },
                    'issue_date':         { 'type': 'string', 'description': 'Invoice issue date in YYYY-MM-DD.' },
                    'due_date':           { 'type': 'string', 'description': 'Payment due date in YYYY-MM-DD.' },
                    'po_number':          { 'type': 'string', 'description': 'Purchase order number.' },
                    'services_total':     { 'type': 'string', 'description': 'Total professional services. Number only.' },
                    'expenses_total':     { 'type': 'string', 'description': 'Total costs/expenses. Number only. 0 if none.' },
                    'subtotal':           { 'type': 'string', 'description': 'Subtotal before tax. Number only.' },
                    'tax_rate':           { 'type': 'string', 'description': 'Tax rate percentage number.' },
                    'tax_amount':         { 'type': 'string', 'description': 'Tax amount. Number only.' },
                    'total_due':          { 'type': 'string', 'description': 'Total amount due. Number only.' },
                    'payment_terms':      { 'type': 'string', 'description': 'Payment terms.' },
                    'raw_text':           { 'type': 'string', 'description': 'Full text content of the invoice.' },
                    'time_entries': {
                        'type': 'object',
                        'description': 'Attorney/staff time entries.',
                        'column_ordering': ['attorney_name', 'title', 'work_description', 'hours', 'hourly_rate', 'amount'],
                        'properties': {
                            'attorney_name':    { 'description': 'Attorney or staff name', 'type': 'array' },
                            'title':            { 'description': 'Title', 'type': 'array' },
                            'work_description': { 'description': 'Work description', 'type': 'array' },
                            'hours':            { 'description': 'Hours, number only', 'type': 'array' },
                            'hourly_rate':      { 'description': 'Rate, number only', 'type': 'array' },
                            'amount':           { 'description': 'Amount, number only', 'type': 'array' }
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
    ) AS extraction_json
FROM DIRECTORY(@INVOICE_STAGE)
WHERE relative_path ILIKE '%.pdf'
  AND SPLIT_PART(relative_path, '/', -1) NOT IN (SELECT FILE_NAME FROM RAW_INVOICES);

-- Verify extraction
SELECT COUNT(*) AS invoices_extracted FROM RAW_INVOICES;

SELECT
    FILE_NAME,
    EXTRACTION_JSON:response:invoice_number::VARCHAR AS inv_num,
    EXTRACTION_JSON:response:firm_name::VARCHAR      AS firm,
    EXTRACTION_JSON:response:total_due::VARCHAR      AS total_raw
FROM RAW_INVOICES
ORDER BY FILE_NAME
LIMIT 10;


-- =============================================================
-- STEP 6: Build a training dataset for fine-tuning
-- =============================================================
-- Fine-tuning arctic-extract requires a Dataset with three columns:
--   File   - path to the PDF on stage
--   Prompt - the extraction schema (what to extract)
--   Response - the corrected ground-truth JSON
--
-- We'll use our existing extractions as a starting point,
-- manually correcting the ones where AI got it wrong.

-- First, build the prompt (same schema we used for extraction)
SET EXTRACTION_PROMPT = '{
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
}';

-- Populate training data from our existing extractions.
-- In production you'd manually review and correct these responses.
-- For this lab, we clean the numeric formatting as our "corrections".
INSERT INTO TRAINING_DATA (F, P, R)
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

SELECT COUNT(*) AS training_rows FROM TRAINING_DATA;
SELECT * FROM TRAINING_DATA LIMIT 3;


-- =============================================================
-- STEP 7: Create the Dataset and kick off fine-tuning
-- =============================================================

CREATE OR REPLACE DATASET LEGAL_SPEND_DB.PUBLIC.INVOICE_TRAINING_DS;

ALTER DATASET LEGAL_SPEND_DB.PUBLIC.INVOICE_TRAINING_DS
ADD VERSION 'v1' FROM (
    SELECT
        FL_GET_STAGE(F) || '/' || FL_GET_RELATIVE_PATH(F) AS "file",
        P AS "prompt",
        R AS "response"
    FROM TRAINING_DATA
);

-- Kick off the fine-tuning job (~15-20 minutes)
-- The model will learn your invoice format and return cleaner output.
SELECT SNOWFLAKE.CORTEX.FINETUNE(
    'CREATE',
    '@LEGAL_SPEND_DB.PUBLIC.INVOICE_TUNED_MODEL',
    'arctic-extract',
    'snow://dataset/LEGAL_SPEND_DB.PUBLIC.INVOICE_TRAINING_DS/versions/v1'
);

-- Save the job ID from the output above, then check progress:
-- SELECT SNOWFLAKE.CORTEX.FINETUNE('DESCRIBE', '<job_id>');

-- While the model trains, proceed to Section 2 (Flatten).
-- Come back here for Step 8 when training completes.


-- =============================================================
-- STEP 8: Run inference with the fine-tuned model
-- =============================================================
-- Once FINETUNE('DESCRIBE') shows status = 'SUCCESS', test it.

-- Zero-shot (base model) on a single invoice:
SELECT 'ZERO-SHOT' AS model_type,
    AI_EXTRACT(
        file => TO_FILE('@INVOICE_STAGE', 'SRF-INV-0001.pdf'),
        responseFormat => {
            'invoice_number': 'What is the invoice number?',
            'total_due': 'What is the total due? Number only.',
            'firm_name': 'What is the law firm name?',
            'matter_number': 'What is the matter number?'
        }
    ) AS extraction;

-- Fine-tuned model on the same invoice:
SELECT 'FINE-TUNED' AS model_type,
    AI_EXTRACT(
        model => 'LEGAL_SPEND_DB.PUBLIC.INVOICE_TUNED_MODEL',
        file => TO_FILE('@INVOICE_STAGE', 'SRF-INV-0001.pdf')
    ) AS extraction;

-- Compare side by side:
-- The fine-tuned model should return:
--   - Clean numbers (46244.25 not "$46,244.25")
--   - Consistent field names
--   - Better handling of your specific invoice layout


-- =============================================================
-- STEP 9: Re-extract with the fine-tuned model (optional)
-- =============================================================
-- If you want to re-extract all invoices with the tuned model:

-- TRUNCATE TABLE RAW_INVOICES;
--
-- INSERT INTO RAW_INVOICES (FILE_NAME, EXTRACTION_JSON)
-- SELECT
--     SPLIT_PART(relative_path, '/', -1) AS file_name,
--     AI_EXTRACT(
--         model => 'LEGAL_SPEND_DB.PUBLIC.INVOICE_TUNED_MODEL',
--         file => TO_FILE('@INVOICE_STAGE', SPLIT_PART(relative_path, '/', -1))
--     ) AS extraction_json
-- FROM DIRECTORY(@INVOICE_STAGE)
-- WHERE relative_path ILIKE '%.pdf';
