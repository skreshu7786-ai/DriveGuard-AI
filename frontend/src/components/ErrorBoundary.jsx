import React from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "An unexpected UI error occurred." };
  }

  componentDidCatch(error, info) {
    // Surface diagnostic info in developer console without exposing stack trace to users
    console.error("DriveGuard UI error:", error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen dg-grid-bg flex items-center justify-center p-6">
          <div className="dg-card-critical max-w-md w-full p-6 text-center space-y-4">
            <div className="w-12 h-12 rounded-xl bg-[#FF4057]/15 border border-[#FF4057]/40 flex items-center justify-center mx-auto">
              <AlertTriangle className="w-6 h-6 text-[#FF4057]" />
            </div>
            <h2 className="text-lg font-bold text-[#E8F0FA]">Interface Recovery Required</h2>
            <p className="text-xs text-[#91A1B7]">{this.state.message}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="btn-primary mx-auto text-xs"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Reload Application
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
