// Mock backend data for Backhaul Copilot.
// Source: candidates_sample.csv (10 rows) + ranking via src/lib/backhaulRanker.ts
// (TypeScript port of rank_metrics.py). Each row is enriched with sales-style
// copy (description, evidence, outreach drafts) so the existing UI can render
// the CSV-driven candidates the same way as the previous mocks.

import {
  rankLead,
  scoreToFit,
  type ChargingNode,
  type DemandSignal,
  type Priority,
  type RankResult,
} from "@/lib/backhaulRanker";

export type Company = {
  id: string;
  name: string;
  city: string;
  industry: string;
  fitScore: number;
  confidence: "High" | "Medium" | "Low";
  tags: string[];
  shortDescription: string;
  whyMatch: string;
  evidence: { label: string; detail: string; source: string }[];
  estimatedPotential: string;
  salesAngle: string;
  sustainabilityRelevance: "High" | "Medium" | "Low";
  locationAlongRoute: "Origin" | "Mid-corridor" | "Destination";
  outreachDraftEN: { subject: string; body: string };
  outreachDraftSV: { subject: string; body: string };

  // --- Backend ranking output (port of rank_metrics.py) ---
  rank: RankResult;
  detourMin: number;       // raw detour from CSV (minutes)
  facilityType: string;    // warehouse, 3pl, manufacture, ...
  freightType: string;     // dry_van, food, pharma, ...
  sniCode: string;
  sniActivity: string;
  facilityAreaM2: number;
  source: "osm" | "seed";
};

// Raw CSV row + supplemental signals used by the ranker.
// `signals` and `weight_tons` are inferred (not in CSV) — they represent the
// upstream signal-mining pipeline that would normally feed BackhaulRanker.
type CsvRow = {
  id: string;
  name: string;
  city: string;
  lat: number;
  lng: number;
  sniCode: string;
  sniActivity: string;
  facilityType: string;
  facilityAreaM2: number;
  detourMin: number;
  freightType: string;
  compatible: boolean;
  source: "osm" | "seed";
  // Synthesised inputs for the ranker
  chargingNode: ChargingNode;
  weightTons: number;
  signals: DemandSignal[];
  capacityFit: number;
};

