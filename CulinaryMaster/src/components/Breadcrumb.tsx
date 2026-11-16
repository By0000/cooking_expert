import { ChevronRight, Home } from 'lucide-react';

export interface BreadcrumbItem {
  label: string;
  onClick?: () => void;
}

export function Breadcrumb({ items }: { items: BreadcrumbItem[] }) {
  return <nav className="breadcrumb" aria-label="面包屑导航">
    <button type="button" className="breadcrumb-item breadcrumb-home" onClick={items[0]?.onClick} aria-label="返回首页"><Home size={14} /></button>
    {items.slice(1).map((item, index) => <span className="breadcrumb-segment" key={`${item.label}-${index}`}><ChevronRight size={13} className="breadcrumb-separator" />{item.onClick ? <button type="button" className="breadcrumb-item" onClick={item.onClick}>{item.label}</button> : <span className="breadcrumb-item breadcrumb-current">{item.label}</span>}</span>)}
  </nav>;
}
