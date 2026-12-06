import React, { useState } from "react";
import { Alert, Button, Card, Form, Input, Typography } from "antd";
import { Lock, Mail, ShieldCheck } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";

export const LoginPage: React.FC = () => {
  const { login, verifyMfaLogin } = useAuth();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mfaToken, setMfaToken] = useState<string | null>(null);

  const onFinish = async (values: { email: string; password: string }) => {
    setLoading(true);
    setError(null);
    try {
      const result = await login(values.email, values.password);
      if (result.mfaRequired && result.mfaToken) {
        setMfaToken(result.mfaToken);
      } else {
        navigate("/");
      }
    } catch (err) {
      setError(getApiErrorMessage(err, "Invalid email or password."));
    } finally {
      setLoading(false);
    }
  };

  const onVerifyMfa = async (values: { otp_code: string }) => {
    if (!mfaToken) return;
    setLoading(true);
    setError(null);
    try {
      await verifyMfaLogin(mfaToken, values.otp_code);
      navigate("/");
    } catch (err) {
      setError(getApiErrorMessage(err, "Invalid authenticator or backup code."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-900 via-blue-950 to-slate-900 p-4">
      <Card className="w-full max-w-md shadow-2xl border-0 rounded-2xl">
        <div className="text-center mb-6">
          <div className="w-12 h-12 mx-auto rounded-xl bg-gradient-to-br from-blue-600 to-indigo-600 flex items-center justify-center text-white font-bold text-lg mb-3">
            BX
          </div>
          <Typography.Title level={3} className="!mb-1">
            Bizentrix AI SalesOS
          </Typography.Title>
          <Typography.Text type="secondary">
            Enterprise Multi-Project Lead &amp; Revenue Platform
          </Typography.Text>
        </div>

        {error && <Alert type="error" message={error} showIcon className="mb-4" />}

        {!mfaToken ? (
          <Form layout="vertical" onFinish={onFinish} requiredMark={false}>
            <Form.Item
              label="Work Email"
              name="email"
              rules={[
                { required: true, message: "Please enter your email" },
                { type: "email", message: "Enter a valid email address" },
              ]}
            >
              <Input size="large" prefix={<Mail size={16} className="text-slate-400" />} placeholder="you@company.com" />
            </Form.Item>
            <Form.Item
              label="Password"
              name="password"
              rules={[{ required: true, message: "Please enter your password" }]}
            >
              <Input.Password
                size="large"
                prefix={<Lock size={16} className="text-slate-400" />}
                placeholder="Enter password"
              />
            </Form.Item>

            <div className="flex justify-end mb-4">
              <Link to="/forgot-password" className="text-sm text-blue-600 hover:underline">
                Forgot password?
              </Link>
            </div>

            <Button type="primary" htmlType="submit" size="large" block loading={loading}>
              Sign In
            </Button>
          </Form>
        ) : (
          <Form layout="vertical" onFinish={onVerifyMfa} requiredMark={false}>
            <Alert
              type="info"
              showIcon
              className="mb-4"
              message="Two-Factor Verification Required"
              description="Enter your 6-digit authenticator code or an 8-character recovery backup code."
            />
            <Form.Item
              label="Verification Code"
              name="otp_code"
              rules={[{ required: true, message: "Enter your OTP or backup code" }]}
            >
              <Input
                size="large"
                prefix={<ShieldCheck size={16} className="text-blue-500" />}
                placeholder="123456 or XXXX-XXXX"
                autoFocus
              />
            </Form.Item>
            <div className="flex gap-2">
              <Button block onClick={() => { setMfaToken(null); setError(null); }}>
                Back
              </Button>
              <Button type="primary" htmlType="submit" block loading={loading}>
                Verify &amp; Sign In
              </Button>
            </div>
          </Form>
        )}
      </Card>
    </div>
  );
};
