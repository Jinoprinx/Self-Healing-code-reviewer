"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { GitPullRequest, ShieldAlert, BarChart3, Terminal } from "lucide-react";

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <div className="sidebar">
      <div className="logo-container">
        <Terminal size={24} style={{ color: "hsl(250 85% 65%)" }} />
        <span className="logo-text">Self-Healing Reviewer</span>
      </div>
      <nav style={{ marginTop: "8px" }}>
        <ul className="nav-list">
          <li>
            <Link href="/" className={`nav-link ${pathname === "/" ? "active" : ""}`}>
              <GitPullRequest size={18} />
              <span>Pull Requests</span>
            </Link>
          </li>
          <li>
            <Link href="/rules" className={`nav-link ${pathname === "/rules" ? "active" : ""}`}>
              <ShieldAlert size={18} />
              <span>Rules Vector DB</span>
            </Link>
          </li>
          <li>
            <Link href="/analytics" className={`nav-link ${pathname === "/analytics" ? "active" : ""}`}>
              <BarChart3 size={18} />
              <span>Analytics KPIs</span>
            </Link>
          </li>
        </ul>
      </nav>
      <div style={{ marginTop: "auto", fontSize: "11px", color: "hsl(var(--text-muted))", display: "flex", flexDirection: "column", gap: "4px", borderTop: "1px solid hsl(var(--border-color))", paddingTop: "16px" }}>
        <div>Environment: <span style={{ color: "hsl(var(--warning))" }}>Demo Mode</span></div>
        <div>API Port: 8001</div>
        <div>Service: Next.js :3002</div>
      </div>
    </div>
  );
}
