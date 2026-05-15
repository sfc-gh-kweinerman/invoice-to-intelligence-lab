# Invoice to Intelligence: Presenter Guide

Cell-by-cell talking points for the hands-on lab notebook. Read from this while participants follow along in Snowsight.

---

## Section 0: Setting Up the Environment

**Cell 1 (md)** -- Intro
- "We're playing the role of a data engineer at Summit Ridge Financial, a regional bank. Legal has 11 outside law firms. The GC wants to know how much we're spending and on what. Today we're going to build that answer from raw PDFs."

**Cell 2 (sql)** -- Create warehouse
- "We're using a MEDIUM warehouse. AI_EXTRACT runs on Snowflake's managed Cortex infrastructure, not on our warehouse, so bigger doesn't help. MEDIUM is plenty."

**Cell 3 (sql)** -- Create database
- Quick, just run it.

**Cell 4 (md)** -- Stage and tables header
- "We need a directory-enabled stage -- that's what lets AI_EXTRACT reference files with TO_FILE. Server-side encryption is required."

**Cell 5 (sql)** -- Create stage
- Point out `DIRECTORY = (ENABLE = TRUE)` -- this is the key setting.

**Cell 6 (sql)** -- Create tables
- "Five tables. RAW_INVOICES stores the raw JSON from AI_EXTRACT -- one row per PDF. The others are our clean, typed BI tables. TRAINING_DATA is for the fine-tuning walkthrough later."

**Cell 7 (sql)** -- Grant Cortex role
- "This is required for AI_EXTRACT and fine-tuning. CORTEX_USER gives access to all Cortex AI functions."

**Cell 8 (md)** -- Verify header
- "40 legal invoices are pre-loaded on stage. Let's confirm they're there."

**Cell 9 (sql)** -- List stage files
- "You should see 40 PDF files, SRF-INV-0001 through 0040. These are realistic legal billing invoices -- attorney hours, partner rates, paralegal time, filing fees, expert witnesses."

---

## Section 1: Extracting Data from PDFs with AI_EXTRACT

**Cell 10 (md)** -- Section header
- "This is the wow moment. One SQL function reads a PDF and returns structured JSON. No OCR vendor, no templates, no training data."

**Cell 11 (md)** -- Single extract header
- "We're going to call AI_EXTRACT with a schema that tells it exactly what to pull. Two types of extraction happening here:"
  - **Entity extraction** (type: string) -- single values like invoice number, firm name, total due
  - **Table extraction** (type: object with column_ordering) -- tabular data like attorney time entries
- "The `description` field on each property is important -- it's how you guide the model. The more specific your description, the better the output."
- "Notice we ask for 'number only, no $ or commas' -- the model doesn't always listen, which is why we need cleaning later."

**Cell 12 (sql)** -- Single invoice extract
- **This takes ~5-10 seconds.** Let it run.
- "Expand the JSON result. Point out:"
  - Invoice number, firm name, practice area all extracted correctly
  - Time entries came back as parallel arrays (attorney_name array, hours array, etc.)
  - Check total_due -- did it come back clean or with $ formatting?
  - raw_text has the full document text -- we'll use this for Cortex Search later

**Cell 13 (md)** -- Scores header
- "New feature -- extraction scores. A confidence value 0-1 per field."

**Cell 14 (sql)** -- Scored extraction
- "Look at the `scoring` object in the result. invoice_number is probably 0.95+. total_due might be lower -- that's the model telling you it's less sure about numeric formatting."
- "In production, you'd set a threshold: anything below 0.8 goes to human review."

**Cell 15 (md)** -- Problems header
- "Now let's see the inconsistency across multiple documents."

**Cell 16 (sql)** -- Quick extract on 5 invoices
- "Look at total_due across the 5 results. Some might say 46244.25, others $46,244.25. This inconsistency is exactly what fine-tuning fixes -- but for now, we handle it in the flattening layer."

**Cell 17 (md)** -- Bulk extract header
- "Now we run all 40. This is the production pattern -- scan the stage directory, extract every PDF, store the raw JSON."

**Cell 18 (sql)** -- Bulk extract
- **This takes 3-5 minutes.** Good time for Q&A while it runs.
- "Each PDF is one AI_EXTRACT call. The NOT IN clause makes this idempotent -- safe to re-run."

