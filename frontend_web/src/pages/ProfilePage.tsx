import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ApiError, isCancelled } from '../api';
import { useSession } from '../auth';
import { Card, Field, fieldA11y, PageTitle, Status } from '../components';
import type { ProfileUpdate } from '../contracts';
import { useProfile } from '../shell';

export function ProfilePage() {
  const { student, update } = useProfile(); const { session } = useSession();
  const initial = () => ({ full_name: student.full_name, department: student.department || '',
    semester: student.semester?.toString() || '', programming_language_preference: student.programming_language_preference || '',
    target_company_categories: student.target_company_categories.join(', '), preparation_goals: student.preparation_goals || '' });
  const [form, setForm] = useState(initial); const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null); const [success, setSuccess] = useState('');
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);
  const change = (name: keyof typeof form, value: string) => { setForm(current => ({ ...current, [name]: value })); setSuccess(''); };
  async function save(event: FormEvent) {
    event.preventDefault(); if (busy) return;
    setBusy(true); setError(null); setSuccess('');
    const controller = new AbortController(); pending.current = controller;
    const body: ProfileUpdate = { full_name: form.full_name, department: form.department || null,
      semester: form.semester === '' ? null : Number(form.semester),
      programming_language_preference: form.programming_language_preference || null,
      target_company_categories: form.target_company_categories.trim() ? form.target_company_categories.split(',').map(v => v.trim()) : [],
      preparation_goals: form.preparation_goals || null };
    try {
      const saved = await session.updateProfile(body, controller.signal);
      if (!controller.signal.aborted) { update(saved); setSuccess('Your profile has been saved.'); }
    } catch (failure) {
      if (!isCancelled(failure)) setError(failure instanceof ApiError ? failure : new ApiError(0, 'Unable to save your profile.'));
    } finally { if (!controller.signal.aborted) setBusy(false); }
  }
  async function reloadSaved() {
    setBusy(true); setError(null); setSuccess('');
    const controller = new AbortController(); pending.current = controller;
    try {
      const saved = await session.profile(controller.signal);
      if (!controller.signal.aborted) {
        update(saved);
        setForm({ full_name: saved.full_name, department: saved.department || '', semester: saved.semester?.toString() || '',
          programming_language_preference: saved.programming_language_preference || '', target_company_categories: saved.target_company_categories.join(', '), preparation_goals: saved.preparation_goals || '' });
        setSuccess('Loaded your saved profile.');
      }
    } catch (failure) {
      if (!isCancelled(failure)) setError(failure instanceof ApiError ? failure : new ApiError(0, 'Unable to load your saved profile.'));
    } finally { if (!controller.signal.aborted) setBusy(false); }
  }
  const fields = error?.fields || {};
  return <><PageTitle title="Your profile" description="Keep your preparation goals and background up to date." />
    <div className="profile-grid"><Card title="Preparation details">
      {error && <Status error>{error.message} Your edits are kept.</Status>}
      {success && <Status>{success}</Status>}
      {busy && <Status>Saving or retrieving your profile…</Status>}
      <form onSubmit={save} aria-busy={busy}>
        <Field name="full_name" label="Full name" error={fields.full_name}><input id="full_name" autoComplete="name" value={form.full_name} onChange={e => change('full_name', e.target.value)} maxLength={150} required disabled={busy} {...fieldA11y('full_name', fields)} /></Field>
        <div className="form-row"><Field name="department" label="Department" error={fields.department}><input id="department" value={form.department} onChange={e => change('department', e.target.value)} maxLength={120} disabled={busy} {...fieldA11y('department', fields)} /></Field>
          <Field name="semester" label="Semester" error={fields.semester}><input id="semester" type="number" min={1} max={20} step={1} value={form.semester} onChange={e => change('semester', e.target.value)} disabled={busy} {...fieldA11y('semester', fields)} /></Field></div>
        <Field name="programming_language_preference" label="Preferred programming language" error={fields.programming_language_preference}><input id="programming_language_preference" value={form.programming_language_preference} onChange={e => change('programming_language_preference', e.target.value)} maxLength={80} disabled={busy} {...fieldA11y('programming_language_preference', fields)} /></Field>
        <Field name="target_company_categories" label="Target company categories" hint="Separate categories with commas. Up to 20 categories." error={fields.target_company_categories}><input id="target_company_categories" value={form.target_company_categories} onChange={e => change('target_company_categories', e.target.value)} disabled={busy} {...fieldA11y('target_company_categories', fields, true)} /></Field>
        <Field name="preparation_goals" label="Preparation goals" error={fields.preparation_goals}><textarea id="preparation_goals" rows={4} value={form.preparation_goals} onChange={e => change('preparation_goals', e.target.value)} disabled={busy} {...fieldA11y('preparation_goals', fields)} /></Field>
        <div className="form-actions"><button className="button primary" disabled={busy}>{busy ? 'Please wait…' : 'Save changes'}</button>
          <button type="button" className="button secondary" disabled={busy} onClick={reloadSaved}>Reload saved profile</button></div>
        <p className="help-text">Reload saved profile replaces unsaved edits. After an uncertain save, use it to check what persisted before saving again.</p>
      </form></Card><div><Card title="Account identity"><dl className="identity"><dt>Email</dt><dd>{student.email}</dd><dt>Member since</dt><dd>{new Date(student.created_at).toLocaleDateString()}</dd></dl>
        <p className="muted">Email and password editing are not supported here.</p></Card>
      <aside className="profile-note"><span className="eyebrow">Make it yours</span><h2>A little context goes a long way.</h2><p>Your background and goals give your preparation a useful direction.</p></aside></div></div>
  </>;
}
