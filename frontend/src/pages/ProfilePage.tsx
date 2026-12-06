import React, { useState } from "react";
import { Button, Card, Col, Form, Input, Row, Switch, Typography, message } from "antd";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";

export const ProfilePage: React.FC = () => {
  const { user, refreshWorkspace } = useAuth();
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPwd, setSavingPwd] = useState(false);
  const [pwdForm] = Form.useForm();

  const onSaveProfile = async (values: Record<string, unknown>) => {
    setSavingProfile(true);
    try {
      await apiClient.patch("/auth/profile/", values);
      await refreshWorkspace();
      message.success("Profile updated");
    } catch (err) {
      message.error(getApiErrorMessage(err));
    } finally {
      setSavingProfile(false);
    }
  };

  const onChangePassword = async (values: { current_password: string; new_password: string }) => {
    setSavingPwd(true);
    try {
      await apiClient.post("/auth/change-password/", values);
      pwdForm.resetFields();
      message.success("Password changed successfully");
    } catch (err) {
      message.error(getApiErrorMessage(err));
    } finally {
      setSavingPwd(false);
    }
  };

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} lg={12}>
        <Card title="User Profile & Notification Preferences">
          <Form
            layout="vertical"
            initialValues={{
              full_name: user?.full_name,
              phone: user?.phone,
              job_title: user?.job_title,
              timezone: user?.timezone || "UTC",
              notification_preferences: user?.notification_preferences || {},
            }}
            onFinish={onSaveProfile}
          >
            <Form.Item label="Email">
              <Input value={user?.email} disabled />
            </Form.Item>
            <Form.Item name="full_name" label="Full Name" rules={[{ required: true }]}>
              <Input />
            </Form.Item>
            <Form.Item name="phone" label="Phone">
              <Input />
            </Form.Item>
            <Form.Item name="job_title" label="Job Title">
              <Input />
            </Form.Item>
            <Form.Item name="timezone" label="Timezone">
              <Input />
            </Form.Item>
            <Typography.Text strong className="block mb-2">
              In-App Notification Preferences
            </Typography.Text>
            <Form.Item name={["notification_preferences", "in_app_lead_assigned"]} valuePropName="checked">
              <Switch checkedChildren="Lead Assigned: ON" unCheckedChildren="Lead Assigned: OFF" />
            </Form.Item>
            <Form.Item name={["notification_preferences", "in_app_followup_reminder"]} valuePropName="checked">
              <Switch checkedChildren="Follow-up Reminders: ON" unCheckedChildren="Follow-up Reminders: OFF" />
            </Form.Item>
            <Form.Item name={["notification_preferences", "in_app_followup_overdue"]} valuePropName="checked">
              <Switch checkedChildren="Overdue Alerts: ON" unCheckedChildren="Overdue Alerts: OFF" />
            </Form.Item>
            <Button type="primary" htmlType="submit" loading={savingProfile}>
              Save Profile
            </Button>
          </Form>
        </Card>
      </Col>

      <Col xs={24} lg={12}>
        <Card title="Change Password">
          <Form form={pwdForm} layout="vertical" onFinish={onChangePassword}>
            <Form.Item name="current_password" label="Current Password" rules={[{ required: true }]}>
              <Input.Password />
            </Form.Item>
            <Form.Item name="new_password" label="New Password" rules={[{ required: true, min: 8 }]}>
              <Input.Password />
            </Form.Item>
            <Button type="primary" htmlType="submit" loading={savingPwd}>
              Update Password
            </Button>
          </Form>
        </Card>
      </Col>
    </Row>
  );
};
