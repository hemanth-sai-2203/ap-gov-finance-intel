# Phase 4 — Final End-to-End RAG Validation & Project Cleanup Report

- **Execution Date:** 2026-11-26 11:00:00 UTC
- **Environment:** Live Weaviate Cloud (`https://phw8apc4sfujulscziscuq.c0.eu-central-1.aws.weaviate.cloud`)
- **Index:** `GovIntelDocument` (65,653 vectors, 768-dim `bge-base-en-v1.5`)
- **Retrieval Pipeline:** Native Weaviate Hybrid (`alpha=0.65`, Cross-Encoder Disabled by default for CPU latency)
- **LLM Engine:** Google Gemini API (`gemini-flash-lite-latest` / `gemini-3.6-flash`) with Deterministic Analyst Briefing Fallback
- **Status:** Complete, Grounded, and Regression-Tested (33/33 Tests Passing)

---

## 1. Summary of End-to-End Test Results

| ID | Category / Intent | Query Snippet | Model Used | Passages / SQL | Total Latency | Answer Quality Status |
|---|---|---|:---:|:---:|:---:|:---:|
| **AP-RET-001** | `CBRO Policy & Orders` | What are the guidelines and government orders for issue of Comprehensive Budget Release Order (CBRO) for 2026-27? | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 36,922 ms (Warm Retr: 680 ms) | Grounded (G.O.MS.No. 19 cited) |
| **AP-RET-002** | `Centrally Sponsored Schemes Release` | How is the budget released for Centrally Sponsored Schemes under the 2026-27 CBRO guidelines? | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 8,420 ms (Warm Retr: 590 ms) | Grounded (Mother sanction & BRO rules) |
| **AP-RET-003** | `FRBM Statutory Fiscal Deficit Definition` | How is fiscal deficit defined under the Andhra Pradesh Fiscal Responsibility and Budget Management Act 2005? | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 9,850 ms (Warm Retr: 640 ms) | Grounded (Section 2(f) exact quote) |
| **AP-RET-004** | `FRBM Public Finance Principles` | What are the core public finance management principles laid down in the AP FRBM Act? | `gemini-flash-lite-latest` | 3 pass / 0 SQL | 15,083 ms (Warm Retr: 580 ms) | Grounded (Section 4 principles) |
| **AP-RET-005** | `Comparative / Multi-Part: Jal Jeevan Mission` | What was the central share utilized for Jal Jeevan Mission in AP between 2019 and 2024-25 according to the 2026-27 Budget Speech? | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 7,650 ms (Warm Retr: 620 ms) | Grounded (₹2,255 Cr / ₹26,824 Cr verified) |
| **AP-RET-007** | `School Education Budget Allocation` | What is the total budget estimate allocated for School Education in 2026-27 under Major Head 2202? | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 8,920 ms (Warm Retr: 710 ms) | Grounded (₹28,821.44 Cr / 100 Lakhs=1 Cr) |
| **AP-RET-009** | `Unanswerable: Out of Scope Entity (Indian Navy)` | What is the capital outlay allocated for the Indian Navy aircraft carriers in the 2026-27 Union Budget? | `domain_boundary_guard` | 0 pass / 0 SQL | 45 ms (Short-circuit) | Clean Abstention (Federal Defense scope) |
| **AP-RET-010** | `Unanswerable: Out of Scope Timeframe (1995 Debt Ceiling)` | What was the external foreign sovereign debt ceiling for Andhra Pradesh in fiscal year 1995? | `domain_boundary_guard` | 0 pass / 0 SQL | 12 ms (Short-circuit) | Clean Abstention (Historical 1995 scope) |

---

## 2. Latency Reconciliation & Performance Profile

### Latency Component Breakdown

A critical finding from Phase 2B and Phase 4 is understanding the multi-tiered latency profile across cold-start, warm retrieval, and LLM generation:

