import React, { useState } from "react";
import { Alert, Button, Card, Form, Input, Modal, Select, Space, Switch, Table, Tag, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Plus } from "lucide-react";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { PaginatedResponse, User } from "../types";

export const UsersPage: React.FC = () => {
  const { activeOrg, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [createOpen, setCreateOpen] = useState(false);
  const [resetTarget, setResetTarget] = useState<User | null>(null);

  const { data: users, isLoading } = useQuery({
    queryKey: ["users", activeOrg?.id],
    enabled: Boolean(activeOrg),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<User>>("/auth/users/", {
          params: { organization_id: activeOrg!.id },
        })
      ).data.results,
  });

  const { data: roles } = useQuery({
    queryKey: ["roles"],
    queryFn: async () => (await apiClient.get<Array<{ code: string; name: string }>>("/roles/")).data,
  });

  const handleCreateUser = async (values: Record<string, unknown>) => {
    if (!activeOrg) return;
    try {
      await apiClient.post("/auth/users/", {
        ...values,
        organization_id: activeOrg.id,
      });
      message.success("User created and assigned to organization");
      setCreateOpen(false);
      queryClient.invalidateQueries({ queryKey: ["users"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleToggleActive = async (target: User) => {
    try {
      await apiClient.patch(`/auth/users/${target.id}/`, { is_active: !target.is_active });
      message.success(`User ${target.is_active ? "deactivated" : "activated"}`);
      queryClient.invalidateQueries({ queryKey: ["users"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleResetPassword = async (values: { new_password: string }) => {
    if (!resetTarget) return;
    try {
      await apiClient.post(`/auth/users/${resetTarget.id}/reset-password/`, values);
      message.success("Password reset successfully");
      setResetTarget(null);
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  if (!activeOrg) {
    return <Alert type="info" message="Select an organization to manage users." />;
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            User & Role Management — {activeOrg.name}
          </Typography.Title>
          <Typography.Text type="secondary">
            Manage organization users, role assignments, activation status, and password resets
          </Typography.Text>
        </div>
        {hasPermission("user.manage") && (
          <Button type="primary" icon={<Plus size={16} />} onClick={() => setCreateOpen(true)}>
            Create User
          </Button>
        )}
      </div>

      <Card styles={{ body: { padding: 0 } }}>
        <Table<User>
          rowKey="id"
          loading={isLoading}
          dataSource={users || []}
          columns={[
            {
              title: "Name",
              dataIndex: "full_name",
              render: (n: string, r) => (
                <div>
                  <div className="font-semibold">{n}</div>
                  <div className="text-xs text-slate-500">{r.email}</div>
                </div>
              ),
            },
            { title: "Job Title", dataIndex: "job_title", render: (j: string) => j || "—" },
            {
              title: "Status",
              dataIndex: "is_active",
              render: (a: boolean) => <Tag color={a ? "green" : "red"}>{a ? "Active" : "Inactive"}</Tag>,
            },
            {
              title: "Actions",
              render: (_, r) =>
                hasPermission("user.manage") ? (
                  <Space>
                    <Switch checked={r.is_active} onChange={() => handleToggleActive(r)} size="small" />
                    <Button size="small" icon={<KeyRound size={13} />} onClick={() => setResetTarget(r)}>
                      Reset Password
                    </Button>
                  </Space>
                ) : null,
            },
          ]}
        />
      </Card>

      <Modal title="Create Organization User" open={createOpen} onCancel={() => setCreateOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleCreateUser} initialValues={{ role_code: "sales_executive" }}>
          <Form.Item name="full_name" label="Full Name" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="email" label="Email" rules={[{ required: true, type: "email" }]}>
            <Input />
          </Form.Item>
          <Form.Item name="password" label="Initial Password" rules={[{ required: true, min: 8 }]}>
            <Input.Password />
          </Form.Item>
          <Form.Item name="job_title" label="Job Title">
            <Input />
          </Form.Item>
          <Form.Item name="role_code" label="Organization Role" rules={[{ required: true }]}>
            <Select
              options={(roles || [])
                .filter((r) => r.code !== "platform_super_admin")
                .map((r) => ({ label: r.name, value: r.code }))}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Create User
          </Button>
        </Form>
      </Modal>

      <Modal
        title={`Reset Password: ${resetTarget?.full_name}`}
        open={Boolean(resetTarget)}
        onCancel={() => setResetTarget(null)}
        footer={null}
      >
        <Form layout="vertical" onFinish={handleResetPassword}>
          <Form.Item name="new_password" label="New Password" rules={[{ required: true, min: 8 }]}>
            <Input.Password />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Reset Password
          </Button>
        </Form>
      </Modal>
    </div>
  );
};
