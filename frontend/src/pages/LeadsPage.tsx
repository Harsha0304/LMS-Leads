import React, { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Col,
  Form,
  Input,
  InputNumber,
  Modal,
  Row,
  Select,
  Space,
  Steps,
  Switch,
  Table,
  Tag,
  Typography,
  Upload,
  message,
} from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Plus, Save, Search, Upload as UploadIcon, UserPlus } from "lucide-react";
import dayjs from "dayjs";
import { Link } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { CustomFieldDefinition, Lead, PaginatedResponse, PipelineStage, SavedView } from "../types";

const STATUS_COLORS: Record<string, string> = {
  new: "blue",
  in_progress: "cyan",
  qualified: "purple",
  won: "green",
  lost: "red",
};

const PRIORITY_COLORS: Record<string, string> = {
  low: "default",
  medium: "blue",
  high: "orange",
  urgent: "red",
};

export const LeadsPage: React.FC = () => {
  const { activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [priorityFilter, setPriorityFilter] = useState<string | undefined>();
  const [stageFilter, setStageFilter] = useState<string | undefined>();
  const [unassignedOnly, setUnassignedOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [selectedRowKeys, setSelectedRowKeys] = useState<React.Key[]>([]);

  const [createOpen, setCreateOpen] = useState(false);
  const [bulkAssignOpen, setBulkAssignOpen] = useState(false);
  const [bulkStatusOpen, setBulkStatusOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [saveViewOpen, setSaveViewOpen] = useState(false);
  const [newViewName, setNewViewName] = useState("");

  const [duplicateAlert, setDuplicateAlert] = useState<Lead | null>(null);
  const [createForm] = Form.useForm();

  // CSV Import state
  const [importStep, setImportStep] = useState(0);
  const [importJob, setImportJob] = useState<{
    job_id: string;
    headers: string[];
    preview_rows: Record<string, string>[];
    total_rows: number;
  } | null>(null);
  const [columnMapping, setColumnMapping] = useState<Record<string, string>>({});
  const [importResult, setImportResult] = useState<{
    id: string;
    created_count: number;
    duplicate_count: number;
    failed_count: number;
  } | null>(null);

  const { data: leadsData, isLoading } = useQuery({
    queryKey: ["leads", activeProject?.id, search, statusFilter, priorityFilter, stageFilter, unassignedOnly, page],
    enabled: Boolean(activeProject),
    queryFn: async () => {
      const params: Record<string, unknown> = {
        project: activeProject!.id,
        page,
      };
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;
      if (priorityFilter) params.priority = priorityFilter;
      if (stageFilter) params.stage = stageFilter;
      if (unassignedOnly) params.unassigned = true;
      return (await apiClient.get<PaginatedResponse<Lead>>("/leads/", { params })).data;
    },
  });

  const { data: savedViews } = useQuery({
    queryKey: ["saved-views", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (await apiClient.get<SavedView[]>("/saved-views/", { params: { module: "leads", project: activeProject!.id } })).data,
  });

  const { data: stages } = useQuery({
    queryKey: ["stages", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (await apiClient.get<PipelineStage[]>("/pipeline/stages/", { params: { project: activeProject!.id } })).data,
  });

  const { data: customFields } = useQuery({
    queryKey: ["custom-fields", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<CustomFieldDefinition[]>("/custom-fields/", {
          params: { project: activeProject!.id, is_active: true },
        })
      ).data,
  });

  const { data: sources } = useQuery({
    queryKey: ["lead-sources", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (await apiClient.get<Array<{ id: string; name: string }>>("/lead-sources/", { params: { project: activeProject!.id } })).data,
  });

  const { data: members } = useQuery({
    queryKey: ["project-members", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<{ user: string; user_detail: { id: string; full_name: string } }>>(
          "/memberships/project/",
          { params: { project: activeProject!.id, is_active: true } }
        )
      ).data.results,
  });

  const checkDuplicate = async () => {
    if (!activeProject) return;
    const email = createForm.getFieldValue("email") || "";
    const phone = createForm.getFieldValue("phone") || "";
    if (!email && !phone) {
      setDuplicateAlert(null);
      return;
    }
    try {
      const res = await apiClient.get("/leads/check-duplicate/", {
        params: { project_id: activeProject.id, email, phone },
      });
      setDuplicateAlert(res.data.is_duplicate ? res.data.duplicate_lead : null);
    } catch {
      setDuplicateAlert(null);
    }
  };

  const handleCreateLead = async (values: Record<string, unknown>) => {
    if (!activeProject) return;
    try {
      await apiClient.post("/leads/", {
        ...values,
        project: activeProject.id,
      });
      message.success("Lead created successfully");
      setCreateOpen(false);
      setDuplicateAlert(null);
      createForm.resetFields();
      queryClient.invalidateQueries({ queryKey: ["leads"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleExportCSV = async () => {
    if (!activeProject) return;
    try {
      const params: Record<string, unknown> = { project: activeProject.id };
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;
      if (priorityFilter) params.priority = priorityFilter;
      const res = await apiClient.get("/leads/export-csv/", { params, responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = `leads_${activeProject.code}.csv`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleBulkAssign = async (values: { owner_id?: string }) => {
    try {
      await apiClient.post("/leads/bulk-assign/", {
        lead_ids: selectedRowKeys,
        owner_id: values.owner_id || null,
      });
      message.success("Leads assigned");
      setBulkAssignOpen(false);
      setSelectedRowKeys([]);
      queryClient.invalidateQueries({ queryKey: ["leads"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleBulkStatus = async (values: { status: string }) => {
    try {
      await apiClient.post("/leads/bulk-status/", {
        lead_ids: selectedRowKeys,
        status: values.status,
      });
      message.success("Lead statuses updated");
      setBulkStatusOpen(false);
      setSelectedRowKeys([]);
      queryClient.invalidateQueries({ queryKey: ["leads"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleCsvUpload = async (file: File) => {
    if (!activeProject) return false;
    const formData = new FormData();
    formData.append("project_id", activeProject.id);
    formData.append("file", file);
    try {
      const res = await apiClient.post("/leads/import-preview/", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setImportJob(res.data);
      const autoMap: Record<string, string> = {};
      (res.data.headers as string[]).forEach((h) => {
        const lower = h.toLowerCase();
        if (lower.includes("name")) autoMap[h] = "full_name";
        else if (lower.includes("email")) autoMap[h] = "email";
        else if (lower.includes("phone") || lower.includes("mobile")) autoMap[h] = "phone";
        else if (lower.includes("company")) autoMap[h] = "company";
      });
      setColumnMapping(autoMap);
      setImportStep(1);
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
    return false;
  };

  const handleConfirmImport = async () => {
    if (!importJob) return;
    try {
      const res = await apiClient.post("/leads/import-confirm/", {
        job_id: importJob.job_id,
        column_mapping: columnMapping,
      });
      setImportResult(res.data);
      setImportStep(2);
      queryClient.invalidateQueries({ queryKey: ["leads"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleDownloadFailedRows = async () => {
    if (!importResult) return;
    const res = await apiClient.get(`/leads/import-failed-csv/?job_id=${importResult.id}`, {
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const a = document.createElement("a");
    a.href = url;
    a.download = `failed_rows_${importResult.id}.csv`;
    a.click();
  };

  if (!activeProject) {
    return <Alert type="info" message="Please select an active project from the top bar to manage leads." />;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Leads — {activeProject.name}
          </Typography.Title>
          <Typography.Text type="secondary">
            Manage inquiries, qualification scores, duplicates, and bulk operations
          </Typography.Text>
        </div>

        <Space wrap>
          {hasPermission("lead.import") && (
            <Button
              icon={<UploadIcon size={15} />}
              onClick={() => {
                setImportStep(0);
                setImportJob(null);
                setImportResult(null);
                setImportOpen(true);
              }}
            >
              Import CSV
            </Button>
          )}
          {hasPermission("lead.export") && (
            <Button icon={<Download size={15} />} onClick={handleExportCSV}>
              Export CSV
            </Button>
          )}
          {hasPermission("lead.create") && (
            <Button type="primary" icon={<Plus size={16} />} onClick={() => setCreateOpen(true)}>
              New Lead
            </Button>
          )}
        </Space>
      </div>

      <Card size="small">
        <div className="flex flex-wrap items-center gap-3">
          <Input
            allowClear
            prefix={<Search size={15} className="text-slate-400" />}
            placeholder="Search name, phone, email, company..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            style={{ width: 260 }}
          />
          <Select
            allowClear
            placeholder="Status"
            style={{ width: 140 }}
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { label: "New", value: "new" },
              { label: "In Progress", value: "in_progress" },
              { label: "Qualified", value: "qualified" },
              { label: "Won", value: "won" },
              { label: "Lost", value: "lost" },
            ]}
          />
          <Select
            allowClear
            placeholder="Priority"
            style={{ width: 130 }}
            value={priorityFilter}
            onChange={setPriorityFilter}
            options={[
              { label: "Low", value: "low" },
              { label: "Medium", value: "medium" },
              { label: "High", value: "high" },
              { label: "Urgent", value: "urgent" },
            ]}
          />
          <Select
            allowClear
            placeholder="Stage"
            style={{ width: 170 }}
            value={stageFilter}
            onChange={setStageFilter}
            options={(stages || []).map((s) => ({ label: s.name, value: s.id }))}
          />
          <Checkbox checked={unassignedOnly} onChange={(e) => setUnassignedOnly(e.target.checked)}>
            Unassigned Only
          </Checkbox>

          <Select
            allowClear
            placeholder="Saved Views"
            style={{ width: 170 }}
            options={(savedViews || []).map((sv) => ({ label: sv.name, value: sv.id }))}
            onChange={(id) => {
              const found = (savedViews || []).find((s) => s.id === id);
              if (found) {
                const f = found.filters || {};
                setStatusFilter((f.status as string) || undefined);
                setPriorityFilter((f.priority as string) || undefined);
                setUnassignedOnly(Boolean(f.unassigned));
                setPage(1);
              } else {
                setStatusFilter(undefined);
                setPriorityFilter(undefined);
                setUnassignedOnly(false);
              }
            }}
          />
          <Button size="small" icon={<Save size={13} />} onClick={() => setSaveViewOpen(true)}>
            Save View
          </Button>

          {selectedRowKeys.length > 0 && (
            <div className="ml-auto flex items-center gap-2">
              <Tag color="blue">{selectedRowKeys.length} selected</Tag>
              {hasPermission("lead.assign") && (
                <Button size="small" icon={<UserPlus size={14} />} onClick={() => setBulkAssignOpen(true)}>
                  Bulk Assign
                </Button>
              )}
              {hasPermission("lead.update") && (
                <Button size="small" onClick={() => setBulkStatusOpen(true)}>
                  Bulk Status
                </Button>
              )}
            </div>
          )}
        </div>
      </Card>

      <Card styles={{ body: { padding: 0 } }}>
        <Table<Lead>
          rowKey="id"
          loading={isLoading}
          dataSource={leadsData?.results || []}
          rowSelection={{ selectedRowKeys, onChange: setSelectedRowKeys }}
          scroll={{ x: 1000 }}
          pagination={{
            current: page,
            pageSize: 20,
            total: leadsData?.count || 0,
            onChange: setPage,
          }}
          columns={[
            {
              title: "Lead Name",
              dataIndex: "full_name",
              render: (text: string, record) => (
                <div>
                  <Link to={`/leads/${record.id}`} className="font-semibold text-blue-600 hover:underline">
                    {text}
                  </Link>
                  <div className="text-xs text-slate-500">{record.company || "—"}</div>
                  {record.is_potential_duplicate && (
                    <Tag color="warning" className="mt-1 text-[11px]">
                      Potential Duplicate
                    </Tag>
                  )}
                </div>
              ),
            },
            {
              title: "Contact",
              render: (_, r) => (
                <div className="text-xs">
                  <div>{r.phone || "—"}</div>
                  <div className="text-slate-500">{r.email || "—"}</div>
                </div>
              ),
            },
            {
              title: "Stage",
              dataIndex: "stage_name",
              render: (name: string, r) => (
                <Tag color={r.stage_color || "blue"}>{name || "New"}</Tag>
              ),
            },
            {
              title: "Status",
              dataIndex: "status",
              render: (st: string) => <Tag color={STATUS_COLORS[st] || "default"}>{st.toUpperCase()}</Tag>,
            },
            {
              title: "Priority",
              dataIndex: "priority",
              render: (p: string) => <Tag color={PRIORITY_COLORS[p] || "default"}>{p.toUpperCase()}</Tag>,
            },
            {
              title: "Score",
              dataIndex: "qualification_score",
              align: "center",
              render: (s: number) => <Tag color={s >= 60 ? "green" : s >= 35 ? "blue" : "default"}>{s}</Tag>,
            },
            {
              title: "Owner",
              dataIndex: "owner_name",
              render: (o: string | null) => o || <Tag color="orange">Unassigned</Tag>,
            },
            {
              title: "Source",
              dataIndex: "lead_source_name",
              render: (s: string | null) => s || "Direct",
            },
            {
              title: "Created",
              dataIndex: "created_at",
              render: (d: string) => <span className="text-xs">{dayjs(d).format("MMM D, YYYY")}</span>,
            },
          ]}
        />
      </Card>

      <Modal
        title="Create New Lead"
        open={createOpen}
        onCancel={() => {
          setCreateOpen(false);
          setDuplicateAlert(null);
        }}
        footer={null}
        width={680}
      >
        {duplicateAlert && (
          <Alert
            type="warning"
            showIcon
            className="mb-4"
            message={`Potential duplicate found: ${duplicateAlert.full_name} (${duplicateAlert.phone || duplicateAlert.email})`}
            description="Saving will still preserve both records and flag this lead as a potential duplicate."
          />
        )}
        <Form form={createForm} layout="vertical" onFinish={handleCreateLead} initialValues={{ priority: "medium" }}>
          <Row gutter={12}>
            <Col xs={24} sm={12}>
              <Form.Item name="full_name" label="Full Name" rules={[{ required: true }]}>
                <Input placeholder="Dr. Arjun Patel" />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item name="company" label="Company / Organization">
                <Input placeholder="CityCare Hospitals" />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item name="phone" label="Phone Number">
                <Input placeholder="+919820112233" onBlur={checkDuplicate} />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12}>
              <Form.Item name="email" label="Email Address" rules={[{ type: "email" }]}>
                <Input placeholder="arjun@citycare.in" onBlur={checkDuplicate} />
              </Form.Item>
            </Col>
            <Col xs={24} sm={8}>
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
            </Col>
            <Col xs={24} sm={8}>
              <Form.Item name="lead_source" label="Lead Source">
                <Select
                  allowClear
                  options={(sources || []).map((s) => ({ label: s.name, value: s.id }))}
                />
              </Form.Item>
            </Col>
            <Col xs={24} sm={8}>
              <Form.Item name="owner" label="Assign Owner">
                <Select
                  allowClear
                  placeholder="Auto / Unassigned"
                  options={(members || []).map((m) => ({
                    label: m.user_detail.full_name,
                    value: m.user_detail.id,
                  }))}
                />
              </Form.Item>
            </Col>
          </Row>

          {customFields && customFields.length > 0 && (
            <>
              <Typography.Text strong className="block mb-2 mt-1">
                Project Custom Fields
              </Typography.Text>
              <Row gutter={12}>
                {customFields.map((cf) => (
                  <Col xs={24} sm={12} key={cf.id}>
                    <Form.Item
                      name={["custom_fields", cf.field_key]}
                      label={cf.label}
                      rules={cf.is_required ? [{ required: true, message: `${cf.label} is required` }] : []}
                      valuePropName={cf.field_type === "boolean" ? "checked" : "value"}
                    >
                      {cf.field_type === "number" ? (
                        <InputNumber className="w-full" />
                      ) : cf.field_type === "boolean" ? (
                        <Switch />
                      ) : cf.field_type === "single_select" ? (
                        <Select options={cf.options.map((o) => ({ label: o, value: o }))} />
                      ) : cf.field_type === "multi_select" ? (
                        <Select mode="multiple" options={cf.options.map((o) => ({ label: o, value: o }))} />
                      ) : (
                        <Input type={cf.field_type === "date" ? "date" : cf.field_type === "url" ? "url" : "text"} />
                      )}
                    </Form.Item>
                  </Col>
                ))}
              </Row>
            </>
          )}

          <Form.Item name="notes" label="Notes">
            <Input.TextArea rows={2} />
          </Form.Item>

          <div className="flex justify-end gap-2">
            <Button onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="primary" htmlType="submit">
              Create Lead
            </Button>
          </div>
        </Form>
      </Modal>

      <Modal title="Bulk Assign Leads" open={bulkAssignOpen} onCancel={() => setBulkAssignOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleBulkAssign}>
          <Form.Item name="owner_id" label="Assign Selected Leads To">
            <Select
              allowClear
              placeholder="Select Owner (leave blank to unassign)"
              options={(members || []).map((m) => ({
                label: m.user_detail.full_name,
                value: m.user_detail.id,
              }))}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Apply Assignment
          </Button>
        </Form>
      </Modal>

      <Modal title="Bulk Update Status" open={bulkStatusOpen} onCancel={() => setBulkStatusOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleBulkStatus}>
          <Form.Item name="status" label="New Status" rules={[{ required: true }]}>
            <Select
              options={[
                { label: "New", value: "new" },
                { label: "In Progress", value: "in_progress" },
                { label: "Qualified", value: "qualified" },
                { label: "Won", value: "won" },
                { label: "Lost", value: "lost" },
              ]}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Update Status
          </Button>
        </Form>
      </Modal>

      <Modal
        title="Import Leads from CSV"
        open={importOpen}
        onCancel={() => setImportOpen(false)}
        footer={null}
        width={720}
      >
        <Steps
          size="small"
          current={importStep}
          className="mb-6"
          items={[{ title: "Upload CSV" }, { title: "Map Columns" }, { title: "Summary" }]}
        />

        {importStep === 0 && (
          <Upload.Dragger accept=".csv" beforeUpload={handleCsvUpload} showUploadList={false}>
            <p className="font-medium">Click or drag a CSV file here to preview & map columns</p>
            <p className="text-xs text-slate-500">Required: Full Name and at least Phone or Email</p>
          </Upload.Dragger>
        )}

        {importStep === 1 && importJob && (
          <div className="space-y-4">
            <Alert type="info" message={`Detected ${importJob.total_rows} rows. Map CSV columns to lead fields below.`} />
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {importJob.headers.map((header) => (
                <div key={header} className="flex items-center justify-between gap-4 border-b pb-2">
                  <span className="font-medium text-sm">{header}</span>
                  <Select
                    allowClear
                    style={{ width: 240 }}
                    value={columnMapping[header]}
                    onChange={(val) => setColumnMapping((prev) => ({ ...prev, [header]: val }))}
                    placeholder="Ignore column"
                    options={[
                      { label: "Full Name", value: "full_name" },
                      { label: "Phone", value: "phone" },
                      { label: "Email", value: "email" },
                      { label: "Company", value: "company" },
                      { label: "Job Title", value: "job_title" },
                      { label: "Priority", value: "priority" },
                      { label: "Notes", value: "notes" },
                      ...(customFields || []).map((cf) => ({
                        label: `Custom: ${cf.label}`,
                        value: `custom:${cf.field_key}`,
                      })),
                    ]}
                  />
                </div>
              ))}
            </div>
            <div className="flex justify-end gap-2">
              <Button onClick={() => setImportStep(0)}>Back</Button>
              <Button type="primary" onClick={handleConfirmImport}>
                Confirm & Run Import
              </Button>
            </div>
          </div>
        )}

        {importStep === 2 && importResult && (
          <div className="space-y-4">
            <Alert
              type={importResult.failed_count > 0 ? "warning" : "success"}
              showIcon
              message="Import Completed"
              description={`Created: ${importResult.created_count} | Potential Duplicates Flagged: ${importResult.duplicate_count} | Failed: ${importResult.failed_count}`}
            />
            {importResult.failed_count > 0 && (
              <Button icon={<Download size={14} />} onClick={handleDownloadFailedRows}>
                Download Failed Rows CSV
              </Button>
            )}
          </div>
        )}
      </Modal>

      <Modal
        title="Save Filter Preset View"
        open={saveViewOpen}
        onCancel={() => setSaveViewOpen(false)}
        onOk={async () => {
          if (!activeProject || !newViewName.trim()) return;
          try {
            await apiClient.post("/saved-views/", {
              project: activeProject.id,
              module: "leads",
              name: newViewName.trim(),
              filters: {
                ...(statusFilter ? { status: statusFilter } : {}),
                ...(priorityFilter ? { priority: priorityFilter } : {}),
                ...(unassignedOnly ? { unassigned: true } : {}),
              },
            });
            message.success("Saved view preset created");
            setNewViewName("");
            setSaveViewOpen(false);
            queryClient.invalidateQueries({ queryKey: ["saved-views"] });
          } catch (err) {
            message.error(getApiErrorMessage(err));
          }
        }}
      >
        <Input
          placeholder="e.g. Hot Unassigned Enterprise"
          value={newViewName}
          onChange={(e) => setNewViewName(e.target.value)}
        />
      </Modal>
    </div>
  );
};
