import React, { useState } from "react";
import { Alert, Button, Card, Checkbox, Form, Input, InputNumber, Result, Select, Skeleton, Typography } from "antd";
import { useQuery } from "@tanstack/react-query";
import { useParams, useSearchParams } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";
import type { CustomFieldDefinition } from "../types";

interface PublicFormConfig {
  project_name: string;
  organization_name: string;
  require_consent: boolean;
  consent_text: string;
  required_fields: string[];
  custom_fields: CustomFieldDefinition[];
}

export const PublicFormPage: React.FC = () => {
  const { publicKey } = useParams<{ publicKey: string }>();
  const [searchParams] = useSearchParams();
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["public-form", publicKey],
    enabled: Boolean(publicKey),
    queryFn: async () => (await apiClient.get<PublicFormConfig>(`/public/forms/${publicKey}/`)).data,
  });

  const onFinish = async (values: Record<string, unknown>) => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      await apiClient.post(`/public/forms/${publicKey}/submit/`, {
        ...values,
        utm_source: searchParams.get("utm_source") || "",
        utm_medium: searchParams.get("utm_medium") || "",
        utm_campaign: searchParams.get("utm_campaign") || "",
        utm_term: searchParams.get("utm_term") || "",
        utm_content: searchParams.get("utm_content") || "",
      });
      setSubmitted(true);
    } catch (err) {
      setSubmitError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 bg-slate-50">
        <Card className="w-full max-w-lg">
          <Skeleton active paragraph={{ rows: 6 }} />
        </Card>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 bg-slate-50">
        <Result status="404" title="Form Unavailable" subTitle={getApiErrorMessage(error, "This lead capture form is invalid or disabled.")} />
      </div>
    );
  }

  if (submitted) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 bg-slate-50">
        <Card className="w-full max-w-lg shadow-lg">
          <Result
            status="success"
            title="Thank you for your inquiry!"
            subTitle={`Our team at ${data.organization_name} (${data.project_name}) will contact you shortly.`}
          />
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-gradient-to-br from-slate-100 to-blue-50">
      <Card className="w-full max-w-lg shadow-xl rounded-2xl">
        <div className="mb-5">
          <Typography.Text type="secondary" className="text-xs uppercase tracking-wider">
            {data.organization_name}
          </Typography.Text>
          <Typography.Title level={3} className="!mt-0.5 !mb-1">
            {data.project_name} Inquiry
          </Typography.Title>
          <Typography.Text type="secondary">Fill in your details and our team will get back to you.</Typography.Text>
        </div>

        {submitError && <Alert type="error" message={submitError} showIcon className="mb-4" />}

        <Form layout="vertical" onFinish={onFinish}>
          {/* Honeypot field hidden from human users */}
          <Form.Item name="website_hp" className="hidden">
            <Input tabIndex={-1} autoComplete="off" />
          </Form.Item>

          <Form.Item name="full_name" label="Full Name" rules={[{ required: true }]}>
            <Input size="large" placeholder="Your full name" />
          </Form.Item>
          <Form.Item
            name="phone"
            label="Phone Number"
            rules={data.required_fields.includes("phone") ? [{ required: true }] : []}
          >
            <Input size="large" placeholder="+91 98XXXXXXXX" />
          </Form.Item>
          <Form.Item
            name="email"
            label="Email Address"
            rules={[
              { type: "email", message: "Valid email required" },
              ...(data.required_fields.includes("email") ? [{ required: true }] : []),
            ]}
          >
            <Input size="large" placeholder="you@company.com" />
          </Form.Item>
          <Form.Item name="company" label="Company / Organization">
            <Input size="large" />
          </Form.Item>

          {data.custom_fields.map((cf) => (
            <Form.Item
              key={cf.id}
              name={["custom_fields", cf.field_key]}
              label={cf.label}
              rules={cf.is_required ? [{ required: true }] : []}
            >
              {cf.field_type === "number" ? (
                <InputNumber className="w-full" size="large" />
              ) : cf.field_type === "single_select" ? (
                <Select size="large" options={cf.options.map((o) => ({ label: o, value: o }))} />
              ) : (
                <Input size="large" />
              )}
            </Form.Item>
          ))}

          <Form.Item name="notes" label="Message / Requirements">
            <Input.TextArea rows={3} />
          </Form.Item>

          <Form.Item
            name="consent_given"
            valuePropName="checked"
            rules={
              data.require_consent
                ? [
                    {
                      validator: (_, val) =>
                        val ? Promise.resolve() : Promise.reject(new Error("Please accept consent to submit.")),
                    },
                  ]
                : []
            }
          >
            <Checkbox>{data.consent_text}</Checkbox>
          </Form.Item>

          <Button type="primary" htmlType="submit" size="large" block loading={submitting}>
            Submit Inquiry
          </Button>
        </Form>
      </Card>
    </div>
  );
};
