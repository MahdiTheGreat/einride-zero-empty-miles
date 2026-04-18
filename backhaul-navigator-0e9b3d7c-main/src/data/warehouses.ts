// Mock warehouse / logistics locations along the E4/E20 Stockholm–Gothenburg corridor.
export type Warehouse = {
  id: string;
  name: string;
  city: string;
  industry: "Warehouse" | "Distribution" | "Manufacturing" | "Retail distribution" | "Logistics hub";
  fitScore: number;
  description: string;
  why: string;
  sustainability: "High" | "Medium" | "Low";
  distanceFromRouteKm: number; // km off corridor centerline
  lat: number;
  lng: number;
};

// Stockholm ~ 59.3293, 18.0686 — Gothenburg ~ 57.7089, 11.9746
export const STOCKHOLM: [number, number] = [59.3293, 18.0686];
export const GOTHENBURG: [number, number] = [57.7089, 11.9746];

// Approximate E4/E20 corridor polyline (Stockholm → Södertälje → Norrköping → Linköping → Jönköping → Borås → Gothenburg)
export const CORRIDOR_LINE: [number, number][] = [
  [59.3293, 18.0686], // Stockholm
  [59.1955, 17.6256], // Södertälje
  [58.8939, 17.6219], // Nyköping
  [58.5877, 16.1924], // Norrköping
  [58.4108, 15.6214], // Linköping
  [57.7826, 14.1618], // Jönköping
  [57.721, 12.9401],  // Borås
  [57.7089, 11.9746], // Gothenburg
];

// Buffer polygon (~30km) around the corridor — hand-tuned to wrap the line.
export const CORRIDOR_POLYGON: [number, number][] = [
  [59.55, 18.30],
  [59.40, 18.55],
  [59.05, 17.95],
  [58.75, 17.95],
  [58.40, 16.55],
  [58.20, 15.95],
  [57.95, 14.45],
  [57.95, 13.20],
  [57.92, 12.10],
  [57.55, 11.75],
  [57.50, 12.30],
  [57.50, 13.10],
  [57.55, 14.10],
  [58.10, 15.30],
  [58.30, 15.95],
  [58.65, 17.20],
  [58.95, 17.30],
  [59.20, 17.35],
  [59.55, 18.30],
];

