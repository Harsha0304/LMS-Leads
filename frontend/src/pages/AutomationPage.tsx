import React, { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Drawer,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
} from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, Check, GitBranch, Layers, Pause, Play, Plus, RefreshCw, ShieldCheck, Trash2, X } from "lucide-react";
import dayjs from "dayjs";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { AutomationExecution, AutomationRule, AutomationStep, PaginatedResponse } from "../types";

const STEP_LABELS: Record<string, string> = {
  ai_score_and_summary: "AI Score & Summarize",
  condition: "Condition Branch (If/Else)",
  delay: "Wait / Delay Timer",
  human_approval: "Human Approval Gate",
  send_whatsapp_template: "Send WhatsApp Template",
  assign_lead: "Round-Robin Assign AE",
  create_followup: "Create Follow-up Task",
  notify_owner: "Notify Lead Owner",
  check_voice_call_eligibility: "Voice Call Compliance Check",
  http_webhook: "HTTP API Webhook (SSRF-Safe)",
  human_takeover: "Force WhatsApp Human Takeover",
};

export const AutomationPage: React.FC = () => {
  const { activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [modalOpen, setModalOpen] = useState(false);
  const [traceExec, setTraceExec] = useState<AutomationExecution | null>(null);
  const [steps, setSteps] = useState<AutomationStep[]>([
    { id: "s1", type: "ai_score_and_summary", label: "AI Score & Summarize" },
    { id: "s2", type: "condition", label: "Score >= 50?", field: "qualification_score", operator: ">=", value: 50 },
    { id: "s3", type: "create_followup", label: "Schedule 2h Follow-up", hours: 2 },
  ]);
  const [form] = Form.useForm();

  const { data: rules } = useQuery({
    queryKey: ["automation-rules", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<AutomationRule>>("/automation/rules/", { params: { project: activeProject!.id } })).data.results,
  });

  const { data: executions } = useQuery({
    queryKey: ["automation-executions", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<AutomationExecution>>("/automation/executions/", { params: { project: activeProject!.id } })).data.results,
  });

  const { data: templates } = useQuery({
    queryKey: ["automation-templates"],
    queryFn: async () =>
      (await apiClient.get<{ templates: Array<{ code: string; name: string; category: string; trigger_event: string; description: string; actions: AutomationStep[] }> }>("/automation/rules/templates/")).data.templates,
  });

  const createMutation = useMutation({
    mutationFn: async (vals: { name: string; trigger_event: string; description?: string }) =>
      apiClient.post("/automation/rules/", {
        ...vals,
        project: activeProject!.id,
        actions: steps,
        workflow_graph: { nodes: steps },
        is_active: true,
      }),
    onSuccess: () => {
      message.success("Visual workflow rule created.");
      setModalOpen(false);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ["automation-rules"] });
    },
    onError: (err) => message.error(getApiErrorMessage(err)),
  });

  const ruleToggle = useMutation({
    mutationFn: async ({ id, action }: { id: string; action: "pause" | "resume" }) =>
      apiClient.post(`/automation/rules/${id}/${action}/`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["automation-rules"] }),
  });

  const execAction = useMutation({
    mutationFn: async ({ id, action }: { id: string; action: "retry" | "pause" | "resume" | "approve" | "reject" }) =>
      apiClient.post(`/automation/executions/${id}/${action}/`),
    onSuccess: () => {
      message.success("Workflow execution updated.");
      queryClient.invalidateQueries({ queryKey: ["automation-executions"] });
    },
    onError: (err) => message.error(getApiErrorMessage(err)),
  });

  if (!activeProject) return <Alert type="info" message="Select a project to manage AI automation workflows." />;

  const pendingApprovals = (executions || []).filter((e) => e.status === "awaiting_approval");

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Typography.Title level={4} className="!mb-0.5">Visual Workflow Engine</Typography.Title>
          <Typography.Text type="secondary">
            Conditional branches, time delays, human approval gates, SSRF-safe API webhooks &amp; idempotent execution
          </Typography.Text>
        </div>
        {hasPermission("automation.manage") && (
          <Button type="primary" icon={<Plus size={15} />} onClick={() => setModalOpen(true)}>
            Build Visual Workflow
          </Button>
        )}
      </div>

      <Tabs
        items={[
          {
            key: "rules",
            label: `Workflow Rules (${(rules || []).length})`,
            children: (
              <Card styles={{ body: { padding: 0 } }}>
                <Table<AutomationRule>
                  rowKey="id"
                  dataSource={rules || []}
                  pagination={false}
                  columns={[
                    {
                      title: "Workflow",
                      dataIndex: "name",
                      render: (n: string, r) => (
                        <div>
                          <div className="font-semibold">{n}</div>
                          <div className="text-xs text-slate-500">{r.description}</div>
                        </div>
                      ),
                    },
                    { title: "Trigger", dataIndex: "trigger_event", render: (t: string) => <Tag color="blue">{t}</Tag> },
                    {
                      title: "Visual Flow Steps",
                      dataIndex: "actions",
                      render: (acts: Array<AutomationStep | string>) => (
                        <div className="flex flex-wrap items-center gap-1">
                          {(acts || []).map((a, idx) => {
                            const typeStr = typeof a === "string" ? a : a.type;
                            return (
                              <React.Fragment key={idx}>
                                <Tag color={typeStr === "condition" ? "purple" : typeStr === "human_approval" ? "gold" : "geekblue"}>
                                  {typeof a === "object" && a.label ? a.label : typeStr}
                                </Tag>
                                {idx < acts.length - 1 && <span className="text-slate-400 text-xs">&rarr;</span>}
                              </React.Fragment>
                            );
                          })}
                        </div>
                      ),
                    },
                    { title: "Runs", dataIndex: "execution_count" },
                    { title: "Status", dataIndex: "is_active", render: (a: boolean) => <Tag color={a ? "green" : "orange"}>{a ? "ACTIVE" : "PAUSED"}</Tag> },
                    {
                      title: "Control",
                      render: (_, r) =>
                        hasPermission("automation.manage") && (
                          <Button
                            size="small"
                            icon={r.is_active ? <Pause size={12} /> : <Play size={12} />}
                            onClick={() => ruleToggle.mutate({ id: r.id, action: r.is_active ? "pause" : "resume" })}
                          >
                            {r.is_active ? "Pause" : "Resume"}
                          </Button>
                        ),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "approvals",
            label: `Approval Queue (${pendingApprovals.length})`,
            children: (
              <Card styles={{ body: { padding: 0 } }}>
                <Table<AutomationExecution>
                  rowKey="id"
                  dataSource={pendingApprovals}
                  pagination={false}
                  columns={[
                    { title: "Workflow", dataIndex: "rule_name" },
                    { title: "Lead", dataIndex: "lead_name", render: (l: string) => l || "—" },
                    { title: "Requested", dataIndex: "created_at", render: (d: string) => dayjs(d).format("MMM D, HH:mm") },
                    {
                      title: "Decision",
                      render: (_, ex) =>
                        hasPermission("automation.approve") && (
                          <Space>
                            <Button
                              size="small"
                              type="primary"
                              icon={<Check size={12} />}
                              onClick={() => execAction.mutate({ id: ex.id, action: "approve" })}
                            >
                              Approve &amp; Continue
                            </Button>
                            <Button
                              size="small"
                              danger
                              icon={<X size={12} />}
                              onClick={() => execAction.mutate({ id: ex.id, action: "reject" })}
                            >
                              Reject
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
            key: "templates",
            label: `Reusable Templates (${(templates || []).length})`,
            children: (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {(templates || []).map((tpl) => (
                  <Card
                    key={tpl.code}
                    size="small"
                    title={tpl.name}
                    extra={<Tag color="cyan">{tpl.category}</Tag>}
                  >
                    <Typography.Paragraph type="secondary" className="text-xs">
                      {tpl.description}
                    </Typography.Paragraph>
                    <div className="flex flex-wrap gap-1 mb-3">
                      {tpl.actions.map((s, idx) => (
                        <Tag key={idx} className="text-[11px]">{s.label || s.type}</Tag>
                      ))}
                    </div>
                    {hasPermission("automation.manage") && (
                      <Button
                        size="small"
                        type="primary"
                        icon={<Layers size={13} />}
                        onClick={() => {
                          form.setFieldsValue({
                            name: tpl.name,
                            trigger_event: tpl.trigger_event,
                            description: tpl.description,
                          });
                          setSteps(tpl.actions);
                          setModalOpen(true);
                        }}
                      >
                        Use Template
                      </Button>
                    )}
                  </Card>
                ))}
              </div>
            ),
          },
          {
            key: "executions",
            label: `Execution History (${(executions || []).length})`,
            children: (
              <Card styles={{ body: { padding: 0 } }}>
                <Table<AutomationExecution>
                  rowKey="id"
                  dataSource={executions || []}
                  pagination={false}
                  columns={[
                    { title: "Workflow", dataIndex: "rule_name" },
                    { title: "Lead", dataIndex: "lead_name", render: (l: string) => l || "—" },
                    {
                      title: "Status",
                      dataIndex: "status",
                      render: (s: string) => (
                        <Tag color={s === "completed" ? "green" : s === "failed" ? "red" : s === "awaiting_approval" ? "gold" : "blue"}>
                          {s.toUpperCase()}
                        </Tag>
                      ),
                    },
                    { title: "Retries", dataIndex: "retry_count" },
                    { title: "Created", dataIndex: "created_at", render: (d: string) => dayjs(d).format("MMM D, HH:mm") },
                    {
                      title: "Controls",
                      render: (_, ex) => (
                        <Space>
                          <Button size="small" onClick={() => setTraceExec(ex)}>
                            Trace ({(ex.step_results || []).length})
                          </Button>
                          {hasPermission("automation.manage") && ex.status === "failed" && (
                            <Button size="small" icon={<RefreshCw size={12} />} onClick={() => execAction.mutate({ id: ex.id, action: "retry" })}>
                              Retry
                            </Button>
                          )}
                        </Space>
                      ),
                    },
                  ]}
                />
              </Card>
            ),
          },
        ]}
      />

      <Modal
        title={
          <span className="flex items-center gap-2">
            <GitBranch size={17} /> Visual Workflow Canvas Builder
          </span>
        }
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        width={760}
        onOk={() => form.submit()}
        confirmLoading={createMutation.isPending}
      >
        <Form form={form} layout="vertical" onFinish={(v) => createMutation.mutate(v)}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <Form.Item name="name" label="Workflow Name" rules={[{ required: true }]}>
              <Input placeholder="e.g. Hot Lead Instant Escalation" />
            </Form.Item>
            <Form.Item name="trigger_event" label="Trigger Event" initialValue="lead_created" rules={[{ required: true }]}>
              <Select
                options={[
                  { value: "lead_created", label: "New Lead Entered CRM" },
                  { value: "whatsapp_inbound", label: "Inbound WhatsApp Message" },
                  { value: "call_missed", label: "Missed Voice Call" },
                  { value: "lead_qualified", label: "AI Identified Qualified Lead" },
                  { value: "human_requested", label: "Customer Requested Human" },
                ]}
              />
            </Form.Item>
          </div>
          <Form.Item name="description" label="Description">
            <Input placeholder="Explain business outcome and safety rules..." />
          </Form.Item>

          <div className="bg-slate-50 dark:bg-slate-900 rounded-xl p-4 border space-y-2">
            <div className="flex items-center justify-between">
              <Typography.Text strong>Visual Node Sequence</Typography.Text>
              <Button
                size="small"
                icon={<Plus size={12} />}
                onClick={() =>
                  setSteps((prev) => [
                    ...prev,
                    { id: `s${Date.now()}`, type: "notify_owner", label: "Notify Lead Owner" },
                  ])
                }
              >
                Add Node
              </Button>
            </div>

            {steps.map((step, idx) => (
              <div key={step.id || idx} className="flex flex-col items-center">
                <div className="w-full bg-white dark:bg-slate-800 border rounded-lg p-3 shadow-xs space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <Tag color="blue">Step {idx + 1}</Tag>
                    <Select
                      size="small"
                      style={{ flex: 1 }}
                      value={step.type}
                      options={Object.entries(STEP_LABELS).map(([k, v]) => ({ value: k, label: v }))}
                      onChange={(newType) =>
                        setSteps((prev) =>
                          prev.map((s, i) => (i === idx ? { ...s, type: newType, label: STEP_LABELS[newType] } : s))
                        )
                      }
                    />
                    <Button
                      size="small"
                      danger
                      icon={<Trash2 size={12} />}
                      onClick={() => setSteps((prev) => prev.filter((_, i) => i !== idx))}
                    />
                  </div>
                  {step.type === "condition" && (
                    <div className="grid grid-cols-3 gap-2">
                      <Input
                        size="small"
                        placeholder="Field (e.g. qualification_score)"
                        value={step.field}
                        onChange={(e) =>
                          setSteps((prev) => prev.map((s, i) => (i === idx ? { ...s, field: e.target.value } : s)))
                        }
                      />
                      <Select
                        size="small"
                        value={step.operator || ">="}
                        options={[">=", "<=", "==", "!=", "contains"].map((op) => ({ value: op, label: op }))}
                        onChange={(op) =>
                          setSteps((prev) => prev.map((s, i) => (i === idx ? { ...s, operator: op } : s)))
                        }
                      />
                      <Input
                        size="small"
                        placeholder="Value"
                        value={String(step.value ?? "")}
                        onChange={(e) =>
                          setSteps((prev) => prev.map((s, i) => (i === idx ? { ...s, value: e.target.value } : s)))
                        }
                      />
                    </div>
                  )}
                  {step.type === "delay" && (
                    <InputNumber
                      size="small"
                      min={1}
                      addonAfter="minutes"
                      value={step.delay_minutes || 15}
                      onChange={(v) =>
                        setSteps((prev) => prev.map((s, i) => (i === idx ? { ...s, delay_minutes: Number(v || 15) } : s)))
                      }
                    />
                  )}
                  {step.type === "http_webhook" && (
                    <Input
                      size="small"
                      placeholder="https://external-crm.example.com/hook (SSRF checked)"
                      value={step.url}
                      onChange={(e) =>
                        setSteps((prev) => prev.map((s, i) => (i === idx ? { ...s, url: e.target.value } : s)))
                      }
                    />
                  )}
                </div>
                {idx < steps.length - 1 && <ArrowDown size={14} className="text-slate-400 my-1" />}
              </div>
            ))}
          </div>
        </Form>
      </Modal>

      <Drawer
        title={`Execution Step Trace: ${traceExec?.rule_name || ""}`}
        open={Boolean(traceExec)}
        onClose={() => setTraceExec(null)}
        width={480}
      >
        {traceExec && (
          <div className="space-y-3">
            <Alert
              type={traceExec.status === "failed" ? "error" : "info"}
              showIcon
              icon={<ShieldCheck size={16} />}
              message={`Status: ${traceExec.status.toUpperCase()}`}
              description={traceExec.error_message || "Idempotent step trace recorded."}
            />
            {(traceExec.step_results || []).map((st, idx) => (
              <Card size="small" key={idx}>
                <pre className="text-xs whitespace-pre-wrap m-0">{JSON.stringify(st, null, 2)}</pre>
              </Card>
            ))}
          </div>
        )}
      </Drawer>
    </div>
  );
};
