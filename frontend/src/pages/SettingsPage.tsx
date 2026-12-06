import React, { useState } from "react";
import { Button, Card, Form, Input, InputNumber, Modal, Select, Table, Tabs, Tag, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import dayjs from "dayjs";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { PaginatedResponse } from "../types";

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
