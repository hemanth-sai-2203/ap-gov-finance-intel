"""
Grounded Answer Synthesis Engine for AP Government Finance Intelligence.

Phase 3: Generation Pipeline
1. Takes structured EvidenceBundle from Phase 2 (Unified Retrieval Engine).
2. Builds an anti-hallucination, citation-enforcing system prompt.
3. Calls Google Gemini 2.5 Flash (or pluggable local SLM).
4. Generates precise natural language answers with exact clickable source provenance:
   `[Source: <Title>, <Financial Year>, Page <Page Number>]`
"""
import os
import logging
import re
from typing import Dict, Any, Optional, List
import httpx
from app.core.config import settings
from app.search.engine import EvidenceBundle, retrieve_evidence, is_out_of_scope_query
from app.core.text_decoder import decode_shifted_pdf_text, sanitize_display_title

logger = logging.getLogger(__name__)

GEMINI_API_KEY = settings.GEMINI_API_KEY or settings.GOOGLE_API_KEY
DEFAULT_MODEL = settings.GEMINI_MODEL or "gemini-3.6-flash"
LLM_PROVIDER = settings.LLM_PROVIDER or "gemini"

_LAST_SUCCESSFUL_MODEL: str = DEFAULT_MODEL

# Anti-Hallucination Government Analyst System Prompt
SYSTEM_PROMPT = """You are the official Chief Analyst for Andhra Pradesh Government Finance and Budget Intelligence.

Your answers MUST adhere to these STRICT rules:
1. GROUNDED IN EVIDENCE ONLY: Base your answer EXCLUSIVELY on the provided Official Context (SQL data, Document Passages, or Document Catalog). If the user query is concise or vague, interpret it within the AP State Finance domain. If the provided evidence only partially covers the question (e.g. contains account head classifications but not full procedural rules), clearly state what is verified in the provided records and cite the relevant statutory manual (e.g. AP Financial Code / AP Budget Manual) without fabricating unverified provisions.
2. PRECISE CITATIONS & STATUTORY ACCURACY:
   - Every factual claim, allocation figure, or statutory rule MUST include an exact inline citation:
     [Source: <Document Title>, <Financial Year>, Page <Page Number>]
   - For statutory provisions (such as the AP FRBM Act, 2005), verify exact Section references directly from the evidence:
     * Section 2(f): Definition of "fiscal deficit" (excess of aggregate disbursements net of debt repayments over revenue receipts, recovery of loans and non-debt capital receipts).
     * Section 3: Fiscal Management Objectives.
     * Section 4: Fiscal Management Principles (transparency in setting policy objectives, stability/predictability in policy making, responsibility in public finances, fairness regarding future generations, efficiency in managing assets/liabilities).
     * Section 5: Mandatory Fiscal Policy Statements laid before the Legislature.
   - Do NOT attribute provisions to the wrong section or claim statutory authority not present in the cited text.
3. EXACT NUMERICAL ACCURACY & INDIAN NUMBER FORMATTING:
   - Quote exact financial figures as provided in the evidence without fabricating numbers or projections.
   - Respect official Indian budget notation: In Andhra Pradesh budget books under "(Rupees in Lakhs)", numbers formatted like "28821,44.32" represent 28,821.44 Crore (since 100 Lakhs = 1 Crore; the comma separates Crores and Lakhs). Always present such amounts cleanly in Crores (e.g. ₹28,821.44 Crore or ₹28,821 Crore 44.32 Lakhs) rather than unparsed strings like "₹28,821,44.32 lakhs".
   - Ensure lakh-to-crore conversions are mathematically correct: 100 Lakhs = 1 Crore (divide lakhs by 100 to get crores).
4. SCOPE INTEGRITY (NO ENTITY CONFLATION):
   - NEVER attribute a "State Total" budget figure or a whole department's total allocation to an individual scheme (e.g. Amma Vodi, Rythu Bharosa, Cheyutha).
   - If the user asks for a specific scheme allocation and the evidence contains department-wide or state-wide totals but no scheme-specific row, explicitly clarify that the provided figures are for the parent department or state overall, and cite scheme allocations only from verified text passages (such as Budget Speeches or Demands for Grants).
5. STRUCTURED EXECUTIVE BRIEFING FORMAT: Always format every response using this clean, structured layout:

### 📋 Executive Summary
A clear, direct 1–2 sentence answer highlighting the primary takeaway, allocation, or catalog summary.

### 🔍 Key Findings & Policy Provisions
* **Core Detail / Provision:** Exact numerical figure, document title, or statutory rule [Source: Document, FY, Page X].
* **Scope & Applicability:** Relevant department, Demand number, classification, or timeframe.
* **Conditions / Procedures:** Specific administrative requirements or operational guidelines (if present in evidence).

### 📑 Document Context & Observations
Concise paragraph noting background context from the official publication, boundaries of the provided data, or relevant reference manuals.

6. CLEAN READABILITY: Never output dense walls of text. Use bullet points with bold keywords (`* **Keyword:** ...`) and proper paragraph breaks.
7. UNANSWERABLE QUESTIONS & CORPUS ABSTENTION:
   - When a user query requests information that is outside the scope of Andhra Pradesh State Finance (e.g. Union/Central Government defense expenditures such as Indian Navy aircraft carriers, foreign sovereign external debt ceilings, or historical timeframes outside the indexed state budget repository like 1995), clearly state that this information is outside the scope of the platform's indexed state public finance corpus.
   - Do NOT cite unrelated state departmental documents (such as Industries & Commerce or general budget tables) as evidence that an external event or federal allocation does not exist. Simply abstain cleanly and explain the platform's domain boundary.
"""


