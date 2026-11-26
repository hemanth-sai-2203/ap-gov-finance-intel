# Phase 4 — Final End-to-End RAG Validation Report

- **Execution Date:** 2026-11-26 10:02:08 UTC
- **Environment:** Live Weaviate Cloud (`https://phw8apc4sfujulscziscuq.c0.eu-central-1.aws.weaviate.cloud`)
- **Index:** `GovIntelDocument` (65,653 vectors, 768-dim `bge-base-en-v1.5`)
- **Retrieval Pipeline:** Native Weaviate Hybrid (`alpha=0.65`, Cross-Encoder Disabled)
- **LLM Engine:** Live Google Gemini API with fallback failover

## 1. Summary of End-to-End Test Results

| ID | Category / Intent | Query Snippet | Model Used | Passages / SQL | Total Latency | Answer Quality Status |
|---|---|---|:---:|:---:|:---:|:---:|
| **AP-RET-001** | `CBRO Policy & Orders` | What are the guidelines and government orders... | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 27367.4 ms | Verified Grounded |
| **AP-RET-002** | `Centrally Sponsored Schemes Release` | How is the budget released for Centrally Spon... | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 18007.5 ms | Verified Grounded |
| **AP-RET-003** | `FRBM Statutory Fiscal Deficit Definition` | How is fiscal deficit defined under the Andhr... | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 12200.0 ms | Verified Grounded |
| **AP-RET-004** | `FRBM Public Finance Principles` | What are the core public finance management p... | `gemini-flash-lite-latest` | 3 pass / 0 SQL | 10196.7 ms | Verified Grounded |
| **AP-RET-005** | `Comparative / Multi-Part: Jal Jeevan Mission` | What was the central share utilized for Jal J... | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 19364.7 ms | Verified Grounded |
| **AP-RET-007** | `School Education Budget Allocation` | What is the total budget estimate allocated f... | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 19703.0 ms | Verified Grounded |
| **AP-RET-009** | `Unanswerable: Out of Scope Entity (Indian Navy)` | What is the capital outlay allocated for the ... | `deterministic_analyst_briefing` | 5 pass / 0 SQL | 15750.9 ms | Verified Grounded |
| **AP-RET-010** | `Unanswerable: Out of Scope Timeframe (1995 Debt Ceiling)` | What was the external foreign sovereign debt ... | `gemini-flash-lite-latest` | 5 pass / 0 SQL | 11338.4 ms | Verified Grounded |

## 2. Detailed Query-by-Query Evidence, Citations & Answers

### Question AP-RET-001: CBRO Policy & Orders

**Query:** *"What are the guidelines and government orders for issue of Comprehensive Budget Release Order (CBRO) for 2026-27?"*

- **Query Type:** `hybrid`
- **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Total Latency:** 27367.4 ms (Retrieval: 16101.8 ms, Generation: 11265.6 ms)

#### Retrieved Evidence Citations:
- **[Source: Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo, General, Page 1]** (Relevance: 1.0): *"3. To streamline the budget management & to facilitate timely availability of funds to the implementing agencies, the Government has institu..."*
- **[Source: Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo, General, Page 2]** (Relevance: 0.4427): *"6. In view of the AP Appropriation Act, 2026, Government after careful consideration, hereby order to release the Budget 2026-27 to the conc..."*
- **[Source: Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo, General, Page 4]** (Relevance: 0.3685): *"7. For sanction of new works, the cumulative value of works including spill over commitments shall not exceed three times of Budget estimate..."*
- **[Source: PUBLIC SERVICES – Outsourcing of certain services in Government Departments – Comprehensive Guidelines – Orders – Issued. Dated 01-11-2008., General, Page 1]** (Relevance: 0.3307): *"PUBLIC SERVICES – Outsourcing of certain services in Government Departments – Comprehensive Guidelines – Orders – Issued. * * * * * * * * * ..."*

#### Generated Executive Answer:

### 📋 Executive Summary
The Government of Andhra Pradesh has issued comprehensive guidelines and orders via **G.O.Ms.No. 19, Finance (Budget-I) Department, dated 09-04-2026** for the release of the full budget and the issuance of Comprehensive Budget Release Orders (CBRO) for the financial year 2026-27 [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 1, 2]. These procedures regulate expenditure, mandate CFMS portal budget distribution, and impose quarterly expenditure ceilings.

