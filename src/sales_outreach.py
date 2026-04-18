"""
sales_outreach.py — Personalized sales message generator for Einride backhaul prospects.

Takes a candidate row from backhaul_candidates.csv together with its SniLoadResult
(live freight ads from the mock loadboard) and generates a concise, personalized
outreach email via the Gemini API.

Usage:
    Set your API key in the .env file in the root directory:
        GEMINI_API_KEY=your_key_here

    Then run:
        uv run python src/sales_outreach.py

    Or import and call generate_outreach_messages() from a pipeline script.
"""

from __future__ import annotations

import csv
import os
import textwrap
from dataclasses import dataclass
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()  # Automatically loads environment variables from the .env file

from loadboard_api import LoadAd, SniLoadResult, query_and_process

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Universal LLM Configuration (defaults to Gemini if not specified in .env)
MODEL = os.environ.get("LLM_MODEL", "gemini-2.0-flash")
BASE_URL = os.environ.get("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")

DATA_FILE = Path(__file__).parent.parent / "data" / "backhaul_candidates.csv"

# Einride value propositions injected into every prompt — keeps the LLM on-brand
_EINRIDE_VALUE_PROPS = """
- Zero direct emissions: Einride operates battery-electric autonomous trucks (AETs)
- Backhaul opportunity: Einride's trucks return empty from Stockholm to Gothenburg on E20 — your load fills that gap
- Cost advantage: utilising otherwise empty miles means competitive rates per km
- Proven partners on this exact route: DB Schenker (Jönköping), Volvo Cars, Scania, Apotea
- Sustainability reporting: every tonne moved with Einride reduces the shipper's Scope 3 emissions
""".strip()

_FEW_SHOT_EXAMPLES = """
1. Warehouse Expansion (HIGH QUALITY)
Subject: Supporting your new distribution capacity between Stockholm and Gothenburg
Hi [Name],
We noticed that you recently expanded your warehouse operations in [Location]. This typically leads to increased outbound distribution flows, especially across key corridors like Stockholm–Gothenburg.
At the same time, we currently have recurring return capacity on this route that could support part of this flow — particularly for non-urgent or flexible shipments.
This could help reduce both transport costs and emissions without changing your core logistics setup.
Would you be open to exploring if this fits your upcoming distribution needs?

2. Hiring Signal (SMART & SUBTLE)
Subject: A quick thought on your growing logistics operations
Hi [Name],
I saw that your team is currently hiring for logistics roles, which often signals increasing operational complexity or volume.
We’re currently running regular freight capacity between Stockholm and Gothenburg, and in many cases like yours, we can support part of that growth with flexible return capacity.
Instead of committing to additional fixed capacity, some companies use this as a way to absorb peak demand more efficiently.
Would it make sense to have a quick look at whether this could support your current setup?

3. Sustainability Angle (VERY EINRIDE-FIT)
Subject: Reducing emissions on your Stockholm–Gothenburg transport
Hi [Name],
I came across your sustainability initiatives, particularly your focus on reducing logistics-related emissions.
We’re currently operating electric freight routes between Stockholm and Gothenburg, with available return capacity that can be used without disrupting existing supply chains.
For companies with similar goals, this has been an effective way to reduce emissions on specific lanes without requiring a full logistics redesign.
Would you be open to exploring if this could apply to your current transport flows?

4. Cluster Opportunity (THIS IS YOUR WOW)
Subject: A shared logistics opportunity in [Region]
Hi [Name],
We’ve identified a growing cluster of logistics activity in the [Norrköping / Jönköping] area, where multiple companies are increasing outbound shipments toward Gothenburg.
Based on this, we see an opportunity to combine smaller flows into a shared transport solution using existing return capacity.
This typically allows companies to access more efficient transport without needing full truck volumes individually.
We believe your operations could fit well into this setup.
Would you be open to a quick discussion to explore this?

5. Direct Opportunity Framing (STRONGEST)
Subject: Available capacity for your Stockholm–Gothenburg flow
Hi [Name],
We currently have available return capacity between Stockholm and Gothenburg on a recurring basis.
Based on your operations in [Location / Industry], this could potentially support part of your existing transport needs — especially for flexible or non-time-critical shipments.
Rather than introducing a new logistics setup, this works as an extension of your current flows, using capacity that is already in motion.
Would it be worth a quick conversation to see if there’s a fit?
""".strip()


