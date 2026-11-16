import type { LucideIcon } from 'lucide-react';

interface ResourceItem { label: string; value: number; detail: string; icon: LucideIcon }

export function ResourceGrid({ resources }: { resources: ResourceItem[] }) {
  return <div className="home-resource-grid">{resources.map(({ label, value, detail, icon: Icon }, index) => <article className="home-resource-card" key={label}>
    <div className="home-resource-top"><span>0{index + 1} / RESOURCE</span><Icon size={18} /></div>
    <strong>{value}</strong><span>{label}</span><small>{detail}</small>
  </article>)}</div>;
}
