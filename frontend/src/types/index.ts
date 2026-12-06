export interface User {
  id: string;
  email: string;
  full_name: string;
  phone: string;
  job_title: string;
  avatar_url: string;
  timezone: string;
  is_active: boolean;
  is_platform_admin: boolean;
  mfa_enabled?: boolean;
  notification_preferences: Record<string, boolean>;
  last_active_at?: string | null;
  date_joined?: string;
}

export interface WhiteLabelSettings {
  brand_name?: string;
  logo_url?: string;
  primary_color?: string;
  support_email?: string;
  hide_powered_by?: boolean;
}

export interface WorkspaceOrg {
  id: string;
  name: string;
  slug: string;
  code: string;
  logo_url?: string;
  white_label?: WhiteLabelSettings;
  is_active: boolean;
  role_code: string | null;
}

export interface WorkspaceProject {
  id: string;
  organization_id: string;
  organization_name: string;
  name: string;
  slug: string;
  code: string;
  is_active: boolean;
  role_code: string | null;
  permissions: string[];
  last_accessed_at: string | null;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  code: string;
  domain: string;
  industry: string;
  logo_url: string;
  timezone: string;
  is_active: boolean;
  settings: Record<string, unknown>;
  project_count: number;
  member_count: number;
  created_at: string;
}

export interface Project {
  id: string;
  organization: string;
  organization_name: string;
  organization_code: string;
  name: string;
  slug: string;
  code: string;
  description: string;
  public_key: string;
  is_active: boolean;
  assignment_mode: "manual" | "round_robin" | "auto_default";
  default_assignee: string | null;
  settings: Record<string, unknown>;
  lead_capture_settings: Record<string, unknown>;
  lead_count: number;
  created_at: string;
}

export interface PipelineStage {
  id: string;
  organization: string;
  project: string;
  name: string;
  code: string;
  color: string;
  order: number;
  is_default: boolean;
  is_won: boolean;
  is_lost: boolean;
  is_active: boolean;
  allowed_next_stage_codes: string[];
}

export interface CustomFieldDefinition {
  id: string;
  project: string;
  field_key: string;
  label: string;
  field_type:
    | "text"
    | "number"
    | "date"
    | "boolean"
    | "single_select"
    | "multi_select"
    | "url"
    | "document_ref";
  is_required: boolean;
  show_in_public_form: boolean;
  options: string[];
  display_order: number;
  is_active: boolean;
  current_version_number: number;
}

export interface LeadFieldValue {
  id: string;
  field_key: string;
  label: string;
  field_type: string;
  version_number: number;
  value_json: unknown;
}

export interface Lead {
  id: string;
  organization: string;
  organization_name: string;
  project: string;
  project_name: string;
  owner: string | null;
  owner_name: string | null;
  stage: string | null;
  stage_name: string | null;
  stage_color: string;
  lead_source: string | null;
  lead_source_name: string | null;
  campaign: string | null;
  campaign_name: string | null;
  full_name: string;
  phone: string;
  email: string;
  company: string;
  job_title: string;
  status: "new" | "in_progress" | "qualified" | "won" | "lost";
  priority: "low" | "medium" | "high" | "urgent";
  qualification_score: number;
  is_potential_duplicate: boolean;
  duplicate_of: string | null;
  duplicate_of_name?: string | null;
  ageing_days: number;
  next_followup_at: string | null;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
  notes?: string;
  custom_data?: Record<string, unknown>;
  field_values?: LeadFieldValue[];
  consent_given?: boolean;
  utm_source?: string;
  utm_medium?: string;
  utm_campaign?: string;
  lost_reason?: string;
}

export interface Activity {
  id: string;
  lead: string;
  lead_name: string;
  actor: string | null;
  actor_name: string;
  activity_type: "call" | "meeting" | "note" | "email" | "task" | "other";
  subject: string;
  description: string;
  outcome: string;
  duration_minutes: number | null;
  occurred_at: string;
  created_at: string;
}

