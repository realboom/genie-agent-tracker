import { createContext, useContext } from "react";
import type { Config, Glossary, Me, Term } from "./types";

export interface AppCtx {
  me: Me;
  config: Config;
  glossary: Glossary;
  reloadGlossary: () => Promise<void>;
  reloadConfig: () => Promise<void>;
}

export const Ctx = createContext<AppCtx | null>(null);

export function useApp(): AppCtx {
  const c = useContext(Ctx);
  if (!c) throw new Error("App context missing");
  return c;
}

/** Glossary keys for the words that appear around the app. */
export const STATUS_TERM: Record<string, string> = {
  "New Demand": "status_new_demand", "Ready to Implement": "status_ready", Implementation: "status_implementation",
  Pilot: "status_pilot", "In Production": "status_production", Deferred: "status_deferred",
};
export const HEALTH_TERM: Record<string, string> = { "On Track": "health_on_track", "At Risk": "health_at_risk", Delayed: "health_delayed" };
export const FIELD_TERM: Record<string, string> = {
  requester_name: "role_requester", business_owner_name: "role_business_owner", champion: "role_champion",
  pm_name: "role_pm", executive_sponsor: "role_executive_sponsor", coe_advisor_name: "role_coe_advisor",
  target_date: "term_target_date",
};
export const stepTerm = (stepKey: string) => `step_${stepKey}`;

export function findTerm(glossary: Glossary, key?: string): Term | undefined {
  return key ? glossary.terms.find((t) => t.term_key === key) : undefined;
}