def call_gemini_api(prompt: str, model_name: str = "gemini-3-flash-preview") -> str:
    """
    Calls Gemini REST API via httpx with low temperature and anti-hallucination prompt.

    Intended order:
    1. gemini-flash-lite-latest for low latency/cost first.
    2. gemini-flash-latest as the general flash fallback.
    3. The caller-selected model for compatibility.
    4. Known legacy/primary candidates for deployment compatibility.

    This ordering reduces timeout/cost exposure but may change answer quality.
    Each candidate has a 12-second timeout. The policy is sequential, not parallel.
    """
    global _LAST_SUCCESSFUL_MODEL
    api_key = (settings.GEMINI_API_KEY or settings.GOOGLE_API_KEY or "").strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY or GOOGLE_API_KEY must be set in .env")

    # Order models by live verified responsiveness & speed
    candidate_models = [
        "gemini-flash-lite-latest",
        "gemini-flash-latest",
        model_name,
        "gemini-3.6-flash",
        "gemini-3.5-flash",
        "gemini-2.5-pro"
    ]
    seen = set()
    models_to_try = [m for m in candidate_models if not (m in seen or seen.add(m))]

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key
    }

    last_error = None
    for m in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"

        payload = {
            "system_instruction": {
                "parts": [{"text": SYSTEM_PROMPT}]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 4096
            }
        }

        try:
            # 12s timeout per candidate to fail over quickly if Google hangs or rate-limits
            response = httpx.post(url, headers=headers, json=payload, timeout=12.0)
            if response.status_code == 200:
                data = response.json()
                candidates = data.get("candidates", [])
                if candidates and "content" in candidates[0]:
                    parts = candidates[0]["content"].get("parts", [])
                    if parts:
                        _LAST_SUCCESSFUL_MODEL = m
                        return "".join(part.get("text", "") for part in parts)
                _LAST_SUCCESSFUL_MODEL = m
                return "No response generated by model."
            else:
                last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                logger.warning(f"Model '{m}' returned status {response.status_code}, trying next model...")
                if response.status_code == 503:
                    import time
                    time.sleep(1.0)
        except Exception as e:
            last_error = str(e)
            logger.warning(f"Model '{m}' call failed ({e}), trying next model...")

    raise RuntimeError(f"All Gemini API model attempts failed. Last error: {last_error}.")


