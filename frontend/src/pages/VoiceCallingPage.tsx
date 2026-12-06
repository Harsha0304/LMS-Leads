import React, { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Col,
  Descriptions,
  Form,
  Input,
  Modal,
  Row,
  Select,
  Space,
  Switch,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
} from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Pause, PhoneCall, PhoneForwarded, Play, Plus, OctagonAlert } from "lucide-react";
import dayjs from "dayjs";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { CallingCampaign, CallRecord, PaginatedResponse, TelephonyProvider } from "../types";

export const VoiceCallingPage: React.FC = () => {
  const { activeOrg, activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const [provModal, setProvModal] = useState(false);
  const [campModal, setCampModal] = useState(false);
  const [detailCall, setDetailCall] = useState<CallRecord | null>(null);

  const { data: providers } = useQuery({
    queryKey: ["voice-providers", activeOrg?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<TelephonyProvider>>("/voice/providers/")).data.results,
  });

  const { data: campaigns } = useQuery({
    queryKey: ["voice-campaigns", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<CallingCampaign>>("/voice/campaigns/", {
          params: { project: activeProject!.id },
        })
      ).data.results,
  });

  const { data: calls } = useQuery({
    queryKey: ["voice-calls", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<CallRecord>>("/voice/calls/", {
          params: { project: activeProject!.id },
        })
      ).data.results,
  });

  if (!activeProject) {
    return <Alert type="info" message="Select an active project to manage AI Voice Calling." />;
  }

  const handoverCalls = (calls || []).filter((c) => c.handover_requested);

  return (
    <div className="space-y-4">
      <div>
        <Typography.Title level={4} className="!mb-0.5">
          AI Voice Calling &amp; Campaigns — {activeProject.name}
        </Typography.Title>
        <Typography.Text type="secondary">
          First-level AI qualification calls (English / Hindi / Kannada), TRAI DND &amp; calling-hour controls, and human handover
        </Typography.Text>
      </div>

      <Tabs
        items={[
          {
            key: "calls",
            label: `Call History (${calls?.length || 0})`,
            children: (
              <Card styles={{ body: { padding: 0 } }}>
                <Table<CallRecord>
                  rowKey="id"
                  dataSource={calls || []}
                  columns={[
                    { title: "Lead", dataIndex: "lead_name", render: (n: string) => <strong>{n}</strong> },
                    { title: "Phone", dataIndex: "to_number" },
                    { title: "Language", dataIndex: "language", render: (l: string) => <Tag>{l.toUpperCase()}</Tag> },
                    {
                      title: "Status",
                      dataIndex: "status",
                      render: (s: string) => <Tag color={s === "completed" ? "green" : s === "failed" ? "red" : "blue"}>{s.toUpperCase()}</Tag>,
                    },
                    {
                      title: "Outcome",
                      dataIndex: "outcome",
                      render: (o: string) => (o ? <Tag color="purple">{o.replace(/_/g, " ").toUpperCase()}</Tag> : "—"),
                    },
                    { title: "Duration", dataIndex: "duration_seconds", render: (d: number) => `${d}s` },
                    { title: "Est. Cost", dataIndex: "estimated_cost_usd", render: (c: string) => `$${c}` },
                    { title: "Time", dataIndex: "created_at", render: (d: string) => dayjs(d).format("MMM D, HH:mm") },
                    {
                      title: "Details",
                      render: (_, r) => (
                        <Button size="small" onClick={() => setDetailCall(r)}>
                          Transcript &amp; Summary
                        </Button>
                      ),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "handover",
            label: `Human Handover Queue (${handoverCalls.length})`,
            children: (
              <Card>
                <Table<CallRecord>
                  rowKey="id"
                  dataSource={handoverCalls}
                  columns={[
                    { title: "Lead", dataIndex: "lead_name" },
                    { title: "Phone", dataIndex: "to_number" },
                    { title: "Handover Status", dataIndex: "handover_status", render: (s: string) => <Tag color="orange">{s.toUpperCase()}</Tag> },
                    { title: "Assigned Executive", dataIndex: "assigned_human_name", render: (n: string | null) => n || "Unassigned" },
                    {
                      title: "Action",
                      render: (_, r) => (
                        <Button size="small" icon={<PhoneForwarded size={13} />} onClick={() => setDetailCall(r)}>
                          Inspect
                        </Button>
                      ),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "campaigns",
            label: `Calling Campaigns (${campaigns?.length || 0})`,
            children: (
              <Card
                extra={
                  hasPermission("voice.manage") && (
                    <Button type="primary" size="small" icon={<Plus size={14} />} onClick={() => setCampModal(true)}>
                      New Calling Campaign
                    </Button>
                  )
                }
              >
                <Table<CallingCampaign>
                  rowKey="id"
                  dataSource={campaigns || []}
                  columns={[
                    { title: "Campaign", dataIndex: "name", render: (n: string) => <strong>{n}</strong> },
                    { title: "Language", dataIndex: "language", render: (l: string) => <Tag>{l.toUpperCase()}</Tag> },
                    {
                      title: "Status",
                      dataIndex: "status",
                      render: (s: string, r) => (
                        <Space>
                          <Tag color={s === "running" ? "green" : s === "stopped" ? "red" : "orange"}>{s.toUpperCase()}</Tag>
                          {r.kill_switch_triggered && <Tag color="red">KILL SWITCH</Tag>}
                        </Space>
                      ),
                    },
                    { title: "Initiated / Completed / Qualified", render: (_, r) => `${r.calls_initiated} / ${r.calls_completed} / ${r.qualified_count}` },
                    {
                      title: "Controls",
                      render: (_, r) =>
                        hasPermission("voice.manage") && (
                          <Space size="small">
                            <Button
                              size="small"
                              icon={<Play size={12} />}
                              onClick={async () => {
                                await apiClient.post(`/voice/campaigns/${r.id}/start/`);
                                queryClient.invalidateQueries({ queryKey: ["voice-campaigns"] });
                              }}
                            >
                              Start
                            </Button>
                            <Button
                              size="small"
                              icon={<Pause size={12} />}
                              onClick={async () => {
                                await apiClient.post(`/voice/campaigns/${r.id}/pause/`);
                                queryClient.invalidateQueries({ queryKey: ["voice-campaigns"] });
                              }}
                            >
                              Pause
                            </Button>
                            <Button
                              size="small"
                              danger
                              icon={<OctagonAlert size={12} />}
                              onClick={async () => {
                                await apiClient.post(`/voice/campaigns/${r.id}/stop/`);
                                message.warning("Campaign kill switch activated");
                                queryClient.invalidateQueries({ queryKey: ["voice-campaigns"] });
                              }}
                            >
                              Stop
                            </Button>
                          </Space>
                        ),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "providers",
            label: `Telephony Providers (${providers?.length || 0})`,
            children: (
              <Card
                extra={
                  hasPermission("voice.manage") && (
                    <Button type="primary" size="small" icon={<Plus size={14} />} onClick={() => setProvModal(true)}>
                      Configure Telephony
                    </Button>
                  )
                }
              >
                <Table<TelephonyProvider>
                  rowKey="id"
                  dataSource={providers || []}
                  columns={[
                    { title: "Name", dataIndex: "name" },
                    { title: "Provider", dataIndex: "provider", render: (p: string) => <Tag>{p.toUpperCase()}</Tag> },
                    { title: "Caller ID", dataIndex: "caller_id", render: (c: string) => c || "—" },
                    { title: "Calling Hours", render: (_, r) => `${r.calling_hours_start}–${r.calling_hours_end} (${r.timezone})` },
                    {
                      title: "Status",
                      dataIndex: "status",
                      render: (s: string) => (
                        <Tag color={s === "connected" ? "green" : "orange"}>{s.replace(/_/g, " ").toUpperCase()}</Tag>
                      ),
                    },
                  ]}
                />
              </Card>
            ),
          },
        ]}
      />

      <Modal title="Configure Telephony Provider" open={provModal} onCancel={() => setProvModal(false)} footer={null}>
        <Form
          layout="vertical"
          initialValues={{ provider: "exotel", calling_hours_start: "09:00", calling_hours_end: "21:00", timezone: "Asia/Kolkata", enforce_trai_hours: true }}
          onFinish={async (vals) => {
            try {
              await apiClient.post("/voice/providers/", { ...vals, project: activeProject.id });
              message.success("Telephony provider saved");
              setProvModal(false);
              queryClient.invalidateQueries({ queryKey: ["voice-providers"] });
            } catch (err) {
              message.error(getApiErrorMessage(err));
            }
          }}
        >
          <Form.Item name="provider" label="Telephony Provider">
            <Select
              options={[
                { label: "Exotel (India UL-VNO)", value: "exotel" },
                { label: "Twilio Programmable Voice", value: "twilio" },
                { label: "Knowlarity", value: "knowlarity" },
                { label: "Generic SIP / WebSocket", value: "sip" },
              ]}
            />
          </Form.Item>
          <Form.Item name="name" label="Configuration Name" rules={[{ required: true }]}>
            <Input placeholder="Exotel India Sales Trunk" />
          </Form.Item>
          <Form.Item name="caller_id" label="Approved Caller ID / 140/1600 Series">
            <Input placeholder="+9180XXXXXXXX" />
          </Form.Item>
          <Form.Item name="enforce_trai_hours" label="Enforce TRAI 09:00–21:00 Calling Hours" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Save Telephony Provider
          </Button>
        </Form>
      </Modal>

      <Modal title="Create AI Calling Campaign" open={campModal} onCancel={() => setCampModal(false)} footer={null}>
        <Form
          layout="vertical"
          initialValues={{ language: "en", max_attempts: 3, retry_interval_minutes: 120 }}
          onFinish={async (vals) => {
            try {
              await apiClient.post("/voice/campaigns/", { ...vals, project: activeProject.id });
              message.success("Calling campaign created");
              setCampModal(false);
              queryClient.invalidateQueries({ queryKey: ["voice-campaigns"] });
            } catch (err) {
              message.error(getApiErrorMessage(err));
            }
          }}
        >
          <Form.Item name="name" label="Campaign Name" rules={[{ required: true }]}>
            <Input placeholder="HMS Inbound Fast Qualification" />
          </Form.Item>
          <Form.Item name="language" label="Primary Language">
            <Select options={[{ label: "English", value: "en" }, { label: "Hindi", value: "hi" }, { label: "Kannada", value: "kn" }]} />
          </Form.Item>
          <Form.Item name="telephony_provider" label="Telephony Provider">
            <Select allowClear options={(providers || []).map((p) => ({ label: p.name, value: p.id }))} />
          </Form.Item>
          <Form.Item name="script_intro" label="AI Disclosure Intro">
            <Input.TextArea rows={2} placeholder="Honest AI introduction identifying business & project..." />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Create Campaign
          </Button>
        </Form>
      </Modal>

      <Modal
        title={`Call Detail: ${detailCall?.lead_name}`}
        open={Boolean(detailCall)}
        onCancel={() => setDetailCall(null)}
        footer={null}
        width={680}
      >
        {detailCall && (
          <div className="space-y-4">
            <Descriptions bordered size="small" column={2}>
              <Descriptions.Item label="Status">{detailCall.status}</Descriptions.Item>
              <Descriptions.Item label="Outcome">{detailCall.outcome || "—"}</Descriptions.Item>
              <Descriptions.Item label="Requirements">{detailCall.summary?.requirements || "—"}</Descriptions.Item>
              <Descriptions.Item label="Budget">{detailCall.summary?.budget || "—"}</Descriptions.Item>
              <Descriptions.Item label="Timeline">{detailCall.summary?.timeline || "—"}</Descriptions.Item>
              <Descriptions.Item label="Location">{detailCall.summary?.location || "—"}</Descriptions.Item>
              <Descriptions.Item label="Next Action" span={2}>
                {detailCall.summary?.next_action || "—"}
              </Descriptions.Item>
            </Descriptions>
            {detailCall.transcript && (
              <Card size="small" title="Call Transcript">
                <pre className="whitespace-pre-wrap text-xs m-0">{detailCall.transcript.full_text}</pre>
              </Card>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};
