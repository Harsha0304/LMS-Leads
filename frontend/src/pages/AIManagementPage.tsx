import React, { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Col,
  Form,
  Input,
  InputNumber,
  Modal,
  Row,
  Select,
  Space,
  Statistic,
  Switch,
  Table,
  Tabs,
  Tag,
  Typography,
  Upload,
  message,
} from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Play, Plus, RefreshCw, Search, Upload as UploadIcon } from "lucide-react";
import dayjs from "dayjs";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { AIAgent, AIAgentKnowledge, AIProviderConfiguration, PaginatedResponse } from "../types";

export const AIManagementPage: React.FC = () => {
  const { activeOrg, activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const [provModal, setProvModal] = useState(false);
  const [agentModal, setAgentModal] = useState(false);
  const [kbModal, setKbModal] = useState(false);
  const [playgroundAgent, setPlaygroundAgent] = useState<AIAgent | null>(null);
  const [playgroundPrompt, setPlaygroundPrompt] = useState("");
  const [playgroundResponse, setPlaygroundResponse] = useState<Record<string, unknown> | null>(null);
  const [playgroundLoading, setPlaygroundLoading] = useState(false);
  const [kbQuery, setKbQuery] = useState("");
  const [kbResults, setKbResults] = useState<Array<{ title: string; version: number; score: number; text: string }>>([]);

  const { data: dashboard } = useQuery({
    queryKey: ["ai-dashboard", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (await apiClient.get("/ai/dashboard/", { params: { project_id: activeProject!.id } })).data,
  });

  const { data: providers } = useQuery({
    queryKey: ["ai-providers", activeOrg?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<AIProviderConfiguration>>("/ai/providers/")).data.results,
  });

  const { data: agents } = useQuery({
    queryKey: ["ai-agents", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<AIAgent>>("/ai/agents/", {
          params: { project: activeProject!.id },
        })
      ).data.results,
  });

  const { data: knowledgeDocs } = useQuery({
    queryKey: ["ai-knowledge", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<AIAgentKnowledge>>("/ai/knowledge/", {
          params: { project: activeProject!.id },
        })
      ).data.results,
  });

  const { data: scoringRules } = useQuery({
    queryKey: ["ai-scoring-rules", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<Array<{ id: string; code: string; label: string; points: number; rule_version: number; is_active: boolean }>>(
          "/ai/scoring-rules/",
          { params: { project: activeProject!.id } }
        )
      ).data,
  });

  const { data: usageLogs } = useQuery({
    queryKey: ["ai-usage-logs", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<
          PaginatedResponse<{
            id: string;
            operation: string;
            model: string;
            input_tokens: number;
            output_tokens: number;
            estimated_cost_usd: string;
            status: string;
            error_message: string;
            created_at: string;
          }>
        >("/ai/usage-logs/", { params: { project: activeProject!.id } })
      ).data.results,
  });

  const handleRunPlayground = async () => {
    if (!playgroundAgent || !playgroundPrompt.trim()) return;
    setPlaygroundLoading(true);
    try {
      const res = await apiClient.post(`/ai/agents/${playgroundAgent.id}/playground/`, {
        message: playgroundPrompt,
      });
      setPlaygroundResponse(res.data);
      queryClient.invalidateQueries({ queryKey: ["ai-usage-logs"] });
      queryClient.invalidateQueries({ queryKey: ["ai-dashboard"] });
    } catch (err) {
      message.warning(getApiErrorMessage(err));
    } finally {
      setPlaygroundLoading(false);
    }
  };

  const handleSearchKb = async () => {
    if (!activeProject || !kbQuery.trim()) return;
    try {
      const res = await apiClient.get("/ai/knowledge/search/", {
        params: { project_id: activeProject.id, q: kbQuery },
      });
      setKbResults(res.data.results || []);
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  if (!activeProject) {
    return <Alert type="info" message="Select an active project to manage AI providers, agents, and knowledge base." />;
  }

  return (
    <div className="space-y-4">
      <div>
        <Typography.Title level={4} className="!mb-0.5">
          AI Sales Engine &amp; Knowledge Base — {activeProject.name}
        </Typography.Title>
        <Typography.Text type="secondary">
          Configure server-side AI providers, sales agents, project-isolated RAG knowledge, scoring rules, and cost caps
        </Typography.Text>
      </div>

      {dashboard && (
        <Row gutter={[12, 12]}>
          <Col xs={12} md={4}>
            <Card size="small">
              <Statistic title="Daily Cost (Est.)" value={dashboard.daily_cost_usd} prefix="$" precision={4} />
            </Card>
          </Col>
          <Col xs={12} md={4}>
            <Card size="small">
              <Statistic title="Monthly Cost (Est.)" value={dashboard.monthly_cost_usd} prefix="$" precision={4} />
            </Card>
          </Col>
          <Col xs={12} md={4}>
            <Card size="small">
              <Statistic title="Monthly Tokens" value={dashboard.monthly_tokens} />
            </Card>
          </Col>
          <Col xs={12} md={4}>
            <Card size="small">
              <Statistic title="Cost / Qualified Lead" value={dashboard.cost_per_qualified_lead_usd} prefix="$" precision={4} />
            </Card>
          </Col>
          <Col xs={12} md={4}>
            <Card size="small">
              <Statistic title="Hot / Warm / Cold" value={`${dashboard.hot_leads} / ${dashboard.warm_leads} / ${dashboard.cold_leads}`} />
            </Card>
          </Col>
          <Col xs={12} md={4}>
            <Card size="small">
              <Statistic title="Indexed KB Docs" value={dashboard.indexed_knowledge_docs} />
            </Card>
          </Col>
        </Row>
      )}

      <Tabs
        items={[
          {
            key: "agents",
            label: `AI Agents (${agents?.length || 0})`,
            children: (
              <Card
                extra={
                  hasPermission("ai.manage") && (
                    <Button type="primary" size="small" icon={<Plus size={14} />} onClick={() => setAgentModal(true)}>
                      Create AI Agent
                    </Button>
                  )
                }
              >
                <Table<AIAgent>
                  rowKey="id"
                  pagination={false}
                  dataSource={agents || []}
                  columns={[
                    { title: "Agent Name", dataIndex: "name", render: (n: string) => <strong>{n}</strong> },
                    { title: "Type", dataIndex: "agent_type", render: (t: string) => <Tag color="purple">{t}</Tag> },
                    { title: "Language", dataIndex: "language", render: (l: string) => l.toUpperCase() },
                    {
                      title: "Mode",
                      dataIndex: "operating_mode",
                      render: (m: string) => <Tag color={m === "auto" ? "green" : m === "assist" ? "blue" : "default"}>AI {m.toUpperCase()}</Tag>,
                    },
                    { title: "Provider", dataIndex: "provider_name", render: (p: string) => p || "Default" },
                    {
                      title: "Action",
                      render: (_, r) => (
                        <Button
                          size="small"
                          icon={<Play size={13} />}
                          onClick={() => {
                            setPlaygroundAgent(r);
                            setPlaygroundResponse(null);
                          }}
                        >
                          Playground
                        </Button>
                      ),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "knowledge",
            label: `Knowledge Base (${knowledgeDocs?.length || 0})`,
            children: (
              <div className="space-y-4">
                <Card
                  title="Project-Isolated RAG Documents"
                  extra={
                    hasPermission("ai.manage") && (
                      <Button type="primary" size="small" icon={<UploadIcon size={14} />} onClick={() => setKbModal(true)}>
                        Add Knowledge Doc
                      </Button>
                    )
                  }
                >
                  <div className="flex gap-2 mb-4">
                    <Input
                      placeholder="Test semantic retrieval within this project..."
                      value={kbQuery}
                      onChange={(e) => setKbQuery(e.target.value)}
                    />
                    <Button icon={<Search size={14} />} onClick={handleSearchKb}>
                      Test Retrieval
                    </Button>
                  </div>
                  {kbResults.length > 0 && (
                    <Alert
                      type="success"
                      className="mb-4"
                      message={`Retrieved ${kbResults.length} matching chunk(s)`}
                      description={kbResults.map((r, i) => (
                        <div key={i} className="text-xs mt-1">
                          <strong>[{r.title} v{r.version}]</strong> (score {r.score}): {r.text}
                        </div>
                      ))}
                    />
                  )}
                  <Table<AIAgentKnowledge>
                    rowKey="id"
                    pagination={false}
                    dataSource={knowledgeDocs || []}
                    columns={[
                      { title: "Title", dataIndex: "title" },
                      { title: "Type", dataIndex: "doc_type", render: (t: string) => <Tag>{t.toUpperCase()}</Tag> },
                      { title: "Chunks", dataIndex: "chunk_count", align: "right" },
                      { title: "Version", dataIndex: "version_number", render: (v: number) => <Tag color="blue">v{v}</Tag> },
                      {
                        title: "Indexed",
                        dataIndex: "is_indexed",
                        render: (ok: boolean) => <Tag color={ok ? "green" : "orange"}>{ok ? "Indexed" : "Pending"}</Tag>,
                      },
                      {
                        title: "Action",
                        render: (_, r) => (
                          <Button
                            size="small"
                            icon={<RefreshCw size={13} />}
                            onClick={async () => {
                              await apiClient.post(`/ai/knowledge/${r.id}/reindex/`);
                              message.success("Re-indexed");
                              queryClient.invalidateQueries({ queryKey: ["ai-knowledge"] });
                            }}
                          >
                            Re-index
                          </Button>
                        ),
                      },
                    ]}
                  />
                </Card>
              </div>
            ),
          },
          {
            key: "providers",
            label: `AI Providers (${providers?.length || 0})`,
            children: (
              <Card
                extra={
                  hasPermission("ai.manage") && (
                    <Button type="primary" size="small" icon={<Plus size={14} />} onClick={() => setProvModal(true)}>
                      Configure Provider
                    </Button>
                  )
                }
              >
                <Table<AIProviderConfiguration>
                  rowKey="id"
                  pagination={false}
                  dataSource={providers || []}
                  columns={[
                    { title: "Name", dataIndex: "name" },
                    { title: "Provider", dataIndex: "provider", render: (p: string) => <Tag>{p.toUpperCase()}</Tag> },
                    { title: "Model", dataIndex: "default_model" },
                    { title: "Daily / Monthly Cap", render: (_, r) => `$${r.daily_budget_usd} / $${r.monthly_budget_usd}` },
                    {
                      title: "API Key",
                      render: (_, r) => (r.has_api_key ? <Tag color="green">Encrypted Key Set</Tag> : <Tag color="orange">Awaiting Key</Tag>),
                    },
                    {
                      title: "Status",
                      dataIndex: "status",
                      render: (s: string) => (
                        <Tag color={s === "connected" ? "green" : s === "awaiting_credentials" ? "orange" : "red"}>
                          {s.replace(/_/g, " ").toUpperCase()}
                        </Tag>
                      ),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "scoring",
            label: "AI Scoring Rules",
            children: (
              <Card title="Configurable Qualification Scoring Rules (0–100)">
                <Table
                  rowKey="id"
                  pagination={false}
                  dataSource={scoringRules || []}
                  columns={[
                    { title: "Rule Code", dataIndex: "code", render: (c: string) => <code>{c}</code> },
                    { title: "Description", dataIndex: "label" },
                    {
                      title: "Points",
                      dataIndex: "points",
                      render: (p: number) => <Tag color={p >= 0 ? "green" : "red"}>{p >= 0 ? `+${p}` : p}</Tag>,
                    },
                    { title: "Version", dataIndex: "rule_version", render: (v: number) => `v${v}` },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: "logs",
            label: "Usage & Cost Logs",
            children: (
              <Card>
                <Table
                  rowKey="id"
                  dataSource={usageLogs || []}
                  columns={[
                    { title: "Operation", dataIndex: "operation", render: (o: string) => <Tag>{o}</Tag> },
                    { title: "Model", dataIndex: "model" },
                    { title: "In / Out Tokens", render: (_, r) => `${r.input_tokens} / ${r.output_tokens}` },
                    { title: "Est. Cost", dataIndex: "estimated_cost_usd", render: (c: string) => `$${c}` },
                    {
                      title: "Status",
                      dataIndex: "status",
                      render: (s: string) => <Tag color={s === "success" ? "green" : "red"}>{s}</Tag>,
                    },
                    { title: "Time", dataIndex: "created_at", render: (d: string) => dayjs(d).format("MMM D, HH:mm:ss") },
                  ]}
                />
              </Card>
            ),
          },
        ]}
      />

      <Modal title="Configure AI Provider" open={provModal} onCancel={() => setProvModal(false)} footer={null}>
        <Form
          layout="vertical"
          initialValues={{ provider: "openai", default_model: "gpt-4o-mini", temperature: 0.3, max_tokens: 600, daily_budget_usd: 10, monthly_budget_usd: 150, auto_pause_on_budget: true }}
          onFinish={async (vals) => {
            try {
              await apiClient.post("/ai/providers/", { ...vals, project: activeProject.id });
              message.success("AI provider configuration saved");
              setProvModal(false);
              queryClient.invalidateQueries({ queryKey: ["ai-providers"] });
            } catch (err) {
              message.error(getApiErrorMessage(err));
            }
          }}
        >
          <Form.Item name="provider" label="Provider">
            <Select options={[{ label: "OpenAI API", value: "openai" }]} />
          </Form.Item>
          <Form.Item name="name" label="Config Name" rules={[{ required: true }]}>
            <Input placeholder="OpenAI Production" />
          </Form.Item>
          <Form.Item name="api_key" label="API Key (Stored encrypted server-side; leave blank if pending)">
            <Input.Password />
          </Form.Item>
          <Form.Item name="default_model" label="Model ID">
            <Input />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="daily_budget_usd" label="Daily Cap ($)">
                <InputNumber className="w-full" min={0} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="monthly_budget_usd" label="Monthly Cap ($)">
                <InputNumber className="w-full" min={0} />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="auto_pause_on_budget" label="Auto-Pause When Budget Reached" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Save Provider
          </Button>
        </Form>
      </Modal>

      <Modal title="Create AI Agent" open={agentModal} onCancel={() => setAgentModal(false)} footer={null}>
        <Form
          layout="vertical"
          initialValues={{ agent_type: "lead_qualification", language: "en", operating_mode: "assist" }}
          onFinish={async (vals) => {
            try {
              await apiClient.post("/ai/agents/", { ...vals, project: activeProject.id });
              message.success("AI agent created");
              setAgentModal(false);
              queryClient.invalidateQueries({ queryKey: ["ai-agents"] });
            } catch (err) {
              message.error(getApiErrorMessage(err));
            }
          }}
        >
          <Form.Item name="name" label="Agent Name" rules={[{ required: true }]}>
            <Input placeholder="HMS Qualification Executive" />
          </Form.Item>
          <Form.Item name="agent_type" label="Agent Role">
            <Select
              options={[
                { label: "Lead Qualification Agent", value: "lead_qualification" },
                { label: "WhatsApp Support Agent", value: "whatsapp_support" },
                { label: "Voice Calling Agent", value: "voice_calling" },
                { label: "Appointment Scheduling Agent", value: "appointment_scheduling" },
                { label: "Product Enquiry Agent", value: "product_enquiry" },
              ]}
            />
          </Form.Item>
          <Form.Item name="provider_config" label="AI Provider Config">
            <Select allowClear options={(providers || []).map((p) => ({ label: p.name, value: p.id }))} />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="language" label="Language">
                <Select options={[{ label: "English", value: "en" }, { label: "Hindi", value: "hi" }, { label: "Kannada", value: "kn" }]} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="operating_mode" label="Operating Mode">
                <Select options={[{ label: "AI OFF", value: "off" }, { label: "AI ASSIST", value: "assist" }, { label: "AI AUTO", value: "auto" }]} />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="system_instructions" label="System Instructions">
            <Input.TextArea rows={3} placeholder="Polite enterprise sales qualification instructions..." />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Create Agent
          </Button>
        </Form>
      </Modal>

      <Modal title="Add Project Knowledge Document" open={kbModal} onCancel={() => setKbModal(false)} footer={null}>
        <Form
          layout="vertical"
          initialValues={{ doc_type: "faq" }}
          onFinish={async (vals) => {
            try {
              await apiClient.post("/ai/knowledge/", { ...vals, project: activeProject.id });
              message.success("Knowledge document indexed");
              setKbModal(false);
              queryClient.invalidateQueries({ queryKey: ["ai-knowledge"] });
              queryClient.invalidateQueries({ queryKey: ["ai-dashboard"] });
            } catch (err) {
              message.error(getApiErrorMessage(err));
            }
          }}
        >
          <Form.Item name="title" label="Document Title" rules={[{ required: true }]}>
            <Input placeholder="HMS Product Modules & Deployment FAQ" />
          </Form.Item>
          <Form.Item name="doc_type" label="Document Type">
            <Select
              options={[
                { label: "FAQ", value: "faq" },
                { label: "Product Catalogue", value: "catalogue" },
                { label: "Pricing Document", value: "pricing" },
                { label: "Sales Script", value: "script" },
                { label: "Text / Markdown", value: "txt" },
              ]}
            />
          </Form.Item>
          <Form.Item name="raw_text" label="Knowledge Content" rules={[{ required: true }]}>
            <Input.TextArea rows={6} placeholder="Paste approved product specs, FAQs, or pricing rules..." />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Save &amp; Index Document
          </Button>
        </Form>
      </Modal>

      <Modal
        title={
          <span className="flex items-center gap-2">
            <Bot size={17} /> AI Agent Playground — {playgroundAgent?.name}
          </span>
        }
        open={Boolean(playgroundAgent)}
        onCancel={() => setPlaygroundAgent(null)}
        footer={null}
        width={640}
      >
        <div className="space-y-3">
          <Input.TextArea
            rows={3}
            placeholder="Simulate a customer inquiry to test RAG grounding and guardrails..."
            value={playgroundPrompt}
            onChange={(e) => setPlaygroundPrompt(e.target.value)}
          />
          <Button type="primary" loading={playgroundLoading} onClick={handleRunPlayground}>
            Test Agent Response
          </Button>
          {playgroundResponse && (
            <Alert
              type="info"
              message={`Intent: ${String(playgroundResponse.intent || "N/A")} | Escalate: ${String(playgroundResponse.escalate_to_human)}`}
              description={<pre className="whitespace-pre-wrap text-xs m-0">{String(playgroundResponse.reply || "")}</pre>}
            />
          )}
        </div>
      </Modal>
    </div>
  );
};