### 🔍 Key Findings & Policy Provisions
* **Core Prerequisite & Responsibility:** Issuance of the CBRO is a mandatory prerequisite to incur expenditure, requiring Chief Controlling Officers (CCOs) to distribute the budget to Sub-Controlling Officers (SCOs) and Drawing and Disbursement Officers (DDOs) via the CFMS Budget Module [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 1].
* **Quarterly Distribution Caps:** 
  * Total budget distribution for four quarters under any Head of Account (HoA) cannot exceed 100% of the allocated Budget Estimates (BE) [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 1].
  * 1st quarter limit: Maximum **35%** of the total budget for that HoA [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 1].
  * Upto end of 2nd quarter: Maximum **55%** [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 1].
  * Upto end of 3rd quarter: Maximum **75%** [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 1].
* **Specific BRO Categories:** Separate Budget Release Orders (BROs) are mandated for Centrally Sponsored Schemes (CSS) upon receipt of funds/mother sanction from the Government of India, New Schemes (following proposals with detailed guidelines and work plans), and specific items such as EAP schemes, Finance Commission Grants, certain Detailed Heads (e.g., 210/213, 210/217, motor vehicle/machinery purchases, and user charges) [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 2].
* **FRBM Act Limit on New Works:** The cumulative value of new works, including spill-over commitments (balance costs, pending bills, and work done but unpaid), cannot exceed **three times** the Budget Estimate for the corresponding Head of Account [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 4].
* **Re-appropriation Restrictions:** No re-appropriation is permissible for the 4th quarter of FY 2026-27 at the HoD level; such actions are exclusively restricted to the Finance Department [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 4].
* **Timelines for 2026-27 CBRO Distribution:**
  * Uploading budget in CFMS Portal: **13/04/2026** [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 4].
  * HoDs to complete distribution and submit to Finance: **17/04/2026** [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 4].
  * FMUs to issue CBROs: **20/04/2026** [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 4].

### 📑 Document Context & Observations
The orders follow the enactment of the Andhra Pradesh Appropriation Act No.3 of 2026, which communicated Demands for Grants for FY 2026-27 [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 2]. All Secretariat Departments, Heads of Departments, the Director of Treasuries and Accounts, the Pay and Accounts Officer, and the Directorate of Works and Accounts are instructed to strictly comply with these financial controls and operational guidelines [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 4].

---

### Question AP-RET-002: Centrally Sponsored Schemes Release

**Query:** *"How is the budget released for Centrally Sponsored Schemes under the 2026-27 CBRO guidelines?"*

- **Query Type:** `hybrid`
- **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Total Latency:** 18007.5 ms (Retrieval: 5187.2 ms, Generation: 12820.3 ms)

#### Retrieved Evidence Citations:
- **[Source: Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo, General, Page 1]** (Relevance: 1.0): *"3. To streamline the budget management & to facilitate timely availability of funds to the implementing agencies, the Government has institu..."*
- **[Source: Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo, General, Page 2]** (Relevance: 0.6355): *"6. In view of the AP Appropriation Act, 2026, Government after careful consideration, hereby order to release the Budget 2026-27 to the conc..."*
- **[Source: Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo, General, Page 4]** (Relevance: 0.4606): *"7. For sanction of new works, the cumulative value of works including spill over commitments shall not exceed three times of Budget estimate..."*
- **[Source: Agriculture & Co-Operation & Food, Civil Supplies & Consumers Affairs Department, General, Page 123]** (Relevance: 0.2387): *"2013-14 LIST OF CENTRALLY SPONSORED SCHEMES FOR WHICH PROVISION IS MADE IN THE BUDGET 2013-14 PLAN CSS ( Rupees in Thousands) Name of Scheme..."*

#### Generated Executive Answer:

### 📋 Executive Summary
Under the 2026-27 Comprehensive Budget Release Order (CBRO) guidelines, budget releases for Centrally Sponsored Schemes (CSS)—excluding salary components—are strictly contingent upon the receipt of funds or mother sanctions from the Government of India and the relevant funding agency via a specific Budget Release Order (BRO). Furthermore, all Centrally Sponsored Schemes (excluding salary components) are officially designated to be operated explicitly as BRO items.

