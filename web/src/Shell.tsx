import type { MouseEvent, ReactNode } from "react";
import type { Page } from "./url.ts";

const PAGES: { page: Page; name: string }[] = [
  { page: "cases", name: "Cases" },
  { page: "quality", name: "Quality" },
  { page: "method", name: "Method" },
];

/** A real link, so it can be copied or opened in a new tab, that navigates in place. */
export function PageLink(props: {
  page: Page;
  onGo: (page: Page) => void;
  current?: boolean;
  className?: string;
  children: ReactNode;
}) {
  function go(event: MouseEvent) {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) return;
    event.preventDefault();
    props.onGo(props.page);
  }
  return (
    <a
      href={props.page === "cases" ? "?" : `?page=${props.page}`}
      onClick={go}
      className={props.className}
      aria-current={props.current ? "page" : undefined}
    >
      {props.children}
    </a>
  );
}

export function Header({ page, onGo }: { page: Page; onGo: (page: Page) => void }) {
  return (
    <header>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <PageLink page="cases" onGo={onGo} className="logo">
        <img src="logo.svg" alt="" width="30" height="30" />
        Casefile
      </PageLink>
      <nav aria-label="Main">
        {PAGES.map((p) => (
          <PageLink key={p.page} page={p.page} onGo={onGo} current={p.page === page}>
            {p.name}
          </PageLink>
        ))}
      </nav>
    </header>
  );
}

export function Footer({ live, onGo }: { live: boolean | null; onGo: (page: Page) => void }) {
  return (
    <footer>
      <span>
        Casefile{live === false && " demo"} · synthetic data, amounts are illustrative
      </span>
      <span className="links">
        <PageLink page="method" onGo={onGo}>
          How it works
        </PageLink>
        <a href="https://github.com/Arnavparashar/FinCase">GitHub</a>
      </span>
    </footer>
  );
}

/** Empty, error and first-time states: what happened, and one way forward. */
export function Notice(props: {
  title: string;
  children: ReactNode;
  action?: ReactNode;
  detail?: string;
  alert?: boolean;
}) {
  return (
    <section className="card notice" role={props.alert ? "alert" : undefined}>
      <h1>{props.title}</h1>
      <p className="lead">{props.children}</p>
      {props.action && <div className="actions">{props.action}</div>}
      {props.detail && (
        <details>
          <summary>Technical detail</summary>
          <p className="mono">{props.detail}</p>
        </details>
      )}
    </section>
  );
}

export function Loading({ slow }: { slow?: boolean }) {
  return (
    <section className="card hero" aria-busy="true">
      <div>
        <p className="visually-hidden" role="status">
          Loading
        </p>
        <div className="bone tall" />
        <div className="bone" />
        <div className="bone short" />
        {slow && (
          <p className="muted">
            Still waiting. The server answers one request at a time, so an investigation in progress
            holds this up.
          </p>
        )}
      </div>
      <div className="bone chart-bone" />
    </section>
  );
}
