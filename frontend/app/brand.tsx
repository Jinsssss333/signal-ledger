import Link from "next/link";

export function Brand() {
  return <Link className="brand" href="/" aria-label="Signal Ledger home">
    <span aria-hidden="true">sl.</span>signal ledger.
  </Link>;
}
