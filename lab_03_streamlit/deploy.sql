-- =============================================================
-- INVOICE TO INTELLIGENCE: Hands-On Lab
-- Section 3: Deploy Streamlit App
-- =============================================================

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE LEGAL_WH;
USE DATABASE LEGAL_SPEND_DB;
USE SCHEMA PUBLIC;

CREATE STAGE IF NOT EXISTS LEGAL_SPEND_DB.PUBLIC.STREAMLIT_STAGE
  ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE');

-- Upload files from CLI:
-- snow stage copy lab_03_streamlit/streamlit_app.py @LEGAL_SPEND_DB.PUBLIC.STREAMLIT_STAGE --overwrite
-- snow stage copy lab_03_streamlit/environment.yml @LEGAL_SPEND_DB.PUBLIC.STREAMLIT_STAGE --overwrite

CREATE OR REPLACE STREAMLIT LEGAL_SPEND_DB.PUBLIC.LEGAL_SPEND_INTELLIGENCE
  FROM '@LEGAL_SPEND_DB.PUBLIC.STREAMLIT_STAGE'
  MAIN_FILE = 'streamlit_app.py';

ALTER STREAMLIT LEGAL_SPEND_DB.PUBLIC.LEGAL_SPEND_INTELLIGENCE SET QUERY_WAREHOUSE = LEGAL_WH;