export interface FollowUpTask {
  id: string;
  project: string;
  project_name: string;
  lead: string;
  lead_name: string;
  lead_phone: string;
  assigned_to: string | null;
  assigned_to_name: string | null;
  title: string;
  description: string;
  due_at: string;
  reminder_at: string | null;
  status: "pending" | "overdue" | "completed" | "cancelled";
  outcome: string;
  completed_at: string | null;
  is_overdue: boolean;
}

export interface Campaign {
  id: string;
  project: string;
  lead_source: string | null;
  lead_source_name: string;
  name: string;
  code: string;
  channel: string;
  budget: string;
  spend: string;
  start_date: string | null;
  end_date: string | null;
  status: "draft" | "active" | "paused" | "completed";
  utm_source: string;
  utm_medium: string;
  utm_campaign: string;
  description: string;
  lead_count: number;
  converted_count: number;
  conversion_rate: number;
}

export interface IntegrationConnection {
  id: string;
  project: string;
  project_name: string;
  provider: string;
  name: string;
  status: "awaiting_configuration" | "connected" | "error" | "disabled";
  config: Record<string, unknown>;
  has_credentials: boolean;
  last_synced_at: string | null;
  last_error: string;
  is_active: boolean;
  created_at: string;
}

export interface WebhookEvent {
  id: string;
  connection: string;
  connection_name: string;
  provider: string;
  idempotency_key: string;
  event_type: string;
  payload: Record<string, unknown>;
  signature_valid: boolean;
  status: "received" | "processed" | "failed" | "retrying";
  retry_count: number;
  max_retries: number;
  error_message: string;
  processed_at: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  notification_type: string;
  title: string;
  message: string;
  entity_type: string;
  entity_id: string;
  is_read: boolean;
  created_at: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface WhatsAppAccount {
  id: string;
  organization: string;
  project: string | null;
  name: string;
  waba_id: string;
  graph_api_version: string;
  has_access_token: boolean;
  has_app_secret: boolean;
  webhook_verify_token: string;
  token_expires_at: string | null;
  is_token_expiring_soon: boolean;
  status: "awaiting_credentials" | "connected" | "token_expired" | "error" | "disconnected";
  last_health_check_at: string | null;
  last_error: string;
  is_active: boolean;
  created_at: string;
}

export interface WhatsAppPhoneNumber {
  id: string;
  project: string;
  project_name: string;
  account: string;
  account_name: string;
  phone_number_id: string;
  display_phone_number: string;
  verified_name: string;
  quality_rating: string;
  is_default: boolean;
  is_active: boolean;
}

export interface WhatsAppTemplate {
  id: string;
  project: string;
  account: string;
  name: string;
  language: string;
  category: string;
  status: string;
  body_text: string;
}

export interface WhatsAppConversation {
  id: string;
  project: string;
  project_name: string;
  phone_number: string;
  lead: string;
  lead_name: string;
  lead_company: string;
  lead_stage: string;
  lead_score: number;
  assigned_to: string | null;
  assigned_to_name: string | null;
  customer_phone: string;
  customer_name: string;
  status: "open" | "pending" | "resolved" | "closed";
  ai_mode: "off" | "assist" | "auto";
  human_takeover: boolean;
  unread_count: number;
  last_inbound_at: string | null;
  last_message_at: string | null;
  last_message_preview: string;
  within_service_window: boolean;
  internal_notes: Array<{ author: string; note: string; created_at: string }>;
}

export interface WhatsAppMessage {
  id: string;
  conversation: string;
  sender_type: "customer" | "human_agent" | "ai_agent" | "system";
  sender_name: string;
  direction: "inbound" | "outbound";
  message_type: string;
  body: string;
  template_name: string;
  media_url: string;
  media_filename: string;
  status: "queued" | "sent" | "delivered" | "read" | "failed";
  error_code: string;
  error_message: string;
  created_at: string;
}

export interface AIProviderConfiguration {
  id: string;
  organization: string;
  project: string | null;
  provider: string;
  name: string;
  has_api_key: boolean;
  api_base_url: string;
  default_model: string;
  temperature: number;
  max_tokens: number;
  daily_budget_usd: string;
  monthly_budget_usd: string;
  auto_pause_on_budget: boolean;
  status: "awaiting_credentials" | "connected" | "budget_paused" | "error";
  last_error: string;
  is_active: boolean;
}

export interface AIAgent {
  id: string;
  project: string;
  project_name: string;
  provider_config: string | null;
  provider_name: string;
  name: string;
  agent_type: string;
  description: string;
  model_override: string;
  system_instructions: string;
  qualification_questions: string[];
  language: "en" | "hi" | "kn";
  operating_mode: "off" | "assist" | "auto";
  allowed_actions: string[];
  daily_token_limit: number;
  is_active: boolean;
}

export interface AIAgentKnowledge {
  id: string;
  project: string;
  agent: string | null;
  title: string;
  doc_type: string;
  raw_text: string;
  chunk_count: number;
  version_number: number;
  is_indexed: boolean;
  is_active: boolean;
  updated_at: string;
}

export interface AILeadAnalysis {
  id: string;
  lead: string;
  requirement: string;
  product_interest: string;
  budget: string;
  timeline: string;
  location: string;
  concerns: string;
  interaction_summary: string;
  intent: string;
  next_best_action: string;
  recommended_reply: string;
  confidence: number;
  analyzed_at: string;
}

export interface TelephonyProvider {
  id: string;
  provider: string;
  name: string;
  has_credentials: boolean;
  caller_id: string;
  rate_per_minute_usd: string;
  calling_hours_start: string;
  calling_hours_end: string;
  timezone: string;
  enforce_trai_hours: boolean;
  status: "awaiting_credentials" | "connected" | "error" | "disabled";
  is_active: boolean;
}

export interface CallingCampaign {
  id: string;
  project: string;
  project_name: string;
  telephony_provider: string | null;
  ai_agent: string | null;
  agent_name: string;
  name: string;
  description: string;
  script_intro: string;
  qualification_questions: string[];
  language: "en" | "hi" | "kn";
  max_attempts: number;
  retry_interval_minutes: number;
  status: "draft" | "running" | "paused" | "stopped" | "completed";
  kill_switch_triggered: boolean;
  calls_initiated: number;
  calls_completed: number;
  qualified_count: number;
}

export interface CallRecord {
  id: string;
  project: string;
  project_name: string;
  lead: string;
  lead_name: string;
  campaign_name: string;
  assigned_human_name: string | null;
  direction: string;
  to_number: string;
  language: string;
  status: string;
  outcome: string;
  duration_seconds: number;
  estimated_cost_usd: string;
  handover_requested: boolean;
  handover_status: string;
  error_message: string;
  created_at: string;
  summary?: {
    requirements: string;
    budget: string;
    timeline: string;
    location: string;
    interest_level: string;
    next_action: string;
  };
  transcript?: {
    turns: Array<{ speaker: string; text: string }>;
    full_text: string;
  };
}

export interface AutomationStep {
  id?: string;
  type: string;
  label?: string;
  field?: string;
  operator?: string;
  value?: string | number;
  delay_minutes?: number;
  hours?: number;
  url?: string;
}

export interface AutomationRule {
  id: string;
  project: string;
  project_name: string;
  name: string;
  description: string;
  trigger_event: string;
  actions: Array<AutomationStep | string>;
  workflow_graph?: Record<string, unknown>;
  is_template?: boolean;
  template_category?: string;
  is_active: boolean;
  priority: number;
  execution_count: number;
}

export interface AutomationExecution {
  id: string;
  rule: string;
  rule_name: string;
  lead: string | null;
  lead_name: string;
  status: string;
  next_step_index?: number;
  scheduled_resume_at?: string | null;
  approval_notes?: string;
  retry_count: number;
  error_message: string;
  step_results: Array<Record<string, unknown>>;
  created_at: string;
}

export interface SavedView {
  id: string;
  project: string | null;
  module: string;
  name: string;
  filters: Record<string, unknown>;
  is_default: boolean;
  created_at: string;
}

export interface GlobalSearchResult {
  type: "lead" | "project" | "campaign" | "whatsapp";
  id: string;
  title: string;
  subtitle: string;
  route: string;
}

export interface SalesIntelligenceOverview {
  generated_at: string;
  sla_config: {
    first_response_sla_minutes: number;
    stale_lead_days: number;
    default_deal_value_usd: number;
  };
  sla_monitoring: {
    on_track: number;
    at_risk: number;
    breached: number;
    compliance_pct: number;
    breach_queue: Array<{
      lead_id: string;
      full_name: string;
      company: string;
      project_name: string;
      elapsed_minutes: number;
      sla_target_minutes: number;
      owner_name: string;
    }>;
  };
  lead_leakage: {
    total_leaking: number;
    items: Array<{
      lead_id: string;
      full_name: string;
      company: string;
      qualification_score: number;
      owner_name: string;
      leak_reasons: string[];
    }>;
  };
  lost_lead_recovery: Array<{
    lead_id: string;
    full_name: string;
    company: string;
    project_name: string;
    qualification_score: number;
    lost_reason: string;
    whatsapp_eligible: boolean;
    compliance_note: string;
    suggested_angle: string;
  }>;
  revenue_forecast: {
    weighted_forecast_usd: number;
    commit_usd: number;
    best_case_usd: number;
    early_pipeline_usd: number;
    closed_won_usd: number;
    open_deal_count: number;
    stage_breakdown: Array<{
      stage: string;
      lead_count: number;
      weighted_usd: number;
      win_probability_pct: number;
    }>;
    assumptions: string[];
    limitations: string[];
  };
  campaign_roi: {
    campaigns: Array<{
      campaign_id: string;
      name: string;
      channel: string;
      budget_usd: number;
      total_leads: number;
      won_leads: number;
      cpl_usd: number | null;
      cost_per_won_usd: number | null;
      estimated_revenue_usd: number;
      roi_pct: number | null;
    }>;
    assumptions: string[];
    limitations: string[];
  };
  objections: Array<{ objection: string; occurrences: number }>;
  sentiment_distribution: Record<string, number>;
  next_best_actions: Array<{
    lead_id: string;
    lead_name: string;
    intent: string;
    next_best_action: string;
    confidence: number;
    recommended_reply: string;
  }>;
  call_quality: {
    average_score: number | null;
    evaluated_calls: number;
    recent_calls: Array<{
      call_id: string;
      lead_name: string;
      outcome: string;
      sentiment: string;
      call_quality_score: number;
      criteria: Record<string, boolean>;
    }>;
    limitations: string[];
  };
}

export interface SubscriptionPlan {
  id: string;
  code: string;
  name: string;
  description: string;
  monthly_price_usd: string;
  monthly_ai_credits: number;
  monthly_automation_runs: number;
  monthly_voice_minutes: number;
  max_projects: number;
  max_users: number;
  features: Record<string, boolean>;
}

export interface BillingOverview {
  subscription: {
    id: string;
    organization: string;
    organization_name: string;
    plan: string;
    plan_detail: SubscriptionPlan;
    status: string;
    trial_ends_at: string | null;
    ai_credits_included: number;
    ai_credits_topup: number;
    ai_credits_used: number;
    credits_remaining: number;
    payment_provider: string;
    billing_email: string;
    onboarding_checklist: Record<string, boolean>;
  };
  project_quotas: Array<{
    id: string;
    project: string;
    project_name: string;
    monthly_ai_credit_limit: number | null;
    monthly_ai_credits_used: number;
    monthly_automation_limit: number | null;
    monthly_automations_used: number;
    monthly_voice_minutes_limit: number | null;
    monthly_voice_minutes_used: number;
    period_month: string;
  }>;
  credit_ledger: Array<{
    id: string;
    project_name: string;
    delta_credits: number;
    reason: string;
    actor_email: string;
    created_at: string;
  }>;
  invoices: Array<{
    id: string;
    invoice_number: string;
    amount_usd: string;
    currency: string;
    status: string;
    provider: string;
    issued_at: string;
  }>;
  white_label: WhiteLabelSettings;
  payment_gateways: Array<{
    provider: string;
    configured: boolean;
    status: string;
  }>;
}

export interface DataRetentionPolicy {
  id: string;
  organization: string;
  lead_retention_days: number;
  call_recording_retention_days: number;
  transcript_retention_days: number;
  auto_anonymize_lost_leads: boolean;
  last_enforced_at: string | null;
  last_summary: Record<string, unknown>;
}