const CSV: CsvRow[] = [
  {
    id: "db-schenker-gbg",
    name: "DB Schenker",
    city: "Göteborg",
    lat: 57.682289,
    lng: 12.000923,
    sniCode: "52.25",
    sniActivity: "Service activities incidental to land transport",
    facilityType: "warehouse",
    facilityAreaM2: 12000,
    detourMin: 3.7,
    freightType: "dry_van",
    compatible: true,
    source: "osm",
    chargingNode: "dest",
    weightTons: 18,
    capacityFit: 0.7,
    signals: [
      { reliability: "official", recency: "new", specificity: "logistic" },
      { reliability: "official", recency: "new", specificity: "logistic" },
    ],
  },
  {
    id: "postnord-solna",
    name: "PostNord Sverige AB",
    city: "Solna",
    lat: 59.349473,
    lng: 18.009887,
    sniCode: "53.10",
    sniActivity: "Postal activities under universal service obligation",
    facilityType: "logistics hub",
    facilityAreaM2: 18000,
    detourMin: 5.0,
    freightType: "dry_van",
    compatible: true,
    source: "osm",
    chargingNode: "near",
    weightTons: 12,
    capacityFit: 0.6,
    signals: [
      { reliability: "official", recency: "new", specificity: "logistic" },
    ],
  },
  {
    id: "schenker-jkpg",
    name: "DB Schenker Terminal",
    city: "Jönköping",
    lat: 57.74,
    lng: 14.2,
    sniCode: "52.10",
    sniActivity: "Warehousing and storage",
    facilityType: "3pl",
    facilityAreaM2: 16000,
    detourMin: 21.0,
    freightType: "dry_van",
    compatible: true,
    source: "seed",
    chargingNode: "near",
    weightTons: 14,
    capacityFit: 0.6,
    signals: [
      { reliability: "official", recency: "new", specificity: "logistic" },
      { reliability: "rumor", recency: "new", specificity: "logistic" },
    ],
  },
  {
    id: "volvo-torslanda",
    name: "Volvo Cars Torslanda",
    city: "Göteborg",
    lat: 57.72,
    lng: 11.97,
    sniCode: "29.10",
    sniActivity: "Manufacture of motor vehicles",
    facilityType: "manufacture",
    facilityAreaM2: 60000,
    detourMin: 13.6,
    freightType: "dry_van",
    compatible: true,
    source: "seed",
    chargingNode: "dest",
    weightTons: 22,
    capacityFit: 0.85,
    signals: [
      { reliability: "official", recency: "new", specificity: "logistic" },
      { reliability: "official", recency: "new", specificity: "logistic" },
      { reliability: "official", recency: "new", specificity: "generic" },
    ],
  },
  {
    id: "scania-sodertalje",
    name: "Scania Södertälje",
    city: "Södertälje",
    lat: 59.19,
    lng: 17.63,
    sniCode: "29.10",
    sniActivity: "Manufacture of motor vehicles",
    facilityType: "manufacture",
    facilityAreaM2: 45000,
    detourMin: 8.8,
    freightType: "dry_van",
    compatible: true,
    source: "seed",
    chargingNode: "origin",
    weightTons: 20,
    capacityFit: 0.85,
    signals: [
      { reliability: "official", recency: "new", specificity: "logistic" },
      { reliability: "official", recency: "new", specificity: "logistic" },
    ],
  },
  {
    id: "ikea-eskilstuna",
    name: "IKEA Distribution Centre",
    city: "Eskilstuna",
    lat: 59.36,
    lng: 16.48,
    sniCode: "46.49",
    sniActivity: "Wholesale: consumer goods",
    facilityType: "warehouse",
    facilityAreaM2: 90000,
    detourMin: 56.2,
    freightType: "dry_van",
    compatible: true,
    source: "seed",
    chargingNode: "near",
    weightTons: 24,
    capacityFit: 0.85,
    signals: [
      { reliability: "official", recency: "new", specificity: "logistic" },
    ],
  },
  {
    id: "elgiganten-jkpg",
    name: "Elgiganten Central DC",
    city: "Jönköping",
    lat: 57.78,
    lng: 14.16,
    sniCode: "46.43",
    sniActivity: "Wholesale: consumer electronics",
    facilityType: "warehouse",
    facilityAreaM2: 35000,
    detourMin: 6.4,
    freightType: "dry_van",
    compatible: true,
    source: "seed",
    chargingNode: "near",
    weightTons: 16,
    capacityFit: 0.75,
    signals: [
      { reliability: "official", recency: "new", specificity: "logistic" },
    ],
  },
  {
    id: "axfood-jkpg",
    name: "Axfood DC",
    city: "Jönköping",
    lat: 57.77,
    lng: 14.13,
    sniCode: "46.39",
    sniActivity: "Wholesale: household goods (FMCG DCs)",
    facilityType: "warehouse",
    facilityAreaM2: 30000,
    detourMin: 7.1,
    freightType: "food",
    compatible: false,
    source: "seed",
    chargingNode: "near",
    weightTons: 0,
    capacityFit: 0,
    signals: [],
  },
  {
    id: "astrazeneca-sodertalje",
    name: "AstraZeneca Södertälje",
    city: "Södertälje",
    lat: 59.18,
    lng: 17.64,
    sniCode: "21.20",
    sniActivity: "Manufacture of pharmaceutical preparations",
    facilityType: "manufacture",
    facilityAreaM2: 55000,
    detourMin: 3.6,
    freightType: "pharma",
    compatible: false,
    source: "seed",
    chargingNode: "origin",
    weightTons: 0,
    capacityFit: 0,
    signals: [],
  },
  {
    id: "catena-norrkoping",
    name: "Catena Ingelsta",
    city: "Norrköping",
    lat: 58.57,
    lng: 16.15,
    sniCode: "52.10",
    sniActivity: "Warehousing and storage",
    facilityType: "3pl",
    facilityAreaM2: 40000,
    detourMin: 11.3,
    freightType: "dry_van",
    compatible: true,
    source: "seed",
    chargingNode: "near",
    weightTons: 14,
    capacityFit: 0.7,
    signals: [
      { reliability: "rumor", recency: "new", specificity: "logistic" },
      { reliability: "official", recency: "new", specificity: "generic" },
    ],
  },
];