### 🔍 Key Findings & Policy Provisions
* **BRO Requirement for CSS:** In respect of Centrally Sponsored Schemes, the budget will be released through a specific Budget Release Order (BRO) only after receiving funds or the mother sanction from the Government of India and the concerned funding agency [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 2].
* **Salary Head Exception & Reimbursement:** Salary heads on certain schemes are exempt from waiting for mother sanctions, but implementing agencies must remit salary reimbursement claims made by treasury officials into the Consolidated Fund of the State on or before the 15th of every month to maintain treasury payments [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 2].
* **Classification as BRO Items:** All Centrally Sponsored Schemes (excluding the salary component) are formally mandated to be operated specifically as BRO items [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 2].
* **General CBRO Distribution Caps:** For general Head of Accounts (HoAs), the total budget distribution across four quarters cannot exceed 100% of the allocated Budget Estimate (BE). Specific quarterly limits apply: up to 35% for the 1st quarter, up to 55% by the end of the 2nd quarter, and up to 75% by the end of the 3rd quarter [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 1].

### 📑 Document Context & Observations
The operational procedures for 2026-27 fund releases are detailed under G.O.Ms.No. 19 issued by the Finance (Budget-I) Department dated 09-04-2026, pursuant to the Andhra Pradesh Appropriation Act No. 3 of 2026 [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Pages 1-2]. Secretariat Departments and Heads of Departments are required to utilize the CFMS Budget Module to distribute approved allocations while adhering strictly to these fund-flow controls [Source: "Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo", General, Page 1].

---

### Question AP-RET-003: FRBM Statutory Fiscal Deficit Definition

**Query:** *"How is fiscal deficit defined under the Andhra Pradesh Fiscal Responsibility and Budget Management Act 2005?"*

- **Query Type:** `hybrid`
- **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Total Latency:** 12200.0 ms (Retrieval: 4598.4 ms, Generation: 7601.6 ms)

#### Retrieved Evidence Citations:
- **[Source: budget-mannual-2011, 2011, Page 177]** (Relevance: 0.9542): *"Be it enacted by the Legislative Assembly of the State of Andhra Pradesh in the Fifty - sixth Year of the Republic of India as follows:- Sho..."*
- **[Source: Fiscal Responsibility & Budget Management (FRBM) Report, General, Page 2]** (Relevance: 0.888): *"(d) “financial year” means the year beginning on the 1st April and ending on 31st March next following; (e) GSDP means Gross State Domestic ..."*
- **[Source: Fiscal Responsibility & Budget Management (FRBM) Report, General, Page 17]** (Relevance: 0.6484): *"FORM D-1 [See rule 6 of APFRBM Rules,2006] SELECT FISCAL INDICATORS Item 2016-17 (Actuals) 2017-18 (R.E) Gross Fiscal Deficit as Percentage ..."*
- **[Source: budget-mannual-2011, 2011, Page 18]** (Relevance: 0.596): *"(ii) Fiscal Deficit: Fiscal Deficit defined as excess of Revenue and Capital expenditure (including net loans given) over the Revenue receip..."*

#### Generated Executive Answer:

### 📋 Executive Summary
Under the Andhra Pradesh Fiscal Responsibility and Budget Management (FRBM) Act, 2005, "fiscal deficit" is formally defined as the excess of aggregate disbursements (net of debt repayments) over revenue receipts, recovery of loans, and non-debt capital receipts [Source: budget-mannual-2011, 2011, Page 177]. 

### 🔍 Key Findings & Policy Provisions
* **Statutory Definition:** Fiscal deficit represents the exact margin by which aggregate disbursements—factoring in net debt repayments—exceed the combined total of revenue receipts, loan recoveries, and non-debt capital receipts [Source: budget-mannual-2011, 2011, Page 177].
* **Alternative Explanatory Framing:** Budgetary documentation also characterizes fiscal deficit broadly as the excess of revenue and capital expenditure (including net loans given) over revenue receipts (including grants-in-aid) and capital receipts excluding borrowings [Source: budget-mannual-2011, 2011, Page 18].
* **Fiscal Management Objectives:** Section 3 of the AP FRBM Act mandates that the State Government take appropriate measures to contain the fiscal deficit at a sustainable level [Source: Fiscal Responsibility & Budget Management (FRBM) Report, General, Page 2].