export const warehouses: Warehouse[] = [
  { id: "ikea-sthlm", name: "IKEA Distribution Services", city: "Stockholm", industry: "Retail distribution", fitScore: 94, description: "Major distribution hub with regular westbound flows.", why: "Daily outbound shipments to western Sweden + zero-emission pledge.", sustainability: "High", distanceFromRouteKm: 4, lat: 59.3120, lng: 18.0250 },
  { id: "axfood-jordbro", name: "Axfood Logistics", city: "Jordbro", industry: "Distribution", fitScore: 87, description: "Grocery DC supplying Willys & Hemköp nationwide.", why: "Dense store network in Västra Götaland.", sustainability: "High", distanceFromRouteKm: 8, lat: 59.1531, lng: 18.1186 },
  { id: "scania-sodertalje", name: "Scania Parts Logistics", city: "Södertälje", industry: "Manufacturing", fitScore: 91, description: "Global parts DC with daily Scandinavia dispatch.", why: "Stated electrification roadmap aligns with Einride.", sustainability: "High", distanceFromRouteKm: 2, lat: 59.1955, lng: 17.6256 },
  { id: "hm-sthlm", name: "H&M Group Supply Chain", city: "Stockholm", industry: "Retail distribution", fitScore: 85, description: "Global retailer with Nordic westbound flows.", why: "SBTi-verified halving of emissions by 2030.", sustainability: "High", distanceFromRouteKm: 6, lat: 59.3326, lng: 18.0649 },
  { id: "alfa-tumba", name: "Alfa Laval Industrial", city: "Tumba", industry: "Manufacturing", fitScore: 64, description: "Industrial equipment with periodic west-coast shipments.", why: "Premium overflow option for high-value cargo.", sustainability: "Low", distanceFromRouteKm: 5, lat: 59.2000, lng: 17.8333 },
  { id: "postnord-nrk", name: "PostNord Terminal", city: "Norrköping", industry: "Logistics hub", fitScore: 82, description: "National parcel sortation along the E4.", why: "Continuous westbound parcel volumes.", sustainability: "Medium", distanceFromRouteKm: 1, lat: 58.5841, lng: 16.1812 },
  { id: "stora-nrk", name: "Stora Enso Packaging", city: "Norrköping", industry: "Manufacturing", fitScore: 72, description: "Sustainable packaging plant on the corridor.", why: "Sustainability brand match + co-marketing potential.", sustainability: "High", distanceFromRouteKm: 3, lat: 58.5912, lng: 16.1500 },
  { id: "saab-link", name: "Saab Logistics Centre", city: "Linköping", industry: "Manufacturing", fitScore: 70, description: "Defence & aerospace inbound/outbound flows.", why: "High-value cargo with reliability requirements.", sustainability: "Medium", distanceFromRouteKm: 4, lat: 58.4108, lng: 15.6214 },
  { id: "dhl-jko", name: "DHL Supply Chain", city: "Jönköping", industry: "Logistics hub", fitScore: 88, description: "Sweden's logistics capital — multi-tenant 3PL hub.", why: "Mid-corridor position ideal for backhaul consolidation.", sustainability: "Medium", distanceFromRouteKm: 1, lat: 57.7826, lng: 14.1618 },
  { id: "elgiganten-jko", name: "Elgiganten Central DC", city: "Jönköping", industry: "Distribution", fitScore: 84, description: "Consumer electronics DC for Nordic stores.", why: "Steady westbound flows + cost-driven RFP cycle.", sustainability: "Medium", distanceFromRouteKm: 2, lat: 57.7501, lng: 14.1900 },
  { id: "schenker-jko", name: "DB Schenker Terminal", city: "Jönköping", industry: "Logistics hub", fitScore: 80, description: "Cross-dock terminal on the E4.", why: "Open to electric line-haul subcontractors.", sustainability: "Medium", distanceFromRouteKm: 2, lat: 57.7720, lng: 14.1800 },
  { id: "boras-textile", name: "Borås Wäfveri Logistics", city: "Borås", industry: "Warehouse", fitScore: 75, description: "Textile distribution to Nordic retailers.", why: "Regular flows toward Stockholm region.", sustainability: "Medium", distanceFromRouteKm: 3, lat: 57.7210, lng: 12.9401 },
  { id: "ellos-boras", name: "Ellos Group Fulfilment", city: "Borås", industry: "Distribution", fitScore: 78, description: "E-commerce fulfilment for Nordic markets.", why: "Westbound parcel growth + sustainability KPIs.", sustainability: "High", distanceFromRouteKm: 4, lat: 57.7150, lng: 12.9500 },
  { id: "volvo-gbg", name: "Volvo Cars Logistics", city: "Gothenburg", industry: "Manufacturing", fitScore: 92, description: "OEM with port-bound and inbound parts flows.", why: "Strategic electrification partner narrative.", sustainability: "High", distanceFromRouteKm: 2, lat: 57.7200, lng: 11.9100 },
  { id: "maersk-gbg", name: "Maersk Inland Hub", city: "Gothenburg", industry: "Logistics hub", fitScore: 89, description: "Port-adjacent inland container hub.", why: "Heavy inbound flows needing eastbound capacity.", sustainability: "High", distanceFromRouteKm: 1, lat: 57.6950, lng: 11.8500 },
  { id: "ica-vastra", name: "ICA Västra Frölunda DC", city: "Gothenburg", industry: "Retail distribution", fitScore: 86, description: "Regional grocery DC for western Sweden.", why: "Daily inbound from suppliers in east.", sustainability: "Medium", distanceFromRouteKm: 3, lat: 57.6500, lng: 11.9100 },
  { id: "lindex-gbg", name: "Lindex Logistics", city: "Gothenburg", industry: "Retail distribution", fitScore: 76, description: "Fashion retailer with Nordic store flows.", why: "Stockholm region store replenishment.", sustainability: "Medium", distanceFromRouteKm: 4, lat: 57.7350, lng: 11.9900 },
  { id: "nynas-nyk", name: "Nynas Terminal", city: "Nyköping", industry: "Warehouse", fitScore: 62, description: "Specialty oils warehouse on the E4.", why: "Niche but consistent corridor volumes.", sustainability: "Low", distanceFromRouteKm: 6, lat: 58.8939, lng: 17.0219 },
];
