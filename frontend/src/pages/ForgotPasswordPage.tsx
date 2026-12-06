import React, { useState } from "react";
import { Alert, Button, Card, Form, Input, Typography } from "antd";
import { Mail } from "lucide-react";
import { Link } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";

export const ForgotPasswordPage: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onFinish = async (values: { email: string }) => {
    setLoading(true);
    setError(null);
    try {
      await apiClient.post("/auth/password-reset/", values);
      setSubmitted(true);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-900 p-4">
      <Card className="w-full max-w-md shadow-xl rounded-2xl">
        <Typography.Title level={4}>Reset Your Password</Typography.Title>
        <Typography.Text type="secondary" className="block mb-4">
          Enter your registered email address to request a password reset token.
        </Typography.Text>

        {submitted && (
          <Alert
            type="success"
            showIcon
            className="mb-4"
            message="If an account exists with that email, reset instructions have been issued."
          />
        )}
        {error && <Alert type="error" message={error} showIcon className="mb-4" />}

        <Form layout="vertical" onFinish={onFinish}>
          <Form.Item name="email" label="Email" rules={[{ required: true, type: "email" }]}>
            <Input size="large" prefix={<Mail size={16} className="text-slate-400" />} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block size="large" loading={loading}>
            Request Reset
          </Button>
        </Form>

        <div className="mt-4 text-center flex justify-between text-sm">
          <Link to="/login">Back to Login</Link>
          <Link to="/reset-password">Have a reset token?</Link>
        </div>
      </Card>
    </div>
  );
};