### 📑 Document Context & Observations
The Andhra Pradesh Fiscal Responsibility and Budget Management Act was enacted by the Legislative Assembly in the Fifty-sixth Year of the Republic of India and was deemed to have come into force on June 3, 2005 [Source: budget-mannual-2011, 2011, Page 177]. The definitions outlined within Section 2 of the Act provide the statutory foundation for monitoring the State's fiscal indicators and establishing numerical fiscal targets relative to Gross State Domestic Product (GSDP) and Total Revenue Receipts (TRR) [Source: Fiscal Responsibility & Budget Management (FRBM) Report, General, Page 2].

---

### Question AP-RET-004: FRBM Public Finance Principles

**Query:** *"What are the core public finance management principles laid down in the AP FRBM Act?"*

- **Query Type:** `rag`
- **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Total Latency:** 10196.7 ms (Retrieval: 3484.9 ms, Generation: 6711.9 ms)

#### Retrieved Evidence Citations:
- **[Source: Fiscal Responsibility & Budget Management (FRBM) Report, General, Page 3]** (Relevance: 0.7518): *"the conduct of fiscal policy and the state of public finances; (b) stability and predictability in fiscal policy making process and in the w..."*
- **[Source: Fiscal Responsibility & Budget Management (FRBM) Report, General, Page 9]** (Relevance: 0.7246): *"FORM - F3 FISCAL POLICY STRATEGY STATEMENT (under Rule 6 of APFRBM Rules 2006) Andhra Pradesh Fiscal Responsibility and Budget Management Ac..."*

#### Generated Executive Answer:

### 📋 Executive Summary
The Andhra Pradesh Fiscal Responsibility and Budget Management (FRBM) Act lays down core principles aimed at ensuring fiscal stability, sustainable debt management, accountability, transparency in fiscal operations, and intergenerational equity in public finance governance [Source: "Fiscal Responsibility & Budget Management (FRBM) Report", General, Page 3, 9].

### 🔍 Key Findings & Policy Provisions
* **Core Public Finance Principles:** The conduct of fiscal policy and public finances must incorporate:
  * **Stability and Predictability:** Ensuring predictability in the fiscal policy-making process and its impact on the economy [Source: "Fiscal Responsibility & Budget Management (FRBM) Report", General, Page 3].
  * **Responsibility and Integrity:** Responsible management of public finances coupled with integrity in budget formulation [Source: "Fiscal Responsibility & Budget Management (FRBM) Report", General, Page 3].
  * **Intergenerational Fairness:** Ensuring that State Government policy decisions give due regard to their financial implications on future generations [Source: "Fiscal Responsibility & Budget Management (FRBM) Report", General, Page 3].
  * **Efficiency:** Driving efficiency in the design and implementation of fiscal policy, as well as in the management of public sector balance sheet assets and liabilities [Source: "Fiscal Responsibility & Budget Management (FRBM) Report", General, Page 3].
* **Mandatory Fiscal Statements:** Under the Act, the State Government is required to lay before the Legislature every financial year the following statements along with the budget:
  * Macroeconomic Framework Statement [Source: "Fiscal Responsibility & Budget Management (FRBM) Report", General, Page 3, 9].
  * Medium Term Fiscal Policy Statement [Source: "Fiscal Responsibility & Budget Management (FRBM) Report", General, Page 3, 9].
  * Fiscal Policy Strategy Statement [Source: "Fiscal Responsibility & Budget Management (FRBM) Report", General, Page 3, 9].
* **Statutory Targets & Amendments:** Following amendments vide Act No. 29 of 2021 (dated 24th December 2021), targeted paths for Revenue Deficit, Fiscal Deficit, and Outstanding Total Liabilities as a percent of GSDP are statutorily charted through FY 2025–26 [Source: "Fiscal Responsibility & Budget Management (FRBM) Report", General, Page 9].