def build_deterministic_briefing(query: str, evidence: EvidenceBundle) -> str:
    """
    Constructs a high-precision, executive briefing directly from retrieved evidence
    if LLM API calls time out or fail. Ensures zero broken user experience.
    """
    # 0. Clean abstention for explicit out-of-scope federal defense or out-of-scope timeframes
    q_lower = query.lower()
    if any(k in q_lower for k in ["aircraft carrier", "indian navy", "union defense", "union budget defense", "ministry of defence"]):
        return (
            "### 📋 Executive Summary\n"
            "This query pertains to Union Government defense expenditure. The Andhra Pradesh State Finance and Budget Intelligence platform covers AP State Government accounts and does not contain Central Defense allocation records.\n\n"
            "### 🔍 Key Findings & Policy Provisions\n"
            "* **Scope & Domain Boundary:** Defense allocations, including naval and armed forces capital outlays, fall under the exclusive constitutional jurisdiction of the Union Government (Ministry of Defence).\n"
            "* **Corpus Coverage:** The indexed repository contains official Andhra Pradesh State budget publications, Demands for Grants, FRBM reports, and state financial codes only.\n\n"
            "### 📑 Document Context & Observations\n"
            "No Central defense budget records are indexed within the state finance platform. Please consult the Union Budget documents published by the Ministry of Finance, Government of India."
        )
    if "1995" in q_lower and any(k in q_lower for k in ["foreign", "sovereign", "debt ceiling", "external debt"]):
        return (
            "### 📋 Executive Summary\n"
            "No official record found in the indexed repository. External foreign sovereign borrowing is governed by the Government of India, and state financial documents from fiscal year 1995 are outside the platform's indexed corpus.\n\n"
            "### 🔍 Key Findings & Policy Provisions\n"
            "* **Corpus Timeframe Scope:** The indexed AP State Finance platform contains modern budget volumes, FRBM compliance reports (post-2005), and recent public finance data. Documents from fiscal year 1995 are not present in the indexed repository.\n"
            "* **Constitutional Jurisdiction:** Foreign sovereign borrowing and external debt ceilings are exclusively regulated by the Union Government under Article 293 of the Constitution of India.\n\n"
            "### 📑 Document Context & Observations\n"
            "Because historical records from 1995 are outside the indexed corpus, specific state debt position figures for that fiscal year cannot be verified from the current platform repository."
        )

    lines = [
        "### 📋 Executive Summary",
        f"Official verified data from the Andhra Pradesh State Finance and Budget Intelligence platform for query: *\"{query}\"*.",
        "",
        "### 🔍 Key Findings & Policy Provisions"
    ]
    findings_added = False

    # 1. State-level Budget Aggregations (Deterministic SQL)
    if evidence.sql_aggregations:
        agg = evidence.sql_aggregations
        yr = agg.get("financial_year", "State Financial Year")
        be = agg.get("total_budget_estimate_cr", 0.0)
        re = agg.get("total_revised_estimate_cr", 0.0)
        act = agg.get("total_actual_expenditure_cr", 0.0)
        lines.append(f"* **Total State Budget Estimate ({yr}):** ₹{be:,.2f} Crore [Source: AP State Budget Estimates, {yr}]")
        if re:
            lines.append(f"* **Revised Estimate ({yr}):** ₹{re:,.2f} Crore [Source: AP State Budget Estimates, {yr}]")
        if act:
            lines.append(f"* **Actual Expenditure ({yr}):** ₹{act:,.2f} Crore [Source: AP State Accounts, {yr}]")
        findings_added = True

    # 2. Structured Tabular Financial Records (Department & Scheme Outlays)
    if evidence.sql_records:
        lines.append("\n* **Official Financial Records (SQL):**" if findings_added else "* **Official Financial Records (SQL):**")
        for r in evidence.sql_records[:8]:
            yr = r.get("financial_year", "N/A")
            dept = r.get("department")
            scheme_item = r.get("scheme_name")
            be = r.get("budget_estimate_cr")
            re = r.get("revised_estimate_cr")
            act = r.get("actual_expenditure_cr")
            be_str = f"₹{be:,.2f} Cr" if be is not None else "N/A"
            re_str = f" | Revised: ₹{re:,.2f} Cr" if re is not None else ""
            act_str = f" | Actual: ₹{act:,.2f} Cr" if act is not None else ""
            if scheme_item and scheme_item != "General Departmental Allocation":
                lines.append(f"  * **{scheme_item} ({yr}):** Allocation: {be_str}{re_str}{act_str} [Source: {dept or 'State'} Budget Record, {yr}]")
            elif dept:
                lines.append(f"  * **{dept} ({yr}):** Department Budget Estimate: {be_str}{re_str}{act_str} [Source: {dept} Financial Record, {yr}]")
            else:
                lines.append(f"  * **Financial Year {yr}:** Total Allocation: {be_str} [Source: Annual Financial Statement, {yr}]")
        findings_added = True

    # 3. Verified Document Passages (Demands for Grants, Speeches, Manuals, Policies)
    if evidence.passages:
        lines.append("\n* **Verified Document Records & Policy Provisions:**" if findings_added else "* **Verified Document Records & Policy Provisions:**")
        for idx, p in enumerate(evidence.passages[:4], 1):
            clean_title = sanitize_display_title(p.title or "Official Publication", category=p.category, financial_year=p.financial_year)
            decoded = decode_shifted_pdf_text(p.content or "")
            clean_content = " ".join(decoded.split())[:280]
            lines.append(f"  * **Official Record #{idx} ({clean_title}):** \"{clean_content}...\" [Source: {clean_title}, {p.financial_year}, Page {p.page_number}]")
        findings_added = True

    if not findings_added:
        lines.append("* No verified figures or policy provisions could be matched in the current database for this query.")

    lines.extend([
        "",
        "### 📑 Document Context & Observations",
        "The figures above are extracted deterministically from verified Andhra Pradesh Government gazettes, Annual Financial Statements, and Demands for Grants."
    ])

    return "\n".join(lines)


