import { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertTriangle } from 'lucide-react';

interface Props { children: ReactNode }
interface State { hasError: boolean; error?: Error }

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false };
  static getDerivedStateFromError(error: Error): State { return { hasError: true, error }; }
  componentDidCatch(error: Error, info: ErrorInfo) { console.error('CulinaryMaster error boundary:', error, info); }
  render() {
    if (!this.state.hasError) return this.props.children;
    return <main className="error-boundary"><AlertTriangle size={42} /><h2>页面出现了一些问题</h2><p>{this.state.error?.message || '应用暂时无法显示当前内容。'}</p><button type="button" onClick={() => window.location.reload()}>刷新页面</button></main>;
  }
}