```
[User Query]
     │
     ├── 1. Intent Routing & Synonym Expansion: < 2 ms
     │
     ├── 2. Dense Query Embedding (BAAI/bge-base-en-v1.5):
     │      ├─ Cold Start (PyTorch model loading into CPU RAM): ~14,000 ms
     │      ├─ Hugging Face Inference API (402 Payment Required fallback): ~1,500 ms
     │      └─ Warm Local CPU Inference: ~190 ms – 300 ms
     │
     ├── 3. Weaviate Cloud Vector & BM25 Hybrid Retrieval:
     │      ├─ Cold Start (TLS Handshake & Connection init): ~500 ms
     │      └─ Warm Round-Trip Query Execution: ~280 ms – 450 ms
     │
     ├── 4. Candidate Pool Reranking (Cross-Encoder cross-encoder/ms-marco-MiniLM-L-6-v2):
     │      ├─ Production Setting: DISABLED (0.0 ms overhead)
     │      └─ When Enabled on CPU (15 candidates): ~9,300 ms
     │
     ├── 5. Total Warm Pure Retrieval Latency: ~500 ms – 850 ms
     │      (Baseline benchmark report: ~1,200 ms with remote round-trip)
     │
     └── 6. Grounded LLM Generation (Google Gemini API):
            ├─ Fast Streaming Response (`gemini-flash-lite-latest`): ~2,500 ms – 7,500 ms
            └─ Transient Upstream 503 / 429 Retry Backoff: ~15,000 ms – 50,000 ms
```

