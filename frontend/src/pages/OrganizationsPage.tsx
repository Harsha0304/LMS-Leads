import React, { useState } from "react";
import { Button, Card, Form, Input, Modal, Switch, Table, Tag, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Edit, Plus } from "lucide-react";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Organization, PaginatedResponse } from "../types";

export const OrganizationsPage: React.FC = () => {
  const { user, refreshWorkspace, selectOrganization } = useAuth();
  const queryClient = useQueryClient();
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Organization | null>(null);
  const [form] = Form.useForm();

  const { data, isLoading } = useQuery({
    queryKey: ["organizations"],
    queryFn: async () => (await apiClient.get<PaginatedResponse<Organization>>("/organizations/")).data.results,
  });

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ is_active: true, timezone: "UTC" });
    setModalOpen(true);
  };

  const openEdit = (org: Organization) => {
    setEditing(org);
    form.setFieldsValue(org);
    setModalOpen(true);
  };

  const handleSave = async (values: Record<string, unknown>) => {
    try {
      if (editing) {
        await apiClient.patch(`/organizations/${editing.id}/`, values);
        message.success("Organization updated");
      } else {
        await apiClient.post("/organizations/", values);
        message.success("Organization created");
      }
      setModalOpen(false);
      queryClient.invalidateQueries({ queryKey: ["organizations"] });
      await refreshWorkspace();
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Organizations
          </Typography.Title>
          <Typography.Text type="secondary">
            Manage isolated multi-tenant organizations and workspace configurations
          </Typography.Text>
        </div>
        {user?.is_platform_admin && (
          <Button type="primary" icon={<Plus size={16} />} onClick={openCreate}>
            New Organization
          </Button>
        )}
      </div>

      <Card styles={{ body: { padding: 0 } }}>
        <Table<Organization>
          rowKey="id"
          loading={isLoading}
          dataSource={data || []}
          columns={[
            {
              title: "Organization",
              dataIndex: "name",
              render: (n: string, r) => (
                <div>
                  <div className="font-semibold">{n}</div>
                  <div className="text-xs text-slate-500">Code: {r.code} • Domain: {r.domain || "—"}</div>
                </div>
              ),
            },
            { title: "Industry", dataIndex: "industry", render: (i: string) => i || "—" },
            { title: "Projects", dataIndex: "project_count", align: "right" },
            { title: "Users", dataIndex: "member_count", align: "right" },
            {
              title: "Status",
              dataIndex: "is_active",
              render: (a: boolean) => <Tag color={a ? "green" : "red"}>{a ? "Active" : "Inactive"}</Tag>,
            },
            {
              title: "Actions",
              render: (_, r) => (
                <div className="flex gap-2">
                  <Button size="small" onClick={() => selectOrganization(r.id)}>
                    Switch To
                  </Button>
                  <Button size="small" icon={<Edit size={13} />} onClick={() => openEdit(r)}>
                    Edit
                  </Button>
                </div>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editing ? `Edit Organization: ${editing.name}` : "Create Organization"}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        footer={null}
      >
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="name" label="Organization Name" rules={[{ required: true }]}>
            <Input placeholder="Bizentrix Technologies" />
          </Form.Item>
          <Form.Item name="code" label="Organization Code" rules={[{ required: true }]}>
            <Input placeholder="BIZ" disabled={Boolean(editing)} />
          </Form.Item>
          <Form.Item name="domain" label="Domain">
            <Input placeholder="bizentrix.com" />
          </Form.Item>
          <Form.Item name="industry" label="Industry">
            <Input placeholder="Information Technology" />
          </Form.Item>
          <Form.Item name="timezone" label="Timezone">
            <Input placeholder="Asia/Kolkata" />
          </Form.Item>
          <Form.Item name="is_active" label="Active" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            {editing ? "Save Changes" : "Create Organization"}
          </Button>
        </Form>
      </Modal>
    </div>
  );
};
