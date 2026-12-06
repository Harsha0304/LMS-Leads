import React, { useState } from "react";
import { Alert, Button, Card, DatePicker, Form, Input, Modal, Segmented, Space, Table, Tag, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, CheckCircle2, XCircle } from "lucide-react";
import dayjs from "dayjs";
import { Link } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { FollowUpTask, PaginatedResponse } from "../types";

export const FollowUpsPage: React.FC = () => {
  const { activeProject } = useAuth();
  const queryClient = useQueryClient();
  const [view, setView] = useState<string>("my");
  const [completeTarget, setCompleteTarget] = useState<FollowUpTask | null>(null);
  const [rescheduleTarget, setRescheduleTarget] = useState<FollowUpTask | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["followups", activeProject?.id, view],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<FollowUpTask>>("/followups/", {
          params: { project: activeProject!.id, view },
        })
      ).data,
  });

  const handleComplete = async (values: { outcome: string }) => {
    if (!completeTarget) return;
    try {
      await apiClient.post(`/followups/${completeTarget.id}/complete/`, values);
      message.success("Follow-up completed");
      setCompleteTarget(null);
      queryClient.invalidateQueries({ queryKey: ["followups"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleReschedule = async (values: { due_at: dayjs.Dayjs }) => {
    if (!rescheduleTarget) return;
    try {
      await apiClient.post(`/followups/${rescheduleTarget.id}/reschedule/`, {
        due_at: values.due_at.toISOString(),
      });
      message.success("Follow-up rescheduled");
      setRescheduleTarget(null);
      queryClient.invalidateQueries({ queryKey: ["followups"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleCancel = async (taskId: string) => {
    try {
      await apiClient.post(`/followups/${taskId}/cancel/`, { outcome: "Cancelled by user" });
      message.success("Follow-up cancelled");
      queryClient.invalidateQueries({ queryKey: ["followups"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  if (!activeProject) {
    return <Alert type="info" message="Select an active project to view follow-ups." />;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Follow-up Queue
          </Typography.Title>
          <Typography.Text type="secondary">
            Track scheduled callbacks, overdue tasks, and automated reminders
          </Typography.Text>
        </div>
        <Segmented
          value={view}
          onChange={(v) => setView(String(v))}
          options={[
            { label: "My Follow-ups", value: "my" },
            { label: "Due Today", value: "due_today" },
            { label: "Overdue", value: "overdue" },
            { label: "Upcoming", value: "upcoming" },
            { label: "Completed", value: "completed" },
          ]}
        />
      </div>

      <Card styles={{ body: { padding: 0 } }}>
        <Table<FollowUpTask>
          rowKey="id"
          loading={isLoading}
          dataSource={data?.results || []}
          columns={[
            {
              title: "Follow-up Task",
              dataIndex: "title",
              render: (t: string, r) => (
                <div>
                  <div className="font-semibold">{t}</div>
                  <div className="text-xs text-slate-500">{r.description}</div>
                </div>
              ),
            },
            {
              title: "Lead",
              render: (_, r) => (
                <div>
                  <Link to={`/leads/${r.lead}`} className="font-medium text-blue-600 hover:underline">
                    {r.lead_name}
                  </Link>
                  <div className="text-xs text-slate-500">{r.lead_phone}</div>
                </div>
              ),
            },
            {
              title: "Assigned To",
              dataIndex: "assigned_to_name",
              render: (n: string | null) => n || "Unassigned",
            },
            {
              title: "Due At",
              dataIndex: "due_at",
              render: (d: string, r) => (
                <span className={r.is_overdue ? "text-red-600 font-semibold" : ""}>
                  {dayjs(d).format("MMM D, YYYY HH:mm")}
                </span>
              ),
            },
            {
              title: "Status",
              dataIndex: "status",
              render: (st: string, r) => (
                <Tag color={st === "completed" ? "green" : r.is_overdue || st === "overdue" ? "red" : st === "cancelled" ? "default" : "blue"}>
                  {r.is_overdue && st === "pending" ? "OVERDUE" : st.toUpperCase()}
                </Tag>
              ),
            },
            {
              title: "Actions",
              render: (_, r) =>
                r.status === "pending" || r.status === "overdue" ? (
                  <Space size="small">
                    <Button size="small" type="primary" icon={<CheckCircle2 size={13} />} onClick={() => setCompleteTarget(r)}>
                      Complete
                    </Button>
                    <Button size="small" icon={<CalendarClock size={13} />} onClick={() => setRescheduleTarget(r)}>
                      Reschedule
                    </Button>
                    <Button size="small" danger icon={<XCircle size={13} />} onClick={() => handleCancel(r.id)} />
                  </Space>
                ) : (
                  <span className="text-xs text-slate-500">{r.outcome || "—"}</span>
                ),
            },
          ]}
        />
      </Card>

      <Modal title="Complete Follow-up" open={Boolean(completeTarget)} onCancel={() => setCompleteTarget(null)} footer={null}>
        <Form layout="vertical" onFinish={handleComplete}>
          <Form.Item name="outcome" label="Outcome Summary" rules={[{ required: true }]}>
            <Input.TextArea rows={3} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Mark Completed
          </Button>
        </Form>
      </Modal>

      <Modal title="Reschedule Follow-up" open={Boolean(rescheduleTarget)} onCancel={() => setRescheduleTarget(null)} footer={null}>
        <Form layout="vertical" onFinish={handleReschedule}>
          <Form.Item name="due_at" label="New Due Date & Time" rules={[{ required: true }]}>
            <DatePicker showTime className="w-full" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            Save New Schedule
          </Button>
        </Form>
      </Modal>
    </div>
  );
};
