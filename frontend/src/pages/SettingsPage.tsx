import React, { useEffect } from "react";
import { Alert, Button, Card, Descriptions, Form, InputNumber, Switch, Tag, message } from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "../lib/api";
import { AppSettingsPayload } from "../types/api";
import { useAppDispatch } from "../store";
import { setTheme } from "../store/uiSlice";

const SettingsPage: React.FC = () => {
  const queryClient = useQueryClient();
  const dispatch = useAppDispatch();
  const [form] = Form.useForm();

  const { data: settings } = useQuery({
    queryKey: ["app-settings"],
    queryFn: () => apiClient.get<AppSettingsPayload>("/settings"),
  });

  useEffect(() => {
    if (settings) {
      form.setFieldsValue({
        theme: settings.theme,
        refresh_interval_seconds: settings.refresh_interval_seconds,
        sms_enabled: settings.sms_enabled,
        sms_cooldown_minutes: settings.sms_cooldown_minutes,
      });
    }
  }, [settings, form]);

  const saveMutation = useMutation({
    mutationFn: (values: Partial<AppSettingsPayload>) =>
      apiClient.patch<AppSettingsPayload>("/settings", values),
    onSuccess: (updated) => {
      dispatch(setTheme(updated.theme));
      message.success("Settings saved");
      queryClient.invalidateQueries({ queryKey: ["app-settings"] });
    },
    onError: (err: Error) => message.error(err.message),
  });

  return (
    <div className="space-y-4">
      <Alert
        type="info"
        showIcon
        message="Credential & Secret Security"
        description="API keys (TrueData, MSG91) and recipient phone numbers are managed strictly via server-side environment variables and are never exposed to the browser."
      />

      <Card title="Provider & Forecasting Configuration" className="border-border bg-surface" size="small">
        <Descriptions size="small" column={{ xs: 1, sm: 2 }}>
          <Descriptions.Item label="Market Provider">
            <Tag>{settings?.market_data_provider ?? "mock"}</Tag> (
            {settings?.market_data_delay_minutes ?? 15}m delayed)
          </Descriptions.Item>
          <Descriptions.Item label="TrueData Credentials">
            <Tag color={settings?.has_truedata_credentials ? "green" : "orange"}>
              {settings?.has_truedata_credentials ? "Configured on Server" : "Not Configured"}
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label="SMS Provider">
            <Tag>{settings?.sms_provider ?? "mock"}</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="MSG91 DLT Credentials">
            <Tag color={settings?.has_msg91_credentials ? "green" : "orange"}>
              {settings?.has_msg91_credentials ? "Configured on Server" : "Not Configured"}
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label="Registered Mobile">
            {settings?.sms_recipient_masked ?? "Not Configured"}
          </Descriptions.Item>
          <Descriptions.Item label="TimesFM Horizons">
            Daily: [1, 3, 5] · 15m: [1, 2, 4]
          </Descriptions.Item>
        </Descriptions>
      </Card>

      <Card title="Application & Notification Preferences" className="border-border bg-surface" size="small">
        <Form
          form={form}
          layout="vertical"
          onFinish={(vals) => saveMutation.mutate(vals)}
          className="max-w-md"
        >
          <Form.Item label="Dark Theme" name="theme" getValueProps={(v) => ({ checked: v === "dark" })} getValueFromEvent={(c) => (c ? "dark" : "light")}>
            <Switch />
          </Form.Item>

          <Form.Item label="UI Refresh Interval (seconds)" name="refresh_interval_seconds">
            <InputNumber min={15} max={3600} className="w-full" />
          </Form.Item>

          <Form.Item label="Enable SMS Notifications" name="sms_enabled" valuePropName="checked">
            <Switch />
          </Form.Item>

          <Form.Item label="SMS Alert Cooldown (minutes)" name="sms_cooldown_minutes">
            <InputNumber min={5} max={1440} className="w-full" />
          </Form.Item>

          <Button type="primary" htmlType="submit" loading={saveMutation.isPending}>
            Save Preferences
          </Button>
        </Form>
      </Card>
    </div>
  );
};

export default SettingsPage;
