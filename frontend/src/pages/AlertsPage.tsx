import React from "react";
import { Button, Card, Table, Tag, message } from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "../lib/api";
import { AlertItem } from "../types/api";

const AlertsPage: React.FC = () => {
  const queryClient = useQueryClient();

  const { data: alerts, isLoading } = useQuery({
    queryKey: ["alerts-all"],
    queryFn: () => apiClient.get<AlertItem[]>("/alerts?limit=100"),
  });

  const ackMutation = useMutation({
    mutationFn: (id: number) => apiClient.patch(`/alerts/${id}`, { status: "acknowledged" }),
    onSuccess: () => {
      message.success("Alert acknowledged");
      queryClient.invalidateQueries({ queryKey: ["alerts-all"] });
      queryClient.invalidateQueries({ queryKey: ["alerts-recent"] });
    },
    onError: (err: Error) => message.error(err.message),
  });

  return (
    <Card title="SMS Alert & Delivery Audit History" className="border-border bg-surface">
      <Table
        loading={isLoading}
        rowKey="id"
        dataSource={alerts ?? []}
        pagination={{ pageSize: 12 }}
        columns={[
          { title: "ID", dataIndex: "id" },
          { title: "Symbol", dataIndex: "symbol", render: (s: string) => <strong>{s}</strong> },
          { title: "Strategy", dataIndex: "strategy_code" },
          { title: "Alert Type", dataIndex: "alert_type", render: (t: string) => <Tag>{t}</Tag> },
          {
            title: "Timestamp (IST)",
            dataIndex: "created_at",
            render: (dt: string) =>
              new Date(dt).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" }),
          },
          {
            title: "Status",
            dataIndex: "status",
            render: (s: string) => (
              <Tag color={s === "sent" ? "green" : s === "failed" ? "red" : "default"}>{s}</Tag>
            ),
          },
          {
            title: "Delivery Tracking",
            render: (_v, rec) => {
              const d = rec.deliveries?.[0];
              if (!d) return "—";
              return (
                <div className="text-xs text-textSecondary">
                  <div>
                    {d.provider} · {d.delivery_status} (attempts: {d.attempts})
                  </div>
                  {d.provider_message_id && <div>ID: {d.provider_message_id}</div>}
                </div>
              );
            },
          },
          {
            title: "Action",
            render: (_v, rec) =>
              rec.status !== "acknowledged" ? (
                <Button size="small" onClick={() => ackMutation.mutate(rec.id)}>
                  Acknowledge
                </Button>
              ) : (
                <Tag color="blue">Reviewed</Tag>
              ),
          },
        ]}
      />
    </Card>
  );
};

export default AlertsPage;
