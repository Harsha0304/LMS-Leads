import React, { useState } from "react";
import {
  Alert,
  Card,
  Col,
  DatePicker,
  Empty,
  List,
  Row,
  Select,
  Skeleton,
  Statistic,
  Table,
  Tag,
  Typography,
} from "antd";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import dayjs from "dayjs";
import { Link } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { BillingOverview } from "../types";

const { RangePicker } = DatePicker;
const CHART_COLORS = ["#2563eb", "#06b6d4", "#8b5cf6", "#10b981", "#f59e0b", "#ef4444", "#ec4899"];

interface DashboardResponse {
  kpis: {
    total_leads: number;
    new_leads: number;
    assigned_leads: number;
    unassigned_leads: number;
    qualified_leads: number;
    converted_leads: number;
    lost_leads: number;
    todays_followups: number;
    overdue_followups: number;
    conversion_percentage: number;
  };
  lead_source_distribution: Array<{ source_name: string; count: number; won: number }>;
  project_distribution: Array<{ project_id: string; project_name: string; total: number; won: number; lost: number }>;
  executive_performance: Array<{
    owner_id: string;
    owner_name: string;
    total_leads: number;
    won_leads: number;
    qualified_leads: number;
    lost_leads: number;
    conversion_rate: number;
  }>;
  pipeline_funnel: Array<{ stage_name: string; stage_order: number; stage_color: string; count: number }>;
  recent_activities: Array<{ id: string; activity_type: string; subject: string; lead_name: string; actor_name: string; occurred_at: string }>;
  upcoming_followups: Array<{ id: string; title: string; lead_name: string; due_at: string; is_overdue: boolean }>;
}