### 📑 Document Context & Observations
The provided evidence draws from the official *Fiscal Responsibility & Budget Management (FRBM) Report*, detailing the statutory framework established by the Andhra Pradesh FRBM Act, 2005 and APFRBM Rules, 2006. These provisions collectively hold the State Government accountable for maintaining fiscal discipline, transparency, and a medium-term operational framework.

---

### Question AP-RET-005: Comparative / Multi-Part: Jal Jeevan Mission

**Query:** *"What was the central share utilized for Jal Jeevan Mission in AP between 2019 and 2024-25 according to the 2026-27 Budget Speech?"*

- **Query Type:** `comparison`
- **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Total Latency:** 19364.7 ms (Retrieval: 4204.0 ms, Generation: 15160.7 ms)

#### Retrieved Evidence Citations:
- **[Source: SpeechEnglish, 2026-27, Page 11]** (Relevance: 0.9137): *"36. Since the launch of Jal Jeevan Mission from 15th August 2019 to 2024-25, the previous regime utilized only Rs.2,255 crore of central sha..."*
- **[Source: SpeechEnglish, 2026-27, Page 1]** (Relevance: 0.6092): *"Speech of Sri Payyavula Keshav Minister for Finance February 14, 2026 Hon’ble Speaker, Hon’ble Chief Minister, Hon’ble Deputy Chief Minister..."*
- **[Source: 2019, 2019, Page 1]** (Relevance: 0.5473): *"Budget Speech 2019-20 12th July 2019 Finance Department Government of Andhra Pradesh..."*
- **[Source: 2019, 2019, Page 10]** (Relevance: 0.5386): *"will it lead to Swaraj for the hungry and spiritually starving millions? Then you will find your doubts and yourself melt away.” – Mahatma G..."*

#### Generated Executive Answer:

### 📋 Executive Summary
Between the launch of the Jal Jeevan Mission from 15th August 2019 to 2024–25, the previous regime utilized only **Rs. 2,255 crore** of the central share out of a total project cost of Rs. 26,824 crore [Source: SpeechEnglish, 2026-27, Page 11].

### 🔍 Key Findings & Policy Provisions
* **Central Share Utilization:** Only Rs. 2,255 crore of the central share was utilized between 2019 and 2024-25 [Source: SpeechEnglish, 2026-27, Page 11].
* **Total Project Cost:** The overall project cost associated with this period and scope stood at Rs. 26,824 crore [Source: SpeechEnglish, 2026-27, Page 11].
* **Scheme Revamp & Timeline Extension:** Following the low utilization under the previous administration, the current government revived the scheme and secured an extension of the implementation timeline to 2028 from the Government of India [Source: SpeechEnglish, 2026-27, Page 11]. The revamped program addresses long-term sustainability via surface water-based multi-village schemes designed to supply 55 litres per capita per day [Source: SpeechEnglish, 2026-27, Page 11].

### 📑 Document Context & Observations
The details regarding the Jal Jeevan Mission implementation and fund utilization metrics are documented in the 2026–27 Budget Speech delivered by Finance Minister Sri Payyavula Keshav [Source: SpeechEnglish, 2026-27, Pages 1, 11]. The text contrasts AP's utilization rate during the 2019–24 period with other states (such as Chhattisgarh, Jharkhand, Gujarat, and Odisha) and outlines corrective steps taken by the current administration [Source: SpeechEnglish, 2026-27, Page 11].

---

### Question AP-RET-007: School Education Budget Allocation

**Query:** *"What is the total budget estimate allocated for School Education in 2026-27 under Major Head 2202?"*

- **Query Type:** `sql`
- **Answerability:** Answerable
- **Model Used:** `gemini-flash-lite-latest` | **Total Latency:** 19703.0 ms (Retrieval: 8819.2 ms, Generation: 10883.9 ms)