**Cell 19 (md)** -- Verify header

**Cell 20 (sql)** -- Verify extraction count
- "You should see 40 rows. Look at the total_raw column -- mix of clean and formatted numbers. That's what we fix next."

---

## Section 2: Fine-Tuning arctic-extract (Walkthrough)

**Cell 21 (md)** -- Section header
- "Fine-tuning is how you go from 'good enough' to 'production-grade.' You give the model examples of correct output and it learns your format."
- "We're going to build the training data but NOT run the actual training -- it takes 15-20 minutes. But I want to show you the full workflow."
- "Three columns: File (the PDF), Prompt (what to extract), Response (the corrected answer)."

**Cell 22 (md)** -- Training data header

**Cell 23 (sql)** -- Set prompt variable
- "This is the extraction prompt we'll fine-tune on. Simple key-value format."

**Cell 24 (md)** -- Populate header
- "Here's the trick: we use our existing AI_EXTRACT results as the starting point, then clean up the numbers with REPLACE. Those cleaned values become the 'correct' answers that teach the model."

**Cell 25 (sql)** -- Populate training data
- "Notice the REPLACE calls stripping $ and commas -- these are our corrections. In production you'd also manually review and fix actual errors, not just formatting."
- "40 rows of training data -- Snowflake recommends at least 20."

**Cell 26 (md)** -- Fine-tuning syntax
- Walk through the code block:
  1. "Create a Dataset object -- this is a Snowflake-native concept for training data"
  2. "Add a version with our corrected File/Prompt/Response triples"
  3. "FINETUNE creates a custom model based on arctic-extract"
  4. "Once done, you pass `model => 'your_model'` to AI_EXTRACT and get cleaner output"
- "The fine-tuned model is portable -- copy it between databases, schemas, even accounts."
- "Available in US West 2, US East 1, EU Frankfurt, Azure East US 2."

---

## Section 3: Flattening JSON into BI-Ready Tables

**Cell 27 (md)** -- Section header
- "Now we turn raw JSON into typed relational tables. The key pattern you'll see everywhere:"
- `TRY_TO_DOUBLE(REPLACE(REPLACE(value, '$', ''), ',', ''))`
- "Strip the dollar sign, strip commas, try to convert to a number. TRY_TO_DOUBLE returns NULL on failure instead of erroring -- that's the 'defensive' part."

**Cell 28 (md)** -- Inspect header

**Cell 29 (sql)** -- Inspect raw JSON
- "Look at total_raw. Some have $ some don't. This is why we need the REPLACE pattern."

**Cell 30 (md)** -- Flatten headers header
- "Snowflake's semi-structured syntax: `EXTRACTION_JSON:response:field_name::VARCHAR` walks the JSON path."

**Cell 31 (sql)** -- Flatten invoice headers
- "Every numeric field gets the REPLACE + TRY_TO_DOUBLE treatment. Dates get TRY_TO_DATE. The NOT IN clause makes this idempotent."

**Cell 32 (md)** -- LATERAL FLATTEN header
- **This is the most important concept in the lab.** Take time here.
- "AI_EXTRACT returns table data as parallel arrays. attorney_name is an array, hours is an array, amount is an array. Same index = same row."
- "LATERAL FLATTEN on one array gives us one row per element with an INDEX. We use that INDEX to reach into the other arrays."
- "It's like a zip() in Python but in SQL."

**Cell 33 (sql)** -- Flatten time entries
- "LATERAL FLATTEN on attorney_name, then index into hours, hourly_rate, amount using idx.INDEX."

**Cell 34 (md)** -- Expenses header

**Cell 35 (sql)** -- Flatten expenses
- "Same pattern. Some invoices have no expenses -- the IS NOT NULL handles that."

**Cell 36 (md)** -- Analytics header
- "Now the fun part -- we can answer the GC's questions."

**Cell 37 (sql)** -- Portfolio overview
- "Total spend, firm count, matter count. This is the 30-second executive summary."

**Cell 38 (md)** -- Practice area header

**Cell 39 (sql)** -- Spend by practice area
- "This is the answer to 'how much are we spending on litigation vs. compliance?' Took us 40 minutes from PDFs to this answer."

**Cell 40 (md)** -- Attorneys header