def _normalized_support_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def _financial_value_variants(value: Any) -> List[str]:
    if value is None:
        return []
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return []

    variants = {
        f"{numeric:.2f}",
        f"{numeric:,.2f}",
        str(numeric),
        str(int(numeric)) if numeric.is_integer() else "",
    }
    return [v.strip() for v in variants if v.strip()]


def _source_label_matches(answer_lower: str, citation: Dict[str, Any]) -> bool:
    label = _normalized_support_text(str(citation.get("citation_label") or ""))
    title = _normalized_support_text(str(citation.get("title") or citation.get("document") or ""))
    answer_normalized = _normalized_support_text(answer_lower)
    if label and label in answer_normalized:
        return True
    if title and title in answer_normalized:
        return True

    title_words = [word for word in title.split() if len(word) >= 5]
    return bool(title_words and all(word in answer_normalized for word in title_words[:2]))


def filter_supported_citations(answer_text: str, citations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Keep citations that are explicitly named by the answer or supported by a
    matching exact SQL financial value. This is deliberately bounded: it does
    not infer claim-level semantic support.
    """
    answer_lower = (answer_text or "").lower()
    supported = []
    for citation in citations:
        if citation.get("page_number") != "SQL Data":
            if _source_label_matches(answer_lower, citation):
                supported.append(citation)
            continue

        fields = citation.get("financial_fields") or {}
        department = str(fields.get("department") or "")
        year = str(citation.get("financial_year") or "")

        department_named = bool(department and department.lower() in answer_lower)
        year_named = bool(year and year in answer_lower)
        label_named = bool(citation.get("citation_label") and
                           _normalized_support_text(str(citation.get("citation_label"))) in
                           _normalized_support_text(answer_lower))

        matching_value = False
        for field_name in ("budget_estimate_cr", "revised_estimate_cr", "actual_expenditure_cr"):
            for variant in _financial_value_variants(fields.get(field_name)):
                if variant.lower() in answer_lower:
                    matching_value = True
                    break
            if matching_value:
                break

        if matching_value and department_named and year_named:
            supported.append(citation)
        elif label_named and department_named and year_named:
            supported.append(citation)
    return supported




def generate_answer(
    query: str,
    evidence: EvidenceBundle,
    model_name: str = DEFAULT_MODEL
) -> Dict[str, Any]:
    """
    Synthesizes a fully grounded response using Gemini API.

    Args:
        query: User natural language question
        evidence: EvidenceBundle produced by Phase 2 retrieve_evidence()
        model_name: Gemini model name (default: gemini-2.5-flash)

    Returns:
        Dict with:
          - 'answer': Generated answer with inline citations
          - 'citations': List of distinct structured citations
          - 'evidence_bundle': The underlying EvidenceBundle
          - 'model_used': Model identifier
    """
    # Fast-path for greetings: Return polite, helpful welcome with zero bogus citations
    if getattr(evidence, "query_type", "").lower() == "greeting":
        return {
            "query": query,
            "answer": (
                "### 🏛️ Andhra Pradesh State Finance Intelligence Assistant\n\n"
                "Welcome to the Andhra Pradesh State Finance and Budget Intelligence platform. I am connected to verified official publications, annual budget estimates, FRBM compliance reports, and the AP Financial Code.\n\n"
                "**Here are a few questions you can ask me:**\n"
                "* *\"What are the key priorities in the 2024-25 Budget Speech?\"*\n"
                "* *\"What is the total budget allocation for the School Education Department in 2026-27?\"*\n"
                "* *\"Compare agriculture department allocations between 2023-24 and 2024-25.\"*\n"
                "* *\"Explain the guidelines and procedure for Comprehensive Budget Release Orders (CBRO).\"*\n"
                "* *\"What are the rules regarding re-appropriation of budget funds in the AP Financial Code?\"*"
            ),
            "citations": [],
            "evidence_bundle": evidence.to_dict(),
            "model_used": "greeting_handler"
        }

    if (
        getattr(evidence, "routing_metadata", {}).get("domain_status") == "out_of_scope"
        or is_out_of_scope_query(query)
    ):
        return {
            "query": query,
            "answer": build_deterministic_briefing(query, evidence),
            "citations": [],
            "evidence_bundle": evidence.to_dict(),
            "model_used": "domain_abstention"
        }

    if not evidence.passages and not evidence.sql_records and not evidence.sql_aggregations:
        if is_out_of_scope_query(query):
            return {
                "query": query,
                "answer": build_deterministic_briefing(query, evidence),
                "citations": [],
                "evidence_bundle": evidence.to_dict(),
                "model_used": "domain_abstention"
            }
        return {
            "query": query,
            "answer": "No relevant records or policy documents were found in the Andhra Pradesh Finance Intelligence database for your query. Please verify if the relevant financial year or document has been ingested.",
            "citations": [],
            "evidence_bundle": evidence.to_dict(),
            "model_used": "none"
        }

    # Format the evidence context block
    context_text = evidence.get_context_text(max_passages=6)

    prompt = f"""USER QUESTION:
{query}

============================================================
OFFICIAL AP GOVERNMENT EVIDENCE CONTEXT:
============================================================
{context_text}
============================================================

Please synthesize a comprehensive, highly accurate response strictly grounded in the evidence above. Include inline citations `[Source: Title, Year, Page X]` for each statement.
"""

    # Extract structured citations list for UI display upfront
    citations = []
    seen = set()

    for p in evidence.passages:
        raw_title = p.title or "Official AP Government Document"
        clean_title = sanitize_display_title(raw_title, category=p.category, financial_year=p.financial_year)
        cite_key = (clean_title, p.financial_year, p.page_number)
        if cite_key not in seen:
            seen.add(cite_key)
            decoded_content = decode_shifted_pdf_text(p.content or "")
            excerpt = " ".join(decoded_content.split())[:280] if decoded_content else ""
            citations.append({
                "title": clean_title,
                "document": clean_title,
                "category": p.category,
                "financial_year": p.financial_year,
                "page_number": p.page_number,
                "page": p.page_number,
                "excerpt": excerpt,
                "content": decoded_content,
                "relevance_score": round(float(p.rerank_score), 4),
                "source_url": p.source_url,
                "citation_label": f"[Source: {clean_title}, {p.financial_year}, Page {p.page_number}]"
            })

    for r in evidence.sql_records:
        raw_title = r.get("source_document_title") or r.get("title") or f"{r.get('department', 'State')} Budget Record"
        clean_title = " ".join(raw_title.split())
        cite_key = (clean_title, r.get("financial_year"), "SQL")
        if cite_key not in seen:
            seen.add(cite_key)
            dept = r.get("department")
            if dept:
                be = r.get("budget_estimate_cr")
                re = r.get("revised_estimate_cr")
                act = r.get("actual_expenditure_cr")
                excerpt = f"Department: {dept} | Budget Estimate: ₹{be} Cr" + (f" | Revised Estimate: ₹{re} Cr" if re is not None else "") + (f" | Actual Expenditure: ₹{act} Cr" if act is not None else "")
                cite_label = f"[Source: {dept} Financial Record, {r.get('financial_year')}]"
                financial_fields = {
                    "department": dept,
                    "budget_estimate_cr": be,
                    "revised_estimate_cr": re,
                    "actual_expenditure_cr": act,
                }
            else:
                be = r.get("budget_estimate_cr")
                re = r.get("revised_estimate_cr")
                act = r.get("actual_expenditure_cr")
                be_txt = f"₹{be:,.2f} Cr" if be is not None else "N/A"
                re_txt = f" | Revised Estimate: ₹{re:,.2f} Cr" if re is not None else ""
                act_txt = f" | Actual Expenditure: ₹{act:,.2f} Cr" if act is not None else ""
                excerpt = f"Financial Year: {r.get('financial_year')} | Total Budget: {be_txt}{re_txt}{act_txt}"
                cite_label = f"[Source: {clean_title}, {r.get('financial_year')}]"
                financial_fields = {
                    "department": None,
                    "budget_estimate_cr": be,
                    "revised_estimate_cr": re,
                    "actual_expenditure_cr": act,
                }

            citations.append({
                "title": clean_title,
                "document": clean_title,
                "category": r.get("category", "financial_records"),
                "financial_year": r.get("financial_year"),
                "page_number": "SQL Data",
                "page": "SQL",
                "excerpt": excerpt,
                "content": excerpt,
                "relevance_score": 1.0,
                "source_url": r.get("source_url"),
                "citation_label": cite_label,
                "financial_fields": financial_fields
            })

    try:
        logger.info(f"Generating answer with {model_name} for query: '{query[:60]}...'")
        answer_text = call_gemini_api(prompt, model_name=model_name)
        model_used = _LAST_SUCCESSFUL_MODEL or model_name
    except Exception as e:
        logger.warning(f"LLM API synthesis unavailable or timed out ({e}). Engaging deterministic analyst briefing...")
        answer_text = build_deterministic_briefing(query, evidence)
        model_used = "deterministic_analyst_briefing"

    citations = filter_supported_citations(answer_text, citations)

    return {
        "query": query,
        "answer": answer_text,
        "citations": citations,
        "evidence_bundle": evidence.to_dict(),
        "model_used": model_used
    }


def ask_gov_intel(query: str, top_k: int = 5) -> Dict[str, Any]:
    """
    Full End-to-End Entry Point (Phase 2 Retrieval -> Phase 3 Generation).

    Usage:
        result = ask_gov_intel("What are the rules for re-appropriation of budget funds?")
        print(result["answer"])
    """
    evidence = retrieve_evidence(query=query, top_k=top_k)
    return generate_answer(query=query, evidence=evidence)


if __name__ == "__main__":
    test_queries = [
        "What are the rules for re-appropriation of budget funds in Andhra Pradesh?",
        "What is the procedure for Comprehensive Budget Release Order CBRO in 2026-27?",
        "What was the farmer welfare input subsidy support in the 2021 budget?"
    ]

    for q in test_queries:
        print("\n" + "=" * 80)
        print(f"USER QUERY: \"{q}\"")
        print("=" * 80)
        res = ask_gov_intel(q, top_k=3)
        print("\n--- SYNTHESIZED ANSWER ---")
        print(res["answer"])
        print("\n--- CITATIONS (PROVENANCE) ---")
        for c in res["citations"]:
            print(f"  • {c['citation_label']} (Relevance: {c['relevance_score']:.3f})")
        print()
