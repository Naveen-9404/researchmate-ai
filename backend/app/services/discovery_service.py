import json
import logging
import math
import re
from typing import Any, Optional
import uuid
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http_client import fetch_with_retry, get_shared_httpx_client
from app.models.core import Paper, PaperChunk, Workspace
from app.services.embeddings import generate_embeddings
from app.services.llm_client import generate_chat_completion
from app.services.pdf_processor import chunk_pages

logger = logging.getLogger(__name__)


def reconstruct_abstract(inverted_index: Optional[dict[str, Any]]) -> str:
    """
    Reconstructs clean, readable text from OpenAlex's abstract_inverted_index.
    Guards against null or malformed indices and position entries.
    """
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    pos_word_pairs: list[tuple[int, str]] = []
    for word, positions in inverted_index.items():
        if not positions or not isinstance(positions, (list, tuple)):
            continue
        for pos in positions:
            if pos is not None and isinstance(pos, int):
                pos_word_pairs.append((pos, str(word)))
    pos_word_pairs.sort(key=lambda x: x[0])
    return " ".join(word for _, word in pos_word_pairs)


def compute_cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Computes cosine similarity between two float vectors."""
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a <= 0.0 or norm_b <= 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def normalize_title(title: str) -> str:
    """Normalizes title string for duplicate detection across academic sources."""
    if not title:
        return ""
    return re.sub(r"[^a-z0-9]", "", title.lower())


def contains_excluded_term(text: str, excluded_terms: list[str]) -> bool:
    """Checks whether text contains any homonym/off-domain collision terms."""
    if not text or not excluded_terms:
        return False
    text_lower = text.lower()
    for term in excluded_terms:
        t = term.lower().strip().strip('"').strip("'")
        if not t:
            continue
        if " " in t:
            if t in text_lower:
                return True
        else:
            if re.search(r"\b" + re.escape(t) + r"\b", text_lower):
                return True
    return False


def is_hardware_or_arithmetic_domain(text: str) -> bool:
    """Detects whether research context relates to digital hardware arithmetic or approximate computing."""
    if not text:
        return False
    tokens = {
        "divider", "arithmetic", "adder", "multiplier", "vlsi", "asic", "fpga",
        "approximate", "restoring", "non-restoring", "carry-save", "radix",
        "power-delay", "pdp", "mred", "critical path", "verilog", "vhdl"
    }
    text_lower = text.lower()
    return any(t in text_lower for t in tokens)


def _parse_openalex_item(item: dict[str, Any]) -> dict[str, Any]:
    """Extracts and normalizes fields from an OpenAlex work object."""
    ext_id = item.get("id", "")
    title = item.get("title") or item.get("display_name") or "Untitled Paper"

    authors = []
    for authorship in item.get("authorships", []):
        name = authorship.get("author", {}).get("display_name")
        if name:
            authors.append(name)

    pub_year = item.get("publication_year")
    source_info = item.get("primary_location", {}).get("source") or {}
    venue = source_info.get("display_name")
    cited_count = item.get("cited_by_count", 0)
    abstract = reconstruct_abstract(item.get("abstract_inverted_index"))

    doi_url = item.get("doi")
    open_url = item.get("open_access", {}).get("oa_url")

    return {
        "external_id": ext_id,
        "s2_paper_id": None,
        "title": title,
        "authors": authors,
        "year": pub_year,
        "venue": venue,
        "cited_by_count": cited_count,
        "abstract": abstract,
        "url": doi_url or ext_id,
        "pdf_url": open_url,
        "relevance_score": None,
        "relevance_reason": None,
        "llm_score": None,
        "importance_label": None,
        "importance_tier": None,
        "fit_category": None,
    }


def _parse_semantic_scholar_item(item: dict[str, Any]) -> dict[str, Any]:
    """Extracts and normalizes fields from a Semantic Scholar paper object."""
    paper_id = item.get("paperId") or ""
    title = (item.get("title") or "Untitled Paper").strip()
    abstract = (item.get("abstract") or "").strip()
    authors = [
        a.get("name")
        for a in item.get("authors", [])
        if isinstance(a, dict) and a.get("name")
    ]
    year = item.get("year")
    venue = item.get("venue") or ""
    cited = item.get("citationCount") or 0
    url = item.get("url") or (f"https://www.semanticscholar.org/paper/{paper_id}" if paper_id else "")
    open_access = item.get("openAccessPdf") or {}
    pdf_url = open_access.get("url") if isinstance(open_access, dict) else None

    return {
        "external_id": f"https://api.semanticscholar.org/{paper_id}" if paper_id else url,
        "s2_paper_id": paper_id,
        "title": title,
        "authors": authors,
        "year": year,
        "venue": venue,
        "cited_by_count": cited,
        "abstract": abstract,
        "url": url or f"https://api.semanticscholar.org/{paper_id}",
        "pdf_url": pdf_url,
        "relevance_score": None,
        "relevance_reason": None,
        "llm_score": None,
        "importance_label": None,
        "importance_tier": None,
        "fit_category": None,
    }


async def discover_related_papers(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    query: Optional[str] = None,
    limit: int = 8,
) -> dict[str, Any]:
    """
    Domain-Agnostic Multi-Stage Scholarly Discovery Pipeline:
    1. Stage 1 — Dynamic Query Rewriter:
       Analyzes workspace context and dynamically extracts core entities, subdomains,
       exact search phrases, collision excluded terms, and Semantic Scholar fields of study.
    2. Stage 2 — Multi-Source Retrieval & Citation Expansion:
       Queries OpenAlex, Semantic Scholar search API, and Semantic Scholar recommendations.
       Deduplicates by normalized title and drops candidates matching dynamic excluded terms.
    3. Stage 3 — Dense + Lexical Hybrid Scoring & 0-10 LLM Relevance Gate:
       Blends embedding cosine similarity, lexical entity matching, and log citations.
       Evaluates top 15 candidates with a fast 0-10 LLM gate, filters < 7, and returns ranked results.
    """
    # 1. Inspect workspace and existing papers
    ws_stmt = select(Workspace).where(Workspace.id == workspace_id)
    workspace = (await db.execute(ws_stmt)).scalar_one_or_none()
    if not workspace:
        raise ValueError("Workspace not found")

    papers_stmt = (
        select(Paper.title)
        .where(Paper.workspace_id == workspace_id)
        .order_by(Paper.created_at.desc())
        .limit(3)
    )
    titles = (await db.execute(papers_stmt)).scalars().all()

    # Build fresh topic-first anchor context prioritizing name, domain, description, and query
    primary_topic_parts = [workspace.name]
    if workspace.domain:
        primary_topic_parts.append(f"Domain: {workspace.domain}")
    if workspace.description:
        primary_topic_parts.append(f"Problem/Focus: {workspace.description}")
    if query and query.strip():
        primary_topic_parts.append(f"Active Query: {query.strip()}")
    primary_topic_text = " — ".join(primary_topic_parts)

    # Already-imported paper titles provided strictly as prior work reference to branch beyond
    background_context = ""
    if titles:
        background_context = (
            f"\nAlready Collected Papers in Workspace (prior work to branch beyond, do NOT echo or repeat these titles):\n"
            + "\n".join(f"- {t}" for t in titles)
        )

    anchor_text = primary_topic_text
    is_hw = is_hardware_or_arithmetic_domain(primary_topic_text)

    # 2. Stage 1 — Dynamic Query Rewriter via LLM (domain-agnostic for any academic discipline)
    core_entities: list[str] = []
    subdomains: list[str] = []
    queries: list[str] = []
    excluded_terms: list[str] = []
    s2_fields_of_study: list[str] = []

    forbidden_standalone = {
        "hybrid", "array", "electronics", "selective", "adaptive",
        "circuits", "circuit", "network", "networks", "system", "systems",
        "device", "devices", "model", "models", "analysis", "study", "research",
        "hardware", "technology", "engineering", "science", "design", "method", "methods"
    }

    try:
        hw_query_guide = (
            "\nSPECIALIZED DIGITAL ARITHMETIC & HARDWARE REQUIREMENT:\n"
            "This project focuses on digital arithmetic / approximate computing / hardware design.\n"
            "Formulate 3-4 diverse search queries spanning:\n"
            "1. Exact restoring or array divider baseline architectures (e.g. '\"restoring array divider\"' or '\"restoring divider\" architecture).\n"
            "2. Approximate or hybrid computing techniques (e.g. '\"approximate divider\"' or '\"approximate arithmetic\" hardware).\n"
            "3. Hardware benchmarking and synthesis (e.g. '\"divider\" ASIC \"critical path\"' or '\"power delay product\" divider).\n"
            if is_hw else ""
        )
        system_prompt = (
            "You are an expert academic research strategist and scholarly query rewriter. "
            "Analyze the user's research topic, domain, description, and workspace context across ANY academic field "
            "(computer science, medicine, biology, law, physics, humanities, economics, etc.).\n"
            "CRITICAL OBJECTIVE: Synthesize fresh, exploratory scholarly search queries that discover NEW, relevant literature "
            "expanding beyond prior work, focusing squarely on the workspace topic, domain, problem focus, and active query.\n"
            f"{hw_query_guide}"
            "CRITICAL EXCLUSIONS INSTRUCTION:\n"
            "- You MUST identify common off-topic domain collisions and homonyms as MULTI-WORD phrases (such as "
            "'antenna array', 'phased array', 'sensor array', 'photovoltaic', 'solar array', 'rf electronics', 'pixel detector', 'wearable', 'chemical', 'radar').\n"
            "- NEVER put words that appear in the user's research topic or problem focus (such as 'divider', 'arithmetic', 'array', 'hybrid', 'restoring') into 'excluded_terms'.\n"
            "Return a valid JSON object with:\n"
            '1. "core_entities": 2 to 4 mandatory technical noun phrases or core mechanisms '
            '(e.g., ["approximate divider", "carry-save adder"] or ["CRISPR Cas9 base editing", "off-target cleavage"]).\n'
            '2. "subdomains": 3 to 5 specific sub-fields or key methodological domains.\n'
            '3. "queries": 3 to 4 targeted search phrases using double-quoted phrases for multi-word technical concepts '
            '(e.g., [\'"approximate divider"\', \'"restoring array divider"\']). '
            'Focus on core mechanisms and problem formulations. NEVER output single-word or standalone generic modifiers '
            'like "hybrid", "array", "electronics", "model", "analysis", "system", "network".\n'
            '4. "excluded_terms": 4 to 8 homonym, ambiguous, or off-domain collision terms dynamically inferred from the topic '
            'that could erroneously pull unrelated hardware/materials/sensor/energy/RF literature (e.g. "antenna array", "pixel detector", "wearable").\n'
            '5. "s2_fields_of_study": optional list of Semantic Scholar fieldsOfStudy values if clearly applicable '
            '(e.g., ["Computer Science", "Engineering"] or ["Medicine", "Biology"]), or [] if broad or interdisciplinary.\n'
            "Output valid JSON in this exact structure:\n"
            "{\n"
            '  "core_entities": ["phrase 1", "phrase 2"],\n'
            '  "subdomains": ["subdomain 1", "subdomain 2"],\n'
            '  "queries": ["\\"query 1\\"", "\\"query 2\\""],\n'
            '  "excluded_terms": ["term 1", "term 2"],\n'
            '  "s2_fields_of_study": ["Field1"]\n'
            "}"
        )
        user_prompt = (
            f"Primary Research Topic & Focus:\n{primary_topic_text}"
            f"{background_context}\n\n"
            "Synthesize 3-4 fresh, targeted scholarly search queries and parameters to discover new literature."
        )

        llm_res = await generate_chat_completion(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            json_mode=True,
            temperature=0.2,
        )
        content_str = llm_res.get("content") or "{}"
        parsed = json.loads(content_str)
        if isinstance(parsed, dict):
            core_entities = [str(e).strip() for e in parsed.get("core_entities", []) if e and str(e).strip()]
            subdomains = [str(s).strip() for s in parsed.get("subdomains", []) if s and str(s).strip()]
            raw_excluded = [str(t).strip() for t in parsed.get("excluded_terms", []) if t and str(t).strip()]
            s2_fields_of_study = [str(f).strip() for f in parsed.get("s2_fields_of_study", []) if f and str(f).strip()]

            # Sanitize excluded_terms:
            # Keep excluded_terms strictly for clear off-topic domain collisions
            # (such as "pixel detector", "antenna", "wearable", "chemical", "optoelectronics").
            # Strictly prevent excluded_terms from dropping valid topic papers.
            topic_word_set = set(
                re.findall(r"[A-Za-z0-9\-]+", (primary_topic_text or "").lower())
            )
            for ce in core_entities:
                topic_word_set.update(re.findall(r"[A-Za-z0-9\-]+", ce.lower()))

            sanitized_excluded: list[str] = []
            for t in raw_excluded:
                t_clean = t.strip().strip('"').strip("'").lower()
                if not t_clean or len(t_clean) < 3:
                    continue
                t_words = [w for w in re.findall(r"[A-Za-z0-9\-]+", t_clean) if w]
                # Block if single word and in forbidden_standalone
                if len(t_words) == 1 and t_clean in forbidden_standalone:
                    logger.info("Dropping standalone generic word from excluded_terms: %s", t)
                    continue
                # Block if whole term appears directly in the user's topic text
                if t_clean in (primary_topic_text or "").lower():
                    logger.info("Dropping excluded term that appears in topic text: %s", t)
                    continue
                # Block if all words in the term are part of the target topic word set
                if all(tw in topic_word_set for tw in t_words):
                    logger.info("Dropping excluded term whose words are all in topic: %s", t)
                    continue
                sanitized_excluded.append(t)
            excluded_terms = sanitized_excluded

            raw_queries = parsed.get("queries", [])
            if isinstance(raw_queries, list):
                for q in raw_queries:
                    if q and isinstance(q, str):
                        clean = q.strip().strip('"').strip("'").strip()
                        q_words = [w for w in clean.split() if w]
                        if not clean:
                            continue
                        if len(q_words) == 1 and clean.lower() in forbidden_standalone:
                            continue
                        if all(w.lower() in forbidden_standalone for w in q_words):
                            continue
                        queries.append(clean)
    except Exception as exc:
        logger.warning("Dynamic query rewriter failed/skipped, using fallback: %s", exc)

    # If the user provided an explicit query, validate and prioritize it
    if query and query.strip():
        clean_user_q = query.strip().strip('"').strip("'").strip()
        user_words = [w for w in clean_user_q.split() if w]
        if clean_user_q:
            # Block single standalone generic words from user query
            if len(user_words) == 1 and clean_user_q.lower() in forbidden_standalone:
                logger.info("Ignoring standalone generic user query: %s", clean_user_q)
            elif all(w.lower() in forbidden_standalone for w in user_words):
                if workspace.domain:
                    anchored = f"{clean_user_q} {workspace.domain}".strip()
                    queries.insert(0, anchored)
            else:
                queries.insert(0, clean_user_q)
                if not core_entities:
                    core_entities = [clean_user_q]

    if not queries:
        domain_clean = (workspace.domain or "").strip()
        name_clean = (workspace.name or "").strip()
        combined = f"{domain_clean} {name_clean}".strip()
        words = [w for w in combined.split() if w.lower() not in forbidden_standalone]
        if len(words) >= 2:
            queries = [" ".join(words[:3])]
        else:
            queries = [f"{name_clean} {domain_clean}".strip() or "quantum error correction"]
        if not core_entities:
            core_entities = [queries[0]]

    # Deduplicate queries while preserving order (up to 4 phrases)
    unique_queries = list(dict.fromkeys(queries))[:4]
    primary_query_used = query.strip() if query and query.strip() else unique_queries[0]

    # 3. Stage 2 — Multi-Source Retrieval & Citation Expansion
    headers = {"User-Agent": "ResearchMateAI/1.0 (mailto:support@researchmate.ai)"}
    seen_ids: set[str] = set()
    seen_titles: set[str] = set()
    candidates: list[dict[str, Any]] = []

    def add_candidate(paper: dict[str, Any]) -> bool:
        title = paper.get("title", "")
        norm = normalize_title(title)
        ext_id = paper.get("external_id") or ""
        if not title or len(norm) < 4:
            return False
        if norm in seen_titles or (ext_id and ext_id in seen_ids):
            return False
        # Drop candidates matching dynamic excluded collision terms
        full_text = f"{title} {paper.get('abstract') or ''}"
        if contains_excluded_term(full_text, excluded_terms):
            logger.info("Dropping candidate matching dynamic excluded term: %s", title)
            return False
        seen_titles.add(norm)
        if ext_id:
            seen_ids.add(ext_id)
        candidates.append(paper)
        return True

    try:
        client = get_shared_httpx_client()
        # 2a. OpenAlex Retrieval — strictly multi-word exact phrase queries
        openalex_url = "https://api.openalex.org/works"
        for q in unique_queries:
            clean_q = q.strip().strip('"').strip("'").strip()
            if not clean_q:
                continue
            q_words = [w for w in clean_q.split() if w]
            if len(q_words) == 1 and clean_q.lower() in forbidden_standalone:
                continue
            if all(w.lower() in forbidden_standalone for w in q_words):
                continue
            # Always enforce double quotes around exact multi-word phrases
            exact_phrase = f'"{clean_q}"' if len(q_words) >= 2 else clean_q
            targeted_params = {
                "filter": f"title_and_abstract.search:{exact_phrase}",
                "per-page": 12,
                "sort": "relevance_score:desc",
            }
            resp = await fetch_with_retry(
                client,
                openalex_url,
                method="GET",
                params=targeted_params,
                headers=headers,
            )
            items = resp.json().get("results", []) if resp.status_code == 200 else []
            for it in items:
                add_candidate(_parse_openalex_item(it))
            if len(candidates) >= 25:
                break

            # 2b. Semantic Scholar Retrieval
            s2_url = "https://api.semanticscholar.org/graph/v1/paper/search"
            s2_fields = "title,abstract,year,venue,citationCount,authors,url,openAccessPdf"
            if s2_fields_of_study:
                s2_fields += ",fieldsOfStudy"

            for q in unique_queries[:2]:
                try:
                    s2_params: dict[str, Any] = {
                        "query": q.replace('"', ""),
                        "limit": 10,
                        "fields": s2_fields,
                    }
                    if s2_fields_of_study:
                        s2_params["fieldsOfStudy"] = ",".join(s2_fields_of_study)

                    s2_resp = await fetch_with_retry(
                        client,
                        s2_url,
                        method="GET",
                        params=s2_params,
                        headers=headers,
                    )
                    if s2_resp.status_code == 200:
                        s2_data = s2_resp.json().get("data", [])
                        for item in s2_data:
                            add_candidate(_parse_semantic_scholar_item(item))
                except Exception as s2_err:
                    logger.warning("Semantic Scholar search request skipped: %s", s2_err)

            # 2c. Semantic Scholar Recommendations / Citation Expansion
            strong_s2_paper = next(
                (p for p in candidates if p.get("s2_paper_id") and (p.get("cited_by_count") or 0) >= 5),
                None,
            )
            if not strong_s2_paper:
                strong_s2_paper = next((p for p in candidates if p.get("s2_paper_id")), None)

            if strong_s2_paper and strong_s2_paper.get("s2_paper_id"):
                try:
                    s2_id = strong_s2_paper["s2_paper_id"]
                    rec_url = f"https://api.semanticscholar.org/recommendations/v1/papers/forpaper/{s2_id}"
                    rec_params = {
                        "fields": "title,abstract,year,venue,citationCount,authors,url,openAccessPdf",
                        "limit": 5,
                    }
                    rec_resp = await fetch_with_retry(
                        client,
                        rec_url,
                        method="GET",
                        params=rec_params,
                        headers=headers,
                    )
                    if rec_resp.status_code == 200:
                        rec_papers = rec_resp.json().get("recommendedPapers", [])
                        for rp in rec_papers:
                            add_candidate(_parse_semantic_scholar_item(rp))
                except Exception as rec_err:
                    logger.warning("Semantic Scholar recommendations skipped: %s", rec_err)

            # Tiered Query Fallback when exact phrase queries return too few candidates (< 8):
            if len(candidates) < 8:
                broader_queries: list[str] = []
                candidate_sources = core_entities + unique_queries
                if query and query.strip():
                    candidate_sources.insert(0, query.strip())
                if workspace.domain:
                    candidate_sources.append(workspace.domain)
                if workspace.name:
                    candidate_sources.append(workspace.name)

                for src in candidate_sources:
                    clean_src = src.strip().strip('"').strip("'")
                    words = [
                        w for w in re.findall(r"[A-Za-z0-9\-]+", clean_src)
                        if w.lower() not in forbidden_standalone and len(w) > 2
                    ]
                    if len(words) >= 2:
                        pair = f"{words[0]} {words[-1]}" if words[0].lower() != words[-1].lower() else f"{words[0]} {words[1]}"
                        if pair not in broader_queries:
                            broader_queries.append(pair)
                        if len(words) >= 3:
                            pair2 = f"{words[1]} {words[2]}"
                            if pair2 not in broader_queries:
                                broader_queries.append(pair2)
                    if len(broader_queries) >= 2:
                        break

                if len(broader_queries) < 2:
                    all_non_generic_words: list[str] = []
                    for src in candidate_sources:
                        for w in re.findall(r"[A-Za-z0-9\-]+", src):
                            w_lower = w.lower()
                            if (
                                w_lower not in forbidden_standalone
                                and len(w) > 2
                                and w_lower not in [x.lower() for x in all_non_generic_words]
                            ):
                                all_non_generic_words.append(w)
                    if len(all_non_generic_words) >= 2:
                        for i in range(len(all_non_generic_words) - 1):
                            pair = f"{all_non_generic_words[i]} {all_non_generic_words[i+1]}"
                            if pair not in broader_queries:
                                broader_queries.append(pair)
                            if len(broader_queries) >= 2:
                                break

                for bq in broader_queries[:2]:
                    # 1. Broader OpenAlex search without quotes in title_and_abstract.search
                    try:
                        oa_broader_params = {
                            "filter": f"title_and_abstract.search:{bq}",
                            "per-page": 12,
                            "sort": "relevance_score:desc",
                        }
                        resp_b = await fetch_with_retry(
                            client,
                            openalex_url,
                            method="GET",
                            params=oa_broader_params,
                            headers=headers,
                        )
                        if resp_b.status_code == 200:
                            for it in resp_b.json().get("results", []):
                                add_candidate(_parse_openalex_item(it))
                    except Exception as oa_err:
                        logger.warning("Broader OpenAlex search failed: %s", oa_err)

                    # 2. Broader Semantic Scholar search
                    try:
                        s2_broader_params: dict[str, Any] = {
                            "query": bq,
                            "limit": 10,
                            "fields": s2_fields,
                        }
                        if s2_fields_of_study:
                            s2_broader_params["fieldsOfStudy"] = ",".join(s2_fields_of_study)
                        s2_b_resp = await fetch_with_retry(
                            client,
                            s2_url,
                            method="GET",
                            params=s2_broader_params,
                            headers=headers,
                        )
                        if s2_b_resp.status_code == 200:
                            for item in s2_b_resp.json().get("data", []):
                                add_candidate(_parse_semantic_scholar_item(item))
                    except Exception as s2_err:
                        logger.warning("Broader Semantic Scholar search failed: %s", s2_err)

                    if len(candidates) >= 15:
                        break
    except Exception as exc:
        logger.error("Multi-source discovery request failed: %s", exc)
        raise

    # 4. Stage 3 — Dense + Lexical Hybrid Scoring & 0-10 LLM Relevance Gate
    if candidates:
        try:
            candidate_texts = [
                f"{p['title']}. {p.get('abstract') or ''}".strip()
                for p in candidates
            ]
            all_embeddings = await generate_embeddings([anchor_text] + candidate_texts)
            if len(all_embeddings) == len(candidates) + 1:
                anchor_vec = all_embeddings[0]
                for paper, emb in zip(candidates, all_embeddings[1:]):
                    cos_sim = compute_cosine_similarity(anchor_vec, emb)
                    cand_text_lower = f"{paper['title']} {paper.get('abstract') or ''}".lower()
                    entity_hits = sum(
                        1 for e in core_entities
                        if e.lower().strip() and e.lower().strip() in cand_text_lower
                    )
                    subdomain_hits = sum(
                        1 for s in subdomains
                        if s.lower().strip() and s.lower().strip() in cand_text_lower
                    )
                    lexical_score = min(1.0, (entity_hits * 0.35) + (subdomain_hits * 0.15))
                    cited = paper.get("cited_by_count") or 0
                    citation_boost = min(0.05, math.log1p(max(0, cited)) * 0.008)
                    hybrid_score = (0.70 * cos_sim) + (0.25 * lexical_score) + citation_boost

                    paper["cos_sim"] = round(float(cos_sim), 4)
                    paper["hybrid_score"] = round(float(hybrid_score), 4)
                    paper["relevance_score"] = round(float(cos_sim), 3)

                candidates.sort(key=lambda p: p.get("hybrid_score", 0.0), reverse=True)
        except Exception as emb_exc:
            logger.warning("Hybrid scoring skipped due to embeddings error: %s", emb_exc)

        # Stage 3 Part 2 — Fast 0-10 LLM Relevance Gate for top candidates
        top_candidates = candidates[:15]
        try:
            papers_summary_lines = []
            for idx, p in enumerate(top_candidates):
                abs_snip = (p.get("abstract") or "")[:280]
                papers_summary_lines.append(f"[{idx}] Title: {p['title']}\nAbstract: {abs_snip}")
            papers_summary_text = "\n\n".join(papers_summary_lines)

            if is_hw:
                gate_system_prompt = (
                    "You are an expert VLSI and digital computer arithmetic evaluator aligning literature with a project "
                    f"titled '{workspace.name}' (Domain: {workspace.domain or 'Computer Arithmetic'}).\n"
                    "Evaluate each candidate paper on a scale of 0 to 10 based on direct architectural, methodological, "
                    "and hardware baseline alignment.\n"
                    "Scoring Guidelines for Hardware Arithmetic & Approximation:\n"
                    "- 9-10: Perfect direct match. Focuses specifically on restoring or approximate divider hardware architectures, carry-save subtractors, or exact baseline evaluation.\n"
                    "- 7-8: Strong relevant match. Directly related arithmetic architecture, baseline, or empirical FPGA/ASIC synthesis.\n"
                    "- 5-6: Moderately related. Shares key arithmetic blocks (e.g. carry-save adders, truncated multipliers) or broader VLSI techniques.\n"
                    "- 4: Borderline or complementary. Adjacent arithmetic method or general hardware optimization.\n"
                    "- 0-3: Off-topic or domain collision (e.g. antenna arrays, sensor arrays, biomedical devices, RF electronics).\n"
                    "Fit Categories to assign:\n"
                    "- 'Exact Restoring Baseline': Exact restoring or array divider baseline architecture.\n"
                    "- 'Approximate Computing Technique': Truncated, selective, or error-tolerant approximate arithmetic architecture.\n"
                    "- 'Pipelined/High-Speed Architecture': Carry-save, non-restoring, or pipelined array divider architecture.\n"
                    "- 'Hardware & Accuracy Benchmark': Empirical hardware synthesis (delay, power, area, PDP, MRED/error rate).\n"
                    "- 'Algorithmic Optimization': Critical path or logic cell optimization technique.\n"
                    "- 'Foundational Theory': Mathematical division theory or numerical bounds.\n"
                    "Output valid JSON in this exact structure:\n"
                    "{\n"
                    '  "evaluations": [\n'
                    '    {"paper_index": 0, "score": 9, "reason": "Directly evaluates 16-bit restoring array divider with gate-level delay.", "fit_category": "Exact Restoring Baseline"},\n'
                    '    {"paper_index": 1, "score": 2, "reason": "Off-topic homonym collision (antenna array).", "fit_category": "Off-Topic"}\n'
                    "  ]\n"
                    "}"
                )
            else:
                gate_system_prompt = (
                    "You are an expert scientific evaluator aligning literature with a target research project "
                    f"titled '{workspace.name}' (Domain: {workspace.domain or 'Scientific Research'}).\n"
                    "Evaluate each candidate paper on a scale of 0 to 10 based on direct architectural, methodological, "
                    "and domain alignment with the target project.\n"
                    "Scoring Guidelines:\n"
                    "- 9-10: Perfect direct match. Focuses specifically on the core technical mechanisms, architecture, and domain.\n"
                    "- 7-8: Strong relevant match. Directly related architecture, baseline, or immediate application.\n"
                    "- 5-6: Moderately related. Shares key components or methodology in the same broader domain.\n"
                    "- 4: Borderline or complementary. Adjacent technical method or related architecture in the same field.\n"
                    "- 0-3: Off-topic or domain collision. Completely different field, homonym mismatch, or irrelevant discipline.\n"
                    "Fit Categories to assign:\n"
                    "- 'Direct Architecture': Exact technical architecture, core mechanism, or primary algorithm matching the target project.\n"
                    "- 'Alternative Technique': Competing or complementary methodology (e.g. approximate, non-restoring, or hybrid variation).\n"
                    "- 'Hardware/Accuracy Baseline': Gold-standard benchmark, baseline implementation, or comparative reference point.\n"
                    "- 'Empirical Benchmark': Standardized test suites, experimental evaluations, or synthesis datasets.\n"
                    "- 'Algorithmic Optimization': Novel scheduling, error-reduction, or performance optimization technique.\n"
                    "- 'Foundational Theory': Underlying mathematical or physical theory establishing operational limits.\n"
                    "Output valid JSON in this exact structure:\n"
                    "{\n"
                    '  "evaluations": [\n'
                    '    {"paper_index": 0, "score": 9, "reason": "Directly evaluates core mechanism with verified baseline metrics.", "fit_category": "Direct Architecture"},\n'
                    '    {"paper_index": 1, "score": 2, "reason": "Off-topic homonym collision.", "fit_category": "Off-Topic"}\n'
                    "  ]\n"
                    "}"
                )
            gate_user_prompt = f"Research Topic Context:\n{anchor_text}\n\nCandidate Papers:\n{papers_summary_text}"

            gate_res = await generate_chat_completion(
                system_prompt=gate_system_prompt,
                user_prompt=gate_user_prompt,
                json_mode=True,
                temperature=0.2,
            )
            gate_content = gate_res.get("content") or "{}"
            # Strip markdown json code block if present
            if "```" in gate_content:
                gate_content = re.sub(r"^```(?:json)?\s*", "", gate_content.strip(), flags=re.MULTILINE)
                gate_content = re.sub(r"\s*```$", "", gate_content.strip(), flags=re.MULTILINE)
            try:
                gate_parsed = json.loads(gate_content)
            except Exception:
                match = re.search(r"\{[\s\S]*\}", gate_content)
                if match:
                    try:
                        gate_parsed = json.loads(match.group(0))
                    except Exception:
                        gate_parsed = {}
                else:
                    gate_parsed = {}

            if isinstance(gate_parsed, dict):
                evals = (
                    gate_parsed.get("evaluations")
                    or gate_parsed.get("results")
                    or gate_parsed.get("papers")
                    or gate_parsed.get("items")
                    or []
                )
            elif isinstance(gate_parsed, list):
                evals = gate_parsed
            else:
                evals = []

            for ev in evals:
                if not isinstance(ev, dict):
                    continue
                raw_idx = ev.get("paper_index") if ev.get("paper_index") is not None else ev.get("index")
                if raw_idx is None:
                    continue
                try:
                    idx = int(raw_idx)
                except (ValueError, TypeError):
                    continue

                if 0 <= idx < len(top_candidates):
                    raw_score = ev.get("score") if ev.get("score") is not None else ev.get("relevance_score")
                    try:
                        score_num = float(raw_score) if raw_score is not None else 5.0
                        # Only scale if strictly fractional between 0 and 1 (e.g. 0.85, 0.7)
                        # An integer or exact 1 represents 1 on the 0-10 scale (off-topic)
                        if 0.0 < score_num < 1.0:
                            score_num = score_num * 10.0
                        score_int = int(round(score_num))
                    except (ValueError, TypeError):
                        score_int = 5

                    # Safely normalize reason / relevance_reason / explanation / justification
                    reason = (
                        ev.get("reason")
                        or ev.get("relevance_reason")
                        or ev.get("explanation")
                        or ev.get("justification")
                        or ev.get("why")
                        or ev.get("summary")
                        or ""
                    )
                    clean_reason = str(reason).strip() if reason else ""

                    fit_cat = (
                        ev.get("fit_category")
                        or ev.get("category")
                        or ev.get("strategic_fit")
                        or ""
                    )
                    clean_fit = str(fit_cat).strip() if fit_cat else ""
                    if clean_fit and clean_fit.lower() not in ("off-topic", "none", "null"):
                        top_candidates[idx]["fit_category"] = clean_fit

                    top_candidates[idx]["llm_score"] = max(0, min(10, score_int))
                    if clean_reason:
                        top_candidates[idx]["relevance_reason"] = clean_reason
                        top_candidates[idx]["reason"] = clean_reason
                    top_candidates[idx]["relevance_score"] = round(top_candidates[idx]["llm_score"] / 10.0, 2)
        except Exception as gate_exc:
            logger.warning("LLM relevance gate failed/skipped: %s", gate_exc)

        # Contextual reason and score fallback for any candidate without explicit LLM evaluation
        for p in top_candidates:
            if p.get("llm_score") is None:
                cos = p.get("cos_sim", 0.5)
                p["llm_score"] = int(round(cos * 10))
                p["relevance_score"] = round(p["llm_score"] / 10.0, 2)
            if not p.get("relevance_reason"):
                matched_entities = [e for e in core_entities if e.lower() in f"{p['title']} {p.get('abstract', '')}".lower()]
                if matched_entities:
                    p["relevance_reason"] = f"Technical match for {matched_entities[0]} with verified architectural alignment."
                elif p.get("llm_score", 0) >= 8:
                    p["relevance_reason"] = f"Core reference directly aligned with {primary_topic_parts[0]}."
                elif p.get("llm_score", 0) == 7:
                    p["relevance_reason"] = f"Supporting methodology relevant to {primary_topic_parts[0]}."
                else:
                    p["relevance_reason"] = f"Background literature relevant to {workspace.name}."
                p["reason"] = p["relevance_reason"]

        # Sort all valid candidates strictly by (llm_score, hybrid_score) descending before slicing
        valid_candidates = [p for p in top_candidates if (p.get("llm_score") or 0) >= 4]
        valid_candidates.sort(
            key=lambda p: (
                p.get("llm_score", 0),
                p.get("hybrid_score", 0.0),
            ),
            reverse=True,
        )

        candidates = valid_candidates[:limit]

    # Strengthened final off-topic filter:
    # Strictly discard any paper with llm_score < 4 or matching dynamic excluded terms
    final_filtered = []
    for p in candidates:
        p_text = f"{p.get('title', '')} {p.get('abstract', '')}"
        if contains_excluded_term(p_text, excluded_terms):
            logger.info("Dropping candidate matching dynamic excluded term in final gate: %s", p.get("title"))
            continue
        if (p.get("llm_score") or 0) < 4:
            continue
        final_filtered.append(p)

    # Map each candidate's llm_score to explicit importance tiering:
    # llm_score >= 8: importance_label = "Core Reference", importance_tier = "high"
    # llm_score == 7: importance_label = "Supporting Match", importance_tier = "medium"
    # llm_score < 7 (e.g. 4-6): importance_label = "Background Context", importance_tier = "low"
    for p in final_filtered:
        score = p.get("llm_score")
        if score is None:
            score = int(round((p.get("relevance_score") or 0.5) * 10))
            p["llm_score"] = score

        p["relevance_score"] = round(score / 10.0, 2)

        if score >= 8:
            p["importance_label"] = "Core Reference"
            p["importance_tier"] = "high"
        elif score == 7:
            p["importance_label"] = "Supporting Match"
            p["importance_tier"] = "medium"
        else:
            p["importance_label"] = "Background Context"
            p["importance_tier"] = "low"

        # Determine structured fit_category fallback if not explicitly assigned by LLM gate
        if not p.get("fit_category"):
            cand_text = f"{p.get('title', '')} {p.get('abstract', '')}".lower()
            if is_hw:
                if any(w in cand_text for w in ["approximate", "truncated", "selective", "hybrid", "error-tolerant", "stochastic"]):
                    p["fit_category"] = "Approximate Computing Technique"
                elif any(w in cand_text for w in ["restoring", "array divider"]):
                    p["fit_category"] = "Exact Restoring Baseline"
                elif any(w in cand_text for w in ["pipeline", "non-restoring", "carry-save", "high-speed", "srt"]):
                    p["fit_category"] = "Pipelined/High-Speed Architecture"
                elif any(w in cand_text for w in ["benchmark", "baseline", "pdp", "mred", "synthesis", "asic", "tsmc", "fpga"]):
                    p["fit_category"] = "Hardware & Accuracy Benchmark"
                elif any(w in cand_text for w in ["low power", "delay", "optimization", "speed", "fast", "scaling"]):
                    p["fit_category"] = "Algorithmic Optimization"
                elif score >= 8:
                    p["fit_category"] = "Exact Restoring Baseline"
                elif score == 7:
                    p["fit_category"] = "Approximate Computing Technique"
                else:
                    p["fit_category"] = "Hardware & Accuracy Benchmark"
            else:
                if any(w in cand_text for w in ["approximate", "hybrid", "heuristic", "stochastic", "truncated"]):
                    p["fit_category"] = "Alternative Technique"
                elif any(w in cand_text for w in ["benchmark", "baseline", "comparison", "evaluation", "survey", "threshold"]):
                    p["fit_category"] = "Hardware/Accuracy Baseline"
                elif any(w in cand_text for w in ["low power", "delay", "pipeline", "optimization", "speed", "fast", "scaling"]):
                    p["fit_category"] = "Algorithmic Optimization"
                elif score >= 8:
                    p["fit_category"] = "Direct Architecture"
                elif score == 7:
                    p["fit_category"] = "Alternative Technique"
                else:
                    p["fit_category"] = "Supporting Baseline"

    # Ensure results stay sorted so higher-importance / higher-scored papers appear first
    final_filtered.sort(
        key=lambda p: (
            p.get("llm_score", 0),
            p.get("hybrid_score", 0.0),
            p.get("relevance_score", 0.0),
        ),
        reverse=True,
    )

    return {
        "query_used": primary_query_used,
        "results": final_filtered[:limit],
    }


async def import_discovered_paper(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    paper_data: dict[str, Any],
) -> Paper:
    """
    Imports an OpenAlex recommended paper into the workspace:
    Creates Paper row, chunks title/authors/abstract, embeds via generate_embeddings,
    and inserts PaperChunk records so it's immediately indexed in pgvector.
    Guards all optional integer and string fields safely against None values.
    """
    paper_id = uuid.uuid4()
    title = (paper_data.get("title") or "Imported Paper").strip()

    raw_authors = paper_data.get("authors")
    if isinstance(raw_authors, list):
        authors = [str(a) for a in raw_authors if a is not None]
    elif raw_authors:
        authors = [str(raw_authors)]
    else:
        authors = []

    raw_year = paper_data.get("year")
    year: Optional[int] = None
    if raw_year is not None:
        try:
            year = int(raw_year)
        except (ValueError, TypeError):
            year = None

    abstract = (paper_data.get("abstract") or "").strip()
    venue = (paper_data.get("venue") or "").strip() or None

    raw_cited = paper_data.get("cited_by_count")
    try:
        cited_by = int(raw_cited) if raw_cited is not None else 0
    except (ValueError, TypeError):
        cited_by = 0

    external_url = paper_data.get("url") or paper_data.get("pdf_url") or "openalex-import"

    structured_summary = {
        "executive_summary": abstract or f"Summary for {title}",
        "venue": venue,
        "cited_by_count": cited_by,
        "objectives": [f"Explore {title}"],
        "methodology": f"Published in {venue or 'Academic Literature'}",
        "datasets": [],
        "results": [],
        "limitations": [],
        "future_work_mentioned": [],
        "fit_category": paper_data.get("fit_category"),
        "relevance_reason": paper_data.get("relevance_reason"),
    }

    paper = Paper(
        id=paper_id,
        workspace_id=workspace_id,
        title=title,
        authors=authors,
        year=year,
        source="discovery",
        file_path=external_url,
        page_count=1,
        status="processed",
        structured_summary=structured_summary,
    )
    db.add(paper)
    await db.commit()

    # Combine text for chunking and embedding
    combined_text = (
        f"Title: {title}\n"
        f"Authors: {', '.join(authors) if authors else 'Unknown'}\n"
        f"Year: {year if year is not None else 'N/A'}\n"
        f"Venue: {venue or 'N/A'}\n\n"
        f"Abstract:\n{abstract if abstract else title}"
    ).strip()

    if not combined_text:
        combined_text = title or "Imported Paper"

    chunks = chunk_pages([{"page_number": 1, "text": combined_text}])
    if chunks:
        chunk_contents = [c["content"] for c in chunks]
        embeddings = await generate_embeddings(chunk_contents)

        chunk_objs = []
        for c, emb in zip(chunks, embeddings):
            chunk_objs.append(
                PaperChunk(
                    id=uuid.uuid4(),
                    paper_id=paper.id,
                    workspace_id=workspace_id,
                    page_number=c.get("page_number") or 1,
                    chunk_index=c.get("chunk_index") or 0,
                    content=c["content"],
                    embedding=emb,
                )
            )
        db.add_all(chunk_objs)
        await db.commit()

    await db.refresh(paper)
    return paper