// --- Sales-copy enrichment (one entry per CSV id) ----------------------------
// Generated to match the structure of the previous mocks so the UI keeps the
// same look/feel. Numbers are illustrative.
type Enrichment = {
  industry: string;
  tags: string[];
  shortDescription: string;
  whyMatch: string;
  evidence: { label: string; detail: string; source: string }[];
  estimatedPotential: string;
  salesAngle: string;
  sustainabilityRelevance: Company["sustainabilityRelevance"];
  locationAlongRoute: Company["locationAlongRoute"];
  outreachDraftEN: { subject: string; body: string };
  outreachDraftSV: { subject: string; body: string };
};

const ENRICH: Record<string, Enrichment> = {
  "db-schenker-gbg": {
    industry: "Logistics & 3PL",
    tags: ["3PL", "Cross-dock", "West coast", "Dry van"],
    shortDescription:
      "Major Schenker terminal at the gateway to Gothenburg port — daily eastbound consolidation flows.",
    whyMatch:
      "Schenker's Mölndalsvägen terminal aggregates outbound freight toward Stockholm/Mälardalen. A short 3.7 min detour from the corridor and a destination-side charging node makes this an ideal anchor stop.",
    evidence: [
      { label: "Detour", detail: "+3.7 min off the E20 corridor", source: "OSRM routing" },
      { label: "Facility", detail: "12,000 m² cross-dock terminal", source: "OSM / Schenker locations" },
      { label: "Subcontracting signal", detail: "Active 3PL line-haul tenders 2024", source: "Tendsign" },
    ],
    estimatedPotential: "6–9 weekly backhauls · ~€310k ARR",
    salesAngle:
      "Position as zero-emission line-haul subcontractor — minimal route deviation, plug into existing dispatch.",
    sustainabilityRelevance: "Medium",
    locationAlongRoute: "Destination",
    outreachDraftEN: {
      subject: "Electric line-haul slot — Gothenburg to Mälardalen",
      body: `Hi {Name},\n\nWe noticed Schenker's Mölndalsvägen terminal sits less than 4 minutes off our daily Gothenburg–Stockholm electric corridor. We have backhaul capacity available that could plug straight into your eastbound consolidation, with verified per-shipment CO₂.\n\nWorth 20 minutes to compare numbers?\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Eldriven linjetrafik — Göteborg till Mälardalen",
      body: `Hej {Namn},\n\nVi såg att Schenkers terminal på Mölndalsvägen ligger mindre än 4 minuter från vår dagliga eldrivna sträcka Göteborg–Stockholm. Vi har returkapacitet som passar er östliga konsolidering, med verifierad CO₂ per sändning.\n\nHar du 20 minuter för en jämförelse?\n\n{Avsändare}`,
    },
  },
  "postnord-solna": {
    industry: "Logistics & 3PL",
    tags: ["Postal", "Parcels", "Stockholm", "Universal service"],
    shortDescription:
      "PostNord's national parcel operation with a Solna terminal feeding the Mälardalen region.",
    whyMatch:
      "Continuous parcel flows and a stated electrification roadmap make PostNord a structural fit for backhaul slots from Stockholm.",
    evidence: [
      { label: "Detour", detail: "+5.0 min from corridor (origin side)", source: "OSRM routing" },
      { label: "Facility", detail: "18,000 m² Terminalvägen 24, Solna", source: "OSM" },
      { label: "Public commitment", detail: "Fossil-free fleet by 2030", source: "PostNord ESG report" },
    ],
    estimatedPotential: "5–8 weekly backhauls · ~€260k ARR",
    salesAngle: "Lead with reliability KPIs (on-time + CO₂ reporting per route).",
    sustainabilityRelevance: "High",
    locationAlongRoute: "Origin",
    outreachDraftEN: {
      subject: "Backhaul slot for PostNord westbound parcels",
      body: `Hi {Name},\n\nPostNord's fossil-free 2030 commitment lines up directly with Einride's electric line-haul. We have recurring backhaul capacity from Stockholm to Gothenburg that could absorb your western parcel volumes at competitive €/km.\n\nQuick call next week?\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Returslot för PostNords västliga paketflöden",
      body: `Hej {Namn},\n\nPostNords åtagande om fossilfri flotta 2030 matchar Einrides eldrivna linjetrafik. Vi har återkommande returkapacitet Stockholm–Göteborg som kan ta era västliga paketvolymer till konkurrenskraftigt pris.\n\nHar du tid nästa vecka?\n\n{Avsändare}`,
    },
  },
  "schenker-jkpg": {
    industry: "Logistics & 3PL",
    tags: ["3PL", "Mid-corridor", "Cross-dock"],
    shortDescription:
      "Schenker's Jönköping terminal — Sweden's logistics capital, but a 21-minute detour eats most of the budget.",
    whyMatch:
      "Strategic mid-corridor location and active subcontractor network. Detour is at the edge of the budget — feasibility gated.",
    evidence: [
      { label: "Detour", detail: "+21 min — close to 30 min cap", source: "OSRM routing" },
      { label: "Facility", detail: "16,000 m² 3PL cross-dock", source: "Schenker locations" },
    ],
    estimatedPotential: "2–4 weekly backhauls · ~€120k ARR",
    salesAngle: "Pitch as overflow / surge capacity rather than primary lane.",
    sustainabilityRelevance: "Medium",
    locationAlongRoute: "Mid-corridor",
    outreachDraftEN: {
      subject: "Electric overflow capacity — Jönköping",
      body: `Hi {Name},\n\nFor Schenker Jönköping, we can offer flexible overflow capacity on our electric Stockholm–Gothenburg corridor. Useful when your primary 3PLs hit weekly caps.\n\nOpen to a short intro?\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Eldriven överflödskapacitet — Jönköping",
      body: `Hej {Namn},\n\nFör Schenker Jönköping kan vi erbjuda flexibel överflödskapacitet på vår eldrivna sträcka Stockholm–Göteborg. Bra att ha när era ordinarie 3PL:er når veckokapacitet.\n\nKort introduktion?\n\n{Avsändare}`,
    },
  },
  "volvo-torslanda": {
    industry: "Manufacturing",
    tags: ["OEM", "Automotive", "Sustainability focus", "High volume"],
    shortDescription:
      "Volvo Cars' Torslanda plant — Sweden's largest automotive site, with port-bound and inbound parts flows.",
    whyMatch:
      "Strategic electrification narrative + high-volume freight + destination-side charging make this the strongest single anchor on the corridor.",
    evidence: [
      { label: "Detour", detail: "+13.6 min via Torslanda gate", source: "OSRM routing" },
      { label: "Facility", detail: "60,000 m² assembly + outbound logistics", source: "Volvo Cars annual report" },
      { label: "Climate", detail: "Climate-neutral manufacturing target 2025", source: "Volvo Cars sustainability report" },
    ],
    estimatedPotential: "10–14 weekly backhauls · ~€520k ARR",
    salesAngle: "Co-electrification partner story — joint press potential.",
    sustainabilityRelevance: "High",
    locationAlongRoute: "Destination",
    outreachDraftEN: {
      subject: "Electric line-haul partnership — Torslanda flows",
      body: `Hi {Name},\n\nVolvo Cars and Einride share an electrification mission. Our Stockholm–Gothenburg electric corridor passes within 14 minutes of Torslanda — a natural fit for your inbound parts and outbound port flows.\n\nWorth 20 minutes to map the lanes?\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Partnerskap för eldriven linjetrafik — Torslanda",
      body: `Hej {Namn},\n\nVolvo Cars och Einride delar samma elektrifieringsuppdrag. Vår eldrivna sträcka Stockholm–Göteborg passerar inom 14 min från Torslanda — en naturlig matchning för era inflöden av delar och utflöden mot hamnen.\n\n20 minuter för att kartlägga linjerna?\n\n{Avsändare}`,
    },
  },
  "scania-sodertalje": {
    industry: "Manufacturing",
    tags: ["OEM", "Heavy duty", "Spare parts", "Sustainability focus"],
    shortDescription:
      "Scania's Södertälje site — global parts and chassis flows on the origin side of the corridor.",
    whyMatch:
      "Origin-side charging node and a peer-OEM electrification roadmap. Short detour and strong demand signal density.",
    evidence: [
      { label: "Detour", detail: "+8.8 min from corridor", source: "OSRM routing" },
      { label: "Facility", detail: "45,000 m² parts + assembly", source: "Scania annual report" },
      { label: "Electrification", detail: "50% electric transport target by 2025", source: "Scania ESG report" },
    ],
    estimatedPotential: "8–12 weekly backhauls · ~€420k ARR",
    salesAngle: "Peer-OEM story — shared technology vision, not just a freight vendor.",
    sustainabilityRelevance: "High",
    locationAlongRoute: "Origin",
    outreachDraftEN: {
      subject: "Peer-OEM electric backhaul — Södertälje to west coast",
      body: `Hi {Name},\n\nScania's leadership in heavy-duty electrification is something we follow closely. Einride's electric corridor passes 9 minutes from Södertälje and we can absorb recurring westbound flows at competitive cost.\n\nWorth a 20-minute conversation?\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Eldriven returtrafik mellan OEM:er — Södertälje till västkusten",
      body: `Hej {Namn},\n\nScanias arbete med tunga eldrivna fordon följer vi noga. Einrides eldrivna sträcka passerar 9 minuter från Södertälje och vi kan ta återkommande västliga flöden till konkurrenskraftigt pris.\n\nVärt 20 minuter?\n\n{Avsändare}`,
    },
  },
  "ikea-eskilstuna": {
    industry: "Retail Distribution",
    tags: ["DC", "Retail", "High volume", "Detour"],
    shortDescription:
      "IKEA's Eskilstuna distribution centre — huge facility but a 56-minute detour blows the route budget.",
    whyMatch:
      "Demand and CO₂ savings are exceptional, but the detour exceeds the 30-minute feasibility gate. Worth a separate dedicated lane discussion, not a corridor backhaul.",
    evidence: [
      { label: "Detour", detail: "+56.2 min — exceeds 30 min cap", source: "OSRM routing" },
      { label: "Facility", detail: "90,000 m² DC", source: "IKEA filings" },
      { label: "CO₂", detail: "~135 kg saved per backhaul (GLEC)", source: "Internal model" },
    ],
    estimatedPotential: "Dedicated lane study · ARR TBD",
    salesAngle: "Position as separate dedicated lane, not corridor backhaul.",
    sustainabilityRelevance: "High",
    locationAlongRoute: "Mid-corridor",
    outreachDraftEN: {
      subject: "Dedicated electric lane idea — Eskilstuna DC",
      body: `Hi {Name},\n\nIKEA's Eskilstuna DC sits outside our standard backhaul corridor, but the volumes warrant a dedicated electric lane study. Happy to share a feasibility outline.\n\nInterested in exploring?\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Idé om dedikerad eldriven linje — DC Eskilstuna",
      body: `Hej {Namn},\n\nIKEA:s DC i Eskilstuna ligger utanför vår vanliga returkorridor, men volymerna motiverar en egen eldriven linjeanalys. Vi delar gärna en förstudie.\n\nIntresserad?\n\n{Avsändare}`,
    },
  },
  "elgiganten-jkpg": {
    industry: "Retail Distribution",
    tags: ["DC", "Consumer electronics", "Mid-corridor"],
    shortDescription:
      "Elgiganten's central DC in Jönköping — consumer electronics distribution for Nordic stores.",
    whyMatch:
      "Mid-corridor position, only 6.4 min off route, with steady westbound flows to Nordic stores.",
    evidence: [
      { label: "Detour", detail: "+6.4 min from corridor", source: "OSRM routing" },
      { label: "Facility", detail: "35,000 m² DC", source: "Elgiganten" },
      { label: "Procurement", detail: "Active 3PL renegotiation 2024", source: "Industry intel" },
    ],
    estimatedPotential: "5–7 weekly backhauls · ~€240k ARR",
    salesAngle: "Lead with cost-per-shipment + consumer electronics handling expertise.",
    sustainabilityRelevance: "Medium",
    locationAlongRoute: "Mid-corridor",
    outreachDraftEN: {
      subject: "Backhaul slots for Elgiganten Nordic flows",
      body: `Hi {Name},\n\nElgiganten's Jönköping DC is just 6 minutes off our daily Stockholm–Gothenburg electric corridor — a clean fit for your westbound store replenishment.\n\nQuick intro?\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Returslottar för Elgigantens nordiska flöden",
      body: `Hej {Namn},\n\nElgigantens DC i Jönköping ligger bara 6 minuter från vår dagliga eldrivna sträcka Stockholm–Göteborg — en bra matchning för era västliga butiksleveranser.\n\nKort intro?\n\n{Avsändare}`,
    },
  },
  "axfood-jkpg": {
    industry: "Retail Distribution",
    tags: ["DC", "Grocery", "Cold chain", "Incompatible"],
    shortDescription:
      "Axfood food DC — incompatible with our dry-van fleet (cold chain). Excluded from scoring.",
    whyMatch:
      "Freight type (food) requires cold chain capability outside the current Einride dry-van offer. Flagged for future cold-chain product roadmap.",
    evidence: [
      { label: "Freight", detail: "Cold chain — not compatible with dry van", source: "CSV freight_type" },
    ],
    estimatedPotential: "—",
    salesAngle: "Park for cold-chain expansion phase.",
    sustainabilityRelevance: "Medium",
    locationAlongRoute: "Mid-corridor",
    outreachDraftEN: {
      subject: "Future cold-chain capacity — staying in touch",
      body: `Hi {Name},\n\nWe currently focus on dry-van electric line-haul, but Axfood is on our shortlist when we expand to cold-chain. Happy to keep you posted on roadmap milestones.\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Framtida kylkapacitet — håller kontakten",
      body: `Hej {Namn},\n\nVi fokuserar idag på eldriven linjetrafik för torra sändningar, men Axfood står på vår kortlista när vi expanderar till kyltransport. Vi återkommer när det är aktuellt.\n\n{Avsändare}`,
    },
  },
  "astrazeneca-sodertalje": {
    industry: "Pharmaceuticals",
    tags: ["Pharma", "Temperature controlled", "Incompatible"],
    shortDescription:
      "AstraZeneca Södertälje — pharma freight, temperature-sensitive. Excluded from scoring.",
    whyMatch:
      "Pharma cargo requires GDP-compliant temperature control outside our dry-van scope.",
    evidence: [
      { label: "Freight", detail: "Pharma — GDP temperature controlled", source: "CSV freight_type" },
    ],
    estimatedPotential: "—",
    salesAngle: "Strategic relationship; revisit with GDP-capable product.",
    sustainabilityRelevance: "Low",
    locationAlongRoute: "Origin",
    outreachDraftEN: {
      subject: "Strategic intro — Einride electric line-haul",
      body: `Hi {Name},\n\nWe currently can't serve GDP-controlled pharma freight, but I wanted to introduce Einride's electric corridor in case AstraZeneca's logistics roadmap evolves.\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Strategisk introduktion — Einride eldriven linjetrafik",
      body: `Hej {Namn},\n\nVi kan idag inte hantera GDP-kontrollerad läkemedelstrafik, men ville presentera Einrides eldrivna korridor för framtida möjligheter.\n\n{Avsändare}`,
    },
  },
  "catena-norrkoping": {
    industry: "Logistics & 3PL",
    tags: ["3PL", "Mid-corridor", "Warehouse"],
    shortDescription:
      "Catena's Ingelsta logistics park in Norrköping — mid-corridor 3PL hub with multi-tenant flows.",
    whyMatch:
      "Sits squarely on the E4. Multi-tenant 3PL set-up means several backhaul opportunities can be packaged into one stop.",
    evidence: [
      { label: "Detour", detail: "+11.3 min via Ingelsta", source: "OSRM routing" },
      { label: "Facility", detail: "40,000 m² multi-tenant park", source: "Catena annual report" },
    ],
    estimatedPotential: "4–7 weekly backhauls · ~€220k ARR",
    salesAngle: "Pitch to landlord (Catena) + top 2 tenants jointly.",
    sustainabilityRelevance: "Medium",
    locationAlongRoute: "Mid-corridor",
    outreachDraftEN: {
      subject: "Multi-tenant electric backhaul — Ingelsta",
      body: `Hi {Name},\n\nCatena Ingelsta is right on our Stockholm–Gothenburg corridor. We'd like to explore a joint backhaul programme across your top tenants — single stop, shared CO₂ credit.\n\nOpen to a chat?\n\n{Sender}`,
    },
    outreachDraftSV: {
      subject: "Eldriven returtrafik för flera hyresgäster — Ingelsta",
      body: `Hej {Namn},\n\nCatena Ingelsta ligger mitt på vår sträcka Stockholm–Göteborg. Vi vill gärna utforska ett gemensamt returprogram med era främsta hyresgäster — ett stopp, delad CO₂-besparing.\n\nKort samtal?\n\n{Avsändare}`,
    },
  },
};

