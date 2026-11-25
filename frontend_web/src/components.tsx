import { useEffect, useRef, type ReactNode, type Ref } from 'react';

export function Card({ title, children, className = '', titleRef }: { title?: string; children: ReactNode; className?: string; titleRef?: Ref<HTMLHeadingElement> }) {
  return <section className={`card ${className}`}>{title && <h2 ref={titleRef} tabIndex={titleRef ? -1 : undefined}>{title}</h2>}{children}</section>;
}
export function Status({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return <div className={`notice ${error ? 'error' : ''}`} role={error ? 'alert' : 'status'}>{children}</div>;
}
export function PageTitle({ title, description }: { title: string; description: string }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, [title]);
  return <header className="page-heading"><h1 ref={heading} tabIndex={-1}>{title}</h1><p>{description}</p></header>;
}
export function Field({ name, label, error, children, hint }: {
  name: string; label: string; error?: string; children: ReactNode; hint?: string;
}) {
  return <div className="field"><label htmlFor={name}>{label}</label>{children}
    {hint && <small id={`${name}-hint`}>{hint}</small>}
    {error && <small className="field-error" id={`${name}-error`}>{error}</small>}</div>;
}
export function fieldA11y(name: string, errors: Record<string, string>, hint = false) {
  return { 'aria-invalid': Boolean(errors[name]), 'aria-describedby':
    [hint && `${name}-hint`, errors[name] && `${name}-error`].filter(Boolean).join(' ') || undefined };
}
export function safeExternalLink(value: unknown): string | null {
  if (typeof value !== 'string' || !value || /[\s\\]/.test(value)) return null;
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password ? url.href : null;
  } catch { return null; }
}
export function LegacyLink() {
  const url = safeExternalLink(import.meta.env.VITE_LEGACY_APP_URL);
  return <aside className="legacy-note"><div><strong>Keep your preparation moving</strong>
    <p>Path management, coding practice, tutor, and detailed analytics remain in the existing Streamlit app. Benchmark assessments are available here. Sign in there separately.</p></div>
    {url && <a className="button secondary" href={url} target="_blank" rel="noopener noreferrer">Open existing preparation app <span aria-hidden="true">↗</span></a>}</aside>;
}
