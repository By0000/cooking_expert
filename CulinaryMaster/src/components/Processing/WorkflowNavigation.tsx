import { ArrowRight } from 'lucide-react';

interface WorkflowNavigationProps {
  label: string;
  onNext: () => void;
  disabled?: boolean;
}

export function WorkflowNavigation({ label, onNext, disabled = false }: WorkflowNavigationProps) {
  return <div className="processing-workflow-navigation"><button type="button" onClick={onNext} disabled={disabled}>{label}<ArrowRight size={16} /></button></div>;
}
