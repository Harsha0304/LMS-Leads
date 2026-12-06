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
  notification_preferences: Record<string, boolean>;
  last_active_at?: string | null;
  date_joined?: string;
}

export interface WorkspaceOrg {
  id: string;
  name: string;
  slug: string;
  code: string;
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
