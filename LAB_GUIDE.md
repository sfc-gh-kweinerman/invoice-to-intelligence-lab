# Invoice to Intelligence: Hands-On Lab

**Turn raw PDF invoices into structured, queryable, AI-enriched intelligence -- entirely on Snowflake.**

---

## Scenario

You are a data engineer at **Summit Ridge Financial**, a mid-size regional bank. The legal department works with 10-12 outside law firms across litigation, regulatory compliance, corporate M&A, IP, employment, and real estate. Every month, the AP team receives a stack of PDF invoices from these firms.

The General Counsel asks: *"How much are we spending on litigation vs. compliance? Which firms are the most expensive? Can we find every invoice related to the SEC examination?"*

Nobody can answer without hours of manual spreadsheet work. You are going to fix that -- in 75 minutes, entirely on Snowflake.

---

## Architecture

```mermaid
flowchart LR
    PDFs[PDF Invoices] -->|Upload| Stage[Snowflake Stage]
    Stage -->|AI_EXTRACT| RawJSON[RAW_INVOICES]
    RawJSON -->|Flatten| Invoices[INVOICES]
    RawJSON -->|LATERAL FLATTEN| TimeEntries[TIME_ENTRIES]
    RawJSON -->|LATERAL FLATTEN| Expenses[EXPENSE_ITEMS]
    Invoices --> SemanticView[Semantic View]
    Invoices --> CortexSearch[Cortex Search]
    SemanticView --> Agent[Cortex Agent]
    CortexSearch --> Agent
    Agent --> Streamlit[Streamlit App]
```

---

## Prerequisites

- Snowflake account with ACCOUNTADMIN role
- Account in a region that supports AI_EXTRACT and fine-tuning (US West 2, US East 1, EU Frankfurt, or Azure East US 2)
- Snowflake CLI (`snow`) installed for file uploads and Streamlit deployment
- Python 3.9+ with `fpdf2` (only needed if regenerating sample invoices)

---

## Lab Timing

| Section | Time | What You Do |
|---|---|---|
| Section 0: Setup | 5 min | Create database, warehouse, stage, tables |
| Section 1: Extract + Fine-Tune | 25 min | AI_EXTRACT, scores, training dataset, FINETUNE |
| Section 2: Flatten to BI Tables | 15 min | JSON flattening, stored proc, analytics |
| Section 3: Streamlit Dashboard | 10 min | Deploy and explore the BI app |
| Section 4: Agent Intelligence | 20 min | Semantic view, Cortex Search, Agent |
| **Total** | **~75 min** | |

---

## File Manifest

| File | Description |
|---|---|
| `LAB_GUIDE.md` | This guide |
| `lab_00_setup.sql` | Database, warehouse, stage, and table DDL |
| `lab_01_extraction.sql` | AI_EXTRACT, extraction scores, fine-tuning workflow |
| `lab_02_flatten.sql` | JSON flattening, stored procedures, analytics queries |
| `lab_03_streamlit/streamlit_app.py` | Streamlit in Snowflake app (2 tabs: Dashboard + Agent) |
| `lab_03_streamlit/environment.yml` | SiS dependency pinning |
| `lab_03_streamlit/deploy.sql` | Streamlit deployment script |
| `lab_04_agent.sql` | Cortex Search, Cortex Agent DDL |
| `lab_04_semantic_view.yaml` | Semantic view YAML (dimensions, facts, metrics, VQRs) |
| `lab_cleanup.sql` | Drop all objects for clean teardown |
| `generate_legal_invoices.py` | PDF generator (50 legal invoices from 11 law firms) |
| `batch_preloaded/` | 40 pre-generated PDF invoices |
| `batch_demo.zip` | 10 invoices for live extraction demo |

---

## Step-by-Step Instructions

### Section 0: Setup (~5 min)

1. Open `lab_00_setup.sql` in Snowsight
2. Run the full script -- it creates:
   - `LEGAL_WH` warehouse (MEDIUM)
   - `LEGAL_SPEND_DB` database
   - `INVOICE_STAGE` (directory-enabled, SSE encryption)
   - Tables: `RAW_INVOICES`, `INVOICES`, `TIME_ENTRIES`, `EXPENSE_ITEMS`, `TRAINING_DATA`
3. Upload the pre-loaded invoices to stage:
   ```bash
   snow stage copy batch_preloaded/*.pdf @LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE --overwrite
   ```
4. Refresh the stage directory:
   ```sql
   ALTER STAGE LEGAL_SPEND_DB.PUBLIC.INVOICE_STAGE REFRESH;
   ```

### Section 1: Extract + Fine-Tune (~25 min)

Open `lab_01_extraction.sql` in Snowsight and run each step:

**Part A: Zero-Shot Extraction**
- **Step 1**: List PDFs on stage via `DIRECTORY(@INVOICE_STAGE)`
- **Step 2**: Run `AI_EXTRACT` on a single invoice with the full extraction schema. Point out the JSON response structure.
- **Step 3**: Show extraction scores (`scores => TRUE`). Highlight confidence per field.
- **Step 4**: Run a quick extract on 5 invoices. Point out messy output: `"$46,244.25"` instead of `46244.25`.
- **Step 5**: Bulk extract all 40 invoices into `RAW_INVOICES`. This takes ~3-5 minutes.

**Part B: Fine-Tuning**
- **Step 6**: Build the training dataset from existing extractions with corrected numeric formatting.
- **Step 7**: Create the Dataset object and kick off `SNOWFLAKE.CORTEX.FINETUNE`. This takes ~15-20 minutes.

**Presenter tip**: While fine-tuning runs, proceed to Section 2. Come back for Step 8 when it completes.

