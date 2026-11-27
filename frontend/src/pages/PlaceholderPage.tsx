import React from "react";
import { Card, Typography } from "antd";

export const PlaceholderPage: React.FC<{ title: string; subtitle: string }> = ({
  title,
  subtitle,
}) => (
  <Card className="border-border bg-surface">
    <Typography.Title level={4} className="!mb-1 !text-textPrimary">
      {title}
    </Typography.Title>
    <Typography.Text className="text-textSecondary">{subtitle}</Typography.Text>
  </Card>
);
