import React, { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Col,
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
import { Copy, Plus, Settings2 } from "lucide-react";
import { Link } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { CustomFieldDefinition, PaginatedResponse, PipelineStage, Project } from "../types";

export const ProjectsPage: React.FC = () => {
  const { activeOrg, activeProject, selectProject, refreshWorkspace, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const [createOpen, setCreateOpen] = useState(false);
  const [configProject, setConfigProject] = useState<Project | null>(null);
  const [cfModalOpen, setCfModalOpen] = useState(false);
  const [stageModalOpen, setStageModalOpen] = useState(false);
  const [memberModalOpen, setMemberModalOpen] = useState(false);
  const [playbookModalOpen, setPlaybookModalOpen] = useState(false);
  const [playbookBusy, setPlaybookBusy] = useState(false);

  const { data: playbooks } = useQuery({
    queryKey: ["industry-playbooks"],
    queryFn: async () =>
      (await apiClient.get<{ playbooks: Array<{ code: string; name: string; description: string; first_response_sla_minutes: number; stage_count: number }> }>("/projects/playbooks/")).data.playbooks,
  });

  const { data: projectList, isLoading } = useQuery({
    queryKey: ["projects-list", activeOrg?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<Project>>("/projects/", {
          params: { organization: activeOrg!.id },
        })
      ).data.results,
  });

  const targetConfigProject = configProject || (projectList || []).find((p) => p.id === activeProject?.id) || null;

  const { data: customFields } = useQuery({
    queryKey: ["proj-custom-fields", targetConfigProject?.id],
    enabled: Boolean(targetConfigProject),
    queryFn: async () =>
      (
        await apiClient.get<CustomFieldDefinition[]>("/custom-fields/", {
          params: { project: targetConfigProject!.id },
        })
      ).data,
  });

  const { data: stages } = useQuery({
    queryKey: ["proj-stages", targetConfigProject?.id],
    enabled: Boolean(targetConfigProject),
    queryFn: async () =>
      (
        await apiClient.get<PipelineStage[]>("/pipeline/stages/", {
          params: { project: targetConfigProject!.id },
        })
      ).data,
  });

  const { data: members } = useQuery({
    queryKey: ["proj-members-cfg", targetConfigProject?.id],
    enabled: Boolean(targetConfigProject),
    queryFn: async () =>
      (
        await apiClient.get<
          PaginatedResponse<{
            id: string;
            user: string;
            user_detail: { id: string; full_name: string; email: string };
            role_code: string;
            role_name: string;
            is_active: boolean;
            is_available_for_assignment: boolean;
          }>
        >("/memberships/project/", { params: { project: targetConfigProject!.id } })
      ).data.results,
  });

  const { data: orgUsers } = useQuery({
    queryKey: ["org-users", activeOrg?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<{ id: string; full_name: string; email: string }>>("/auth/users/", {
          params: { organization_id: activeOrg!.id },
        })
      ).data.results,
  });

  const handleCreateProject = async (values: Record<string, unknown>) => {
    if (!activeOrg) return;
    try {
      await apiClient.post("/projects/", { ...values, organization: activeOrg.id });
      message.success("Project created with default pipeline stages and lead sources");
      setCreateOpen(false);
      queryClient.invalidateQueries({ queryKey: ["projects-list"] });
      await refreshWorkspace();
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleUpdateSettings = async (values: Record<string, unknown>) => {
    if (!targetConfigProject) return;
    try {
      await apiClient.patch(`/projects/${targetConfigProject.id}/settings/`, values);
      message.success("Project settings saved");
      queryClient.invalidateQueries({ queryKey: ["projects-list"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleAddCustomField = async (values: {
    field_key: string;
    label: string;
    field_type: string;
    is_required: boolean;
    options_text?: string;
  }) => {
    if (!targetConfigProject) return;
    try {
      const options = values.options_text
        ? values.options_text
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean)
        : [];
      await apiClient.post("/custom-fields/", {
        project: targetConfigProject.id,
        field_key: values.field_key,
        label: values.label,
        field_type: values.field_type,
        is_required: values.is_required,
        options,
      });
      message.success("Custom field added");
      setCfModalOpen(false);
      queryClient.invalidateQueries({ queryKey: ["proj-custom-fields", targetConfigProject.id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleAddStage = async (values: { name: string; code: string; color: string; order: number }) => {
    if (!targetConfigProject) return;
    try {
      await apiClient.post("/pipeline/stages/", {
        ...values,
        project: targetConfigProject.id,
      });
      message.success("Pipeline stage created");
      setStageModalOpen(false);
      queryClient.invalidateQueries({ queryKey: ["proj-stages", targetConfigProject.id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleAddMember = async (values: { user: string; role_code: string }) => {
    if (!targetConfigProject) return;
    try {
      await apiClient.post("/memberships/project/", {
        ...values,
        project: targetConfigProject.id,
      });
      message.success("Member added to project");
      setMemberModalOpen(false);
      queryClient.invalidateQueries({ queryKey: ["proj-members-cfg", targetConfigProject.id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  if (!activeOrg) {
    return <Alert type="info" message="Select an organization to manage projects." />;
  }

  const publicFormUrl = targetConfigProject ? `${window.location.origin}/forms/${targetConfigProject.public_key}` : "";

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Projects & Configuration — {activeOrg.name}
          </Typography.Title>
          <Typography.Text type="secondary">
            Configure projects, custom fields, pipeline stages, assignment rules, and public lead capture without code changes
          </Typography.Text>
        </div>
        {hasPermission("project.manage") && (
          <Space>
            {targetConfigProject && (
              <Button onClick={() => setPlaybookModalOpen(true)}>
                Install Industry Playbook
              </Button>
            )}
            <Button type="primary" icon={<Plus size={16} />} onClick={() => setCreateOpen(true)}>
              New Project
            </Button>
          </Space>
        )}
      </div>

      <Card styles={{ body: { padding: 0 } }}>
        <Table<Project>
          rowKey="id"
          loading={isLoading}
          dataSource={projectList || []}
          pagination={false}
          columns={[
            {
              title: "Project",
              dataIndex: "name",
              render: (n: string, r) => (
                <div>
                  <div className="font-semibold">{n}</div>
                  <div className="text-xs text-slate-500">Code: {r.code}</div>
                </div>
              ),
            },
            {
              title: "Assignment",
              dataIndex: "assignment_mode",
              render: (m: string) => <Tag color="blue">{m.replace("_", " ").toUpperCase()}</Tag>,
            },
            { title: "Active Leads", dataIndex: "lead_count", align: "right" },
            {
              title: "Status",
              dataIndex: "is_active",
              render: (a: boolean) => <Tag color={a ? "green" : "red"}>{a ? "Active" : "Inactive"}</Tag>,
            },
            {
              title: "Actions",
              render: (_, r) => (
                <Space>
                  <Button size="small" onClick={() => selectProject(r.id)}>
                    Set Active
                  </Button>
                  <Button size="small" icon={<Settings2 size={13} />} onClick={() => setConfigProject(r)}>
                    Configure
                  </Button>
                </Space>
              ),
            },
          ]}
        />
      </Card>

      {targetConfigProject && (
        <Card title={`Configuration: ${targetConfigProject.name}`}>
          <Tabs
            items={[
              {
                key: "general",
                label: "General & Assignment",
                children: (
                  <Form
                    key={targetConfigProject.id}
                    layout="vertical"
                    initialValues={{
                      name: targetConfigProject.name,
                      description: targetConfigProject.description,
                      assignment_mode: targetConfigProject.assignment_mode,
                      is_active: targetConfigProject.is_active,
                    }}
                    onFinish={handleUpdateSettings}
                  >
                    <Row gutter={16}>
                      <Col xs={24} md={12}>
                        <Form.Item name="name" label="Project Name" rules={[{ required: true }]}>
                          <Input />
                        </Form.Item>
                      </Col>
                      <Col xs={24} md={12}>
                        <Form.Item name="assignment_mode" label="Lead Assignment Engine">
                          <Select
                            options={[
                              { label: "Manual Queue", value: "manual" },
                              { label: "Round Robin (Concurrency-safe)", value: "round_robin" },
                              { label: "Auto Default Owner", value: "auto_default" },
                            ]}
                          />
                        </Form.Item>
                      </Col>
                      <Col xs={24}>
                        <Form.Item name="description" label="Description">
                          <Input.TextArea rows={2} />
                        </Form.Item>
                      </Col>
                      <Col xs={24}>
                        <Form.Item name="is_active" label="Project Active" valuePropName="checked">
                          <Switch />
                        </Form.Item>
                      </Col>
                    </Row>
                    {hasPermission("project.configure") && (
                      <Button type="primary" htmlType="submit">
                        Save Configuration
                      </Button>
                    )}
                  </Form>
                ),
              },
              {
                key: "custom_fields",
                label: `Custom Fields (${customFields?.length || 0})`,
                children: (
                  <div className="space-y-3">
                    {hasPermission("custom_field.configure") && (
                      <Button type="primary" icon={<Plus size={15} />} onClick={() => setCfModalOpen(true)}>
                        Add Custom Field
                      </Button>
                    )}
                    <Table
                      rowKey="id"
                      size="small"
                      pagination={false}
                      dataSource={customFields || []}
                      columns={[
                        { title: "Label", dataIndex: "label" },
                        { title: "Key", dataIndex: "field_key", render: (k: string) => <code>{k}</code> },
                        { title: "Type", dataIndex: "field_type", render: (t: string) => <Tag>{t}</Tag> },
                        { title: "Required", dataIndex: "is_required", render: (r: boolean) => (r ? "Yes" : "No") },
                        {
                          title: "Version",
                          dataIndex: "current_version_number",
                          render: (v: number) => <Tag color="purple">v{v}</Tag>,
                        },
                      ]}
                    />
                  </div>
                ),
              },
              {
                key: "pipeline",
                label: `Pipeline Stages (${stages?.length || 0})`,
                children: (
                  <div className="space-y-3">
                    {hasPermission("pipeline.configure") && (
                      <Button type="primary" icon={<Plus size={15} />} onClick={() => setStageModalOpen(true)}>
                        Add Pipeline Stage
                      </Button>
                    )}
                    <Table
                      rowKey="id"
                      size="small"
                      pagination={false}
                      dataSource={stages || []}
                      columns={[
                        { title: "Order", dataIndex: "order", width: 70 },
                        {
                          title: "Stage",
                          dataIndex: "name",
                          render: (n: string, r) => <Tag color={r.color}>{n}</Tag>,
                        },
                        { title: "Code", dataIndex: "code", render: (c: string) => <code>{c}</code> },
                        { title: "Won", dataIndex: "is_won", render: (v: boolean) => (v ? "Yes" : "—") },
                        { title: "Lost", dataIndex: "is_lost", render: (v: boolean) => (v ? "Yes" : "—") },
                      ]}
                    />
                  </div>
                ),
              },
              {
                key: "members",
                label: `Members (${members?.length || 0})`,
                children: (
                  <div className="space-y-3">
                    {hasPermission("user.manage") && (
                      <Button type="primary" icon={<Plus size={15} />} onClick={() => setMemberModalOpen(true)}>
                        Add Project Member
                      </Button>
                    )}
                    <Table
                      rowKey="id"
                      size="small"
                      pagination={false}
                      dataSource={members || []}
                      columns={[
                        { title: "User", render: (_, r) => r.user_detail.full_name },
                        { title: "Email", render: (_, r) => r.user_detail.email },
                        { title: "Role", dataIndex: "role_name", render: (n: string) => <Tag color="blue">{n}</Tag> },
                        {
                          title: "Round-Robin Eligible",
                          dataIndex: "is_available_for_assignment",
                          render: (v: boolean) => (v ? <Tag color="green">Available</Tag> : <Tag>Paused</Tag>),
                        },
                      ]}
                    />
                  </div>
                ),
              },
              {
                key: "public_capture",
                label: "Public Lead Capture",
                children: (
                  <div className="space-y-4">
                    <Alert
                      type="info"
                      showIcon
                      message="Public Web Form & API Endpoint"
                      description="Use this project-specific public form URL or POST directly to the versioned public capture API."
                    />
                    <div>
                      <Typography.Text strong>Public Hosted Form URL:</Typography.Text>
                      <div className="flex items-center gap-2 mt-1">
                        <Input value={publicFormUrl} readOnly />
                        <Button
                          icon={<Copy size={14} />}
                          onClick={() => {
                            navigator.clipboard?.writeText(publicFormUrl);
                            message.success("Copied URL");
                          }}
                        >
                          Copy
                        </Button>
                        <Link to={`/forms/${targetConfigProject.public_key}`} target="_blank">
                          <Button type="primary">Open Form</Button>
                        </Link>
                      </div>
                    </div>
                    <div>
                      <Typography.Text strong>API Endpoint:</Typography.Text>
                      <pre className="p-3 bg-slate-100 dark:bg-slate-900 rounded text-xs overflow-x-auto mt-1">
                        POST /api/v1/public/forms/{targetConfigProject.public_key}/submit/
                      </pre>
                    </div>
                  </div>
                ),
              },
            ]}
          />
        </Card>
      )}

      <Modal title="Create Project" open={createOpen} onCancel={() => setCreateOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleCreateProject} initialValues={{ assignment_mode: "round_robin" }}>
          <Form.Item name="name" label="Project Name" rules={[{ required: true }]}>
            <Input placeholder="Solar Rooftop Enquiries" />
          </Form.Item>
          <Form.Item name="code" label="Project Code" rules={[{ required: true }]}>
            <Input placeholder="SOLAR" />
          </Form.Item>
          <Form.Item name="assignment_mode" label="Assignment Mode">
            <Select
              options={[
                { label: "Round Robin", value: "round_robin" },
                { label: "Manual", value: "manual" },
              ]}
            />
          </Form.Item>
          <Form.Item name="description" label="Description">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Create Project
          </Button>
        </Form>
      </Modal>

      <Modal title="Add Custom Field" open={cfModalOpen} onCancel={() => setCfModalOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleAddCustomField} initialValues={{ field_type: "text", is_required: false }}>
          <Form.Item name="label" label="Field Label" rules={[{ required: true }]}>
            <Input placeholder="Annual Budget" />
          </Form.Item>
          <Form.Item name="field_key" label="Field Key (slug)" rules={[{ required: true }]}>
            <Input placeholder="annual_budget" />
          </Form.Item>
          <Form.Item name="field_type" label="Field Type" rules={[{ required: true }]}>
            <Select
              options={[
                { label: "Text", value: "text" },
                { label: "Number", value: "number" },
                { label: "Date", value: "date" },
                { label: "Boolean", value: "boolean" },
                { label: "Single Select", value: "single_select" },
                { label: "Multi Select", value: "multi_select" },
                { label: "URL", value: "url" },
                { label: "Document Reference", value: "document_ref" },
              ]}
            />
          </Form.Item>
          <Form.Item name="options_text" label="Select Options (comma-separated)">
            <Input placeholder="Small, Medium, Enterprise" />
          </Form.Item>
          <Form.Item name="is_required" label="Required" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Create Field
          </Button>
        </Form>
      </Modal>

      <Modal title="Add Pipeline Stage" open={stageModalOpen} onCancel={() => setStageModalOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleAddStage} initialValues={{ color: "#1677ff", order: 10 }}>
          <Form.Item name="name" label="Stage Name" rules={[{ required: true }]}>
            <Input placeholder="Technical Evaluation" />
          </Form.Item>
          <Form.Item name="code" label="Stage Code" rules={[{ required: true }]}>
            <Input placeholder="tech_eval" />
          </Form.Item>
          <Form.Item name="color" label="Badge Color">
            <Input type="color" />
          </Form.Item>
          <Form.Item name="order" label="Display Order">
            <Input type="number" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Add Stage
          </Button>
        </Form>
      </Modal>

      <Modal title="Add Project Member" open={memberModalOpen} onCancel={() => setMemberModalOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleAddMember} initialValues={{ role_code: "sales_executive" }}>
          <Form.Item name="user" label="Organization User" rules={[{ required: true }]}>
            <Select
              options={(orgUsers || []).map((u) => ({ label: `${u.full_name} (${u.email})`, value: u.id }))}
            />
          </Form.Item>
          <Form.Item name="role_code" label="Project Role" rules={[{ required: true }]}>
            <Select
              options={[
                { label: "Project Admin", value: "project_admin" },
                { label: "Sales Manager", value: "sales_manager" },
                { label: "Sales Executive", value: "sales_executive" },
                { label: "Marketing Manager", value: "marketing_manager" },
                { label: "Client Viewer", value: "client_viewer" },
              ]}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Assign to Project
          </Button>
        </Form>
      </Modal>

      <Modal
        title={`Install Industry Playbook — ${targetConfigProject?.name || ""}`}
        open={playbookModalOpen}
        onCancel={() => setPlaybookModalOpen(false)}
        footer={null}
        width={680}
      >
        <div className="space-y-3">
          {(playbooks || []).map((pb) => (
            <Card size="small" key={pb.code} title={pb.name} extra={<Tag color="blue">{pb.stage_count} Stages • {pb.first_response_sla_minutes}m SLA</Tag>}>
              <Typography.Paragraph type="secondary" className="text-xs mb-2">{pb.description}</Typography.Paragraph>
              <Button
                size="small"
                type="primary"
                loading={playbookBusy}
                onClick={async () => {
                  if (!targetConfigProject) return;
                  setPlaybookBusy(true);
                  try {
                    await apiClient.post(`/projects/${targetConfigProject.id}/apply-playbook/`, { playbook_code: pb.code });
                    message.success(`Installed '${pb.name}' playbook.`);
                    setPlaybookModalOpen(false);
                    queryClient.invalidateQueries({ queryKey: ["proj-stages-cfg"] });
                    queryClient.invalidateQueries({ queryKey: ["projects-list"] });
                  } catch (err) {
                    message.error(getApiErrorMessage(err));
                  } finally {
                    setPlaybookBusy(false);
                  }
                }}
              >
                Apply to {targetConfigProject?.name}
              </Button>
            </Card>
          ))}
        </div>
      </Modal>
    </div>
  );
};