export const DashboardPage: React.FC = () => {
  const { activeOrg, activeProject, projects } = useAuth();
  const [scopeProjectId, setScopeProjectId] = useState<string>("active");
  const [dateRange, setDateRange] = useState<[dayjs.Dayjs, dayjs.Dayjs] | null>(null);

  const effectiveProjectId = scopeProjectId === "active" ? activeProject?.id : scopeProjectId === "all" ? undefined : scopeProjectId;

  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard", activeOrg?.id, effectiveProjectId, dateRange?.[0]?.format("YYYY-MM-DD"), dateRange?.[1]?.format("YYYY-MM-DD")],
    enabled: Boolean(activeOrg),
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (activeOrg?.id) params.organization_id = activeOrg.id;
      if (effectiveProjectId) params.project_id = effectiveProjectId;
      if (dateRange?.[0]) params.date_from = dateRange[0].format("YYYY-MM-DD");
      if (dateRange?.[1]) params.date_to = dateRange[1].format("YYYY-MM-DD");
      return (await apiClient.get<DashboardResponse>("/reports/dashboard/", { params })).data;
    },
  });

  const { data: billingOverview } = useQuery({
    queryKey: ["billing-overview-dash", activeOrg?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (await apiClient.get<BillingOverview>("/billing/overview/", { params: { organization_id: activeOrg!.id } })).data,
  });

  const orgProjects = projects.filter((p) => p.organization_id === activeOrg?.id);

  if (!activeOrg) {
    return <Empty description="Select or create an organization to view the analytics dashboard." />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Executive CRM Dashboard
          </Typography.Title>
          <Typography.Text type="secondary">
            Real-time pipeline, conversion, and follow-up telemetry for {activeOrg.name}
          </Typography.Text>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Select
            value={scopeProjectId}
            onChange={setScopeProjectId}
            style={{ width: 220 }}
            options={[
              { label: `Active: ${activeProject?.name || "None"}`, value: "active" },
              { label: "All Permitted Projects", value: "all" },
              ...orgProjects.map((p) => ({ label: p.name, value: p.id })),
            ]}
          />
          <RangePicker
            value={dateRange}
            onChange={(vals) => setDateRange(vals as [dayjs.Dayjs, dayjs.Dayjs] | null)}
          />
        </div>
      </div>

      {error && <Alert type="error" message={getApiErrorMessage(error)} showIcon />}

      {billingOverview && !billingOverview.subscription.onboarding_checklist?.dismissed && (
        <Card
          size="small"
          title="SalesOS Launch Checklist"
          extra={
            <div className="flex items-center gap-2">
              <Link to="/intelligence" className="text-xs text-blue-600 hover:underline">Open Sales Intelligence &rarr;</Link>
              <Tag color="blue">{billingOverview.subscription.plan_detail.name}</Tag>
            </div>
          }
        >
          <div className="grid grid-cols-2 md:grid-cols-5 gap-2 text-xs">
            {[
              { key: "org_configured", label: "Organization Configured", route: "/organizations" },
              { key: "project_configured", label: "Project & Playbook Ready", route: "/projects" },
              { key: "ai_configured", label: "AI Provider & Knowledge", route: "/ai" },
              { key: "whatsapp_connected", label: "WhatsApp Cloud API", route: "/whatsapp/settings" },
              { key: "first_automation_active", label: "Visual Workflow Active", route: "/automation" },
            ].map((item) => {
              const done = Boolean(billingOverview.subscription.onboarding_checklist?.[item.key]);
              return (
                <Link
                  key={item.key}
                  to={item.route}
                  className="p-2 rounded border border-slate-200 hover:border-blue-400 flex items-center justify-between"
                >
                  <span className="truncate pr-1">{item.label}</span>
                  <Tag color={done ? "green" : "default"} className="!mr-0">{done ? "Done" : "Setup"}</Tag>
                </Link>
              );
            })}
          </div>
        </Card>
      )}

      {isLoading || !data ? (
        <Skeleton active paragraph={{ rows: 8 }} />
      ) : (
        <>
          <Row gutter={[14, 14]}>
            {[
              { title: "Total Leads", value: data.kpis.total_leads, color: "#1d4ed8" },
              { title: "New Leads", value: data.kpis.new_leads, color: "#0284c7" },
              { title: "Assigned", value: data.kpis.assigned_leads, color: "#4f46e5" },
              { title: "Unassigned", value: data.kpis.unassigned_leads, color: "#d97706" },
              { title: "Qualified", value: data.kpis.qualified_leads, color: "#7c3aed" },
              { title: "Converted (Won)", value: data.kpis.converted_leads, color: "#059669" },
              { title: "Lost Leads", value: data.kpis.lost_leads, color: "#dc2626" },
              { title: "Conversion Rate", value: data.kpis.conversion_percentage, suffix: "%", color: "#0d9488" },
              { title: "Today's Follow-ups", value: data.kpis.todays_followups, color: "#2563eb" },
              { title: "Overdue Follow-ups", value: data.kpis.overdue_followups, color: "#e11d48" },
            ].map((kpi) => (
              <Col xs={12} sm={8} md={6} xl={4} key={kpi.title} className="xl:flex-1">
                <Card size="small" className="h-full shadow-xs border-slate-200">
                  <Statistic
                    title={<span className="text-xs font-medium text-slate-500">{kpi.title}</span>}
                    value={kpi.value}
                    suffix={kpi.suffix}
                    valueStyle={{ color: kpi.color, fontSize: 22, fontWeight: 700 }}
                  />
                </Card>
              </Col>
            ))}
          </Row>

          <Row gutter={[16, 16]}>
            <Col xs={24} lg={14}>
              <Card title="Pipeline Funnel" className="h-full">
                {data.pipeline_funnel.length === 0 ? (
                  <Empty description="No pipeline stage data yet" />
                ) : (
                  <ResponsiveContainer width="100%" height={280}>
                    <BarChart data={data.pipeline_funnel}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="stage_name" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} />
                      <Tooltip />
                      <Bar dataKey="count" name="Leads" radius={[6, 6, 0, 0]}>
                        {data.pipeline_funnel.map((entry, idx) => (
                          <Cell key={entry.stage_name} fill={entry.stage_color || CHART_COLORS[idx % CHART_COLORS.length]} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </Card>
            </Col>

            <Col xs={24} lg={10}>
              <Card title="Lead Source Distribution" className="h-full">
                {data.lead_source_distribution.length === 0 ? (
                  <Empty description="No source data yet" />
                ) : (
                  <ResponsiveContainer width="100%" height={280}>
                    <PieChart>
                      <Pie
                        data={data.lead_source_distribution}
                        dataKey="count"
                        nameKey="source_name"
                        cx="50%"
                        cy="50%"
                        outerRadius={95}
                        label
                      >
                        {data.lead_source_distribution.map((entry, idx) => (
                          <Cell key={entry.source_name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                )}
              </Card>
            </Col>
          </Row>

          <Row gutter={[16, 16]}>
            <Col xs={24} lg={12}>
              <Card title="Project-wise Lead Distribution">
                {data.project_distribution.length === 0 ? (
                  <Empty description="No project leads yet" />
                ) : (
                  <ResponsiveContainer width="100%" height={250}>
                    <BarChart data={data.project_distribution}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="project_name" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} />
                      <Tooltip />
                      <Bar dataKey="total" name="Total Leads" fill="#2563eb" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="won" name="Won" fill="#10b981" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </Card>
            </Col>

            <Col xs={24} lg={12}>
              <Card title="Sales Executive Performance">
                <Table
                  size="small"
                  pagination={false}
                  rowKey="owner_id"
                  dataSource={data.executive_performance}
                  columns={[
                    { title: "Executive", dataIndex: "owner_name" },
                    { title: "Total", dataIndex: "total_leads", align: "right" },
                    { title: "Qualified", dataIndex: "qualified_leads", align: "right" },
                    { title: "Won", dataIndex: "won_leads", align: "right" },
                    {
                      title: "Conv %",
                      dataIndex: "conversion_rate",
                      align: "right",
                      render: (v: number) => <Tag color="green">{v}%</Tag>,
                    },
                  ]}
                />
              </Card>
            </Col>
          </Row>

          <Row gutter={[16, 16]}>
            <Col xs={24} lg={12}>
              <Card title="Recent Activities" extra={<Link to="/leads">View Leads</Link>}>
                <List
                  size="small"
                  dataSource={data.recent_activities}
                  locale={{ emptyText: "No recent activities" }}
                  renderItem={(item) => (
                    <List.Item>
                      <List.Item.Meta
                        title={
                          <span className="text-sm">
                            <Tag color="blue">{item.activity_type}</Tag> {item.subject}
                          </span>
                        }
                        description={`${item.lead_name} • by ${item.actor_name} • ${dayjs(item.occurred_at).format("MMM D, HH:mm")}`}
                      />
                    </List.Item>
                  )}
                />
              </Card>
            </Col>

            <Col xs={24} lg={12}>
              <Card title="Upcoming & Overdue Follow-ups" extra={<Link to="/followups">Manage Follow-ups</Link>}>
                <List
                  size="small"
                  dataSource={data.upcoming_followups}
                  locale={{ emptyText: "No pending follow-ups" }}
                  renderItem={(item) => (
                    <List.Item>
                      <List.Item.Meta
                        title={
                          <span className="text-sm flex items-center gap-2">
                            {item.title}
                            {item.is_overdue && <Tag color="red">Overdue</Tag>}
                          </span>
                        }
                        description={`${item.lead_name} • Due ${dayjs(item.due_at).format("MMM D, HH:mm")}`}
                      />
                    </List.Item>
                  )}
                />
              </Card>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
};