**Cell 41 (sql)** -- Top billing attorneys
- "Partner rates in the $700-$900/hr range. This is where legal spend management gets interesting -- you can see who's billing the most and whether the work justifies the rate."

---

## Section 4: Building the Intelligence Layer with Cortex Agent

**Cell 42 (md)** -- Section header
- "We've built the structured data layer. But the GC doesn't want to write SQL. They want to ask questions in English."
- "Three components:"
  - **Semantic View** -- teaches Cortex Analyst how your data works
  - **Cortex Search** -- indexes invoice text for fuzzy content search
  - **Cortex Agent** -- the orchestrator that routes to the right tool
- "Key distinction: Analyst gives you exact numbers from SQL. Search finds documents by content. Agent decides which to use."

**Cell 43 (md)** -- Semantic view header
- "A Semantic View is YAML that defines dimensions, facts, metrics, relationships between tables, and verified queries."
- "Verified queries are the secret sauce -- they're example question-to-SQL pairs that ground the model. 8 verified queries covering common patterns and the Analyst generalizes from there."

**Cell 44 (sql)** -- Create semantic stage

**Cell 45 (md)** -- Upload note
- "Make sure the YAML is on stage before creating the view."

**Cell 46 (sql)** -- Create semantic view

**Cell 47 (md)** -- Search header
- "Cortex Search indexes the raw_text column -- the full text of every invoice. This is what lets you ask 'find invoices mentioning the SEC examination' and get results even if 'SEC' isn't in any structured column."

**Cell 48 (sql)** -- Create search service
- "TARGET_LAG = '1 hour' means it re-indexes hourly. Takes a minute or two to build initially."

**Cell 49 (md)** -- Agent header
- Walk through the agent spec:
  - "Model: claude-4-sonnet for orchestration"
  - "Instructions tell it when to use each tool -- quantitative questions go to Analyst, content questions go to Search"
  - "Two tools declared: legal_analyst (text-to-SQL) and legal_search (content search)"
  - "Tool resources connect each tool to its backend -- the semantic view and the search service"

**Cell 50 (sql)** -- Create agent
- "That's it. One DDL statement creates an intelligent agent."

**Cell 51 (md)** -- Try it out
- "Open Snowflake Intelligence in Snowsight. You should see 'Legal Spend Intelligence' as an agent."
- Demo these questions live:
  1. **"What is our total legal spend?"** -- routes to Analyst, generates SUM(TOTAL_DUE)
  2. **"Which firm has the highest average hourly rate?"** -- routes to Analyst, joins TIME_ENTRIES
  3. **"Find invoices mentioning the SEC examination"** -- routes to Search, returns matching documents
  4. **"How much have we spent on matters related to the OCC?"** -- might use both tools
- "The user never picks which tool to use. The agent reads the question and routes automatically."

**Cell 52 (md)** -- Cleanup
- "When you're done, two DROP statements clean everything up."

---

## Timing Guide

| Section | Est. Time | Notes |
|---|---|---|
| Section 0: Setup | 3 min | Mostly instant DDL |
| Section 1: AI_EXTRACT | 15 min | Single extract (~10s), bulk extract (~3-5 min) |
| Section 2: Fine-tuning | 5 min | Walkthrough only, no execution wait |
| Section 3: Flatten | 10 min | LATERAL FLATTEN is the teaching moment |
| Section 4: Agent | 10 min | Create objects + live demo |
| **Total** | **~45 min** | Plus Q&A time |

---

## Common Questions

- **"How long does extraction take?"** -- ~5-10 seconds per page. 40 single-page invoices in ~3-5 minutes.
- **"Does bigger warehouse help?"** -- No. AI_EXTRACT runs on Cortex infrastructure. Snowflake docs recommend MEDIUM max.
- **"What about multi-page PDFs?"** -- AI_EXTRACT handles up to 125 pages. Table extraction works across pages.
- **"Is the fine-tuned model portable?"** -- Yes, copy between databases, schemas, and accounts.
- **"What about LEDES format?"** -- AI_EXTRACT works on any PDF layout. Fine-tuning adapts to your specific format.
- **"How does Search differ from just doing a LIKE query?"** -- Cortex Search uses semantic embeddings. It understands that "SEC examination" and "Securities and Exchange Commission review" are related.
- **"Can the agent use both tools in one question?"** -- Yes, it can call Search to find relevant documents, then Analyst to aggregate the results.