function confidenceFor(priority: Priority): Company["confidence"] {
  if (priority === "HIGH") return "High";
  if (priority === "MEDIUM") return "Medium";
  return "Low";
}

export const companies: Company[] = CSV.map((row) => {
  const detourMiles = row.detourMin * 0.62;
  const routeMatch = Math.max(0, 1 - row.detourMin / 30);
  const rank = rankLead({
    company: row.name,
    area_m2: row.facilityAreaM2,
    weight_tons: row.weightTons,
    detour_miles: detourMiles,
    route_match_score: routeMatch,
    capacity_fit: row.capacityFit,
    charging_node: row.chargingNode,
    compatible: row.compatible,
    signals: row.signals,
  });

  const enrich = ENRICH[row.id];
  const fitScore = scoreToFit(rank.final_score, rank.priority);

  return {
    id: row.id,
    name: row.name,
    city: row.city,
    industry: enrich.industry,
    fitScore,
    confidence: confidenceFor(rank.priority),
    tags: enrich.tags,
    shortDescription: enrich.shortDescription,
    whyMatch: enrich.whyMatch,
    evidence: enrich.evidence,
    estimatedPotential: enrich.estimatedPotential,
    salesAngle: enrich.salesAngle,
    sustainabilityRelevance: enrich.sustainabilityRelevance,
    locationAlongRoute: enrich.locationAlongRoute,
    outreachDraftEN: enrich.outreachDraftEN,
    outreachDraftSV: enrich.outreachDraftSV,
    rank,
    detourMin: row.detourMin,
    facilityType: row.facilityType,
    freightType: row.freightType,
    sniCode: row.sniCode,
    sniActivity: row.sniActivity,
    facilityAreaM2: row.facilityAreaM2,
    source: row.source,
  };
});

// Coordinates exported for the corridor map.
export const COMPANY_GEO: Record<string, { lat: number; lng: number }> = Object.fromEntries(
  CSV.map((r) => [r.id, { lat: r.lat, lng: r.lng }]),
);
