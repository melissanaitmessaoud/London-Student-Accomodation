import { GUIDES } from '../guides';
import { Link, Photo } from '../ui';

export function GuideCard({ guide }) {
  return (
    <Link to={'/guides/' + guide.slug} className="guide">
      <Photo fallback={guide.photo} alt={guide.title} />
      <div className="eyebrow">{guide.kicker}</div>
      <h3>{guide.title}</h3>
      <p className="muted">{guide.intro}</p>
    </Link>
  );
}

export const Guides = () => (
  <div className="wrap section" style={{ paddingTop: 36 }}>
    <div className="eyebrow">Student life</div>
    <h1>Notes for a London year.</h1>
    <div className="guide-grid">{GUIDES.map((g) => <GuideCard key={g.slug} guide={g} />)}</div>
  </div>
);

export function Guide({ slug }) {
  const guide = GUIDES.find((g) => g.slug === slug);
  if (!guide) return <div className="wrap section"><h2>That guide does not exist.</h2><Link to="/guides" className="btn">All guides</Link></div>;
  return (
    <article className="wrap article">
      <div className="eyebrow">{guide.kicker}</div>
      <h1>{guide.title}</h1>
      <p className="lead">{guide.intro}</p>
      <div className="article-photo"><Photo fallback={guide.photo} alt={guide.title} eager /></div>
      {guide.sections.map(([title, text]) => <section key={title}><h2>{title}</h2><p>{text}</p></section>)}
      {guide.source && <p className="small">Official information: <a href={guide.source[1]} target="_blank" rel="noreferrer">{guide.source[0]}</a></p>}
      <p><Link to="/explore" className="btn">Find a home</Link>{' '}<Link to="/guides" className="btn ghost">More guides</Link></p>
    </article>
  );
}
