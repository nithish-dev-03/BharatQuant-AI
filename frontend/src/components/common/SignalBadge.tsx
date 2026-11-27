import React from "react";
import { Tag } from "antd";

interface SignalBadgeProps {
  signal: string | null | undefined;
}

export const SignalBadge: React.FC<SignalBadgeProps> = ({ signal }) => {
  if (!signal) {
    return <Tag>NO SIGNAL</Tag>;
  }
  switch (signal) {
    case "BULLISH_SETUP":
      return <Tag color="green">BULLISH SETUP</Tag>;
    case "BEARISH_SETUP":
      return <Tag color="red">BEARISH SETUP</Tag>;
    case "STALE_DATA":
      return <Tag color="orange">STALE DATA</Tag>;
    case "INSUFFICIENT_DATA":
      return <Tag color="gold">INSUFFICIENT DATA</Tag>;
    default:
      return <Tag color="default">NEUTRAL</Tag>;
  }
};
