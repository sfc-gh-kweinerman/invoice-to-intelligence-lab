-- =============================================================
-- INVOICE TO INTELLIGENCE: Hands-On Lab
-- Section 4: Semantic View + Cortex Search + Cortex Agent
-- Time: ~20 minutes
-- =============================================================
-- This is the payoff. We turn structured data + unstructured text
-- into an intelligence layer that anyone can query in English.
--
-- Three pieces:
--   1. Semantic View  --> Cortex Analyst (structured SQL queries)
--   2. Cortex Search  --> Content search (fuzzy text lookups)
--   3. Cortex Agent   --> Orchestrator that picks the right tool
-- =============================================================

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE LEGAL_WH;
USE DATABASE LEGAL_SPEND_DB;
USE SCHEMA PUBLIC;

-- =============================================================
-- STEP 1: Create the Semantic View
-- =============================================================
-- A Semantic View is a business-friendly layer over your tables.
-- It defines dimensions, facts, metrics, relationships, and
-- verified queries that teach Cortex Analyst how your data works.
--
-- Upload the YAML to a stage, then create the view from it.
-- (The YAML is provided as lab_04_semantic_view.yaml)

CREATE STAGE IF NOT EXISTS LEGAL_SPEND_DB.PUBLIC.SEMANTIC_STAGE
  DIRECTORY = (ENABLE = TRUE)
  ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE');

-- Upload from CLI:
-- snow stage copy lab_04_semantic_view.yaml @LEGAL_SPEND_DB.PUBLIC.SEMANTIC_STAGE --overwrite

CREATE OR REPLACE SEMANTIC VIEW LEGAL_SPEND_DB.PUBLIC.LEGAL_SPEND_SEMANTIC_VIEW
  FROM '@LEGAL_SPEND_DB.PUBLIC.SEMANTIC_STAGE/lab_04_semantic_view.yaml';

-- Verify it was created:
SHOW SEMANTIC VIEWS IN SCHEMA LEGAL_SPEND_DB.PUBLIC;


-- =============================================================
-- STEP 2: Test Cortex Analyst directly
-- =============================================================
-- Before building the agent, test that Analyst can answer
-- structured questions using the semantic view.

-- You can test in Snowsight: AI & ML > Cortex Analyst > select the semantic view
-- Or via the REST API. The agent will do this automatically.


-- =============================================================
-- STEP 3: Create Cortex Search Service
-- =============================================================
-- Cortex Search indexes the raw text from every invoice.
-- This enables fuzzy content searches that SQL can't do:
--   "Find invoices mentioning the SEC examination"
--   "Which matters reference the data breach?"

CREATE OR REPLACE CORTEX SEARCH SERVICE LEGAL_SPEND_DB.PUBLIC.LEGAL_INVOICE_SEARCH
  ON RAW_TEXT
  ATTRIBUTES INVOICE_NUMBER, FIRM_NAME, PRACTICE_AREA, MATTER_NUMBER, MATTER_DESCRIPTION
  WAREHOUSE = LEGAL_WH
  TARGET_LAG = '1 hour'
  AS (
    SELECT
      INVOICE_NUMBER,
      FIRM_NAME,
      PRACTICE_AREA,
      MATTER_NUMBER,
      MATTER_DESCRIPTION,
      RAW_TEXT
    FROM LEGAL_SPEND_DB.PUBLIC.INVOICES
    WHERE RAW_TEXT IS NOT NULL
  );

-- Verify:
SHOW CORTEX SEARCH SERVICES IN SCHEMA LEGAL_SPEND_DB.PUBLIC;


-- =============================================================
-- STEP 4: Create the Cortex Agent
-- =============================================================
-- The agent combines Analyst + Search into one conversational interface.
-- It automatically routes questions to the right tool:
--   - Data questions (totals, averages, breakdowns) --> Analyst
--   - Content questions (find mentions, search text) --> Search

