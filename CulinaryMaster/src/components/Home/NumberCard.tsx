import type { LucideIcon } from 'lucide-react';
import { ArrowUpRight } from 'lucide-react';

export function NumberCard({ number, icon: Icon, title, description, cta, onClick, tone }: {
  number: string; icon: LucideIcon; title: string; description: string; cta: string; onClick: () => void; tone: 'peach' | 'sage';
}) {
  return <button type="button" className={`home-number-card ${tone}`} onClick={onClick} aria-label={`${title}：${cta}`}>
    <span className="home-number-card-top"><span>{number}</span><Icon size={22} /></span>
    <strong>{title}</strong><span className="home-number-description">{description}</span>
    <span className="home-number-cta">{cta}<ArrowUpRight size={15} /></span>
  </button>;
}
