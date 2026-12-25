import "./experiment.css";
export default function Experiment({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <>
      <header>
        <nav className="shell top research-nav">
          <a className="brand" aria-label="AFTERBELL terminal" href="/">
            <svg viewBox="0 0 32 30" fill="currentColor" aria-hidden="true">
              <path d="M0 26 12 4h6L6 26zm10 0L20 8l3 5-7 13zm10 0 5-9 5 9z" />
            </svg>
            AFTERBELL
          </a>
          <span className="sim">Simulation</span>
          <a href="/ten">Ten shares</a>
          <a href="/shock">Live market</a>
          <a href="/replay">Replay</a>
          <a href="/lab">Break the Exchange</a>
          <span className="spacer" />
          <small>HBR · Python reference</small>
        </nav>
      </header>
      <main className="shell research">{children}</main>
    </>
  );
}
