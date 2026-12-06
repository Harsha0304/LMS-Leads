import React, { useState } from "react";
import { Alert, Button, Card, Form, Input, Modal, Select, Table, Tabs, Tag, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, RefreshCw } from "lucide-react";
import dayjs from "dayjs";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { IntegrationConnection, PaginatedResponse, WebhookEvent } from "../types";

const STATUS_TAG: Record<string, string> = {
  connected: "green",
  awaiting_configuration: "orange",
  error: "red",
  disabled: "default",
  processed: "green",
  failed: "red",
  retrying: "blue",
};

export const IntegrationsPage: React.FC = () => {
  const { activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [addOpen, setAddOpen] = useState(false);

  const { data: connections, isLoading: connLoading } = useQuery({
    queryKey: ["integrations", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<IntegrationConnection>>("/integrations/connections/", {
          params: { project: activeProject!.id },
        })
      ).data.results,
  });

  const { data: events, isLoading: evtLoading } = useQuery({
    queryKey: ["webhook-events", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<WebhookEvent>>("/integrations/events/", {
          params: { project: activeProject!.id },
        })
      ).data.results,
  });

  const handleCreate = async (values: { provider: string; name: string; webhook_secret?: string }) => {
    if (!activeProject) return;
    try {
      const credentials = values.webhook_secret ? { webhook_secret: values.webhook_secret } : {};
      await apiClient.post("/integrations/connections/", {
        project: activeProject.id,
        provider: values.provider,
        name: values.name,
        credentials,
      });
      message.success("Integration connector added");
      setAddOpen(false);
      queryClient.invalidateQueries({ queryKey: ["integrations"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleReplay = async (eventId: string) => {
    try {
      await apiClient.post(`/integrations/events/${eventId}/replay/`);
      message.success("Webhook event replayed");
      queryClient.invalidateQueries({ queryKey: ["webhook-events"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  if (!activeProject) {
    return <Alert type="info" message="Select an active project to view integration connections and webhook logs." />;
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Integration Monitor — {activeProject.name}
          </Typography.Title>
          <Typography.Text type="secondary">
            Manage provider connectors, webhook signature verification, and failed-event replay
          </Typography.Text>
        </div>
        {hasPermission("integration.manage") && (
          <Button type="primary" icon={<Plus size={16} />} onClick={() => setAddOpen(true)}>
            Add Connector
          </Button>
        )}
      </div>

      <Tabs
        items={[
          {
            key: "connections",
            label: `Connections (${connections?.length || 0})`,
            children: (
              <Card styles={{ body: { padding: 0 } }}>
                <Table<IntegrationConnection>
                  rowKey="id"
                  loading={connLoading}
                  dataSource={connections || []}
                  columns={[
                    { title: "Connector Name", dataIndex: "name", render: (n: string) => <strong>{n}</strong> },
                    { title: "Provider", dataIndex: "provider", render: (p: string) => <Tag>{p}</Tag> },
                    {
                      title: "Status",
                      dataIndex: "status",
                      render: (s: string) => <Tag color={STATUS_TAG[s] || "default"}>{s.replace(/_/g, " ").toUpperCase()}</Tag>,
                    },
                    {
                      title: "Credentials",
                      dataIndex: "has_credentials",
                      render: (ok: boolean) => (ok ? <Tag color="green">Configured (Encrypted)</Tag> : <Tag color="orange">Awaiting Credentials</Tag>),
                    },
                    {
                      title: "Last Sync",
                      dataIndex: "last_synced_at",
                      render: (d: string | null) => (d ? dayjs(d).format("MMM D, HH:mm") : "Never"),
                    },
                    {
                      title: "Webhook Endpoint",
                      render: (_, r) => <code className="text-xs">/api/v1/integrations/webhooks/{r.id}/</code>,
                    },
                    { title: "Last Error", dataIndex: "last_error", render: (e: string) => e || "—" },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "events",
            label: `Webhook Events (${events?.length || 0})`,
            children: (
              <Card styles={{ body: { padding: 0 } }}>
                <Table<WebhookEvent>
                  rowKey="id"
                  loading={evtLoading}
                  dataSource={events || []}
                  columns={[
                    { title: "Connection", dataIndex: "connection_name" },
                    { title: "Event Type", dataIndex: "event_type" },
                    {
                      title: "Status",
                      dataIndex: "status",
                      render: (s: string) => <Tag color={STATUS_TAG[s] || "default"}>{s.toUpperCase()}</Tag>,
                    },
                    { title: "Retries", render: (_, r) => `${r.retry_count} / ${r.max_retries}` },
                    { title: "Error", dataIndex: "error_message", render: (e: string) => e || "—" },
                    {
                      title: "Received",
                      dataIndex: "created_at",
                      render: (d: string) => dayjs(d).format("MMM D, HH:mm:ss"),
                    },
                    {
                      title: "Action",
                      render: (_, r) =>
                        r.status === "failed" && hasPermission("integration.manage") ? (
                          <Button size="small" icon={<RefreshCw size={13} />} onClick={() => handleReplay(r.id)}>
                            Replay
                          </Button>
                        ) : null,
                    },
                  ]}
                />
              </Card>
            ),
          },
        ]}
      />

      <Modal title="Add Integration Connector" open={addOpen} onCancel={() => setAddOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleCreate}>
          <Form.Item name="provider" label="Provider Adapter" rules={[{ required: true }]}>
            <Select
              options={[
                { label: "Website Forms", value: "website_forms" },
                { label: "Meta Lead Ads", value: "meta_lead_ads" },
                { label: "Google Campaign Tracking", value: "google_ads" },
                { label: "WhatsApp Business Platform", value: "whatsapp" },
                { label: "Email Provider", value: "email" },
                { label: "External REST API", value: "rest_api" },
              ]}
            />
          </Form.Item>
          <Form.Item name="name" label="Connector Name" rules={[{ required: true }]}>
            <Input placeholder="Meta Lead Ads - Main Page" />
          </Form.Item>
          <Form.Item name="webhook_secret" label="Webhook Secret (Optional — stored encrypted)">
            <Input.Password placeholder="Leave empty to mark as awaiting configuration" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Create Connector
          </Button>
        </Form>
      </Modal>
    </div>
  );
};
