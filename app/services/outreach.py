"""Outreach email generation.

PLACEHOLDER: Uses templates. Replace with LLM-based generation for production.
"""

from __future__ import annotations

from app.schemas import Candidate, Lang, OutreachResponse, Tone

TEMPLATES_EN = {
    Tone.professional: (
        "Reducing empty miles on your {city} lane",
        (
            "Hi {contact},\n\n"
            "I'm reaching out from Einride regarding a potential backhaul opportunity "
            "on our Gothenburg\u2013Stockholm electric truck corridor.\n\n"
            "{company} in {city} is well-positioned along our return route, with only "
            "{detour_min:.0f} minutes of additional driving time. By utilizing our "
            "available capacity on the return leg, we estimate a CO\u2082 reduction of "
            "{co2_saved_kg:.0f} kg per trip.\n\n"
            "Our analysis shows a strong route-match fit ({feasibility:.0%} feasibility score) "
            "for your facility. I'd welcome the chance to discuss how we can turn empty "
            "miles into shared value.\n\n"
            "Would you have 15 minutes this week for a quick call?\n\n"
            "Best regards,\n{{Sender}}"
        ),
    ),
    Tone.concise: (
        "Backhaul opportunity \u2014 {city} \u2194 Gothenburg",
        (
            "Hi {contact},\n\n"
            "Einride runs electric trucks Gothenburg\u2013Stockholm daily. "
            "Your {city} facility is {detour_min:.0f} min off our return route.\n\n"
            "Potential: {co2_saved_kg:.0f} kg CO\u2082 saved/trip, "
            "{feasibility:.0%} route fit.\n\n"
            "Interested in a quick chat?\n\n"
            "{{Sender}}"
        ),
    ),
    Tone.sustainability_led: (
        "Cut {co2_saved_kg:.0f} kg CO\u2082 per shipment \u2014 backhaul partnership",
        (
            "Hi {contact},\n\n"
            "Every empty truck on Swedish roads adds unnecessary carbon to our shared "
            "atmosphere. Einride's electric fleet runs the Gothenburg\u2013Stockholm "
            "corridor daily \u2014 and our return trucks have capacity.\n\n"
            "{company} in {city} sits just {detour_min:.0f} minutes from our route. "
            "By filling that return leg together, we can eliminate an estimated "
            "{co2_saved_kg:.0f} kg of CO\u2082 per trip while reducing your transport costs.\n\n"
            "That's real impact: fewer empty miles, lower emissions, "
            "better economics for both sides.\n\n"
            "I'd love to explore this with you. Are you free for a short call?\n\n"
            "Best regards,\n{{Sender}}"
        ),
    ),
}

TEMPLATES_SV = {
    Tone.professional: (
        "Minska tomkörning på er {city}-sträcka",
        (
            "Hej {contact},\n\n"
            "Jag kontaktar er från Einride angående en potentiell returlast-möjlighet "
            "på vår elektriska lastbilskorridor Göteborg\u2013Stockholm.\n\n"
            "{company} i {city} ligger strategiskt längs vår returrutt, med bara "
            "{detour_min:.0f} minuters extra körtid. Genom att utnyttja vår lediga "
            "kapacitet på returen uppskattar vi en CO\u2082-reduktion på "
            "{co2_saved_kg:.0f} kg per resa.\n\n"
            "Vår analys visar en stark ruttmatchning ({feasibility:.0%} genomförbarhet) "
            "för er anläggning. Jag välkomnar möjligheten att diskutera hur vi kan "
            "omvandla tomma mil till delat värde.\n\n"
            "Har ni 15 minuter denna vecka för ett kort samtal?\n\n"
            "Med vänliga hälsningar,\n{{Avsändare}}"
        ),
    ),
    Tone.concise: (
        "Returlast-möjlighet \u2014 {city} \u2194 Göteborg",
        (
            "Hej {contact},\n\n"
            "Einride kör elektriska lastbilar Göteborg\u2013Stockholm dagligen. "
            "Er anläggning i {city} ligger {detour_min:.0f} min från vår returrutt.\n\n"
            "Potential: {co2_saved_kg:.0f} kg CO\u2082 sparas/resa, "
            "{feasibility:.0%} ruttmatchning.\n\n"
            "Intresserade av ett kort samtal?\n\n"
            "{{Avsändare}}"
        ),
    ),
    Tone.sustainability_led: (
        "Spara {co2_saved_kg:.0f} kg CO\u2082 per leverans \u2014 returlastsamarbete",
        (
            "Hej {contact},\n\n"
            "Varje tom lastbil på svenska vägar tillför onödigt koldioxid. "
            "Einrides elflotta trafikerar sträckan Göteborg\u2013Stockholm dagligen "
            "\u2014 och våra returbilar har kapacitet.\n\n"
            "{company} i {city} ligger bara {detour_min:.0f} minuter från vår rutt. "
            "Genom att fylla returen tillsammans kan vi eliminera uppskattningsvis "
            "{co2_saved_kg:.0f} kg CO\u2082 per resa och samtidigt sänka era transportkostnader.\n\n"
            "Det är verklig påverkan: färre tomma mil, lägre utsläpp, "
            "bättre ekonomi för båda parter.\n\n"
            "Jag vill gärna utforska detta med er. Har ni tid för ett kort samtal?\n\n"
            "Med vänliga hälsningar,\n{{Avsändare}}"
        ),
    ),
}


def generate_outreach(candidate: Candidate, tone: Tone, lang: Lang) -> OutreachResponse:
    templates = TEMPLATES_SV if lang == Lang.SV else TEMPLATES_EN
    subject_tpl, body_tpl = templates.get(tone, templates[Tone.professional])

    contact_name = "there"
    if candidate.contact and candidate.contact.name:
        contact_name = candidate.contact.name.split()[0]

    fmt = {
        "company": candidate.name,
        "city": candidate.city or "your area",
        "contact": contact_name,
        "detour_min": candidate.detour.detour_min,
        "co2_saved_kg": candidate.rank.co2_saved_kg,
        "feasibility": candidate.rank.feasibility,
    }

    return OutreachResponse(
        subject=subject_tpl.format(**fmt),
        body=body_tpl.format(**fmt),
    )
