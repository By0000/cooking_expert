export function LoadingSkeleton({ type }: { type: 'card' | 'table' | 'detail' }) {
  return <div className={`skeleton skeleton-${type}`} role="status" aria-label="正在加载"><div className="skeleton-header" /><div className="skeleton-content"><div className="skeleton-line" /><div className="skeleton-line short" /><div className="skeleton-line" /></div></div>;
}
