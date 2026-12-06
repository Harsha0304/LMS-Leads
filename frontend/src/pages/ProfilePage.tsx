import React, { useState } from "react";
import { Alert, Button, Card, Col, Form, Input, Modal, Row, Switch, Tag, Typography, message } from "antd";
import { ShieldCheck, ShieldOff } from "lucide-react";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";

export const ProfilePage: React.FC = () => {
  const { user, refreshWorkspace } = useAuth();
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPwd, setSavingPwd] = useState(false);
  const [mfaSetup, setMfaSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [backupCodes, setBackupCodes] = useState<string[] | null>(null);
  const [disableOpen, setDisableOpen] = useState(false);
  const [mfaBusy, setMfaBusy] = useState(false);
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

  const handleInitMfa = async () => {
    setMfaBusy(true);
    try {
      const res = await apiClient.post<{ secret: string; otpauth_uri: string }>("/auth/mfa/setup/");
      setMfaSetup(res.data);
      setBackupCodes(null);
    } catch (err) {
      message.error(getApiErrorMessage(err));
    } finally {
      setMfaBusy(false);
    }
  };

  const handleConfirmMfa = async () => {
    setMfaBusy(true);
    try {
      const res = await apiClient.post<{ mfa_enabled: boolean; backup_codes: string[] }>("/auth/mfa/confirm/", {
        otp_code: mfaCode,
      });
      setBackupCodes(res.data.backup_codes);
      setMfaSetup(null);
      setMfaCode("");
      await refreshWorkspace();
      message.success("Two-factor authentication enabled.");
    } catch (err) {
      message.error(getApiErrorMessage(err));
    } finally {
      setMfaBusy(false);
    }
  };

  const handleDisableMfa = async (vals: { password: string; otp_code: string }) => {
    setMfaBusy(true);
    try {
      await apiClient.post("/auth/mfa/disable/", vals);
      setDisableOpen(false);
      setBackupCodes(null);
      await refreshWorkspace();
      message.success("Two-factor authentication disabled.");
    } catch (err) {
      message.error(getApiErrorMessage(err));
    } finally {
      setMfaBusy(false);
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

      <Col xs={24} lg={12} className="space-y-4">
        <Card
          title="Two-Factor Authentication (TOTP MFA)"
          extra={
            user?.mfa_enabled ? (
              <Tag color="green" icon={<ShieldCheck size={12} />}>ENABLED</Tag>
            ) : (
              <Tag color="gold">DISABLED</Tag>
            )
          }
        >
          {backupCodes && (
            <Alert
              type="success"
              showIcon
              className="mb-3"
              message="Save Your One-Time Backup Codes"
              description={
                <div className="grid grid-cols-2 gap-1 font-mono text-xs mt-1">
                  {backupCodes.map((c) => (
                    <div key={c}>{c}</div>
                  ))}
                </div>
              }
            />
          )}

          {!user?.mfa_enabled && !mfaSetup && (
            <div className="space-y-3">
              <Typography.Paragraph type="secondary" className="text-sm mb-2">
                Protect your Bizentrix account with any RFC 6238 TOTP authenticator app (Google Authenticator, Authy, 1Password).
              </Typography.Paragraph>
              <Button type="primary" icon={<ShieldCheck size={15} />} loading={mfaBusy} onClick={handleInitMfa}>
                Enable TOTP MFA
              </Button>
            </div>
          )}

          {mfaSetup && (
            <div className="space-y-3">
              <Alert
                type="info"
                message="Add Account to Authenticator App"
                description={
                  <div className="text-xs space-y-1">
                    <div>Manual Secret Key: <code className="font-bold select-all">{mfaSetup.secret}</code></div>
                    <div className="break-all text-slate-500">URI: {mfaSetup.otpauth_uri}</div>
                  </div>
                }
              />
              <Input
                placeholder="Enter 6-digit code to verify"
                value={mfaCode}
                onChange={(e) => setMfaCode(e.target.value)}
                maxLength={6}
              />
              <div className="flex gap-2">
                <Button type="primary" loading={mfaBusy} onClick={handleConfirmMfa}>
                  Verify &amp; Activate
                </Button>
                <Button onClick={() => setMfaSetup(null)}>Cancel</Button>
              </div>
            </div>
          )}

          {user?.mfa_enabled && (
            <Button danger icon={<ShieldOff size={15} />} onClick={() => setDisableOpen(true)}>
              Disable Two-Factor Authentication
            </Button>
          )}
        </Card>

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

      <Modal title="Disable Two-Factor Authentication" open={disableOpen} onCancel={() => setDisableOpen(false)} footer={null}>
        <Form layout="vertical" onFinish={handleDisableMfa}>
          <Form.Item name="password" label="Current Password" rules={[{ required: true }]}>
            <Input.Password />
          </Form.Item>
          <Form.Item name="otp_code" label="Current TOTP or Backup Code" rules={[{ required: true }]}>
            <Input placeholder="123456" />
          </Form.Item>
          <Button type="primary" danger htmlType="submit" block loading={mfaBusy}>
            Confirm Disable MFA
          </Button>
        </Form>
      </Modal>
    </Row>
  );
};