# SNI → plain-English industry label for the prompt
_SNI_LABELS: dict[str, str] = {
    "49": "road freight / 3PL",
    "52": "warehousing & storage",
    "29": "automotive manufacturing",
    "46": "wholesale distribution",
    "28": "industrial machinery",
    "10": "food & beverage manufacturing",
    "20": "chemical manufacturing",
}


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

@dataclass
class Prospect:
    """A single backhaul candidate from backhaul_candidates.csv."""
    company: str
    city: str
    lat: float
    lon: float
    sni_code: str
    facility_type: str
    facility_area_m2: int
    detour_min: int
    freight_type: str
    compatible: bool
    score: int


@dataclass
class OutreachResult:
    """Generated sales message for one prospect."""
    prospect: Prospect
    sni_result: SniLoadResult
    message: str


# ---------------------------------------------------------------------------
# CSV loader
# ---------------------------------------------------------------------------

def load_prospects(csv_path: Path = DATA_FILE) -> list[Prospect]:
    """Load and parse backhaul_candidates.csv into Prospect objects."""
    prospects = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not row["company"]:
                continue
            prospects.append(Prospect(
                company=row["company"],
                city=row["city"],
                lat=float(row["lat"]),
                lon=float(row["lon"]),
                sni_code=row["sni_code"],
                facility_type=row["facility_type"],
                facility_area_m2=int(row["facility_area_m2"]),
                detour_min=int(row["detour_min"]),
                freight_type=row["freight_type"],
                compatible=row["compatible"].lower() == "true",
                score=int(row["score"]),
            ))
    return prospects


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------

def _build_prompt(prospect: Prospect, sni_result: SniLoadResult) -> str:
    """Construct a detailed, data-rich prompt for the LLM."""
    division = sni_result.sni_code.split(".")[0]
    industry_label = _SNI_LABELS.get(division, "logistics")

    # Summarise the live ads that fit in an Einride truck
    if sni_result.ads:
        ad_lines = "\n".join(
            f"  • {ad.cargo_description}: {ad.weight_kg:,} kg, "
            f"{ad.volume_m3} m³, pickup {ad.pickup_city} → Gothenburg, "
            f"payout ~{ad.price_sek:,} SEK"
            for ad in sni_result.ads[:3]          # show max 3 to keep prompt concise
        )
        ad_summary = (
            f"{sni_result.ad_count} compatible load(s) active on the corridor today:\n"
            f"{ad_lines}"
        )
    else:
        ad_summary = (
            "No loads currently active on the loadboard for this SNI segment, "
            "but the corridor is a strong match for their industry profile."
        )

    return textwrap.dedent(f"""
        You are a sharp, consultative sales representative for Einride — the Swedish
        electric autonomous freight company. Write a personalized outreach email to
        the logistics or supply-chain manager at the prospect below.

        Use the following examples to guide your tone, structure, and angle:
        {_FEW_SHOT_EXAMPLES}

        RULES:
        - Maximum 150 words (body only, no subject line needed).
        - Tone: confident, data-driven, not pushy. Avoid generic buzzwords.
        - Reference at least ONE specific data point from the prospect context.
        - Reference at least ONE specific active load ad if available.
        - Close with a single, low-friction call to action (e.g. a 20-minute call).
        - Do NOT fabricate facts. Only use the data provided.

        PROSPECT:
        - Company: {prospect.company}
        - City: {prospect.city}
        - Industry: {industry_label} (SNI {prospect.sni_code})
        - Facility: {prospect.facility_type}, {prospect.facility_area_m2:,} m²
        - Freight type: {prospect.freight_type}
        - Detour from Einride's E20 route to reach them: {prospect.detour_min} minutes


        LIVE LOADBOARD DATA:
        {ad_summary}

        EINRIDE VALUE PROPOSITIONS:
        {_EINRIDE_VALUE_PROPS}

        Write the email body now:
    """).strip()



