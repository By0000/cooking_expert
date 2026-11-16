export function SectionHeading({ eyebrow, title, description, id }: { eyebrow: string; title: string; description?: string; id?: string }) {
  return <div className="home-section-heading">
    <div><span className="home-section-kicker">{eyebrow}</span><h2 id={id}>{title}</h2></div>
    {description && <p>{description}</p>}
  </div>;
}