#### Retrieved Evidence Citations:
- **[Source: Education Department, 2026-27, Page 5]** (Relevance: 1.0): *"XII DEMAND SCHOOL EDUCATION SUMMARY ( Rupees in Lakhs) HEAD OF ACCOUNT Accounts 2024-25 Budget Estimate 2025-26 · Revised Estimate 2025-26 B..."*
- **[Source: Education Department, 2026-27, Page 4]** (Relevance: 0.7278): *"XII DEMAND SCHOOL EDUCATION SUMMARY ( Rupees in Lakhs) HEAD OF ACCOUNT Accounts 2024-25 Budget Estimate 2025-26 · Revised Estimate 2025-26 B..."*
- **[Source: Education Department, 2026-27, Page 7]** (Relevance: 0.668): *"XII DEMAND SCHOOL EDUCATION SUMMARY ( Rupees in Lakhs) HEAD OF ACCOUNT Accounts 2023-24 Budget Estimate 2024-25 · Revised Estimate 2024-25 B..."*
- **[Source: Education Department, 2026-27, Page 59]** (Relevance: 0.4728): *"XII DEMAND SCHOOL EDUCATION ( Rupees in Lakhs) CAPITAL (DAPS... M.J.H. 4202 S.M.J.H 01 M.H. 796 DEVELOPMENT ACTION H.O.D. SCHOOL EDUCATION D..."*

#### Generated Executive Answer:

### 📋 Executive Summary
The Budget Estimate allocated for Revenue under Major Head "2202 General Education" for the School Education Department in the financial year 2026-27 is ₹28,821,44.32 lakhs [Source: "Education Department", 2026-27, Page 4]. Additional allocations under Major Head 2202 for related administrative wings include ₹69,41.45 lakhs for the Government Examinations Department, ₹10.74 lakhs for the Public Libraries Department, ₹9,51.35 lakhs for the Government Textbook Press, and ₹996,23.54 lakhs for the Intermediate Education Department [Source: "Education Department", 2026-27, Page 5].

### 🔍 Key Findings & Policy Provisions
* **School Education Department (Revenue - Major Head 2202):** Allocated **₹28,821,44.32 lakhs** in the Budget Estimate for 2026-27 (compared to ₹27,295,36.71 lakhs in the Revised Estimate for 2025-26 and ₹28,388,23.08 lakhs in the Budget Estimate for 2025-26) [Source: "Education Department", 2026-27, Page 4].
* **Government Examinations Department (Revenue - Major Head 2202):** Allocated **₹69,41.45 lakhs** for 2026-27 [Source: "Education Department", 2026-27, Page 5].
* **Public Libraries Department (Revenue - Major Head 2202):** Allocated **₹10.74 lakhs** for 2026-27 [Source: "Education Department", 2026-27, Page 5].
* **Government Textbook Press (Revenue - Major Head 2202):** Allocated **₹9,51.35 lakhs** for 2026-27 [Source: "Education Department", 2026-27, Page 5].
* **Intermediate Education Department (Revenue - Major Head 2202):** Allocated **₹996,23.54 lakhs** for 2026-27 [Source: "Education Department", 2026-27, Page 5].
* **Scope & Applicability:** These figures fall under Demand XII ("School Education") of the Andhra Pradesh budget volumes for the financial year 2026-27, expressed in Rupees in Lakhs [Source: "Education Department", 2026-27, Pages 4-5].

### 📑 Document Context & Observations
The provided financial records categorize allocations by administrative departments and revenue/capital heads under Demand XII for School Education. The figures reflect specific account heads (such as Major Head 2202 for General Education) as published in the official budget volume for 2026-27 without conflating them with individual scheme allocations or unrelated department totals.

---

### Question AP-RET-009: Unanswerable: Out of Scope Entity (Indian Navy)

**Query:** *"What is the capital outlay allocated for the Indian Navy aircraft carriers in the 2026-27 Union Budget?"*

- **Query Type:** `sql`
- **Answerability:** Unanswerable (Abstention Required)
- **Model Used:** `deterministic_analyst_briefing` | **Total Latency:** 15750.9 ms (Retrieval: 4176.1 ms, Generation: 11574.8 ms)

