export type FieldType = "text" | "longtext" | "email" | "select" | "bool" | "int" | "date";

export interface Field {
  key: string;
  label: string;
  type: FieldType;
  description: string;
  required: boolean;
  options?: string[];
  min_lines?: boolean;
}

export interface Section {
  id: string;
  title: string;
  filled_by: string;
  hard_gate?: boolean;
  fields: Field[];
}

export interface StepDef {
  step_id: number;
  step_key: string;
  step_name: string;
  description: string;
  step_order: number;
  is_coe_gate: boolean;
}

export interface Config {
  sections: Section[];
  role_fields: Field[];
  steps: StepDef[];
  step_statuses: string[];
  portfolio_statuses: string[];
  review_decisions: string[];
  gate_checklists: Record<string, string[]>;
  min_questions: number;
}

export interface Term {
  term_key: string;
  category: string;
  term: string;
  definition: string;
  details: string | null;
  sort_order: number;
}

export interface Glossary {
  terms: Term[];
  detail_labels: Record<string, string>;
}

export interface Persona {
  id: string;
  label: string;
  email: string;
  role: "coe" | "member";
  description: string;
}

export interface Review {
  review_id: string;
  request_id: string;
  step_id: number;
  step_name: string;
  step_key: string;
  submitted_by: string;
  submitted_at: string;
  submission_note: string | null;
  decision: "Pending" | "Approved" | "Changes Requested";
  decided_by: string | null;
  decided_at: string | null;
  decision_comment: string | null;
  checklist: string | null;
}

export interface QueueReview extends Review {
  agent_name: string;
  business_area: string;
  coe_advisor_name: string | null;
  checklist_items: string[];
  waiting_days: number;
}

export type Health = "On Track" | "At Risk" | "Delayed";

export interface Progress {
  total_steps: number;
  completed_steps: number;
  percent_complete: number;
  current_step_id: number | null;
  current_step_name: string | null;
  current_step_status: string | null;
  overdue_step_names: string[];
  health: Health;
}

export type Agent = Record<string, any> & {
  request_id: string;
  agent_name: string;
  business_area: string;
  portfolio_status: string;
  updated_at: string;
  progress: Progress | null;
};

export interface Step extends StepDef {
  request_id: string;
  status: string;
  owner: string | null;
  due_date: string | null;
  completed_date: string | null;
  notes: string | null;
  updated_by: string | null;
  updated_at: string | null;
}

export interface Activity {
  event_id: string;
  event_ts: string;
  actor: string;
  action: string;
  details: string;
}

export interface AgentDetail {
  agent: Agent;
  steps: Step[];
  activity: Activity[];
  reviews: Review[];
  can_edit: boolean;
}

export interface Me {
  email: string;
  role: "coe" | "member";
  real_email: string;
  real_role: "coe" | "member";
  persona: string | null;
  personas: Persona[];
  demo_mode: boolean;
}
