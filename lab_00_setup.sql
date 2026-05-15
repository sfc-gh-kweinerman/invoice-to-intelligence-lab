-- =============================================================
-- INVOICE TO INTELLIGENCE: Hands-On Lab
-- Section 0: Environment Setup
-- Time: ~5 minutes
-- =============================================================
-- Scenario: You are a data engineer at Summit Ridge Financial,
-- a mid-size regional bank. The General Counsel has asked you
-- to build a system that turns outside counsel PDF invoices
-- into structured, queryable intelligence. Let's go.
-- =============================================================

USE ROLE ACCOUNTADMIN;

CREATE WAREHOUSE IF NOT EXISTS LEGAL_WH
  WAREHOUSE_SIZE = 'MEDIUM'
  AUTO_SUSPEND = 120
  AUTO_RESUME = TRUE;

USE WAREHOUSE LEGAL_WH;

CREATE DATABASE IF NOT EXISTS LEGAL_SPEND_DB;
USE DATABASE LEGAL_SPEND_DB;
CREATE SCHEMA IF NOT EXISTS LEGAL_SPEND_DB.PUBLIC;
USE SCHEMA LEGAL_SPEND_DB.PUBLIC;

-- Internal stage with directory enabled (required for AI_EXTRACT file references)
CREATE OR REPLACE STAGE LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE
  DIRECTORY = (ENABLE = TRUE)
  ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE');

-- Raw AI_EXTRACT output (one row per PDF)
CREATE OR REPLACE TABLE LEGAL_SPEND_DB.PUBLIC.RAW_INVOICES (
    FILE_NAME VARCHAR,
    EXTRACTION_JSON VARIANT,
    EXTRACTED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Flattened invoice header data
CREATE OR REPLACE TABLE LEGAL_SPEND_DB.PUBLIC.INVOICES (
    INVOICE_ID VARCHAR DEFAULT UUID_STRING(),
    INVOICE_NUMBER VARCHAR,
    FIRM_NAME VARCHAR,
    PRACTICE_AREA VARCHAR,
    FIRM_ADDRESS VARCHAR,
    FIRM_CONTACT VARCHAR,
    MATTER_NUMBER VARCHAR,
    MATTER_DESCRIPTION VARCHAR,
    BILLING_PERIOD VARCHAR,
    ISSUE_DATE DATE,
    DUE_DATE DATE,
    PO_NUMBER VARCHAR,
    SERVICES_TOTAL FLOAT,
    EXPENSES_TOTAL FLOAT,
    SUBTOTAL FLOAT,
    TAX_RATE FLOAT,
    TAX_AMOUNT FLOAT,
    TOTAL_DUE FLOAT,
    PAYMENT_TERMS VARCHAR,
    NOTES VARCHAR,
    RAW_TEXT VARCHAR,
    CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Attorney/staff time entries (line items)
CREATE OR REPLACE TABLE LEGAL_SPEND_DB.PUBLIC.TIME_ENTRIES (
    INVOICE_NUMBER VARCHAR,
    LINE_NUMBER INT,
    ATTORNEY_NAME VARCHAR,
    TITLE VARCHAR,
    WORK_DESCRIPTION VARCHAR,
    HOURS FLOAT,
    HOURLY_RATE FLOAT,
    AMOUNT FLOAT
);

-- Expense line items
CREATE OR REPLACE TABLE LEGAL_SPEND_DB.PUBLIC.EXPENSE_ITEMS (
    INVOICE_NUMBER VARCHAR,
    LINE_NUMBER INT,
    DESCRIPTION VARCHAR,
    AMOUNT FLOAT
);

-- Training data table for fine-tuning (used in Section 1)
CREATE OR REPLACE TABLE LEGAL_SPEND_DB.PUBLIC.TRAINING_DATA (
    F FILE,
    P VARCHAR,
    R VARCHAR
);

-- Grant the Cortex user role (required for AI_EXTRACT and FINETUNE)
GRANT DATABASE ROLE SNOWFLAKE.CORTEX_USER TO ROLE ACCOUNTADMIN;

-- =============================================================
-- VERIFY: Quick checks that everything is ready
-- =============================================================

SHOW STAGES IN SCHEMA LEGAL_SPEND_DB.PUBLIC;
SHOW TABLES IN SCHEMA LEGAL_SPEND_DB.PUBLIC;

-- Check region supports fine-tuning (GA in: US West 2, US East 1, EU Frankfurt, Azure East US 2)
SELECT CURRENT_REGION() AS region, CURRENT_ACCOUNT() AS account;

-- =============================================================
-- NEXT: Upload the pre-loaded invoices to stage
-- Run from CLI:
--   snow stage copy batch_preloaded/*.pdf @LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE --overwrite
-- Then refresh:
--   ALTER STAGE LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE REFRESH;
-- =============================================================
