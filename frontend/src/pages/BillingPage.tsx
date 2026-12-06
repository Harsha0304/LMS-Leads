import React, { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Col,
  Form,
  Input,
  InputNumber,
  Progress,
  Row,
  Spin,
  Statistic,
  Switch,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
} from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, CreditCard, Palette, ShieldCheck, Sparkles } from "lucide-react";
import dayjs from "dayjs";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { BillingOverview, SubscriptionPlan } from "../types";

export const BillingPage: React.FC = () => {
  const { activeOrg, user, hasPermission, refreshWorkspace } = useAuth();
  const queryClient = useQueryClient();
  const [grantAmount, setGrantAmount] = useState(500);
  const [wlForm] = Form.useForm();

  const { data: overview, isLoading } = useQuery({
    queryKey: ["billing-overview", activeOrg?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (await apiClient.get<BillingOverview>("/billing/overview/", { params: { organization_id: activeOrg!.id } })).data,
  });

  const { data: plans } = useQuery({
    queryKey: ["billing-plans"],
    queryFn: async () => (await apiClient.get<SubscriptionPlan[]>("/billing/plans/")).data,
  });

  const { data: diagnostics } = useQuery({
    queryKey: ["billing-diagnostics"],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () => (await apiClient.get<{ tenants: Array<Record<string, unknown>> }>("/billing/diagnostics/")).data.tenants,
  });

  const changePlanMutation = useMutation({
    mutationFn: async (planCode: string) =>
      (
        await apiClient.post("/billing/actions/change-plan/", {
          organization_id: activeOrg?.id,
          plan_code: planCode,
          payment_provider: "stripe",
        })
      ).data,
    onSuccess: (res) => {
      message.info(res.gateway_result?.message || "Plan updated.");
      queryClient.invalidateQueries({ queryKey: ["billing-overview"] });
    },
    onError: (err) => message.error(getApiErrorMessage(err)),
  });

  const grantCreditsMutation = useMutation({
    mutationFn: async () =>
      apiClient.post("/billing/actions/grant-credits/", {
        organization_id: activeOrg?.id,
        credits: grantAmount,
        reason: "Admin support credit grant",
      }),
    onSuccess: () => {
      message.success(`Granted ${grantAmount} AI credits.`);
      queryClient.invalidateQueries({ queryKey: ["billing-overview"] });
    },
    onError: (err) => message.error(getApiErrorMessage(err)),
  });

  const whiteLabelMutation = useMutation({
    mutationFn: async (values: Record<string, unknown>) =>
      apiClient.post("/billing/actions/white-label/", {
        organization_id: activeOrg?.id,
        ...values,
      }),
    onSuccess: async () => {
      message.success("White-label branding updated.");
      await refreshWorkspace();
      queryClient.invalidateQueries({ queryKey: ["billing-overview"] });
    },
    onError: (err) => message.error(getApiErrorMessage(err)),
  });

  if (isLoading || !overview) {
    return (
      <div className="flex justify-center py-20">
        <Spin size="large" />
      </div>
    );
  }

  const sub = overview.subscription;
  const totalPool = sub.ai_credits_included + sub.ai_credits_topup;
  const usedPct = totalPool ? Math.min(100, Math.round((sub.ai_credits_used / totalPool) * 100)) : 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Commercial Plan, AI Credits &amp; White-Label
          </Typography.Title>
          <Typography.Text type="secondary">
            Manage subscription lifecycle, organization/project AI quotas, invoices, and custom tenant branding
          </Typography.Text>
        </div>
        <Tag color={sub.status === "active" ? "green" : sub.status === "trialing" ? "blue" : "orange"} className="text-sm px-3 py-1">
          {sub.plan_detail.name} • {sub.status.toUpperCase()}
        </Tag>
      </div>

      {sub.payment_provider === "awaiting_configuration" && (
        <Alert
          type="warning"
          showIcon
          message="Payment Gateways Awaiting Credentials"
          description="Stripe / Razorpay API keys are not configured in server environment variables. Plan changes run in trial/pending gateway mode and no live card charges are processed."
        />
      )}

      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}>
          <Card size="small">
            <Statistic title="AI Credits Remaining" value={sub.credits_remaining} prefix={<Sparkles size={16} />} />
            <Progress percent={usedPct} size="small" status={usedPct > 90 ? "exception" : "active"} className="mt-2" />
            <div className="text-xs text-slate-500">
              {sub.ai_credits_used} used / {totalPool} total pool
            </div>
          </Card>
        </Col>
        <Col xs={24} md={8}>
          <Card size="small">
            <Statistic title="Plan Monthly Price" value={`$${sub.plan_detail.monthly_price_usd}`} prefix={<CreditCard size={16} />} />
            <div className="text-xs text-slate-500 mt-2">
              Trial ends: {sub.trial_ends_at ? dayjs(sub.trial_ends_at).format("MMM D, YYYY") : "N/A"}
            </div>
          </Card>
        </Col>
        <Col xs={24} md={8}>
          <Card size="small">
            <Statistic title="Payment Adapter Status" value="Awaiting Keys" valueStyle={{ fontSize: 18 }} />
            <div className="flex gap-2 mt-2">
              {overview.payment_gateways.map((gw) => (
                <Tag key={gw.provider} color={gw.configured ? "green" : "gold"}>
                  {gw.provider}: {gw.status}
                </Tag>
              ))}
            </div>
          </Card>
        </Col>
      </Row>

      <Tabs
        items={[
          {
            key: "plans",
            label: "Subscription Plans",
            children: (
              <Row gutter={[16, 16]}>
                {(plans || []).map((p) => {
                  const isCurrent = p.code === sub.plan_detail.code;
                  return (
                    <Col xs={24} md={8} key={p.id}>
                      <Card
                        title={p.name}
                        extra={isCurrent ? <Tag color="blue">Current</Tag> : <Tag>${p.monthly_price_usd}/mo</Tag>}
                      >
                        <Typography.Paragraph type="secondary" className="text-xs min-h-[40px]">
                          {p.description}
                        </Typography.Paragraph>
                        <div className="space-y-1 text-xs mb-4">
                          <div>AI Credits / mo: <strong>{p.monthly_ai_credits.toLocaleString()}</strong></div>
                          <div>Automation Runs / mo: <strong>{p.monthly_automation_runs.toLocaleString()}</strong></div>
                          <div>Voice Minutes / mo: <strong>{p.monthly_voice_minutes.toLocaleString()}</strong></div>
                          <div>Max Projects: <strong>{p.max_projects}</strong> • Users: <strong>{p.max_users}</strong></div>
                        </div>
                        {hasPermission("billing.manage") && (
                          <Button
                            type={isCurrent ? "default" : "primary"}
                            block
                            disabled={isCurrent}
                            loading={changePlanMutation.isPending}
                            onClick={() => changePlanMutation.mutate(p.code)}
                          >
                            {isCurrent ? "Active Plan" : `Select ${p.name}`}
                          </Button>
                        )}
                      </Card>
                    </Col>
                  );
                })}
              </Row>
            ),
          },
          {
            key: "quotas",
            label: "Project Quotas & Credit Ledger",
            children: (
              <div className="space-y-4">
                {user?.is_platform_admin && (
                  <Card size="small" title="Platform Admin Support: Grant AI Credits">
                    <div className="flex flex-wrap items-center gap-3">
                      <InputNumber min={10} max={50000} value={grantAmount} onChange={(v) => setGrantAmount(Number(v || 500))} />
                      <Button type="primary" loading={grantCreditsMutation.isPending} onClick={() => grantCreditsMutation.mutate()}>
                        Grant Credits to {activeOrg?.name}
                      </Button>
                    </div>
                  </Card>
                )}
                <Card title="Project Usage Quotas (Current Month)" styles={{ body: { padding: 0 } }}>
                  <Table
                    size="small"
                    rowKey="id"
                    pagination={false}
                    dataSource={overview.project_quotas}
                    columns={[
                      { title: "Project", dataIndex: "project_name" },
                      { title: "AI Credits Used", dataIndex: "monthly_ai_credits_used" },
                      { title: "Automations Run", dataIndex: "monthly_automations_used" },
                      { title: "Voice Minutes", dataIndex: "monthly_voice_minutes_used" },
                      { title: "Period", dataIndex: "period_month" },
                    ]}
                  />
                </Card>
                <Card title="AI Credit Ledger" styles={{ body: { padding: 0 } }}>
                  <Table
                    size="small"
                    rowKey="id"
                    pagination={false}
                    dataSource={overview.credit_ledger}
                    columns={[
                      { title: "Delta", dataIndex: "delta_credits", render: (d: number) => <Tag color={d >= 0 ? "green" : "blue"}>{d >= 0 ? `+${d}` : d}</Tag> },
                      { title: "Reason", dataIndex: "reason" },
                      { title: "Project", dataIndex: "project_name", render: (p: string) => p || "Organization" },
                      { title: "Actor", dataIndex: "actor_email" },
                      { title: "Timestamp", dataIndex: "created_at", render: (d: string) => dayjs(d).format("MMM D, HH:mm") },
                    ]}
                  />
                </Card>
              </div>
            ),
          },
          {
            key: "whitelabel",
            label: "White-Label Branding",
            children: (
              <Card title="Tenant White-Label Configuration" extra={<Palette size={16} />}>
                <Form
                  form={wlForm}
                  layout="vertical"
                  initialValues={overview.white_label}
                  onFinish={(vals) => whiteLabelMutation.mutate(vals)}
                  className="max-w-lg"
                >
                  <Form.Item label="Custom Portal Name" name="brand_name">
                    <Input placeholder="e.g. Apex Revenue Cloud" />
                  </Form.Item>
                  <Form.Item label="Brand Logo URL" name="logo_url">
                    <Input placeholder="https://..." />
                  </Form.Item>
                  <Form.Item label="Primary Theme Hex Color" name="primary_color">
                    <Input placeholder="#2563eb" />
                  </Form.Item>
                  <Form.Item label="Support Email" name="support_email">
                    <Input placeholder="support@tenant.com" />
                  </Form.Item>
                  <Form.Item label="Hide Powered By Footer" name="hide_powered_by" valuePropName="checked">
                    <Switch />
                  </Form.Item>
                  {hasPermission("billing.manage") && (
                    <Button type="primary" htmlType="submit" loading={whiteLabelMutation.isPending}>
                      Save White-Label Theme
                    </Button>
                  )}
                </Form>
              </Card>
            ),
          },
          {
            key: "invoices",
            label: "Invoices",
            children: (
              <Card styles={{ body: { padding: 0 } }}>
                <Table
                  rowKey="id"
                  pagination={false}
                  dataSource={overview.invoices}
                  columns={[
                    { title: "Invoice #", dataIndex: "invoice_number" },
                    { title: "Amount", dataIndex: "amount_usd", render: (a: string) => `$${a}` },
                    { title: "Status", dataIndex: "status", render: (s: string) => <Tag color={s === "paid" ? "green" : "gold"}>{s}</Tag> },
                    { title: "Gateway", dataIndex: "provider" },
                    { title: "Issued", dataIndex: "issued_at", render: (d: string) => dayjs(d).format("MMM D, YYYY") },
                  ]}
                />
              </Card>
            ),
          },
          ...(user?.is_platform_admin
            ? [
                {
                  key: "diagnostics",
                  label: "Platform Admin Diagnostics",
                  children: (
                    <Card
                      title="Cross-Tenant Operational Health"
                      extra={<Tag icon={<ShieldCheck size={12} />} color="purple">Platform Super Admin</Tag>}
                      styles={{ body: { padding: 0 } }}
                    >
                      <Table
                        size="small"
                        rowKey="organization_id"
                        pagination={false}
                        dataSource={diagnostics || []}
                        columns={[
                          { title: "Tenant", dataIndex: "organization_name", render: (t: string) => <span className="font-medium flex items-center gap-1"><Building2 size={14} />{t}</span> },
                          { title: "Plan", dataIndex: "plan_code", render: (p: string) => <Tag>{p}</Tag> },
                          { title: "Status", dataIndex: "subscription_status", render: (s: string) => <Tag color="blue">{s}</Tag> },
                          { title: "Credits Left", dataIndex: "credits_remaining" },
                          { title: "Leads", dataIndex: "total_leads" },
                          { title: "Projects", dataIndex: "active_projects" },
                          { title: "24h Failed Webhooks", dataIndex: "failed_whatsapp_webhooks_24h", render: (n: number) => <Tag color={n > 0 ? "red" : "green"}>{n}</Tag> },
                        ]}
                      />
                    </Card>
                  ),
                },
              ]
            : []),
        ]}
      />
    </div>
  );
};
