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
          <b className="brand">AFTERBELL</b>
          <span className="sim">Simulation</span>
          <a href="/">Ten shares</a>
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
