import React, { useState } from "react";
import { Button, Card, Col, DatePicker, Row, Select, Skeleton, Table, Tabs, Tag, Typography, message } from "antd";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import dayjs from "dayjs";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";

const { RangePicker } = DatePicker;

export const ReportsPage: React.FC = () => {
  const { activeOrg, activeProject, projects, hasPermission } = useAuth();
  const [projectId, setProjectId] = useState<string>("all");
  const [dateRange, setDateRange] = useState<[dayjs.Dayjs, dayjs.Dayjs] | null>(null);

  const orgProjects = projects.filter((p) => p.organization_id === activeOrg?.id);
  const queryParams = {
    organization_id: activeOrg?.id,
    project_id: projectId === "all" ? undefined : projectId === "active" ? activeProject?.id : projectId,
    date_from: dateRange?.[0]?.format("YYYY-MM-DD"),
    date_to: dateRange?.[1]?.format("YYYY-MM-DD"),
  };

  const { data: sources, isLoading: srcLoading } = useQuery({
    queryKey: ["report-sources", queryParams],
    enabled: Boolean(activeOrg),
    queryFn: async () => (await apiClient.get("/reports/sources/", { params: queryParams })).data.sources,
  });

  const { data: campaigns } = useQuery({
    queryKey: ["report-campaigns", queryParams],
    enabled: Boolean(activeOrg),
    queryFn: async () => (await apiClient.get("/reports/campaigns/", { params: queryParams })).data.campaigns,
  });

  const { data: executives } = useQuery({
    queryKey: ["report-executives", queryParams],
    enabled: Boolean(activeOrg),
    queryFn: async () => (await apiClient.get("/reports/executives/", { params: queryParams })).data.executives,
  });

  const { data: ageing } = useQuery({
    queryKey: ["report-ageing", queryParams],
    enabled: Boolean(activeOrg),
    queryFn: async () => (await apiClient.get("/reports/ageing/", { params: queryParams })).data.ageing_buckets,
  });

  const { data: funnel } = useQuery({
    queryKey: ["report-funnel", queryParams],
    enabled: Boolean(activeOrg),
    queryFn: async () => (await apiClient.get("/reports/funnel/", { params: queryParams })).data.funnel,
  });

  const handleExport = async () => {
    try {
      const res = await apiClient.get("/reports/export/", { params: queryParams, responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = "bizentrix_analytics_report.csv";
      a.click();
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const ageingChartData = ageing
    ? [
        { bucket: "0-3 days", count: ageing["0_3_days"] },
        { bucket: "4-7 days", count: ageing["4_7_days"] },
        { bucket: "8-14 days", count: ageing["8_14_days"] },
        { bucket: "15-30 days", count: ageing["15_30_days"] },
        { bucket: "30+ days", count: ageing["30_plus_days"] },
      ]
    : [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Reports & Analytics
          </Typography.Title>
          <Typography.Text type="secondary">
            Conversion, source attribution, campaign ROI, executive KPIs, and lead ageing
          </Typography.Text>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Select
            value={projectId}
            onChange={setProjectId}
            style={{ width: 210 }}
            options={[
              { label: "All Permitted Projects", value: "all" },
              ...orgProjects.map((p) => ({ label: p.name, value: p.id })),
            ]}
          />
          <RangePicker value={dateRange} onChange={(v) => setDateRange(v as [dayjs.Dayjs, dayjs.Dayjs] | null)} />
          {hasPermission("report.export") && (
            <Button icon={<Download size={15} />} onClick={handleExport}>
              Export CSV
            </Button>
          )}
        </div>
      </div>

      {srcLoading ? (
        <Skeleton active paragraph={{ rows: 8 }} />
      ) : (
        <Tabs
          items={[
            {
              key: "sources",
              label: "Lead Sources",
              children: (
                <Card>
                  <Table
                    rowKey="source_name"
                    dataSource={sources || []}
                    pagination={false}
                    columns={[
                      { title: "Source", dataIndex: "source_name" },
                      { title: "Channel", dataIndex: "channel", render: (c: string) => <Tag>{c || "direct"}</Tag> },
                      { title: "Total Leads", dataIndex: "total", align: "right" },
                      { title: "Qualified", dataIndex: "qualified", align: "right" },
                      { title: "Won", dataIndex: "won", align: "right" },
                      { title: "Lost", dataIndex: "lost", align: "right" },
                      { title: "Conv %", dataIndex: "conversion_rate", align: "right", render: (v: number) => `${v}%` },
                    ]}
                  />
                </Card>
              ),
            },
            {
              key: "campaigns",
              label: "Campaign Performance",
              children: (
                <Card>
                  <Table
                    rowKey="id"
                    dataSource={campaigns || []}
                    pagination={false}
                    columns={[
                      { title: "Campaign", dataIndex: "name" },
                      { title: "Project", dataIndex: "project_name" },
                      { title: "Spend", dataIndex: "spend", align: "right" },
                      { title: "Leads", dataIndex: "total_leads", align: "right" },
                      { title: "Won", dataIndex: "won_leads", align: "right" },
                      { title: "Cost/Lead", dataIndex: "cost_per_lead", align: "right" },
                      { title: "Conv %", dataIndex: "conversion_rate", align: "right", render: (v: number) => `${v}%` },
                    ]}
                  />
                </Card>
              ),
            },
            {
              key: "executives",
              label: "Executive Performance",
              children: (
                <Card>
                  <Table
                    rowKey="owner_id"
                    dataSource={executives || []}
                    pagination={false}
                    columns={[
                      { title: "Executive", dataIndex: "owner_name" },
                      { title: "Total Leads", dataIndex: "total_leads", align: "right" },
                      { title: "Won", dataIndex: "won_leads", align: "right" },
                      { title: "Lost", dataIndex: "lost_leads", align: "right" },
                      { title: "Avg Score", dataIndex: "avg_score", align: "right" },
                      { title: "Completed Follow-ups", dataIndex: "completed_followups", align: "right" },
                      { title: "Overdue Follow-ups", dataIndex: "overdue_followups", align: "right" },
                      { title: "Conv %", dataIndex: "conversion_rate", align: "right", render: (v: number) => <Tag color="green">{v}%</Tag> },
                    ]}
                  />
                </Card>
              ),
            },
            {
              key: "pipeline",
              label: "Pipeline & Lead Ageing",
              children: (
                <Row gutter={[16, 16]}>
                  <Col xs={24} lg={12}>
                    <Card title="Pipeline Stage Distribution">
                      <ResponsiveContainer width="100%" height={260}>
                        <BarChart data={funnel || []}>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis dataKey="stage_name" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} />
                          <Tooltip />
                          <Bar dataKey="count" fill="#2563eb" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </Card>
                  </Col>
                  <Col xs={24} lg={12}>
                    <Card title="Open Lead Ageing Buckets">
                      <ResponsiveContainer width="100%" height={260}>
                        <BarChart data={ageingChartData}>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis dataKey="bucket" />
                          <YAxis allowDecimals={false} />
                          <Tooltip />
                          <Bar dataKey="count" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </Card>
                  </Col>
                </Row>
              ),
            },
          ]}
        />
      )}
    </div>
  );
};
