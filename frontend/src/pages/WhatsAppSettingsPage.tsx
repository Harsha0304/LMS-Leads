import React, { useState } from "react";
import { Alert, Button, Card, Form, Input, Modal, Select, Space, Table, Tabs, Tag, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, RefreshCw } from "lucide-react";
import dayjs from "dayjs";
import { Link } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type {
  PaginatedResponse,
  WhatsAppAccount,
  WhatsAppPhoneNumber,
  WhatsAppTemplate,
} from "../types";

export const WhatsAppSettingsPage: React.FC = () => {
  const { activeOrg, activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const [accModal, setAccModal] = useState(false);
  const [phoneModal, setPhoneModal] = useState(false);
  const [tplModal, setTplModal] = useState(false);
  const [supModal, setSupModal] = useState(false);

  const { data: accounts } = useQuery({
    queryKey: ["wa-accounts", activeOrg?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<WhatsAppAccount>>("/whatsapp/accounts/")).data.results,
  });

  const { data: phones } = useQuery({
    queryKey: ["wa-phones", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<WhatsAppPhoneNumber>>("/whatsapp/phone-numbers/", {
          params: { project: activeProject!.id },
        })
      ).data.results,
  });

  const { data: templates } = useQuery({
    queryKey: ["wa-templates-all", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<WhatsAppTemplate>>("/whatsapp/templates/", {
          params: { project: activeProject!.id },
        })
      ).data.results,
  });

  const { data: suppression } = useQuery({
    queryKey: ["suppression-list", activeOrg?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (
        await apiClient.get<
          PaginatedResponse<{ id: string; phone: string; channel: string; reason: string; created_at: string }>
        >("/compliance/suppression/")
      ).data.results,
  });

  const handleTestAccount = async (id: string) => {
    try {
      await apiClient.post(`/whatsapp/accounts/${id}/test-connection/`);
      message.success("Meta Cloud API connection verified");
      queryClient.invalidateQueries({ queryKey: ["wa-accounts"] });
    } catch (err) {
      message.warning(getApiErrorMessage(err));
      queryClient.invalidateQueries({ queryKey: ["wa-accounts"] });
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            WhatsApp Cloud API Configuration
          </Typography.Title>
          <Typography.Text type="secondary">
            Manage Meta WABA accounts, Phone Number IDs, approved templates, webhooks, and opt-out suppression
          </Typography.Text>
        </div>
        <Link to="/whatsapp">
          <Button type="primary">Open WhatsApp Inbox</Button>
        </Link>
      </div>

      <Alert
        type="info"
        showIcon
        message="Official Meta Webhook Callback URL"
        description={<code>{`${window.location.origin}/api/v1/whatsapp/webhook/`}</code>}
      />

      <Tabs
        items={[
          {
            key: "accounts",
            label: `WABA Accounts (${accounts?.length || 0})`,
            children: (
              <Card
                extra={
                  hasPermission("whatsapp.manage") && (
                    <Button type="primary" size="small" icon={<Plus size={14} />} onClick={() => setAccModal(true)}>
                      Connect WABA
                    </Button>
                  )
                }
              >
                <Table<WhatsAppAccount>
                  rowKey="id"
                  pagination={false}
                  dataSource={accounts || []}
                  columns={[
                    { title: "Account Name", dataIndex: "name" },
                    { title: "WABA ID", dataIndex: "waba_id", render: (v: string) => v || "—" },
                    { title: "API Version", dataIndex: "graph_api_version" },
                    {
                      title: "Status",
                      dataIndex: "status",
                      render: (s: string) => (
                        <Tag color={s === "connected" ? "green" : s === "awaiting_credentials" ? "orange" : "red"}>
                          {s.replace(/_/g, " ").toUpperCase()}
                        </Tag>
                      ),
                    },
                    {
                      title: "Credentials",
                      render: (_, r) => (r.has_access_token ? <Tag color="green">Encrypted Token</Tag> : <Tag color="orange">Awaiting Token</Tag>),
                    },
                    { title: "Verify Token", dataIndex: "webhook_verify_token", render: (t: string) => <code className="text-xs">{t}</code> },
                    {
                      title: "Action",
                      render: (_, r) => (
                        <Button size="small" icon={<RefreshCw size={13} />} onClick={() => handleTestAccount(r.id)}>
                          Test Health
                        </Button>
                      ),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "phones",
            label: `Phone Numbers (${phones?.length || 0})`,
            children: (
              <Card
                extra={
                  hasPermission("whatsapp.manage") && (
                    <Button type="primary" size="small" icon={<Plus size={14} />} onClick={() => setPhoneModal(true)}>
                      Add Phone Number
                    </Button>
                  )
                }
              >
                <Table<WhatsAppPhoneNumber>
                  rowKey="id"
                  pagination={false}
                  dataSource={phones || []}
                  columns={[
                    { title: "Display Number", dataIndex: "display_phone_number" },
                    { title: "Phone Number ID", dataIndex: "phone_number_id", render: (v: string) => <code>{v}</code> },
                    { title: "Verified Name", dataIndex: "verified_name" },
                    { title: "Account", dataIndex: "account_name" },
                    { title: "Quality", dataIndex: "quality_rating", render: (q: string) => <Tag>{q}</Tag> },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "templates",
            label: `Approved Templates (${templates?.length || 0})`,
            children: (
              <Card
                extra={
                  hasPermission("whatsapp.manage") && (
                    <Button type="primary" size="small" icon={<Plus size={14} />} onClick={() => setTplModal(true)}>
                      Register Template
                    </Button>
                  )
                }
              >
                <Table<WhatsAppTemplate>
                  rowKey="id"
                  pagination={false}
                  dataSource={templates || []}
                  columns={[
                    { title: "Template Name", dataIndex: "name" },
                    { title: "Language", dataIndex: "language" },
                    { title: "Category", dataIndex: "category", render: (c: string) => <Tag>{c}</Tag> },
                    { title: "Status", dataIndex: "status", render: (s: string) => <Tag color="green">{s}</Tag> },
                    { title: "Body Preview", dataIndex: "body_text" },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "suppression",
            label: `Opt-Out / Suppression (${suppression?.length || 0})`,
            children: (
              <Card
                extra={
                  hasPermission("compliance.manage") && (
                    <Button size="small" danger icon={<Plus size={14} />} onClick={() => setSupModal(true)}>
                      Add Suppression Entry
                    </Button>
                  )
                }
              >
                <Table
                  rowKey="id"
                  pagination={false}
                  dataSource={suppression || []}
                  columns={[
                    { title: "Phone", dataIndex: "phone" },
                    { title: "Channel", dataIndex: "channel", render: (c: string) => <Tag>{c.toUpperCase()}</Tag> },
                    { title: "Reason", dataIndex: "reason" },
                    { title: "Added At", dataIndex: "created_at", render: (d: string) => dayjs(d).format("MMM D, YYYY") },
                  ]}
                />
              </Card>
            ),
          },
        ]}
      />

      <Modal title="Connect Meta WhatsApp Business Account" open={accModal} onCancel={() => setAccModal(false)} footer={null}>
        <Form
          layout="vertical"
          initialValues={{ graph_api_version: "v22.0" }}
          onFinish={async (vals) => {
            try {
              await apiClient.post("/whatsapp/accounts/", { ...vals, project: activeProject?.id });
              message.success("WhatsApp account saved");
              setAccModal(false);
              queryClient.invalidateQueries({ queryKey: ["wa-accounts"] });
            } catch (err) {
              message.error(getApiErrorMessage(err));
            }
          }}
        >
          <Form.Item name="name" label="Account Name" rules={[{ required: true }]}>
            <Input placeholder="Bizentrix Official WhatsApp" />
          </Form.Item>
          <Form.Item name="waba_id" label="WhatsApp Business Account ID (WABA ID)">
            <Input />
          </Form.Item>
          <Form.Item name="graph_api_version" label="Meta Graph API Version">
            <Input />
          </Form.Item>
          <Form.Item name="access_token" label="Permanent System User Access Token (Optional until live)">
            <Input.Password />
          </Form.Item>
          <Form.Item name="app_secret" label="Meta App Secret (For X-Hub-Signature-256)">
            <Input.Password />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Save Account
          </Button>
        </Form>
      </Modal>

      <Modal title="Register Phone Number ID" open={phoneModal} onCancel={() => setPhoneModal(false)} footer={null}>
        <Form
          layout="vertical"
          onFinish={async (vals) => {
            try {
              await apiClient.post("/whatsapp/phone-numbers/", { ...vals, project: activeProject?.id });
              message.success("Phone number registered");
              setPhoneModal(false);
              queryClient.invalidateQueries({ queryKey: ["wa-phones"] });
            } catch (err) {
              message.error(getApiErrorMessage(err));
            }
          }}
        >
          <Form.Item name="account" label="WABA Account" rules={[{ required: true }]}>
            <Select options={(accounts || []).map((a) => ({ label: a.name, value: a.id }))} />
          </Form.Item>
          <Form.Item name="phone_number_id" label="Meta Phone Number ID" rules={[{ required: true }]}>
            <Input placeholder="105928374651234" />
          </Form.Item>
          <Form.Item name="display_phone_number" label="Display Phone Number" rules={[{ required: true }]}>
            <Input placeholder="+91 63851 62296" />
          </Form.Item>
          <Form.Item name="verified_name" label="Verified Business Name">
            <Input placeholder="Bizentrix Technologies" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Register Phone Number
          </Button>
        </Form>
      </Modal>

      <Modal title="Register Approved Template" open={tplModal} onCancel={() => setTplModal(false)} footer={null}>
        <Form
          layout="vertical"
          initialValues={{ language: "en", category: "UTILITY", status: "APPROVED" }}
          onFinish={async (vals) => {
            try {
              await apiClient.post("/whatsapp/templates/", { ...vals, project: activeProject?.id });
              message.success("Template registered");
              setTplModal(false);
              queryClient.invalidateQueries({ queryKey: ["wa-templates-all"] });
            } catch (err) {
              message.error(getApiErrorMessage(err));
            }
          }}
        >
          <Form.Item name="account" label="WABA Account" rules={[{ required: true }]}>
            <Select options={(accounts || []).map((a) => ({ label: a.name, value: a.id }))} />
          </Form.Item>
          <Form.Item name="name" label="Meta Template Name" rules={[{ required: true }]}>
            <Input placeholder="lead_welcome_intro" />
          </Form.Item>
          <Form.Item name="language" label="Language Code">
            <Input />
          </Form.Item>
          <Form.Item name="category" label="Category">
            <Select options={[{ label: "UTILITY", value: "UTILITY" }, { label: "MARKETING", value: "MARKETING" }]} />
          </Form.Item>
          <Form.Item name="body_text" label="Template Body Text" rules={[{ required: true }]}>
            <Input.TextArea rows={3} placeholder="Hello {{1}}, thank you for contacting Bizentrix!" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Save Template
          </Button>
        </Form>
      </Modal>

      <Modal title="Add Suppression / Opt-Out Entry" open={supModal} onCancel={() => setSupModal(false)} footer={null}>
        <Form
          layout="vertical"
          initialValues={{ channel: "all", reason: "manual" }}
          onFinish={async (vals) => {
            try {
              await apiClient.post("/compliance/suppression/", { ...vals, project: activeProject?.id });
              message.success("Added to suppression list");
              setSupModal(false);
              queryClient.invalidateQueries({ queryKey: ["suppression-list"] });
            } catch (err) {
              message.error(getApiErrorMessage(err));
            }
          }}
        >
          <Form.Item name="phone" label="Phone Number" rules={[{ required: true }]}>
            <Input placeholder="+9198XXXXXXXX" />
          </Form.Item>
          <Form.Item name="channel" label="Channel">
            <Select
              options={[
                { label: "All Channels", value: "all" },
                { label: "WhatsApp", value: "whatsapp" },
                { label: "Voice Calling", value: "voice" },
              ]}
            />
          </Form.Item>
          <Form.Item name="reason" label="Reason">
            <Select
              options={[
                { label: "Manual Compliance Block", value: "manual" },
                { label: "TRAI / DND", value: "dnd" },
                { label: "Customer STOP", value: "user_stop" },
              ]}
            />
          </Form.Item>
          <Button type="primary" danger htmlType="submit" block>
            Add Block
          </Button>
        </Form>
      </Modal>
    </div>
  );
};
