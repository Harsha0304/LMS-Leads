# Database Design & Entity Relationship Diagram

All tenant-owned tables use **UUID primary keys**, explicit foreign keys to `Organization` and `Project` where applicable, and composite B-tree indexes on high-frequency filter columns (`organization_id`, `project_id`, `owner_id`, `status`, `created_at`, `normalized_phone`, `normalized_email`, `due_at`).

## ER Diagram

```mermaid
erDiagram
  Organization ||--o{ OrganizationMembership : has
  User ||--o{ OrganizationMembership : belongs
  Role ||--o{ OrganizationMembership : grants
  Organization ||--o{ Project : owns
  Project ||--o{ ProjectMembership : has
  User ||--o{ ProjectMembership : assigned
  Role ||--o{ ProjectMembership : grants
  Project ||--o{ PipelineStage : defines
  Project ||--o{ LeadSource : defines
  Project ||--o{ Campaign : runs
  Project ||--o{ CustomFieldDefinition : configures
  CustomFieldDefinition ||--o{ CustomFieldDefinitionVersion : versions
  Project ||--o{ Lead : contains
  Lead ||--o{ LeadFieldValue : stores
  CustomFieldDefinitionVersion ||--o{ LeadFieldValue : binds
  Lead ||--o{ LeadStageHistory : tracks
  Lead ||--o{ AssignmentHistory : tracks
  Lead ||--o{ Activity : logs
  Lead ||--o{ FollowUpTask : schedules
  Lead ||--o{ Document : attaches
  Project ||--o{ IntegrationConnection : connects
  IntegrationConnection ||--o{ WebhookEvent : receives
  Organization ||--o{ AuditLog : records
  User ||--o{ Notification : receives
```

## Custom Field Versioning Strategy

`CustomFieldDefinition` holds the current active schema (`label`, `field_type`, `options`, `is_required`, `current_version_number`). Whenever an administrator edits a field definition, a new immutable `CustomFieldDefinitionVersion` row is created. Each `LeadFieldValue` references the exact `definition_version` active when that value was captured, ensuring historical records are never silently reinterpreted.
