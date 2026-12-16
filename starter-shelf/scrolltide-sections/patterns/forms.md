# Forms

A third of Scrolltide's sections carry a form: a newsletter sign-up, a contact form, a waitlist.
A form in a drop-in section has a job most generated ones skip: it must be honest about where the
data goes. A section has no backend. Either the host connects it, or it says plainly that it isn't
connected. It never pretends to send.

## A newsletter form

One component, styled by whichever section uses it (it takes the section's class prefix, so its
classes stay inside that section's namespace). Labelled input, the browser's own validation, a
honeypot for bots, and every state announced: idle, sending, sent, error.

```tsx
// src/sections/lib/NewsletterForm.tsx
'use client';

import { useId, useState, type FormEvent } from 'react';

export interface NewsletterFormProps {
  /** The section's class prefix: the form's classes become `${prefix}__form`, `${prefix}__input`… */
  prefix: string;
  /** Sends the address. Resolve on success; throw an Error whose message the visitor can read. */
  onSubscribe?: (email: string) => Promise<void>;
  /** Or a URL that accepts a POST with an `email` field (your API route, a form service). */
  action?: string;
  label?: string;
  placeholder?: string;
  button?: string;
  done?: string;
}

type State = { kind: 'idle' } | { kind: 'sending' } | { kind: 'sent' } | { kind: 'error'; message: string };

export function NewsletterForm({
  prefix: p,
  onSubscribe,
  action,
  label = 'Email address',
  placeholder = 'you@company.com',
  button = 'Subscribe',
  done = 'You’re on the list. Check your inbox to confirm.',
}: NewsletterFormProps) {
  const id = useId();
  const [state, setState] = useState<State>({ kind: 'idle' });

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    if (data.get('company')) return; // the honeypot: only bots fill a field nobody can see
    const input = form.elements.namedItem('email') as HTMLInputElement;
    if (!input.checkValidity()) {
      setState({ kind: 'error', message: input.value ? 'That doesn’t look like an email address.' : 'Enter your email address.' });
      input.focus();
      return;
    }
    setState({ kind: 'sending' });
    try {
      if (onSubscribe) await onSubscribe(String(data.get('email')));
      else if (action) {
        const res = await fetch(action, { method: 'POST', body: data, headers: { Accept: 'application/json' } });
        if (!res.ok) throw new Error('That didn’t go through. Try again in a moment.');
      } else throw new Error('This form isn’t connected yet.');
      setState({ kind: 'sent' });
      form.reset();
    } catch (err) {
      setState({ kind: 'error', message: err instanceof Error ? err.message : 'Something went wrong. Try again.' });
    }
  };

  const busy = state.kind === 'sending';
  return (
    <form className={`${p}__form`} onSubmit={submit} noValidate action={action} method="post">
      <label htmlFor={id} className={`${p}__label`}>
        {label}
      </label>
      <div className={`${p}__field`}>
        <input
          id={id}
          name="email"
          type="email"
          required
          autoComplete="email"
          placeholder={placeholder}
          className={`${p}__input`}
          aria-invalid={state.kind === 'error' || undefined}
          aria-describedby={`${id}-status`}
          disabled={busy}
        />
        <button type="submit" className={`${p}__submit`} disabled={busy}>
          {busy ? 'Sending…' : button}
        </button>
      </div>
      <input type="text" name="company" tabIndex={-1} autoComplete="off" className={`${p}__trap`} aria-hidden="true" />
      <p id={`${id}-status`} className={`${p}__status`} aria-live="polite" data-state={state.kind}>
        {state.kind === 'sent' ? done : state.kind === 'error' ? state.message : ''}
      </p>
    </form>
  );
}
```

The section styles `.<prefix>__form`, `__label`, `__field`, `__input`, `__submit`, `__status` and
hides `__trap` (see the footer's stylesheet in `footer.md`).

## Rules

- **Say where it goes.** `onSubscribe` (the host's function) or `action` (a URL). With neither, the
  form says "This form isn't connected yet" instead of faking success. Hand-over notes name exactly
  what the host has to connect.
- **A real `<label>`**, visible or visually hidden; placeholders aren't labels.
- **`type="email"`, `autocomplete="email"`, `required`** so phones show the right keyboard and
  browsers can autofill.
- **Validate on submit, not on every keystroke**, and say what to fix in words.
- **Announce the result** in an `aria-live` region; move focus back to the input on an error.
- **A contact form** follows the same shape with more fields. If the brief has no backend at all,
  a `mailto:` link with a clear address is more honest than a form that goes nowhere.
- **Placeholder addresses use `.example`** (`hello@quillmere.example`), the domain reserved for
  documentation, so a demo can never email a real company.