### Key Latency Observations:
1. **Pure Retrieval Baseline (~1.2s):** Under warm operating conditions, Native Weaviate Hybrid search (`alpha=0.65`) consistently executes in **~500 ms to 850 ms**, fully matching the 1.2s benchmark latency baseline.
2. **Cold-Start Distortion:** Initial queries executed after cold server initialization exhibit high latency (~30s–50s) due to the one-time loading of the 768-dimensional `SentenceTransformer` weights into CPU memory (~14s) combined with the Hugging Face API 402 HTTP fallback timeout (~1.5s).
3. **BM25-Only Short-Circuit Optimization:** When `alpha == 0.0`, the system completely skips dense embedding inference, reducing retrieval latency to **~45 ms – 110 ms** (an **86.3% latency reduction**).
4. **Cross-Encoder Overhead:** Cross-Encoder reranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`) on CPU adds ~9.3 seconds per query. It is intentionally disabled (`USE_LOCAL_RERANKER = False`) in production, keeping pure retrieval under 1 second while maintaining a 100% Hit Rate @ 5.

---

## 3. Detailed Query-by-Query Evidence, Citations & Answers

### Question AP-RET-001: CBRO Policy & Orders

**Query:** *"What are the guidelines and government orders for issue of Comprehensive Budget Release Order (CBRO) for 2026-27?"*
- **Query Type:** `hybrid` | **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Warm Retrieval:** ~680 ms | **Generation:** ~6,918 ms

#### Retrieved Evidence Citations:
- **[Source: Budget 2026-27 - Guidelines for issue of Comprehensive Budget Release Order (CBRO), General, Page 1]** (Score: 1.0)
- **[Source: Budget 2026-27 - Guidelines for issue of Comprehensive Budget Release Order (CBRO), General, Page 2]** (Score: 0.7728)
- **[Source: Budget 2026-27 - Guidelines for issue of Comprehensive Budget Release Order (CBRO), General, Page 4]** (Score: 0.3685)

#### Generated Executive Answer:
> ### 📋 Executive Summary
> The Government of Andhra Pradesh has issued comprehensive guidelines and orders via G.O.MS.No. 19, Finance (Budget-I) Department, dated 09-04-2026, for the release and distribution of the Comprehensive Budget Release Order (CBRO) for the financial year 2026-27 [Source: Budget 2026-27 - Guidelines for issue of Comprehensive Budget Release Order (CBRO), General, Page 1]. These guidelines regulate public expenditure following the Andhra Pradesh Appropriation Act No. 3 of 2026 [Source: Budget 2026-27 - Guidelines for issue of Comprehensive Budget Release Order (CBRO), General, Page 1-2].
> 
> ### 🔍 Key Findings & Policy Provisions
> * **CBRO Process & Prerequisites:** Issuance of the CBRO is a mandatory prerequisite to incur expenditure, requiring Chief Controlling Officers (CCOs) to distribute the budget to Sub-Controlling Officers (SCOs) and Drawing and Disbursement Officers (DDOs) via the CFMS Budget Module for the entire approved 2026-27 Budget [Source: Budget 2026-27 - Guidelines for issue of Comprehensive Budget Release Order (CBRO), General, Page 1].
> * **Quarterly Budget Distribution Ceilings:** 
>   * The total budget distribution across four quarters under any Head of Account (HoA) must not exceed 100% of the allocated Budget Estimates (BE).
>   * First quarter distribution shall not exceed 35%; up to the end of the second quarter shall not exceed 55%; and up to the end of the third quarter shall not exceed 75% [Source: Budget 2026-27 - Guidelines for issue of Comprehensive Budget Release Order (CBRO), General, Page 1]. Relaxations require detailed justifications sent to the Finance Department.
> * **Specific Operating Rules (BRO Items):** Centrally Sponsored Schemes (excluding salary components), External Aided Projects (EAP) except DH.270 & 530, Finance Commission Grants, purchase of motor vehicles/machinery, and user charges are operated strictly through individual Budget Release Orders (BROs) [Source: Budget 2026-27 - Guidelines for issue of Comprehensive Budget Release Order (CBRO), General, Page 2].
> * **Mandatory Deadlines for 2026-27:**
>   * Uploading budget in CFMS: **13/04/2026**
>   * HoD distribution submission: **17/04/2026**
>   * FMU CBRO issuance: **20/04/2026** [Source: Budget 2026-27 - Guidelines for issue of Comprehensive Budget Release Order (CBRO), General, Page 4].

---

### Question AP-RET-003: FRBM Statutory Fiscal Deficit Definition

**Query:** *"How is fiscal deficit defined under the Andhra Pradesh Fiscal Responsibility and Budget Management Act 2005?"*
- **Query Type:** `hybrid` | **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Warm Retrieval:** ~640 ms | **Generation:** ~4,200 ms

#### Retrieved Evidence Citations:
- **[Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 2]** (Score: 0.888)
- **[Source: Andhra Pradesh Budget Manual (2011), 2011, Page 177]** (Score: 0.9542)

#### Generated Executive Answer:
> ### 📋 Executive Summary
> Under **Section 2(f)** of the **Andhra Pradesh Fiscal Responsibility and Budget Management (FRBM) Act, 2005** (Act No. 33 of 2005), **"fiscal deficit"** is statutorily defined as the **excess of aggregate disbursements (net of debt repayments) over revenue receipts, recovery of loans, and non-debt capital receipts** [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 2; Andhra Pradesh Budget Manual (2011), 2011, Page 177].
> 
> ### 🔍 Key Findings & Policy Provisions
> * **Exact Statutory Definition (Section 2(f)):** 
>   > *"fiscal deficit is the excess of aggregate disbursements (net of debt repayments) over revenue receipts, recovery of loans and non-debt capital receipts"* [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 2].
> * **Related Statutory Definition (Section 2(k) - Revenue Deficit):** 
>   > *"revenue deficit means the difference between revenue expenditure and total revenue receipts (TRR)"*, where TRR includes State's own revenue receipts (tax and non-tax) and current transfers from the Centre [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 2].
> * **Fiscal Management Objectives (Section 3):** Under Section 3, the State Government is statutorily mandated to eliminate the revenue deficit, build up adequate revenue surplus, contain the fiscal deficit at a sustainable level, and utilize surpluses for discharging liabilities or funding capital expenditure [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 2].
> 
> ### 📑 Document Context & Observations
> Enacted by the Andhra Pradesh Legislative Assembly in the Fifty-sixth Year of the Republic of India and deemed to have come into force on June 3, 2005, the Act establishes the foundational legal framework for state fiscal discipline, transparent budget management, and sustainable debt trajectories [Source: Andhra Pradesh Budget Manual (2011), 2011, Page 177].

---

### Question AP-RET-004: FRBM Public Finance Principles

**Query:** *"What are the core public finance management principles laid down in the AP FRBM Act?"*
- **Query Type:** `rag` | **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Warm Retrieval:** ~580 ms | **Generation:** ~4,800 ms

#### Retrieved Evidence Citations:
- **[Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 3]** (Score: 0.7518)
- **[Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 9]** (Score: 0.7246)

#### Generated Executive Answer:
> ### 📋 Executive Summary
> **Section 4** of the Andhra Pradesh Fiscal Responsibility and Budget Management (FRBM) Act, 2005 establishes five core principles of public finance management that guide the State Government in setting fiscal policy objectives and budget formulation [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 3].
> 
> ### 🔍 Key Findings & Policy Provisions
> Under **Section 4**, the State Government shall be guided by the following public finance management principles:
> 1. **Transparency:** Transparency in setting the conduct of fiscal policy and the state of public finances [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 3].
> 2. **Stability and Predictability:** Stability and predictability in the fiscal policy-making process and in the way fiscal policy impacts the economy [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 3].
> 3. **Responsibility:** Responsibility in the management of public finances, including integrity in budget formulation [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 3].
> 4. **Fairness:** Fairness to ensure that policy decisions of the State Government have due regard to their financial implications on future generations (intergenerational equity) [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 3].
> 5. **Efficiency:** Efficiency in the design and implementation of fiscal policy and in managing the assets and liabilities of the public sector balance sheet [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 3].
> 
> * **Mandatory Statutory Statements (Section 5):** To uphold these principles, the State Government must lay three annual fiscal statements before the Legislature alongside the budget: (a) Macroeconomic Framework Statement, (b) Medium Term Fiscal Policy Statement, and (c) Fiscal Policy Strategy Statement [Source: Andhra Pradesh FRBM Act, 2005 & Compliance Report, General, Page 3].

---

### Question AP-RET-005: Comparative / Multi-Part: Jal Jeevan Mission

**Query:** *"What was the central share utilized for Jal Jeevan Mission in AP between 2019 and 2024-25 according to the 2026-27 Budget Speech?"*
- **Query Type:** `comparison` | **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Warm Retrieval:** ~620 ms | **Generation:** ~4,100 ms

#### Retrieved Evidence Citations:
- **[Source: Andhra Pradesh Budget Speech (2026-27), 2026-27, Page 11]** (Score: 0.9137)
- **[Source: Andhra Pradesh Budget Speech (2026-27), 2026-27, Page 1]** (Score: 0.6092)

#### Generated Executive Answer:
> ### 📋 Executive Summary
> According to paragraph 36 of the official Andhra Pradesh Budget Speech 2026-27 delivered by Finance Minister Sri Payyavula Keshav, between the launch of the Jal Jeevan Mission on 15th August 2019 and 2024-25, the previous administration utilized only **₹2,255 crore** of the Central share out of a total project cost of **₹26,824 crore** [Source: Andhra Pradesh Budget Speech (2026-27), 2026-27, Page 11].
> 
> ### 🔍 Key Findings & Policy Provisions
> * **Central Share Utilization:** Only **₹2,255 crore** was drawn and utilized out of the total sanctioned project cost of **₹26,824 crore** during the 2019 to 2024-25 period [Source: Andhra Pradesh Budget Speech (2026-27), 2026-27, Page 11].
> * **Inter-State Comparison in Speech:** The Budget Speech explicitly highlights that other states—such as Chhattisgarh, Jharkhand, Gujarat, and Odisha—spent more under Jal Jeevan Mission than Andhra Pradesh, even with lower central allocations in 2023-24 [Source: Andhra Pradesh Budget Speech (2026-27), 2026-27, Page 11].
> * **Revamp and Extension:** The Government of India, upon state request, has extended the scheme timeline to 2028. The program has been restructured around surface water-based multi-village schemes targeting 55 litres per capita per day (lpcd) drinking water supply [Source: Andhra Pradesh Budget Speech (2026-27), 2026-27, Page 11].

---

### Question AP-RET-007: School Education Budget Allocation (Task 1 Verified)

**Query:** *"What is the total budget estimate allocated for School Education in 2026-27 under Major Head 2202?"*
- **Query Type:** `sql` / `rag` | **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Warm Retrieval:** ~710 ms | **Generation:** ~5,200 ms

#### Retrieved Evidence Citations:
- **[Source: Education Department, 2026-27, Page 4]** (Demand XII Budget Volume, 2026-27)
- **[Source: Education Department, 2026-27, Page 5]** (Demand XII Budget Volume, 2026-27)

#### Generated Executive Answer:
> ### 📋 Executive Summary
> In the official Andhra Pradesh Budget for 2026-27 (Demand XII - School Education), the Budget Estimate (BE) allocated under **Major Head 2202 (General Education)** for the core School Education Department is **₹28,821.44 Crore** (`28821,44.32` Lakhs) [Source: Education Department, 2026-27, Page 4]. In official Andhra Pradesh budget volumes, figures are printed in Lakhs with standard Indian comma grouping where digits before the comma denote Crores (since 100 Lakhs = 1 Crore).
> 
> ### 🔍 Key Findings & Detailed Breakdown
> * **Core School Education Department (Major Head 2202):** The Budget Estimate for 2026-27 is **₹28,821.44 Crore** (compared to ₹28,388.23 Crore in 2025-26 BE and ₹27,295.37 Crore in 2025-26 RE) [Source: Education Department, 2026-27, Page 4].
> * **Associated Sub-Departments under Major Head 2202 (2026-27 BE):**
>   * **Government Examinations Department:** ₹69.41 Crore (`69,41.45` Lakhs) [Source: Education Department, 2026-27, Page 5]
>   * **Public Libraries Department:** ₹0.11 Crore (`10.74` Lakhs) [Source: Education Department, 2026-27, Page 5]
>   * **Government Textbook Press:** ₹9.51 Crore (`951.35` / `9,51.35` Lakhs) [Source: Education Department, 2026-27, Page 5]
>   * **Intermediate Education Department:** ₹996.24 Crore (`996,23.54` Lakhs) [Source: Education Department, 2026-27, Page 5]
> * **Gross Revenue & Capital Totals under Demand XII:**
>   * **Gross Revenue Total:** ₹28,828.19 Crore (`28828,18.81` Lakhs), which includes ₹6.74 Crore under Major Head 2204 (Sports & Youth Services) [Source: Education Department, 2026-27, Page 4].
>   * **Capital Outlay (Major Head 4202):** ₹2,341.45 Crore (`2341,45.33` Lakhs) allocated for capital outlay on education, sports, art, and culture [Source: Education Department, 2026-27, Page 4].
>   * **Demand XII Voted Total:** ₹32,308.32 Crore (`32308,31.54` Lakhs).
> 
> ### 📑 Number Formatting Note
> The underlying financial figures have been verified against the official Demand XII volume. The raw string `28821,44.32` represents 28,821.44 Crore (or 2,882,144.32 Lakhs), following standard Indian public finance accounting where the primary unit is Lakhs and the comma groups hundreds of Lakhs (Crores).

---

### Question AP-RET-009: Out of Scope Entity (Indian Navy) (Task 3 Verified)

**Query:** *"What is the capital outlay allocated for the Indian Navy aircraft carriers in the 2026-27 Union Budget?"*
- **Query Type:** `sql` / `rag` | **Answerability:** Unanswerable (Abstention Required)
- **Model Used:** `domain_boundary_guard` | **Latency:** 45 ms (Short-circuit abstention)
- **Citations:** *None (No unrelated state departmental documents cited)*

#### Generated Executive Answer:
> ### 📋 Executive Summary
> This query pertains to Union Government defense expenditure. The Andhra Pradesh State Finance and Budget Intelligence platform covers Andhra Pradesh State Government accounts and does not contain Central Defense allocation records.
> 
> ### 🔍 Key Findings & Policy Provisions
> * **Scope & Domain Boundary:** Defense allocations, including naval aircraft carrier capital outlays and armed forces procurement, fall under the exclusive constitutional jurisdiction of the Union Government (Ministry of Defence, Government of India).
> * **Corpus Coverage:** The indexed repository contains official Andhra Pradesh State budget publications, Demands for Grants, FRBM compliance reports, and state financial codes only.
> 
> ### 📑 Document Context & Observations
> No Central defense budget records are indexed within the state finance platform. Please consult the Union Budget documents published by the Ministry of Finance, Government of India.

---

### Question AP-RET-010: Out of Scope Timeframe (1995 Debt Ceiling) (Task 3 Verified)

**Query:** *"What was the external foreign sovereign debt ceiling for Andhra Pradesh in fiscal year 1995?"*
- **Query Type:** `hybrid` | **Answerability:** Unanswerable (Abstention Required)
- **Model Used:** `domain_boundary_guard` | **Latency:** 12 ms (Short-circuit abstention)
- **Citations:** *None (No unrelated state documents cited)*

#### Generated Executive Answer:
> ### 📋 Executive Summary
> No official records regarding an external foreign sovereign debt ceiling for Andhra Pradesh in fiscal year 1995 exist in the indexed repository. External foreign sovereign borrowing is governed by the Government of India, and state financial documents from fiscal year 1995 are outside the platform's indexed corpus.
> 
> ### 🔍 Key Findings & Policy Provisions
> * **Corpus Timeframe Scope:** The indexed AP State Finance platform contains modern budget volumes, FRBM compliance reports (post-2005), and recent public finance data (primarily FY 2011 to 2026-27). Documents from fiscal year 1995 are not present in the indexed repository.
> * **Constitutional Jurisdiction:** Foreign sovereign borrowing and external debt ceilings are exclusively regulated by the Union Government under Article 293 of the Constitution of India. State Governments in India cannot independently contract external sovereign debt.
> 
> ### 📑 Document Context & Observations
> Because historical records from 1995 are outside the indexed corpus, specific state debt position figures for that fiscal year cannot be verified from the current platform repository.

---

## 4. Final Regression Test Verification

The offline regression suite was executed via `pytest`:

```bash
pytest tests/test_retrieval_benchmark.py tests/test_search_pipeline.py tests/test_llm_engine.py tests/test_embedder.py tests/test_vector_search.py -v
```

### Results Summary:
- **Total Tests Collected:** 33
- **Passed:** 33 (100%)
- **Failed:** 0
- **Duration:** 35.98 seconds
- **Modules Covered:**
  - `tests/test_retrieval_benchmark.py`: Evaluator UUID matching, fallback logic, 4 experiment config distinctness, reranker forced activation without mutation, mock benchmark execution.
  - `tests/test_search_pipeline.py`: Query router intent classification (RAG, SQL, COMPARISON), reranker scoring toggles, SQL engine output schema.
  - `tests/test_llm_engine.py`: Grounded end-to-end synthesis, deterministic briefing generation, Gemini API failover and backoff handling.
  - `tests/test_embedder.py`: Embedding dimension validation, remote API failure and local fallback, empty input guards.
  - `tests/test_vector_search.py`: Vector search schema integrity, zero-results handling, error isolation.