# ---------------------------------------------------------------------------
# LLM API call
# ---------------------------------------------------------------------------

def _call_llm(prompt: str, client: OpenAI) -> str:
    """Send a prompt to the LLM and return the generated text."""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.8,
        max_tokens=300,
    )
    content = response.choices[0].message.content
    return content.strip() if content else "Error: Model returned an empty response."


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_outreach_messages(
    prospects: list[Prospect],
    sni_results: list[SniLoadResult],
    api_key: str = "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",
    min_score: int = 40,
    compatible_only: bool = True,
) -> list[OutreachResult]:
    """
    Generate personalized Einride sales emails for a list of backhaul prospects.

    Args:
        prospects:       List of Prospect objects.
        sni_results:     List of SniLoadResult objects from the loadboard API.
        api_key:         LLM API key. Defaults to the hardcoded Groq key.
        min_score:       Only generate messages for prospects above this score.
        compatible_only: If True, skip incompatible freight types (food/pharma/hazmat).

    Returns:
        List of OutreachResult objects, one per qualifying prospect, sorted by
        prospect score descending.
    """
    api_key = api_key or os.environ.get("LLM_API_KEY")
    if not api_key:
        raise ValueError(
            "LLM API key required. Set LLM_API_KEY env var or pass api_key=."
        )

    # By using the standard OpenAI client, we can connect to Groq, OpenRouter, etc.
    client = OpenAI(
        api_key=api_key,
        base_url=BASE_URL,
        default_headers={
            "HTTP-Referer": "http://localhost",
            "X-Title": "Einride Backhaul Hackathon",
        }
    )

    # Filter to high-value, compatible candidates
    qualifying = [
        p for p in prospects
        if p.score >= min_score and (not compatible_only or p.compatible)
    ]
    qualifying.sort(key=lambda p: p.score, reverse=True)

    # Map the pre-fetched API results
    sni_map: dict[str, SniLoadResult] = {
        r.sni_code: r for r in sni_results
    }

    results: list[OutreachResult] = []
    for prospect in qualifying:
        sni_result = sni_map.get(prospect.sni_code) or SniLoadResult(
            sni_code=prospect.sni_code, ads=[]
        )
        prompt = _build_prompt(prospect, sni_result)
        message = _call_llm(prompt, client)
        results.append(OutreachResult(
            prospect=prospect,
            sni_result=sni_result,
            message=message,
        ))

    return results


# ---------------------------------------------------------------------------
# __main__ — demo run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    api_key = os.environ.get("LLM_API_KEY")
    if not api_key or api_key == "your_actual_api_key_here":
        print("ERROR: Please open the .env file and set your LLM_API_KEY before running.")
        raise SystemExit(1)

    print("Loading prospects and fetching live loadboard ads...\n")
    prospects = load_prospects()
    
    # Batch-fetch loadboard ads for all unique SNI codes of qualifying prospects
    sni_codes = list({p.sni_code for p in prospects if p.score >= 40})
    sni_results = query_and_process(sni_codes)

    print("\nGenerating personalized outreach messages...\n")
    results = generate_outreach_messages(prospects, sni_results, min_score=40)

    for r in results:
        p = r.prospect
        print("=" * 65)
        print(f"  {p.company}  |  {p.city}  |  Score: {p.score}/100")
        print(f"  SNI {p.sni_code}  |  {r.sni_result.ad_count} matching load(s) today")
        print("=" * 65)
        print(r.message)
        print()
