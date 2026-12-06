import React from "react";
import {
  Alert,
  Button,
  Card,
  Col,
  Empty,
  Progress,
  Row,
  Spin,
  Statistic,
  Table,
  Tabs,
  Tag,
  Typography,
} from "antd";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  Brain,
  DollarSign,
  PhoneCall,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiClient } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { SalesIntelligenceOverview } from "../types";

const SENTIMENT_COLORS: Record<string, string> = {
  positive: "#16a34a",
  neutral: "#3b82f6",
  negative: "#f59e0b",
  frustrated: "#dc2626",
};

export const IntelligencePage: React.FC = () => {
  const { activeOrg, activeProject } = useAuth();

  const { data, isLoading, isFetching, refetch } = useQuery({
    queryKey: ["sales-intelligence", activeOrg?.id, activeProject?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (
        await apiClient.get<SalesIntelligenceOverview>("/intelligence/overview/", {
          params: {
            organization_id: activeOrg?.id,
            project_id: activeProject?.id,
          },
        })
      ).data,
  });

  if (isLoading || !data) {
    return (
      <div className="flex justify-center py-20">
        <Spin size="large" />
      </div>
    );
  }

  const sentimentData = Object.entries(data.sentiment_distribution || {}).map(([name, value]) => ({
    name: name.toUpperCase(),
    value,
    color: SENTIMENT_COLORS[name] || "#64748b",
  }));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Sales Intelligence &amp; Forecasting
          </Typography.Title>
          <Typography.Text type="secondary">
            SLA compliance, lead leakage detection, explainable revenue forecast, campaign ROI &amp; AI call quality
          </Typography.Text>
        </div>
        <Button
          icon={<RefreshCw size={15} />}
          loading={isFetching}
          onClick={() => refetch()}
        >
          Refresh Intelligence
        </Button>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card size="small">
            <Statistic
              title={`First-Response SLA (${data.sla_config.first_response_sla_minutes}m target)`}
              value={data.sla_monitoring.compliance_pct}
              suffix="%"
              valueStyle={{ color: data.sla_monitoring.compliance_pct >= 80 ? "#16a34a" : "#d97706" }}
              prefix={<AlertTriangle size={16} />}
            />
            <div className="text-xs text-slate-500 mt-1">
              {data.sla_monitoring.breached} breached • {data.sla_monitoring.at_risk} at risk
            </div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card size="small">
            <Statistic
              title="Leaking Pipeline Leads"
              value={data.lead_leakage.total_leaking}
              valueStyle={{ color: data.lead_leakage.total_leaking > 0 ? "#dc2626" : "#16a34a" }}
              prefix={<ShieldAlert size={16} />}
            />
            <div className="text-xs text-slate-500 mt-1">
              Stale &gt; {data.sla_config.stale_lead_days}d or missing follow-up
            </div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card size="small">
            <Statistic
              title="Weighted Pipeline Forecast"
              value={data.revenue_forecast.weighted_forecast_usd}
              precision={0}
              prefix={<DollarSign size={16} />}
              valueStyle={{ color: "#2563eb" }}
            />
            <div className="text-xs text-slate-500 mt-1">
              Commit: ${data.revenue_forecast.commit_usd.toLocaleString()} • {data.revenue_forecast.open_deal_count} open deals
            </div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card size="small">
            <Statistic
              title="AI Call Quality Score"
              value={data.call_quality.average_score ?? "N/A"}
              suffix={data.call_quality.average_score !== null ? "/100" : ""}
              prefix={<PhoneCall size={16} />}
            />
            <div className="text-xs text-slate-500 mt-1">
              {data.call_quality.evaluated_calls} calls audited for disclosure &amp; discovery
            </div>
          </Card>
        </Col>
      </Row>

      <Tabs
        items={[
          {
            key: "forecast",
            label: "Revenue Forecast & Assumptions",
            children: (
              <div className="space-y-4">
                <Alert
                  type="info"
                  showIcon
                  message="Forecasting Model Assumptions & Known Limitations"
                  description={
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs mt-1">
                      <div>
                        <div className="font-semibold mb-1">Underlying Assumptions</div>
                        <ul className="list-disc pl-4 space-y-0.5">
                          {data.revenue_forecast.assumptions.map((a, i) => (
                            <li key={i}>{a}</li>
                          ))}
                        </ul>
                      </div>
                      <div>
                        <div className="font-semibold mb-1">Model Limitations</div>
                        <ul className="list-disc pl-4 space-y-0.5">
                          {data.revenue_forecast.limitations.map((l, i) => (
                            <li key={i}>{l}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  }
                />
                <Row gutter={[16, 16]}>
                  <Col xs={24} lg={14}>
                    <Card title="Weighted Revenue by Pipeline Stage" size="small">
                      {data.revenue_forecast.stage_breakdown.length === 0 ? (
                        <Empty description="No open pipeline deals" />
                      ) : (
                        <ResponsiveContainer width="100%" height={260}>
                          <BarChart data={data.revenue_forecast.stage_breakdown}>
                            <CartesianGrid strokeDasharray="3 3" />
                            <XAxis dataKey="stage" />
                            <YAxis />
                            <Tooltip />
                            <Bar dataKey="weighted_usd" name="Weighted USD" fill="#2563eb" radius={[4, 4, 0, 0]} />
                          </BarChart>
                        </ResponsiveContainer>
                      )}
                    </Card>
                  </Col>
                  <Col xs={24} lg={10}>
                    <Card title="Forecast Confidence Buckets" size="small">
                      <div className="space-y-3 text-sm">
                        <div className="flex justify-between items-center">
                          <span>Closed Won (Actual)</span>
                          <Tag color="green">${data.revenue_forecast.closed_won_usd.toLocaleString()}</Tag>
                        </div>
                        <div className="flex justify-between items-center">
                          <span>Commit (&ge;70% prob / Hot)</span>
                          <Tag color="blue">${data.revenue_forecast.commit_usd.toLocaleString()}</Tag>
                        </div>
                        <div className="flex justify-between items-center">
                          <span>Best Case (40-69% prob)</span>
                          <Tag color="cyan">${data.revenue_forecast.best_case_usd.toLocaleString()}</Tag>
                        </div>
                        <div className="flex justify-between items-center">
                          <span>Early Pipeline (&lt;40% prob)</span>
                          <Tag>${data.revenue_forecast.early_pipeline_usd.toLocaleString()}</Tag>
                        </div>
                      </div>
                    </Card>
                  </Col>
                </Row>
              </div>
            ),
          },
          {
            key: "sla",
            label: `SLA Breaches & Leakage (${data.lead_leakage.total_leaking})`,
            children: (
              <Row gutter={[16, 16]}>
                <Col xs={24} lg={12}>
                  <Card title="First-Response SLA Breach Queue" size="small" styles={{ body: { padding: 0 } }}>
                    <Table
                      size="small"
                      rowKey="lead_id"
                      pagination={false}
                      dataSource={data.sla_monitoring.breach_queue}
                      columns={[
                        {
                          title: "Lead",
                          dataIndex: "full_name",
                          render: (t: string, r) => <Link to={`/leads/${r.lead_id}`} className="text-blue-600">{t}</Link>,
                        },
                        { title: "Owner", dataIndex: "owner_name" },
                        {
                          title: "Elapsed",
                          dataIndex: "elapsed_minutes",
                          render: (m: number) => <Tag color="red">{m}m</Tag>,
                        },
                      ]}
                    />
                  </Card>
                </Col>
                <Col xs={24} lg={12}>
                  <Card title="Pipeline Leakage Alerts" size="small" styles={{ body: { padding: 0 } }}>
                    <Table
                      size="small"
                      rowKey="lead_id"
                      pagination={false}
                      dataSource={data.lead_leakage.items}
                      columns={[
                        {
                          title: "Lead",
                          dataIndex: "full_name",
                          render: (t: string, r) => <Link to={`/leads/${r.lead_id}`} className="text-blue-600">{t}</Link>,
                        },
                        {
                          title: "Score",
                          dataIndex: "qualification_score",
                          render: (s: number) => <Tag color={s >= 60 ? "green" : "default"}>{s}</Tag>,
                        },
                        {
                          title: "Risk Signals",
                          dataIndex: "leak_reasons",
                          render: (reasons: string[]) => (
                            <div className="space-y-1">
                              {reasons.map((rs, idx) => (
                                <Tag color="orange" key={idx} className="text-[11px]">{rs}</Tag>
                              ))}
                            </div>
                          ),
                        },
                      ]}
                    />
                  </Card>
                </Col>
              </Row>
            ),
          },
          {
            key: "recovery",
            label: `Lost-Lead Recovery (${data.lost_lead_recovery.length})`,
            children: (
              <Card
                title="Recoverable Lost Deals (Compliance Verified)"
                extra={<Tag icon={<RotateCcw size={12} />}>Last 90 days</Tag>}
                styles={{ body: { padding: 0 } }}
              >
                <Table
                  rowKey="lead_id"
                  pagination={false}
                  dataSource={data.lost_lead_recovery}
                  columns={[
                    {
                      title: "Lead",
                      dataIndex: "full_name",
                      render: (t: string, r) => <Link to={`/leads/${r.lead_id}`} className="font-medium text-blue-600">{t}</Link>,
                    },
                    { title: "Lost Reason", dataIndex: "lost_reason" },
                    { title: "Score", dataIndex: "qualification_score", render: (s: number) => <Tag>{s}</Tag> },
                    {
                      title: "WhatsApp Opt-In",
                      dataIndex: "whatsapp_eligible",
                      render: (ok: boolean, r) => <Tag color={ok ? "green" : "red"}>{ok ? "Eligible" : r.compliance_note}</Tag>,
                    },
                    { title: "AI Recovery Angle", dataIndex: "suggested_angle" },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "roi",
            label: "Campaign ROI",
            children: (
              <div className="space-y-3">
                <Alert
                  type="warning"
                  showIcon
                  message="Attribution Scope"
                  description={`${data.campaign_roi.assumptions.join(" ")} Limitations: ${data.campaign_roi.limitations.join(" ")}`}
                />
                <Card styles={{ body: { padding: 0 } }}>
                  <Table
                    rowKey="campaign_id"
                    pagination={false}
                    dataSource={data.campaign_roi.campaigns}
                    columns={[
                      { title: "Campaign", dataIndex: "name", render: (n: string) => <span className="font-medium">{n}</span> },
                      { title: "Channel", dataIndex: "channel", render: (c: string) => <Tag>{c || "General"}</Tag> },
                      { title: "Budget ($)", dataIndex: "budget_usd", render: (v: number) => `$${v.toLocaleString()}` },
                      { title: "Leads", dataIndex: "total_leads" },
                      { title: "Won", dataIndex: "won_leads" },
                      { title: "CPL ($)", dataIndex: "cpl_usd", render: (v: number | null) => (v !== null ? `$${v}` : "—") },
                      { title: "Est. Revenue ($)", dataIndex: "estimated_revenue_usd", render: (v: number) => `$${v.toLocaleString()}` },
                      {
                        title: "ROI %",
                        dataIndex: "roi_pct",
                        render: (v: number | null) =>
                          v !== null ? <Tag color={v >= 0 ? "green" : "red"}>{v}%</Tag> : "Budget $0",
                      },
                    ]}
                  />
                </Card>
              </div>
            ),
          },
          {
            key: "conversations",
            label: "Objections, Sentiment & Call QA",
            children: (
              <Row gutter={[16, 16]}>
                <Col xs={24} lg={8}>
                  <Card title="Customer Sentiment" size="small">
                    <ResponsiveContainer width="100%" height={220}>
                      <PieChart>
                        <Pie data={sentimentData} dataKey="value" nameKey="name" outerRadius={75}>
                          {sentimentData.map((entry, idx) => (
                            <Cell key={idx} fill={entry.color} />
                          ))}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                  </Card>
                </Col>
                <Col xs={24} lg={8}>
                  <Card title="Top Sales Objections" size="small">
                    {data.objections.length === 0 ? (
                      <Empty description="No objections logged yet" />
                    ) : (
                      <div className="space-y-2">
                        {data.objections.map((o, i) => (
                          <div key={i} className="flex justify-between items-center text-xs border-b pb-1.5">
                            <span className="truncate pr-2">{o.objection}</span>
                            <Tag color="volcano">{o.occurrences}x</Tag>
                          </div>
                        ))}
                      </div>
                    )}
                  </Card>
                </Col>
                <Col xs={24} lg={8}>
                  <Card title="Next-Best-Actions" size="small" extra={<Brain size={15} />}>
                    {data.next_best_actions.length === 0 ? (
                      <Empty description="Run AI lead analysis on leads" />
                    ) : (
                      <div className="space-y-2">
                        {data.next_best_actions.slice(0, 5).map((nba) => (
                          <div key={nba.lead_id} className="text-xs border-b pb-1.5">
                            <Link to={`/leads/${nba.lead_id}`} className="font-semibold text-blue-600">{nba.lead_name}</Link>
                            <div className="flex items-center gap-2 mt-0.5">
                              <Tag color="blue">{nba.next_best_action.replace(/_/g, " ")}</Tag>
                              <span className="text-slate-400">{Math.round(nba.confidence * 100)}% conf.</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </Card>
                </Col>
                <Col xs={24}>
                  <Card title="AI Call Quality Audit" size="small">
                    <Alert
                      type="info"
                      showIcon
                      className="mb-3"
                      message={data.call_quality.limitations[0]}
                    />
                    <Table
                      size="small"
                      rowKey="call_id"
                      pagination={false}
                      dataSource={data.call_quality.recent_calls}
                      columns={[
                        { title: "Lead", dataIndex: "lead_name" },
                        { title: "Outcome", dataIndex: "outcome", render: (o: string) => <Tag>{o}</Tag> },
                        { title: "Sentiment", dataIndex: "sentiment", render: (s: string) => <Tag>{s}</Tag> },
                        {
                          title: "QA Score",
                          dataIndex: "call_quality_score",
                          render: (s: number) => <Progress percent={s} size="small" style={{ width: 120 }} />,
                        },
                      ]}
                    />
                  </Card>
                </Col>
              </Row>
            ),
          },
        ]}
      />
    </div>
  );
};
