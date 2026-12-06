import React, { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Col,
  DatePicker,
  Descriptions,
  Empty,
  Form,
  Input,
  InputNumber,
  List,
  Modal,
  Row,
  Select,
  Skeleton,
  Space,
  Tabs,
  Tag,
  Timeline,
  Typography,
  Upload,
  message,
} from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bot, CalendarPlus, Download, Edit, FileText, MessageSquare, PhoneCall, Sparkles, Upload as UploadIcon } from "lucide-react";
import dayjs from "dayjs";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Activity, AILeadAnalysis, CallRecord, FollowUpTask, Lead, PaginatedResponse, PipelineStage, WhatsAppConversation } from "../types";

export const LeadDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { hasPermission } = useAuth();

  const [editOpen, setEditOpen] = useState(false);
  const [activityOpen, setActivityOpen] = useState(false);
  const [followupOpen, setFollowupOpen] = useState(false);
  const [completeModal, setCompleteModal] = useState<FollowUpTask | null>(null);

  const { data: lead, isLoading, error } = useQuery({
    queryKey: ["lead-detail", id],
    enabled: Boolean(id),
    queryFn: async () => (await apiClient.get<Lead>(`/leads/${id}/`)).data,
  });

  const { data: stages } = useQuery({
    queryKey: ["stages", lead?.project],
    enabled: Boolean(lead?.project),
    queryFn: async () =>
      (await apiClient.get<PipelineStage[]>("/pipeline/stages/", { params: { project: lead!.project } })).data,
  });

  const { data: members } = useQuery({
    queryKey: ["project-members", lead?.project],
    enabled: Boolean(lead?.project),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<{ user_detail: { id: string; full_name: string } }>>(
          "/memberships/project/",
          { params: { project: lead!.project, is_active: true } }
        )
      ).data.results,
  });

  const { data: activities } = useQuery({
    queryKey: ["lead-activities", id],
    enabled: Boolean(id),
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<Activity>>("/activities/", { params: { lead: id } })).data.results,
  });

  const { data: followups } = useQuery({
    queryKey: ["lead-followups", id],
    enabled: Boolean(id),
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<FollowUpTask>>("/followups/", { params: { lead: id } })).data.results,
  });

  const { data: documents } = useQuery({
    queryKey: ["lead-documents", id],
    enabled: Boolean(id),
    queryFn: async () =>
      (
        await apiClient.get<
          PaginatedResponse<{ id: string; original_filename: string; file_size: number; uploaded_by_name: string; created_at: string }>
        >("/documents/", { params: { lead: id } })
      ).data.results,
  });

  const { data: stageHistory } = useQuery({
    queryKey: ["lead-stage-history", id],
    enabled: Boolean(id),
    queryFn: async () =>
      (
        await apiClient.get<
          PaginatedResponse<{ id: string; from_stage_name: string | null; to_stage_name: string; changed_by_name: string; note: string; created_at: string }>
        >("/pipeline/history/", { params: { lead: id } })
      ).data.results,
  });

  const { data: assignHistory } = useQuery({
    queryKey: ["lead-assign-history", id],
    enabled: Boolean(id),
    queryFn: async () =>
      (
        await apiClient.get<
          PaginatedResponse<{ id: string; previous_owner_name: string | null; new_owner_name: string | null; assigned_by_name: string; assignment_type: string; reason: string; created_at: string }>
        >("/assignments/history/", { params: { lead: id } })
      ).data.results,
  });

  const { data: aiData } = useQuery({
    queryKey: ["lead-ai-analysis", id],
    enabled: Boolean(id),
    queryFn: async () =>
      (
        await apiClient.get<{
          analysis: AILeadAnalysis | null;
          score_history: Array<{ id: string; score: number; classification: string; reasoning_summary: string; rule_version: number; created_at: string }>;
        }>(`/ai/leads/${id}/analyze/`)
      ).data,
  });

  const { data: waConvs } = useQuery({
    queryKey: ["lead-wa-convs", id],
    enabled: Boolean(id),
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<WhatsAppConversation>>("/whatsapp/conversations/", { params: { lead: id } })).data.results,
  });

  const { data: callHistory } = useQuery({
    queryKey: ["lead-calls", id],
    enabled: Boolean(id),
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<CallRecord>>("/voice/calls/", { params: { lead: id } })).data.results,
  });

  const handleStageChange = async (stageId: string) => {
    try {
      await apiClient.post(`/leads/${id}/move-stage/`, { stage_id: stageId });
      message.success("Pipeline stage updated");
      queryClient.invalidateQueries({ queryKey: ["lead-detail", id] });
      queryClient.invalidateQueries({ queryKey: ["lead-stage-history", id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleAssignOwner = async (ownerId: string) => {
    try {
      await apiClient.post(`/leads/${id}/assign/`, { owner_id: ownerId || null });
      message.success("Lead owner updated");
      queryClient.invalidateQueries({ queryKey: ["lead-detail", id] });
      queryClient.invalidateQueries({ queryKey: ["lead-assign-history", id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleEditLead = async (values: Record<string, unknown>) => {
    try {
      await apiClient.patch(`/leads/${id}/`, values);
      message.success("Lead updated");
      setEditOpen(false);
      queryClient.invalidateQueries({ queryKey: ["lead-detail", id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleAddActivity = async (values: Record<string, unknown>) => {
    try {
      await apiClient.post("/activities/", { ...values, lead: id });
      message.success("Activity logged");
      setActivityOpen(false);
      queryClient.invalidateQueries({ queryKey: ["lead-activities", id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleAddFollowup = async (values: { title: string; description?: string; due_at: dayjs.Dayjs; assigned_to?: string }) => {
    try {
      await apiClient.post("/followups/", {
        lead: id,
        title: values.title,
        description: values.description || "",
        due_at: values.due_at.toISOString(),
        assigned_to: values.assigned_to || undefined,
      });
      message.success("Follow-up scheduled");
      setFollowupOpen(false);
      queryClient.invalidateQueries({ queryKey: ["lead-followups", id] });
      queryClient.invalidateQueries({ queryKey: ["lead-detail", id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleCompleteFollowup = async (values: { outcome: string }) => {
    if (!completeModal) return;
    try {
      await apiClient.post(`/followups/${completeModal.id}/complete/`, values);
      message.success("Follow-up completed");
      setCompleteModal(null);
      queryClient.invalidateQueries({ queryKey: ["lead-followups", id] });
      queryClient.invalidateQueries({ queryKey: ["lead-detail", id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleUploadDoc = async (file: File) => {
    const formData = new FormData();
    formData.append("lead", id!);
    formData.append("file", file);
    try {
      await apiClient.post("/documents/", formData, { headers: { "Content-Type": "multipart/form-data" } });
      message.success("Document uploaded");
      queryClient.invalidateQueries({ queryKey: ["lead-documents", id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
    return false;
  };

  const handleDownloadDoc = async (docId: string, filename: string) => {
    try {
      const res = await apiClient.get(`/documents/${docId}/download/`, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  if (isLoading) return <Skeleton active paragraph={{ rows: 8 }} />;
  if (error || !lead) return <Alert type="error" message={getApiErrorMessage(error, "Lead not found")} />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Space>
          <Button icon={<ArrowLeft size={16} />} onClick={() => navigate("/leads")}>
            Leads
          </Button>
          <div>
            <Typography.Title level={4} className="!mb-0">
              {lead.full_name}
            </Typography.Title>
            <Typography.Text type="secondary" className="text-xs">
              {lead.organization_name} / {lead.project_name} • Score: {lead.qualification_score}
            </Typography.Text>
          </div>
        </Space>

        <Space wrap>
          {hasPermission("pipeline.move_stage") && (
            <Select
              style={{ width: 190 }}
              value={lead.stage || undefined}
              onChange={handleStageChange}
              options={(stages || []).map((s) => ({ label: s.name, value: s.id }))}
            />
          )}
          {hasPermission("lead.assign") && (
            <Select
              allowClear
              placeholder="Assign Owner"
              style={{ width: 180 }}
              value={lead.owner || undefined}
              onChange={handleAssignOwner}
              options={(members || []).map((m) => ({
                label: m.user_detail.full_name,
                value: m.user_detail.id,
              }))}
            />
          )}
          {hasPermission("lead.update") && (
            <Button icon={<Edit size={15} />} onClick={() => setEditOpen(true)}>
              Edit Lead
            </Button>
          )}
        </Space>
      </div>

      {lead.is_potential_duplicate && (
        <Alert
          type="warning"
          showIcon
          message={`Flagged as potential duplicate of ${lead.duplicate_of_name || "an existing lead"}`}
        />
      )}

      <Card>
        <Tabs
          items={[
            {
              key: "overview",
              label: "Overview",
              children: (
                <Row gutter={[16, 16]}>
                  <Col xs={24} lg={16}>
                    <Descriptions bordered column={{ xs: 1, sm: 2 }} size="small">
                      <Descriptions.Item label="Full Name">{lead.full_name}</Descriptions.Item>
                      <Descriptions.Item label="Company">{lead.company || "—"}</Descriptions.Item>
                      <Descriptions.Item label="Phone">{lead.phone || "—"}</Descriptions.Item>
                      <Descriptions.Item label="Email">{lead.email || "—"}</Descriptions.Item>
                      <Descriptions.Item label="Stage">
                        <Tag color={lead.stage_color}>{lead.stage_name || "New"}</Tag>
                      </Descriptions.Item>
                      <Descriptions.Item label="Status">
                        <Tag>{lead.status.toUpperCase()}</Tag>
                      </Descriptions.Item>
                      <Descriptions.Item label="Priority">
                        <Tag>{lead.priority.toUpperCase()}</Tag>
                      </Descriptions.Item>
                      <Descriptions.Item label="Owner">{lead.owner_name || "Unassigned"}</Descriptions.Item>
                      <Descriptions.Item label="Source">{lead.lead_source_name || "Direct"}</Descriptions.Item>
                      <Descriptions.Item label="Campaign">{lead.campaign_name || "—"}</Descriptions.Item>
                      <Descriptions.Item label="Next Follow-up">
                        {lead.next_followup_at ? dayjs(lead.next_followup_at).format("MMM D, YYYY HH:mm") : "None"}
                      </Descriptions.Item>
                      <Descriptions.Item label="Lead Ageing">{lead.ageing_days} days in stage</Descriptions.Item>
                      <Descriptions.Item label="UTM Attribution" span={{ xs: 1, sm: 2 }}>
                        {lead.utm_source || lead.utm_medium || lead.utm_campaign
                          ? `${lead.utm_source || "-"} / ${lead.utm_medium || "-"} / ${lead.utm_campaign || "-"}`
                          : "—"}
                      </Descriptions.Item>
                      <Descriptions.Item label="Notes" span={{ xs: 1, sm: 2 }}>
                        {lead.notes || "—"}
                      </Descriptions.Item>
                    </Descriptions>
                  </Col>
                  <Col xs={24} lg={8}>
                    <Card size="small" title="Custom Fields">
                      {!lead.field_values || lead.field_values.length === 0 ? (
                        <Empty description="No custom field values" />
                      ) : (
                        <List
                          size="small"
                          dataSource={lead.field_values}
                          renderItem={(fv) => (
                            <List.Item>
                              <div>
                                <div className="text-xs text-slate-500">
                                  {fv.label} <Tag className="text-[10px]">v{fv.version_number}</Tag>
                                </div>
                                <div className="font-medium text-sm">
                                  {Array.isArray(fv.value_json) ? fv.value_json.join(", ") : String(fv.value_json ?? "—")}
                                </div>
                              </div>
                            </List.Item>
                          )}
                        />
                      )}
                    </Card>
                  </Col>
                </Row>
              ),
            },
            {
              key: "activities",
              label: `Activities (${activities?.length || 0})`,
              children: (
                <div className="space-y-4">
                  <div className="flex justify-end">
                    {hasPermission("activity.create") && (
                      <Button type="primary" icon={<PhoneCall size={15} />} onClick={() => setActivityOpen(true)}>
                        Log Activity
                      </Button>
                    )}
                  </div>
                  {!activities || activities.length === 0 ? (
                    <Empty description="No activities recorded yet" />
                  ) : (
                    <Timeline
                      items={activities.map((a) => ({
                        children: (
                          <div>
                            <div className="font-semibold text-sm">
                              <Tag color="blue">{a.activity_type.toUpperCase()}</Tag> {a.subject}
                            </div>
                            <div className="text-xs text-slate-500">
                              {a.actor_name} • {dayjs(a.occurred_at).format("MMM D, YYYY HH:mm")}
                              {a.duration_minutes ? ` • ${a.duration_minutes} mins` : ""}
                            </div>
                            {a.description && <p className="text-sm mt-1 mb-0">{a.description}</p>}
                            {a.outcome && (
                              <Tag color="green" className="mt-1">
                                Outcome: {a.outcome}
                              </Tag>
                            )}
                          </div>
                        ),
                      }))}
                    />
                  )}
                </div>
              ),
            },
            {
              key: "followups",
              label: `Follow-ups (${followups?.length || 0})`,
              children: (
                <div className="space-y-4">
                  <div className="flex justify-end">
                    {hasPermission("followup.manage") && (
                      <Button type="primary" icon={<CalendarPlus size={15} />} onClick={() => setFollowupOpen(true)}>
                        Schedule Follow-up
                      </Button>
                    )}
                  </div>
                  <List
                    dataSource={followups || []}
                    locale={{ emptyText: "No follow-ups scheduled" }}
                    renderItem={(fu) => (
                      <List.Item
                        actions={
                          fu.status === "pending" || fu.status === "overdue"
                            ? [
                                <Button size="small" type="primary" onClick={() => setCompleteModal(fu)}>
                                  Complete
                                </Button>,
                              ]
                            : []
                        }
                      >
                        <List.Item.Meta
                          title={
                            <Space>
                              <span>{fu.title}</span>
                              <Tag color={fu.status === "completed" ? "green" : fu.is_overdue ? "red" : "blue"}>
                                {fu.status.toUpperCase()}
                              </Tag>
                            </Space>
                          }
                          description={`Due: ${dayjs(fu.due_at).format("MMM D, YYYY HH:mm")} • Owner: ${fu.assigned_to_name || "Unassigned"}${fu.outcome ? ` • Outcome: ${fu.outcome}` : ""}`}
                        />
                      </List.Item>
                    )}
                  />
                </div>
              ),
            },
            {
              key: "whatsapp",
              label: `WhatsApp (${waConvs?.length || 0})`,
              children: (
                <div className="space-y-4">
                  <div className="flex justify-between items-center">
                    <Typography.Text type="secondary">WhatsApp Cloud API conversations linked to this lead</Typography.Text>
                    <Space>
                      {hasPermission("whatsapp.view") && (
                        <Button
                          icon={<MessageSquare size={14} />}
                          onClick={async () => {
                            try {
                              await apiClient.post("/whatsapp/conversations/start/", { lead_id: id });
                              queryClient.invalidateQueries({ queryKey: ["lead-wa-convs", id] });
                              message.success("WhatsApp conversation initialized");
                            } catch (err) {
                              message.warning(getApiErrorMessage(err));
                            }
                          }}
                        >
                          Start / Open Thread
                        </Button>
                      )}
                      <Link to="/whatsapp">
                        <Button type="primary">Go to WhatsApp Inbox</Button>
                      </Link>
                    </Space>
                  </div>
                  <List
                    dataSource={waConvs || []}
                    locale={{ emptyText: "No WhatsApp threads for this lead yet" }}
                    renderItem={(c) => (
                      <List.Item>
                        <List.Item.Meta
                          title={<span>{c.customer_phone} • <Tag color="blue">AI {c.ai_mode.toUpperCase()}</Tag> {c.human_takeover && <Tag color="orange">Human Takeover</Tag>}</span>}
                          description={`Last message: ${c.last_message_preview || "None"} • Status: ${c.status}`}
                        />
                      </List.Item>
                    )}
                  />
                </div>
              ),
            },
            {
              key: "ai_analysis",
              label: "AI Analysis",
              children: (
                <div className="space-y-4">
                  <div className="flex justify-end gap-2">
                    {hasPermission("ai.use") && (
                      <Button
                        type="primary"
                        icon={<Sparkles size={14} />}
                        onClick={async () => {
                          try {
                            const res = await apiClient.post(`/ai/leads/${id}/analyze/`);
                            if (res.data.status === "awaiting_credentials") {
                              message.info("AI provider awaiting API key — applied rule-based AI qualification scoring");
                            } else {
                              message.success("AI lead summary & scoring updated");
                            }
                            queryClient.invalidateQueries({ queryKey: ["lead-ai-analysis", id] });
                            queryClient.invalidateQueries({ queryKey: ["lead-detail", id] });
                          } catch (err) {
                            message.warning(getApiErrorMessage(err));
                          }
                        }}
                      >
                        Run AI Summarize &amp; Score
                      </Button>
                    )}
                  </div>
                  {aiData?.analysis ? (
                    <Descriptions bordered size="small" column={{ xs: 1, sm: 2 }}>
                      <Descriptions.Item label="Intent"><Tag color="purple">{aiData.analysis.intent.replace(/_/g, " ").toUpperCase()}</Tag></Descriptions.Item>
                      <Descriptions.Item label="Next Best Action"><Tag color="green">{aiData.analysis.next_best_action.replace(/_/g, " ").toUpperCase()}</Tag></Descriptions.Item>
                      <Descriptions.Item label="Requirement" span={2}>{aiData.analysis.requirement || "—"}</Descriptions.Item>
                      <Descriptions.Item label="Budget">{aiData.analysis.budget || "—"}</Descriptions.Item>
                      <Descriptions.Item label="Timeline">{aiData.analysis.timeline || "—"}</Descriptions.Item>
                      <Descriptions.Item label="Location">{aiData.analysis.location || "—"}</Descriptions.Item>
                      <Descriptions.Item label="Concerns">{aiData.analysis.concerns || "—"}</Descriptions.Item>
                      <Descriptions.Item label="Recommended Reply" span={2}>{aiData.analysis.recommended_reply || "—"}</Descriptions.Item>
                    </Descriptions>
                  ) : (
                    <Alert type="info" message="No AI summary generated yet. Click 'Run AI Summarize & Score' above." />
                  )}
                  <Card size="small" title={<span className="flex items-center gap-1.5"><Bot size={14} /> AI Score History</span>}>
                    <List
                      size="small"
                      dataSource={aiData?.score_history || []}
                      locale={{ emptyText: "No AI score snapshots yet" }}
                      renderItem={(s: {
                        id: string;
                        score: number;
                        classification: string;
                        reasoning_summary: string;
                        explainability?: { confidence?: string; assumptions?: string[]; limitations?: string[] };
                      }) => (
                        <List.Item>
                          <div className="space-y-1 w-full">
                            <div>
                              <Tag color={s.classification === "hot" ? "red" : s.classification === "warm" ? "orange" : "blue"}>
                                {s.score} / 100 ({s.classification.toUpperCase()})
                              </Tag>
                              {s.explainability?.confidence && (
                                <Tag color="geekblue">Confidence: {s.explainability.confidence.toUpperCase()}</Tag>
                              )}
                              <span className="text-xs text-slate-600">{s.reasoning_summary}</span>
                            </div>
                            {s.explainability?.assumptions && s.explainability.assumptions.length > 0 && (
                              <div className="text-[11px] text-slate-500">
                                <strong>Assumptions:</strong> {s.explainability.assumptions.join(" ")}
                              </div>
                            )}
                            {s.explainability?.limitations && s.explainability.limitations.length > 0 && (
                              <div className="text-[11px] text-amber-700">
                                <strong>Limitations:</strong> {s.explainability.limitations.join(" ")}
                              </div>
                            )}
                          </div>
                        </List.Item>
                      )}
                    />
                  </Card>
                </div>
              ),
            },
            {
              key: "call_history",
              label: `Call History (${callHistory?.length || 0})`,
              children: (
                <div className="space-y-4">
                  <div className="flex justify-end">
                    {hasPermission("voice.call") && (
                      <Button
                        type="primary"
                        icon={<PhoneCall size={14} />}
                        onClick={async () => {
                          try {
                            const res = await apiClient.post("/voice/calls/initiate/", { lead_id: id });
                            message.info(`Call record created (status: ${res.data.status})`);
                            queryClient.invalidateQueries({ queryKey: ["lead-calls", id] });
                          } catch (err) {
                            message.warning(getApiErrorMessage(err));
                          }
                        }}
                      >
                        Initiate AI Voice Call
                      </Button>
                    )}
                  </div>
                  <List
                    dataSource={callHistory || []}
                    locale={{ emptyText: "No voice calls recorded for this lead" }}
                    renderItem={(c) => (
                      <List.Item>
                        <List.Item.Meta
                          title={<span>{c.to_number} • <Tag>{c.status.toUpperCase()}</Tag> {c.outcome && <Tag color="purple">{c.outcome.toUpperCase()}</Tag>}</span>}
                          description={`Duration: ${c.duration_seconds}s • Language: ${c.language.toUpperCase()} • ${c.summary?.next_action || c.error_message || ""}`}
                        />
                      </List.Item>
                    )}
                  />
                </div>
              ),
            },
            {
              key: "documents",
              label: `Documents (${documents?.length || 0})`,
              children: (
                <div className="space-y-4">
                  {hasPermission("lead.update") && (
                    <Upload beforeUpload={handleUploadDoc} showUploadList={false}>
                      <Button icon={<UploadIcon size={15} />}>Upload Document (PDF, Image, Office)</Button>
                    </Upload>
                  )}
                  <List
                    dataSource={documents || []}
                    locale={{ emptyText: "No documents uploaded" }}
                    renderItem={(doc) => (
                      <List.Item
                        actions={[
                          <Button
                            size="small"
                            icon={<Download size={14} />}
                            onClick={() => handleDownloadDoc(doc.id, doc.original_filename)}
                          >
                            Download
                          </Button>,
                        ]}
                      >
                        <List.Item.Meta
                          avatar={<FileText size={20} className="text-blue-600" />}
                          title={doc.original_filename}
                          description={`Uploaded by ${doc.uploaded_by_name} • ${(doc.file_size / 1024).toFixed(1)} KB • ${dayjs(doc.created_at).format("MMM D, YYYY")}`}
                        />
                      </List.Item>
                    )}
                  />
                </div>
              ),
            },
            {
              key: "history",
              label: "History",
              children: (
                <Row gutter={[16, 16]}>
                  <Col xs={24} md={12}>
                    <Card size="small" title="Pipeline Stage History">
                      <Timeline
                        items={(stageHistory || []).map((h) => ({
                          children: (
                            <div className="text-xs">
                              <strong>
                                {h.from_stage_name ? `${h.from_stage_name} → ` : "Initial: "}
                                {h.to_stage_name}
                              </strong>
                              <div className="text-slate-500">
                                {h.changed_by_name} • {dayjs(h.created_at).format("MMM D, YYYY HH:mm")}
                              </div>
                              {h.note && <div className="italic">{h.note}</div>}
                            </div>
                          ),
                        }))}
                      />
                    </Card>
                  </Col>
                  <Col xs={24} md={12}>
                    <Card size="small" title="Assignment History">
                      <Timeline
                        items={(assignHistory || []).map((a) => ({
                          children: (
                            <div className="text-xs">
                              <strong>
                                {a.previous_owner_name || "Unassigned"} → {a.new_owner_name || "Unassigned"}
                              </strong>{" "}
                              <Tag>{a.assignment_type}</Tag>
                              <div className="text-slate-500">
                                By {a.assigned_by_name} • {dayjs(a.created_at).format("MMM D, YYYY HH:mm")}
                              </div>
                              {a.reason && <div className="italic">{a.reason}</div>}
                            </div>
                          ),
                        }))}
                      />
                    </Card>
                  </Col>
                </Row>
              ),
            },
          ]}
        />
      </Card>

      <Modal title="Edit Lead" open={editOpen} onCancel={() => setEditOpen(false)} footer={null}>
        <Form
          layout="vertical"
          initialValues={{
            full_name: lead.full_name,
            phone: lead.phone,
            email: lead.email,
            company: lead.company,
            priority: lead.priority,
            notes: lead.notes,
          }}
          onFinish={handleEditLead}
        >
          <Form.Item name="full_name" label="Full Name" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="phone" label="Phone">
            <Input />
          </Form.Item>
          <Form.Item name="email" label="Email" rules={[{ type: "email" }]}>
            <Input />
          </Form.Item>
          <Form.Item name="company" label="Company">
            <Input />
          </Form.Item>
          <Form.Item name="priority" label="Priority">
            <Select
              options={[
                { label: "Low", value: "low" },
                { label: "Medium", value: "medium" },
                { label: "High", value: "high" },
                { label: "Urgent", value: "urgent" },
              ]}
            />
          </Form.Item>
          <Form.Item name="notes" label="Notes">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Save Changes
          </Button>
        </Form>
      </Modal>

      <Modal title="Log Activity" open={activityOpen} onCancel={() => setActivityOpen(false)} footer={null}>
        <Form layout="vertical" initialValues={{ activity_type: "call" }} onFinish={handleAddActivity}>
          <Form.Item name="activity_type" label="Activity Type" rules={[{ required: true }]}>
            <Select
              options={[
                { label: "Phone Call", value: "call" },
                { label: "Meeting", value: "meeting" },
                { label: "Note", value: "note" },
                { label: "Email", value: "email" },
                { label: "Task", value: "task" },
                { label: "Other", value: "other" },
              ]}
            />
          </Form.Item>
          <Form.Item name="subject" label="Subject" rules={[{ required: true }]}>
            <Input placeholder="Discovery call with hospital director" />
          </Form.Item>
          <Form.Item name="duration_minutes" label="Duration (minutes)">
            <InputNumber className="w-full" min={1} />
          </Form.Item>
          <Form.Item name="outcome" label="Outcome">
            <Input placeholder="Scheduled product demo" />
          </Form.Item>
          <Form.Item name="description" label="Notes">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Save Activity
          </Button>
        </Form>
      </Modal>

      <Modal title="Schedule Follow-up" open={followupOpen} onCancel={() => setFollowupOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleAddFollowup}>
          <Form.Item name="title" label="Follow-up Title" rules={[{ required: true }]}>
            <Input placeholder="Call back regarding proposal" />
          </Form.Item>
          <Form.Item name="due_at" label="Due Date & Time" rules={[{ required: true }]}>
            <DatePicker showTime className="w-full" />
          </Form.Item>
          <Form.Item name="assigned_to" label="Assign To">
            <Select
              allowClear
              options={(members || []).map((m) => ({
                label: m.user_detail.full_name,
                value: m.user_detail.id,
              }))}
            />
          </Form.Item>
          <Form.Item name="description" label="Description">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Schedule Follow-up
          </Button>
        </Form>
      </Modal>

      <Modal title="Complete Follow-up" open={Boolean(completeModal)} onCancel={() => setCompleteModal(null)} footer={null}>
        <Form layout="vertical" onFinish={handleCompleteFollowup}>
          <Form.Item name="outcome" label="Follow-up Outcome" rules={[{ required: true }]}>
            <Input.TextArea rows={3} placeholder="Summarize call/meeting outcome..." />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Mark Completed
          </Button>
        </Form>
      </Modal>
    </div>
  );
};
