import React, { useState } from "react";
import { Alert, Button, Card, Form, Input, InputNumber, Modal, Select, Switch, Table, Tabs, Tag, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, ShieldAlert } from "lucide-react";
import dayjs from "dayjs";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { DataRetentionPolicy, PaginatedResponse } from "../types";

interface ScoringRule {
  id: string;
  name: string;
  field_name: string;
  operator: string;
  expected_value: string;
  points: number;
  is_active: boolean;
}

interface AuditLogItem {
  id: string;
  actor_email: string;
  actor_name: string;
  action: string;
  entity_type: string;
  entity_id: string;
  ip_address: string | null;
  created_at: string;
}

export const SettingsPage: React.FC = () => {
  const { activeOrg, activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [ruleModalOpen, setRuleModalOpen] = useState(false);

  const { data: scoringRules } = useQuery({
    queryKey: ["scoring-rules", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<ScoringRule>>("/scoring/", {
          params: { project: activeProject!.id },
        })
      ).data.results,
  });

  const { data: auditLogs, isLoading: auditLoading } = useQuery({
    queryKey: ["audit-logs", activeOrg?.id],
    enabled: Boolean(activeOrg && hasPermission("audit.view")),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<AuditLogItem>>("/audit-logs/", {
          params: { organization: activeOrg!.id },
        })
      ).data.results,
  });

  const { data: retentionPolicies } = useQuery({
    queryKey: ["retention-policies", activeOrg?.id],
    enabled: Boolean(activeOrg && hasPermission("compliance.view")),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<DataRetentionPolicy>>("/compliance/retention-policies/", {
          params: { organization: activeOrg!.id },
        })
      ).data.results,
  });

  const activePolicy = retentionPolicies?.[0] || null;

  const handleAddRule = async (values: Record<string, unknown>) => {
    if (!activeProject) return;
    try {
      await apiClient.post("/scoring/", { ...values, project: activeProject.id });
      message.success("Lead scoring rule added");
      setRuleModalOpen(false);
      queryClient.invalidateQueries({ queryKey: ["scoring-rules"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <Typography.Title level={4} className="!mb-0.5">
          Platform & Tenant Settings
        </Typography.Title>
        <Typography.Text type="secondary">
          Lead scoring configuration, security audit logs, and workspace preferences
        </Typography.Text>
      </div>

      <Tabs
        items={[
          {
            key: "scoring",
            label: "Lead Scoring Rules",
            children: (
              <Card
                title={`Lead Scoring Rules — ${activeProject?.name || "Select Project"}`}
                extra={
                  activeProject &&
                  hasPermission("project.configure") && (
                    <Button type="primary" size="small" icon={<Plus size={14} />} onClick={() => setRuleModalOpen(true)}>
                      Add Rule
                    </Button>
                  )
                }
              >
                <Table<ScoringRule>
                  rowKey="id"
                  pagination={false}
                  dataSource={scoringRules || []}
                  columns={[
                    { title: "Rule Name", dataIndex: "name" },
                    { title: "Field", dataIndex: "field_name", render: (f: string) => <code>{f}</code> },
                    { title: "Operator", dataIndex: "operator", render: (o: string) => <Tag>{o}</Tag> },
                    { title: "Expected Value", dataIndex: "expected_value", render: (v: string) => v || "—" },
                    { title: "Points", dataIndex: "points", render: (p: number) => <Tag color="green">+{p}</Tag> },
                    {
                      title: "Status",
                      dataIndex: "is_active",
                      render: (a: boolean) => <Tag color={a ? "blue" : "default"}>{a ? "Active" : "Disabled"}</Tag>,
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "audit",
            label: "Audit Logs",
            children: (
              <Card title={`Security & Activity Audit Trail — ${activeOrg?.name || ""}`}>
                <Table<AuditLogItem>
                  rowKey="id"
                  loading={auditLoading}
                  dataSource={auditLogs || []}
                  columns={[
                    { title: "Action", dataIndex: "action", render: (a: string) => <Tag color="blue">{a}</Tag> },
                    { title: "Entity", render: (_, r) => `${r.entity_type} ${r.entity_id ? `(${r.entity_id.slice(0, 8)})` : ""}` },
                    { title: "Actor", render: (_, r) => r.actor_email || r.actor_name },
                    { title: "IP Address", dataIndex: "ip_address", render: (ip: string | null) => ip || "—" },
                    {
                      title: "Timestamp",
                      dataIndex: "created_at",
                      render: (d: string) => dayjs(d).format("MMM D, YYYY HH:mm:ss"),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "retention",
            label: "Data Retention & Erasure",
            children: (
              <Card
                title={`GDPR / DPDP Data Retention Policy — ${activeOrg?.name || ""}`}
                extra={<Tag icon={<ShieldAlert size={12} />} color="purple">Privacy Governance</Tag>}
              >
                {activePolicy ? (
                  <div className="space-y-4 max-w-xl">
                    <Form
                      layout="vertical"
                      initialValues={activePolicy}
                      onFinish={async (vals) => {
                        try {
                          await apiClient.patch(`/compliance/retention-policies/${activePolicy.id}/`, vals);
                          message.success("Retention policy updated.");
                          queryClient.invalidateQueries({ queryKey: ["retention-policies"] });
                        } catch (err) {
                          message.error(getApiErrorMessage(err));
                        }
                      }}
                    >
                      <Form.Item name="lead_retention_days" label="Lost Lead PII Retention (days)">
                        <InputNumber min={30} max={3650} className="w-full" />
                      </Form.Item>
                      <Form.Item name="transcript_retention_days" label="Call Transcript Retention (days)">
                        <InputNumber min={30} max={3650} className="w-full" />
                      </Form.Item>
                      <Form.Item name="call_recording_retention_days" label="Call Recording Retention (days)">
                        <InputNumber min={30} max={3650} className="w-full" />
                      </Form.Item>
                      <Form.Item name="auto_anonymize_lost_leads" label="Anonymize Expired Lost Leads" valuePropName="checked">
                        <Switch />
                      </Form.Item>
                      {hasPermission("compliance.manage") && (
                        <div className="flex flex-wrap gap-2">
                          <Button type="primary" htmlType="submit">Save Retention Policy</Button>
                          <Button
                            onClick={async () => {
                              const res = await apiClient.post(`/compliance/retention-policies/${activePolicy.id}/enforce/`, { dry_run: true });
                              message.info(
                                `Dry-Run Preview: ${res.data.eligible_leads_to_anonymize} expired leads, ${res.data.eligible_transcripts_to_purge} expired transcripts.`
                              );
                            }}
                          >
                            Dry-Run Preview
                          </Button>
                          <Button
                            danger
                            onClick={async () => {
                              const res = await apiClient.post(`/compliance/retention-policies/${activePolicy.id}/enforce/`, { dry_run: false });
                              message.success(
                                `Enforced: ${res.data.eligible_leads_to_anonymize} leads redacted, ${res.data.eligible_transcripts_to_purge} transcripts purged.`
                              );
                              queryClient.invalidateQueries({ queryKey: ["retention-policies"] });
                            }}
                          >
                            Enforce Policy Now
                          </Button>
                        </div>
                      )}
                    </Form>
                    {activePolicy.last_enforced_at && (
                      <Alert
                        type="success"
                        message={`Last enforced ${dayjs(activePolicy.last_enforced_at).format("MMM D, YYYY HH:mm")}`}
                        description={JSON.stringify(activePolicy.last_summary)}
                      />
                    )}
                  </div>
                ) : (
                  <Alert type="info" message="No retention policy found for this organization." />
                )}
              </Card>
            ),
          },
        ]}
      />

      <Modal title="Add Lead Scoring Rule" open={ruleModalOpen} onCancel={() => setRuleModalOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleAddRule} initialValues={{ operator: "exists", points: 15 }}>
          <Form.Item name="name" label="Rule Name" rules={[{ required: true }]}>
            <Input placeholder="Enterprise Company Bonus" />
          </Form.Item>
          <Form.Item name="field_name" label="Lead or Custom Field Name" rules={[{ required: true }]}>
            <Input placeholder="company" />
          </Form.Item>
          <Form.Item name="operator" label="Condition">
            <Select
              options={[
                { label: "Field Is Present", value: "exists" },
                { label: "Equals", value: "equals" },
                { label: "Contains", value: "contains" },
              ]}
            />
          </Form.Item>
          <Form.Item name="expected_value" label="Expected Value (if Equals/Contains)">
            <Input />
          </Form.Item>
          <Form.Item name="points" label="Score Points" rules={[{ required: true }]}>
            <InputNumber className="w-full" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Save Scoring Rule
          </Button>
        </Form>
      </Modal>
    </div>
  );
};
