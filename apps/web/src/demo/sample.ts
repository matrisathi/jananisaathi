/*
 * SAMPLE DATA for screens whose backend does not exist yet (messaging,
 * child care). Everything here is invented and administrative
 * only: counts, dates and logistics. No clinical content, no real people.
 *
 * Every screen that shows it must display <SampleBadge />. When the real
 * APIs arrive, replace the import of this module with the API call; the
 * shapes below are what those endpoints are expected to return.
 */
export interface SampleChild {
  id: string;
  name: string;
  mother: string;
  ageLabel: string;
  nextStep: string;
  status: "due" | "given" | "unknown";
}

export const sampleChildren: SampleChild[] = [
  { id: "c1", name: "Sample Baby A", mother: "Sample Mother D", ageLabel: "6 weeks", nextStep: "Placeholder dose 2", status: "due" },
  { id: "c2", name: "Sample Baby B", mother: "Sample Mother E", ageLabel: "4 months", nextStep: "Placeholder dose 3", status: "given" },
  { id: "c3", name: "Sample Twin 1", mother: "Sample Mother F", ageLabel: "10 days", nextStep: "Placeholder contact", status: "unknown" },
  { id: "c4", name: "Sample Twin 2", mother: "Sample Mother F", ageLabel: "10 days", nextStep: "Placeholder contact", status: "due" },
];
