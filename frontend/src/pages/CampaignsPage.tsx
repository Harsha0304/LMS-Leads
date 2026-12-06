import React, { useState } from "react";
import { Alert, Button, Card, Col, DatePicker, Form, Input, InputNumber, Modal, Row, Select, Table, Tag, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import dayjs from "dayjs";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Campaign, PaginatedResponse } from "../types";

export const CampaignsPage: React.FC = () => {
  const { activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [modalOpen, setModalOpen] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["campaigns", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<Campaign>>("/campaigns/", {
          params: { project: activeProject!.id },
        })
      ).data,
  });

  const { data: sources } = useQuery({
    queryKey: ["lead-sources", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (await apiClient.get<Array<{ id: string; name: string }>>("/lead-sources/", { params: { project: activeProject!.id } })).data,
  });

  const handleCreate = async (values: Record<string, unknown>) => {
    if (!activeProject) return;
    try {
      const payload = {
        ...values,
        project: activeProject.id,
        start_date: values.start_date ? (values.start_date as dayjs.Dayjs).format("YYYY-MM-DD") : null,
        end_date: values.end_date ? (values.end_date as dayjs.Dayjs).format("YYYY-MM-DD") : null,
      };
      await apiClient.post("/campaigns/", payload);
      message.success("Campaign created");
      setModalOpen(false);
      queryClient.invalidateQueries({ queryKey: ["campaigns"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  if (!activeProject) {
    return <Alert type="info" message="Select an active project to manage campaigns." />;
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Campaign Management — {activeProject.name}
          </Typography.Title>
          <Typography.Text type="secondary">
            Track marketing budgets, spend, UTM attribution, and lead conversions
          </Typography.Text>
        </div>
        {hasPermission("campaign.manage") && (
          <Button type="primary" icon={<Plus size={16} />} onClick={() => setModalOpen(true)}>
            New Campaign
          </Button>
        )}
      </div>

      <Card styles={{ body: { padding: 0 } }}>
        <Table<Campaign>
          rowKey="id"
          loading={isLoading}
          dataSource={data?.results || []}
          columns={[
            {
              title: "Campaign",
              dataIndex: "name",
              render: (n: string, r) => (
                <div>
                  <div className="font-semibold">{n}</div>
                  <div className="text-xs text-slate-500">Code: {r.code} • UTM: {r.utm_campaign || "—"}</div>
                </div>
              ),
            },
            { title: "Channel", dataIndex: "channel", render: (c: string) => <Tag>{c}</Tag> },
            { title: "Source", dataIndex: "lead_source_name", render: (s: string) => s || "—" },
            {
              title: "Status",
              dataIndex: "status",
              render: (s: string) => (
                <Tag color={s === "active" ? "green" : s === "paused" ? "orange" : "default"}>{s.toUpperCase()}</Tag>
              ),
            },
            { title: "Budget", dataIndex: "budget", align: "right" },
            { title: "Spend", dataIndex: "spend", align: "right" },
            { title: "Leads", dataIndex: "lead_count", align: "right" },
            { title: "Won", dataIndex: "converted_count", align: "right" },
            {
              title: "Conv %",
              dataIndex: "conversion_rate",
              align: "right",
              render: (v: number) => <Tag color="blue">{v}%</Tag>,
            },
          ]}
        />
      </Card>

      <Modal title="Create Marketing Campaign" open={modalOpen} onCancel={() => setModalOpen(false)} footer={null} width={640}>
        <Form layout="vertical" onFinish={handleCreate} initialValues={{ status: "active", channel: "paid_social" }}>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="name" label="Campaign Name" rules={[{ required: true }]}>
                <Input placeholder="Q4 Hospital Decision Makers" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="code" label="Campaign Code" rules={[{ required: true }]}>
                <Input placeholder="HMS-Q4-2026" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="channel" label="Marketing Channel">
                <Select
                  options={[
                    { label: "Paid Social", value: "paid_social" },
                    { label: "Search (CPC)", value: "search" },
                    { label: "Email", value: "email" },
                    { label: "WhatsApp", value: "whatsapp" },
                    { label: "Events / Offline", value: "events" },
                  ]}
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="lead_source" label="Lead Source">
                <Select allowClear options={(sources || []).map((s) => ({ label: s.name, value: s.id }))} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="budget" label="Budget">
                <InputNumber className="w-full" min={0} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="spend" label="Current Spend">
                <InputNumber className="w-full" min={0} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="start_date" label="Start Date">
                <DatePicker className="w-full" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="end_date" label="End Date">
                <DatePicker className="w-full" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="utm_source" label="utm_source">
                <Input placeholder="meta" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="utm_medium" label="utm_medium">
                <Input placeholder="cpc" />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="utm_campaign" label="utm_campaign">
                <Input placeholder="hms_q4" />
              </Form.Item>
            </Col>
          </Row>
          <Button type="primary" htmlType="submit" block>
            Create Campaign
          </Button>
        </Form>
      </Modal>
    </div>
  );
};