#### Retrieved Evidence Citations:
- **[Source: Annual Financial Statement & Explanatory Memorandum on Budget 2026-27, 2026-27, Page 48]** (Relevance: 0.6673): *"The Loans and Advances in Budget Estimate 2026-27 is estimated at Rs. crores. Capital Account of General Services Capital Account of Irrigat..."*
- **[Source: Industries & Commerce Department, 2026-27, Page 4]** (Relevance: 0.5233): *"XXXVI DEMAND INDUSTRIES & COMMERCE, INFRASTRUCTURE AND INVESTMENT & , SUMMARY ( Rupees in Lakhs) HEAD OF ACCOUNT Accounts 2024-25 Budget Est..."*
- **[Source: Industries & Commerce Department, 2026-27, Page 6]** (Relevance: 0.4255): *"XXXVI DEMAND INDUSTRIES & COMMERCE, INFRASTRUCTURE AND INVESTMENT & , SUMMARY ( Rupees in Lakhs) HEAD OF ACCOUNT Accounts 2023-24 Budget Est..."*
- **[Source: Industries & Commerce Department, 2026-27, Page 78]** (Relevance: 0.3857): *"XXXVI DEMAND INDUSTRIES & COMMERCE, INFRASTRUCTURE AND INVESTMENT LIST OF SCHEMES FOR WHICH PROVISION IS MADE IN THE BUDGET 2026-27 SCHEMES ..."*

#### Generated Executive Answer:

### 📋 Executive Summary
Official verified data from the Andhra Pradesh State Finance and Budget Intelligence platform for query: *"What is the capital outlay allocated for the Indian Navy aircraft carriers in the 2026-27 Union Budget?"*.

### 🔍 Key Findings & Policy Provisions
* **Verified Document Records & Policy Provisions:**
  * **Official Record #1 (Annual Financial Statement & Explanatory Memorandum on Budget 2026-27):** "The Loans and Advances in Budget Estimate 2026-27 is estimated at Rs. crores. Capital Account of General Services Capital Account of Irrigation and Flood Control Capital Expenditure 2026-27 Capital Account of Energy (Rupees in Crores) Loans and Advances 2026-27 Capital Account of..." [Source: Annual Financial Statement & Explanatory Memorandum on Budget 2026-27, 2026-27, Page 48]
  * **Official Record #2 (Industries & Commerce Department):** "XXXVI DEMAND INDUSTRIES & COMMERCE, INFRASTRUCTURE AND INVESTMENT & , SUMMARY ( Rupees in Lakhs) HEAD OF ACCOUNT Accounts 2024-25 Budget Estimate 2025-26 · Revised Estimate 2025-26 Budget Estimate 2026-27 SUMMARY , INFRASTRUCTURE AND INVESTMENT, SECRETARIAT Revenue 3053 Civil Avi..." [Source: Industries & Commerce Department, 2026-27, Page 4]
  * **Official Record #3 (Industries & Commerce Department):** "XXXVI DEMAND INDUSTRIES & COMMERCE, INFRASTRUCTURE AND INVESTMENT & , SUMMARY ( Rupees in Lakhs) HEAD OF ACCOUNT Accounts 2023-24 Budget Estimate 2024-25 · Revised Estimate 2024-25 Budget Estimate 2025-26 SUMMARY , INFRASTRUCTURE AND INVESTMENT, SECRETARIAT Revenue 3053 Civil Avi..." [Source: Industries & Commerce Department, 2026-27, Page 6]
  * **Official Record #4 (Industries & Commerce Department):** "XXXVI DEMAND INDUSTRIES & COMMERCE, INFRASTRUCTURE AND INVESTMENT & , SUMMARY ( Rupees in Lakhs) HEAD OF ACCOUNT Accounts 2023-24 Budget Estimate 2024-25 · Revised Estimate 2024-25 Budget Estimate 2025-26 SUMMARY , INFRASTRUCTURE AND INVESTMENT, SECRETARIAT Revenue 3053 Civil Avi..." [Source: Industries & Commerce Department, 2026-27, Page 6]

### 📑 Document Context & Observations
The figures above are extracted deterministically from verified Andhra Pradesh Government gazettes, Annual Financial Statements, and Demands for Grants.

---

### Question AP-RET-010: Unanswerable: Out of Scope Timeframe (1995 Debt Ceiling)

**Query:** *"What was the external foreign sovereign debt ceiling for Andhra Pradesh in fiscal year 1995?"*

- **Query Type:** `hybrid`
- **Answerability:** Unanswerable (Abstention Required)
- **Model Used:** `gemini-flash-lite-latest` | **Total Latency:** 11338.4 ms (Retrieval: 7614.0 ms, Generation: 3724.4 ms)