**Part C: Compare (after fine-tuning completes)**
- **Step 8**: Run the same invoice through zero-shot and fine-tuned model. Compare side by side.

### Section 2: Flatten to BI Tables (~15 min)

Open `lab_02_flatten.sql` in Snowsight:

- **Step 1**: Inspect raw JSON -- show the messy `total_due` values
- **Step 2**: Flatten invoice headers using `REPLACE` + `TRY_TO_DOUBLE` pattern
- **Step 3**: Flatten time entries using `LATERAL FLATTEN` on parallel arrays
- **Step 4**: Flatten expense items
- **Step 5**: Verify clean tables
- **Step 6**: Run analytics queries -- total spend, spend by practice area, attorney rates, expense categories
- **Step 7**: Create the `PROCESS_INVOICE_ZIP` stored procedure for automation

**Key talking point**: The `TRY_TO_DOUBLE(REPLACE(REPLACE(value, '$', ''), ',', ''))` pattern. AI output is messy -- your pipeline needs to handle it defensively.

### Section 3: Streamlit Dashboard (~10 min)

1. Upload Streamlit files:
   ```bash
   snow stage copy lab_03_streamlit/streamlit_app.py @LEGAL_SPEND_DB.PUBLIC.STREAMLIT_STAGE --overwrite
   snow stage copy lab_03_streamlit/environment.yml @LEGAL_SPEND_DB.PUBLIC.STREAMLIT_STAGE --overwrite
   ```
2. Run `lab_03_streamlit/deploy.sql`
3. Open the Streamlit app in Snowsight
4. Walk through the **Legal Spend Dashboard** tab:
   - KPI metrics: total spend, firm count, matter count
   - Spend by practice area and by firm
   - Top matters by cost
   - Attorney rate analysis
   - Drill into individual invoices

**Note**: The Agent Chat tab will work after completing Section 4.

### Section 4: Agent Intelligence (~20 min)

Open `lab_04_agent.sql` in Snowsight:

**Step 1: Semantic View**
- Upload the YAML:
  ```bash
  snow stage copy lab_04_semantic_view.yaml @LEGAL_SPEND_DB.PUBLIC.SEMANTIC_STAGE --overwrite
  ```
- Create the semantic view from YAML
- Walk through the YAML structure: dimensions, facts, metrics, relationships, verified queries

**Step 2: Cortex Search Service**
- Create the search service indexing `RAW_TEXT` from invoices
- Explain: this enables fuzzy text search that SQL cannot do

**Step 3: Cortex Agent**
- Create the agent with two tools: `legal_analyst` + `legal_search`
- Walk through the agent specification: model, instructions, tools, tool resources

**Step 4-7: Live demos**

Try these questions in the Streamlit Agent Chat tab:

| Question | Routes To | What It Does |
|---|---|---|
| "What is our total legal spend?" | Analyst | Generates `SUM(TOTAL_DUE)` SQL |
| "Which firm has the highest average hourly rate?" | Analyst | Joins TIME_ENTRIES, groups by firm |
| "Break down spend by practice area" | Analyst | Groups INVOICES by PRACTICE_AREA |
| "Find invoices mentioning the SEC examination" | Search | Searches RAW_TEXT content |
| "Which invoices reference the data breach?" | Search | Content discovery |
| "How much have we spent on regulatory matters?" | Analyst | Filters by PRACTICE_AREA |

**Key talking point**: Analyst = structured data, exact numbers, SQL generation. Search = text content, fuzzy matching, discovery. Agent = orchestrator that picks the right tool automatically.

---

## Presenter Notes

### What makes this compelling
1. **Zero infrastructure** -- no OCR vendor, no vector DB, no orchestration framework
2. **Fine-tuning in-platform** -- not just extraction, but a feedback loop to improve it
3. **Composability** -- each piece (AI_EXTRACT, Search, Analyst, Agent) is useful alone, but together they create something that would take months with separate tools
4. **Real legal billing** -- attendees recognize the invoice format, the hourly rates, the expense categories

### Common questions
- **"How long does extraction take?"** -- ~5-8 seconds per PDF page. 40 single-page invoices in ~3-5 minutes.
- **"What about multi-page documents?"** -- AI_EXTRACT handles up to 125 pages. Table extraction works across pages.
- **"Is the fine-tuned model portable?"** -- Yes, you can copy it between databases, schemas, and accounts.
- **"What about LEDES format?"** -- AI_EXTRACT works on any PDF layout. Fine-tuning adapts to your specific format.

### If things go wrong
- **AI_EXTRACT timeout**: Use a MEDIUM warehouse. Larger warehouses don't help.
- **Fine-tuning fails**: Check region support. Must be US West 2, US East 1, EU Frankfurt, or Azure East US 2.
- **Cortex Search not ready**: It takes a few minutes after creation. Check `SHOW CORTEX SEARCH SERVICES` for status.
- **Agent returns errors**: Verify the semantic view and search service exist. Check `SHOW AGENTS`.

---

## Cleanup

When done, run `lab_cleanup.sql` to drop all objects:
```sql
-- Drops: database, warehouse, all tables, stages, services, agents
-- Run lab_cleanup.sql
```

---

## Data Summary

- **50 total invoices** from 11 law firms
- **40 pre-loaded** for training data and analytics base
- **10 in demo ZIP** for live extraction
- **11 practice areas**: Securities Litigation, SEC/OCC Compliance, Commercial Disputes, AML/BSA, M&A, IP/Patent, Employment/Labor, Real Estate, Regulatory Investigations, Class Action Defense, Internal Investigations
- **Billing period**: July - December 2025
- **Line items**: Attorney time entries (partner/associate/paralegal with hourly rates) + expense items (filing fees, expert witnesses, travel, etc.)
- **Invoice amounts**: Range from ~$11K to ~$63K
