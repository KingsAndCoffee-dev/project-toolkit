# The app shell

The frame every screen sits in: a sidebar with the app's sections, a top bar with the screen's title
and tools, and the content. It has three jobs: show where you are, get out of the way, and collapse
gracefully as the screen narrows: a full sidebar on a desktop, an icon rail on a laptop or tablet,
a bottom bar on a phone. All three from container queries on the app's root.

```tsx
// src/ui/AppShell.tsx
import type { ReactNode } from 'react';
import './app-shell.css';

export interface NavItem {
  label: string;
  href: string;
  icon: ReactNode;
  current?: boolean;
}

export interface AppShellProps {
  product: string;
  nav: NavItem[];
  title: string;
  tools?: ReactNode;
  user: { name: string };
  children: ReactNode;
  theme?: 'dark' | 'light';
}

const initials = (name: string) =>
  name
    .split(/\s+/)
    .map((w) => w[0])
    .slice(0, 2)
    .join('')
    .toUpperCase();

export function AppShell({ product, nav, title, tools, user, children, theme = 'dark' }: AppShellProps) {
  return (
    // The outer .ux is the container the shell's queries measure. The shell can't be its own
    // container: a container query never applies to the element it measures, only to its children.
    <div className="ux" data-theme={theme}>
      <div className="ux-shell">
        <a className="ux-shell__skip" href="#ux-main">
          Skip to content
        </a>
        {/* The aside runs the page's full height; its inner rail is what sticks. */}
        <aside className="ux-shell__side">
          <div className="ux-shell__rail">
            <p className="ux-shell__brand">
              <span className="ux-shell__mark" aria-hidden="true" />
              <span className="ux-shell__product">{product}</span>
            </p>
            <nav aria-label={product}>
              <ul className="ux-shell__nav">
                {nav.map((item) => (
                  <li key={item.href}>
                    <a className="ux-shell__link" href={item.href} aria-current={item.current ? 'page' : undefined} title={item.label}>
                      <span className="ux-shell__icon" aria-hidden="true">
                        {item.icon}
                      </span>
                      <span className="ux-shell__text">{item.label}</span>
                    </a>
                  </li>
                ))}
              </ul>
            </nav>
          </div>
        </aside>
        <div className="ux-shell__body">
          <header className="ux-shell__top">
            <h1 className="ux-shell__title">{title}</h1>
            <div className="ux-shell__tools">{tools}</div>
            <span className="ux-shell__user" title={user.name} aria-label={`Signed in as ${user.name}`}>
              {initials(user.name)}
            </span>
          </header>
          <main id="ux-main" className="ux-shell__main" tabIndex={-1}>
            {children}
          </main>
        </div>
      </div>
    </div>
  );
}
```

```css
/* src/ui/app-shell.css */
.ux-shell {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  min-height: 100svh;
}

.ux-shell__skip {
  position: absolute;
  left: 12px;
  top: -48px;
  z-index: 10;
  padding: 8px 12px;
  border-radius: var(--ux-radius);
  background: var(--ux-accent);
  color: var(--ux-on-accent);
}

.ux-shell__skip:focus {
  top: 12px;
}

.ux-shell__side {
  border-right: 1px solid var(--ux-line);
  background: var(--ux-surface);
}

.ux-shell__rail {
  position: sticky;
  top: 0;
  max-height: 100svh;
  overflow-y: auto;
  padding: 16px 12px;
}

.ux-shell__brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 8px 18px;
  font: 600 14px/1 var(--ux-font-display);
  letter-spacing: -0.01em;
}

.ux-shell__mark {
  width: 22px;
  height: 22px;
  border-radius: 7px;
  background: var(--ux-accent);
}

.ux-shell__nav {
  display: grid;
  gap: 2px;
}

.ux-shell__link {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 36px;
  padding: 0 10px;
  border-radius: 8px;
  color: var(--ux-ink-2);
  text-decoration: none;
  transition: background 100ms var(--ux-ease-state), color 100ms var(--ux-ease-state);
}

.ux-shell__link:hover {
  background: var(--ux-surface-2);
  color: var(--ux-ink);
}

.ux-shell__link[aria-current='page'] {
  background: var(--ux-raise);
  color: var(--ux-ink);
}

.ux-shell__icon {
  display: inline-flex;
  width: 18px;
  height: 18px;
}

.ux-shell__icon svg {
  width: 18px;
  height: 18px;
  stroke: currentColor;
  fill: none;
  stroke-width: 1.6;
}

.ux-shell__body {
  min-width: 0;
}

.ux-shell__top {
  position: sticky;
  top: 0;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 16px;
  min-height: 60px;
  padding: 0 24px;
  border-bottom: 1px solid var(--ux-line);
  background: color-mix(in srgb, var(--ux-bg) 88%, transparent);
  backdrop-filter: blur(12px);
}

.ux-shell__title {
  font: 600 16px/1.2 var(--ux-font-display);
  letter-spacing: -0.015em;
}

.ux-shell__tools {
  display: flex;
  gap: 8px;
  margin-left: auto;
}

.ux-shell__user {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 999px;
  background: var(--ux-raise);
  font: 600 11px/1 var(--ux-font);
  color: var(--ux-ink-2);
}

.ux-shell__main {
  padding: 24px;
  outline: none;
}

/* Laptops and tablets: an icon rail. */
@container (max-width: 1100px) {
  .ux-shell {
    grid-template-columns: 64px minmax(0, 1fr);
  }

  .ux-shell__product,
  .ux-shell__text {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }

  .ux-shell__brand,
  .ux-shell__link {
    justify-content: center;
    padding: 0;
  }

  .ux-shell__brand {
    min-height: 44px;
  }

  .ux-shell__link {
    min-height: 44px;
  }
}

/* Phones: the navigation moves to a bar along the bottom. */
@container (max-width: 700px) {
  .ux-shell {
    grid-template-columns: minmax(0, 1fr);
  }

  .ux-shell__side {
    position: fixed;
    inset: auto 0 0 0;
    z-index: 5;
    border-right: 0;
    border-top: 1px solid var(--ux-line);
  }

  .ux-shell__rail {
    position: static;
    max-height: none;
    padding: 6px 8px calc(6px + env(safe-area-inset-bottom));
  }

  .ux-shell__brand {
    display: none;
  }

  /* Equal columns, so every link is a wide tap target, not an icon-sized one. */
  .ux-shell__nav {
    grid-auto-flow: column;
    grid-auto-columns: minmax(0, 1fr);
  }

  .ux-shell__main {
    padding: 16px 16px 88px;
  }

  .ux-shell__top {
    padding: 0 16px;
  }
}
```

## Rules

- **`aria-current="page"`** marks where you are; the visual "active" state reads it, so they never disagree.
- **A skip link** to the main content, for keyboard users who'd otherwise tab through the whole sidebar.
- **Icons are labelled by their text,** which stays in the DOM (visually hidden) when the sidebar
  collapses to a rail; the `title` shows it on hover.
- **Tap targets at least 44px** in the rail and the bottom bar.
- **The shell is the scroll container's frame, not the scroll container:** the page scrolls; the
  sidebar's rail and the top bar stick. The sidebar itself runs the full height, so its background
  and border never stop short of a long page.
- **The container is the outer `.ux`, not the shell.** A container query measures an ancestor, never
  the element it styles, so a grid that is its own container never changes its columns.