CREATE OR REPLACE AGENT LEGAL_SPEND_DB.PUBLIC.LEGAL_SPEND_AGENT
  COMMENT = 'Legal Spend Intelligence Agent for Summit Ridge Financial'
  PROFILE = '{"display_name": "Legal Spend Intelligence"}'
  FROM SPECIFICATION $$
  {
    "models": {"orchestration": "claude-4-sonnet"},
    "instructions": {
      "orchestration": "You are a legal spend intelligence assistant for Summit Ridge Financial. Use legal_analyst for quantitative questions about legal invoices -- totals, averages, breakdowns by firm, practice area, matter, attorney rates, monthly trends. Use legal_search for finding specific invoices by content, searching for mentions of specific matters, cases, parties, or terms in the invoice text.",
      "response": "Be concise and data-driven. Format currency with $ and 2 decimal places. When showing tables, include relevant context. Always mention which firm or matter the data relates to."
    },
    "tools": [
      {
        "tool_spec": {
          "type": "cortex_analyst_text_to_sql",
          "name": "legal_analyst",
          "description": "Query structured legal spend data: invoice totals, spend by firm, spend by practice area, attorney hourly rates, expense breakdowns, monthly trends, matter-level analysis."
        }
      },
      {
        "tool_spec": {
          "type": "cortex_search",
          "name": "legal_search",
          "description": "Search invoice text content to find specific invoices mentioning particular matters, cases, legal terms, parties, or services described in the invoice documents."
        }
      }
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

GRANT USAGE ON AGENT LEGAL_SPEND_DB.PUBLIC.LEGAL_SPEND_AGENT TO ROLE PUBLIC;


-- =============================================================
-- STEP 5: Demo -- Structured questions (routes to Analyst)
-- =============================================================
-- These questions generate SQL against your semantic view.
-- Try them in the Streamlit Agent Chat tab, or in Snowflake Intelligence.

-- "What is our total legal spend?"
-- "Which firm has the highest total billing?"
-- "Break down spend by practice area"
-- "What is the average hourly rate across all attorneys?"
-- "Show me monthly spend trends"
-- "Which matter has cost us the most?"


-- =============================================================
-- STEP 6: Demo -- Unstructured questions (routes to Search)
-- =============================================================
-- These search the raw invoice text for content matches.

-- "Find invoices mentioning the SEC examination"
-- "Which invoices reference the data breach?"
-- "Show me invoices related to OCC consent order"
-- "Find all invoices mentioning deposition or expert witness"


-- =============================================================
-- STEP 7: Demo -- Mixed questions (agent picks the right tool)
-- =============================================================
-- The agent decides which tool to use based on the question.

-- "How much have we spent on matters related to the SEC?"
--   --> Might use Search to find SEC-related matters, then Analyst for totals

-- "Which firm bills the most for regulatory work?"
--   --> Routes to Analyst (structured query on practice_area)

-- "Find invoices from Harrison Cole about the shareholder case and tell me the total"
--   --> May use both tools


-- =============================================================
-- STEP 8: Understanding the difference
-- =============================================================
--
-- CORTEX ANALYST (via Semantic View):
--   - Structured data queries
--   - Generates and executes SQL
--   - Returns exact numbers: "Total spend is $1,523,456.78"
--   - Best for: aggregations, comparisons, trends, KPIs
--   - Powered by: verified queries + semantic model
--
-- CORTEX SEARCH:
--   - Unstructured text search
--   - Semantic similarity matching
--   - Returns relevant documents: "Found 3 invoices mentioning SEC"
--   - Best for: discovery, content lookup, finding specific mentions
--   - Powered by: vector embeddings of invoice text
--
-- CORTEX AGENT:
--   - Orchestrator that combines both tools
--   - Reads the question, picks the right tool (or both)
--   - Provides a unified conversational interface
--   - No user needs to know which tool handles what
--
-- =============================================================
