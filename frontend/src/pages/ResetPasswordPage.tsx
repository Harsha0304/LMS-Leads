import React, { useState } from "react";
import { Alert, Button, Card, Form, Input, Typography } from "antd";
import { Link, useNavigate } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";

export const ResetPasswordPage: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const onFinish = async (values: { token: string; new_password: string }) => {
    setLoading(true);
    setError(null);
    try {
      await apiClient.post("/auth/password-reset/confirm/", values);
      navigate("/login");
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-900 p-4">
      <Card className="w-full max-w-md shadow-xl rounded-2xl">
        <Typography.Title level={4}>Confirm Password Reset</Typography.Title>
        {error && <Alert type="error" message={error} showIcon className="mb-4" />}
        <Form layout="vertical" onFinish={onFinish}>
          <Form.Item name="token" label="Reset Token" rules={[{ required: true }]}>
            <Input size="large" placeholder="Paste your reset token" />
          </Form.Item>
          <Form.Item name="new_password" label="New Password" rules={[{ required: true, min: 8 }]}>
            <Input.Password size="large" placeholder="Minimum 8 characters" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block size="large" loading={loading}>
            Set New Password
          </Button>
        </Form>
        <div className="mt-4 text-center">
          <Link to="/login">Back to Login</Link>
        </div>
      </Card>
    </div>
  );
};