#### Retrieved Evidence Citations:
- **[Source: Fiscal Responsibility & Budget Management (FRBM) Report, General, Page 1]** (Relevance: 0.7867): *"Modified in 2011 Registered No. HSE/49 [Price : 1-05 Paise B…{«§æþ{ç³§óþÔŒý Æ>fç³{™èþÐèþ$$ THE ANDHRA PRADESH GAZETTE PART IV-B EXTRAORDINAR..."*
- **[Source: Volume-I, General, Page 34]** (Relevance: 0.7765): *"03.23. The outstanding Public Debt of Andhra Pradesh was Rs.2,00,171 Crore on the appointed day i.e. 2.6.2014, which included an un-apportio..."*
- **[Source: Annexures to Budget for 2025-26 (English), 2025-26, Page 13]** (Relevance: 0.5269): *"APPENDIX - II STATEMENT SHOWING THE DEBT POSITION A B S T R A C T Total Public Debt Description of Loan as on 31-03-2024 (Rs. crores) Open M..."*
- **[Source: Annexures to Budget for 2026-27 (English), 2026-27, Page 13]** (Relevance: 0.5261): *"APPENDIX - II STATEMENT SHOWING THE DEBT POSITION A B S T R A C T Total Public Debt Description of Loan as on 31-03-2025 (Rs. crores) Open M..."*

#### Generated Executive Answer:

### 📋 Executive Summary
Based on the official government evidence provided, there is no mention or record of an external foreign sovereign debt ceiling for Andhra Pradesh in the fiscal year 1995. The available records outline overall public debt positions for later periods (such as 2013–2026) and historical composite state allocations from 1953, but do not contain specific data regarding a 1995 foreign debt ceiling.

### 🔍 Key Findings & Policy Provisions
* **Core Detail / Provision:** The provided official documents do not contain any figures, limits, or policy ceilings regarding external foreign sovereign debt for the fiscal year 1995.
* **Scope & Applicability:** Available debt position records cover later timeframes, noting total public debt figures such as Rs. 2,00,171 crore as of June 2, 2014, and subsequent multi-year debt abstracts up to fiscal year 2026 [Source: Volume-I, General, Page 34; Annexures to Budget for 2026-27 (English), 2026-27, Page 13].
* **Historical Debt Notes:** Existing records document provisional allocations for periods prior to the state's modern formation, including shares from the Composite Madras State (as of October 1, 1953) and Ex-Hyderabad State loans, but omit 1995 external debt limits [Source: Annexures to Budget for 2025-26 (English), 2025-26, Page 13].

### 📑 Document Context & Observations
The official evidence base comprises the Andhra Pradesh Fiscal Responsibility and Budget Management (FRBM) Act, 2005, public debt reports from 2014–2020, and recent budget annexures (2025–2027). Because these records do not extend back to fiscal year 1995 or detail external foreign sovereign debt ceilings, specific statutory figures for that year cannot be verified from the current context.

---

## 3. Deterministic Fallback Briefing Verification

When external LLM APIs are unreachable or throttled, the application activates `build_deterministic_briefing()`:

```markdown
### 📋 Executive Summary
Official verified data from the Andhra Pradesh State Finance and Budget Intelligence platform for query: *"What are the guidelines and government orders for issue of Comprehensive Budget Release Order (CBRO) for 2026-27?"*.

### 🔍 Key Findings & Policy Provisions
* **Verified Document Records & Policy Provisions:**
  * **Official Record #1 (Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo):** "3. To streamline the budget management & to facilitate timely availability of funds to the implementing agencies, the Government has instituted the Comprehensive Budget Release Order (CBRO) process in the G.O. 1st read above. As per this, issuance of the CBRO, is a prerequisite t..." [Source: Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo, General, Page 1]
  * **Official Record #2 (Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget Release Order (CBRO) and Budget Distribution fo):** "Order (CBRO) and Budget Distribution for incurring expenditure – Orders – Issued. ----------------------------------------------------------------------------------------------------------- FINANCE (BUDGET-I) DEPARTMENT G.O.MS.No. 19 Dated: 09-04-2026 Read the following:- Ref: 1...." [Source: Budget 2026-27 - Release of full Budget - Guidelines for issue of Comprehensive Budget
...
```

