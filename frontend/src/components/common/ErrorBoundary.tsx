import React from "react";
import { Alert, Button } from "antd";

interface Props {
  children: React.ReactNode;
}

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message };
  }

  render(): React.ReactNode {
    if (this.state.hasError) {
      return (
        <div className="p-6">
          <Alert
            type="error"
            showIcon
            message="View Rendering Error"
            description={this.state.message || "An unexpected UI error occurred."}
            action={
              <Button size="small" onClick={() => this.setState({ hasError: false, message: "" })}>
                Retry
              </Button>
            }
          />
        </div>
      );
    }
    return this.props.children;
  }
}
