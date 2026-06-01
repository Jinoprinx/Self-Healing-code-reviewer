"use client";

import { useState, useEffect } from "react";
import { 
  BarChart3, 
  GitPullRequest, 
  Sparkles, 
  Clock, 
  AlertTriangle, 
  CheckCircle2, 
  XCircle, 
  HelpCircle,
  TrendingUp,
  RefreshCw
} from "lucide-react";

interface AnalyticsData {
  total_prs_processed: number;
  pr_status_breakdown: Record<string, number>;
  total_suggestions_generated: number;
  suggestion_status_breakdown: Record<string, number>;
  acceptance_rate: number;
  severity_breakdown: Record<string, number>;
  time_saved_hours: number;
}

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchAnalytics = async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/analytics");
      if (res.ok) {
        const stats = await res.json();
        setData(stats);
      }
    } catch (err) {
      console.error("Error fetching analytics data:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAnalytics();
  }, []);

  if (loading) {
    return (
      <div style={{ display: "flex", justifyContent: "center", alignItems: "center", minHeight: "60vh" }}>
        <div style={{ textAlign: "center", color: "hsl(var(--text-secondary))" }}>
          <RefreshCw size={32} className="animate-spin" style={{ animation: "spin 2s linear infinite", margin: "0 auto 16px auto" }} />
          <span>Calculating review KPIs and developer metrics...</span>
        </div>
      </div>
    );
  }

  const stats = data || {
    total_prs_processed: 0,
    pr_status_breakdown: {},
    total_suggestions_generated: 0,
    suggestion_status_breakdown: {},
    acceptance_rate: 0,
    severity_breakdown: {},
    time_saved_hours: 0
  };

  // Extract variables with defaults
  const pendingPRs = stats.pr_status_breakdown["pending"] || 0;
  const mergedPRs = stats.pr_status_breakdown["merged"] || 0;
  const rejectedPRs = stats.pr_status_breakdown["rejected"] || 0;
  const totalPRs = stats.total_prs_processed;

  const approvedSugs = stats.suggestion_status_breakdown["approved"] || 0;
  const rejectedSugs = stats.suggestion_status_breakdown["rejected"] || 0;
  const pushedSugs = stats.suggestion_status_breakdown["pushed"] || 0;
  const pendingSugs = stats.suggestion_status_breakdown["pending"] || 0;
  const totalSugs = stats.total_suggestions_generated;

  const highSev = stats.severity_breakdown["high"] || 0;
  const medSev = stats.severity_breakdown["medium"] || 0;
  const lowSev = stats.severity_breakdown["low"] || 0;
  const totalSev = highSev + medSev + lowSev;

  // Convert acceptance rate to percentage
  const acceptancePercent = Math.round(stats.acceptance_rate * 100);

  return (
    <div>
      <div className="header-container">
        <div>
          <h1 className="header-title">System Analytics</h1>
          <p className="header-subtitle">Analyze AI review performance, agent suggestions acceptance rates, and developer time savings</p>
        </div>
        <button 
          onClick={fetchAnalytics}
          className="btn btn-secondary"
          style={{ display: "flex", gap: "8px", alignItems: "center" }}
        >
          <RefreshCw size={16} /> Refresh Metrics
        </button>
      </div>

      {/* KPI METRICS GRID */}
      <div className="metrics-grid">
        {/* Card 1: Total PRs */}
        <div className="card" style={{ marginBottom: "0", display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div>
            <div className="stat-label">PRs Audited</div>
            <div className="stat-value">{totalPRs}</div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", marginTop: "16px", fontSize: "12px", color: "hsl(var(--text-secondary))" }}>
            <GitPullRequest size={16} style={{ color: "hsl(var(--primary))" }} />
            <span>GitHub Webhook active</span>
          </div>
        </div>

        {/* Card 2: Acceptance Rate */}
        <div className="card" style={{ marginBottom: "0", display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div>
            <div className="stat-label">AI Acceptance Rate</div>
            <div className="stat-value">{acceptancePercent}%</div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", marginTop: "16px", fontSize: "12px", color: "hsl(var(--text-secondary))" }}>
            <Sparkles size={16} style={{ color: "hsl(var(--primary-bright))" }} />
            <span>Human-in-the-Loop approved</span>
          </div>
        </div>

        {/* Card 3: Violations Detected */}
        <div className="card" style={{ marginBottom: "0", display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div>
            <div className="stat-label">Violations Flagged</div>
            <div className="stat-value">{totalSugs}</div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", marginTop: "16px", fontSize: "12px", color: "hsl(var(--text-secondary))" }}>
            <AlertTriangle size={16} style={{ color: "hsl(var(--warning))" }} />
            <span>Vector semantic violations</span>
          </div>
        </div>

        {/* Card 4: Time Saved */}
        <div className="card" style={{ marginBottom: "0", display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div>
            <div className="stat-label">Dev Time Saved</div>
            <div className="stat-value">{stats.time_saved_hours}h</div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", marginTop: "16px", fontSize: "12px", color: "hsl(var(--text-secondary))" }}>
            <Clock size={16} style={{ color: "hsl(var(--success))" }} />
            <span>Based on 30m/audit review</span>
          </div>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "28px" }}>
        
        {/* ROW 2 - LEFT: Severity Distribution */}
        <div className="card" style={{ height: "100%", display: "flex", flexDirection: "column" }}>
          <div className="card-title">
            <AlertTriangle size={18} style={{ color: "hsl(var(--warning))" }} />
            <span>Severity Distribution</span>
          </div>
          <p style={{ fontSize: "13px", color: "hsl(var(--text-secondary))", marginBottom: "24px" }}>
            Classification of code review findings mapped across safety and style thresholds.
          </p>

          <div style={{ display: "flex", flexDirection: "column", gap: "20px", flexGrow: 1, justifyContent: "center" }}>
            {/* High Severity */}
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "13px", marginBottom: "8px" }}>
                <span style={{ fontWeight: "600", color: "hsl(var(--destructive))" }}>High Severity (Security/Bugs)</span>
                <span>{highSev} ({totalSev > 0 ? Math.round((highSev / totalSev) * 100) : 0}%)</span>
              </div>
              <div style={{ width: "100%", height: "8px", backgroundColor: "hsl(var(--bg-app))", borderRadius: "99px", overflow: "hidden" }}>
                <div 
                  style={{ 
                    width: `${totalSev > 0 ? (highSev / totalSev) * 100 : 0}%`, 
                    height: "100%", 
                    background: "linear-gradient(90deg, hsl(var(--destructive) / 70%), hsl(var(--destructive)))",
                    borderRadius: "99px"
                  }} 
                />
              </div>
            </div>

            {/* Medium Severity */}
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "13px", marginBottom: "8px" }}>
                <span style={{ fontWeight: "600", color: "hsl(var(--warning))" }}>Medium Severity (Performance/Async)</span>
                <span>{medSev} ({totalSev > 0 ? Math.round((medSev / totalSev) * 100) : 0}%)</span>
              </div>
              <div style={{ width: "100%", height: "8px", backgroundColor: "hsl(var(--bg-app))", borderRadius: "99px", overflow: "hidden" }}>
                <div 
                  style={{ 
                    width: `${totalSev > 0 ? (medSev / totalSev) * 100 : 0}%`, 
                    height: "100%", 
                    background: "linear-gradient(90deg, hsl(var(--warning) / 70%), hsl(var(--warning)))",
                    borderRadius: "99px"
                  }} 
                />
              </div>
            </div>

            {/* Low Severity */}
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "13px", marginBottom: "8px" }}>
                <span style={{ fontWeight: "600", color: "hsl(var(--info))" }}>Low Severity (Naming/PEP8 Style)</span>
                <span>{lowSev} ({totalSev > 0 ? Math.round((lowSev / totalSev) * 100) : 0}%)</span>
              </div>
              <div style={{ width: "100%", height: "8px", backgroundColor: "hsl(var(--bg-app))", borderRadius: "99px", overflow: "hidden" }}>
                <div 
                  style={{ 
                    width: `${totalSev > 0 ? (lowSev / totalSev) * 100 : 0}%`, 
                    height: "100%", 
                    background: "linear-gradient(90deg, hsl(var(--info) / 70%), hsl(var(--info)))",
                    borderRadius: "99px"
                  }} 
                />
              </div>
            </div>
          </div>
        </div>

        {/* ROW 2 - RIGHT: PR Status & Actions */}
        <div className="card" style={{ height: "100%", display: "flex", flexDirection: "column" }}>
          <div className="card-title">
            <TrendingUp size={18} style={{ color: "hsl(var(--primary-bright))" }} />
            <span>PR Review Log Execution</span>
          </div>
          <p style={{ fontSize: "13px", color: "hsl(var(--text-secondary))", marginBottom: "20px" }}>
            The current state distribution of pull request audit logs in the CRM system.
          </p>

          <div style={{ display: "flex", flexDirection: "column", gap: "16px", flexGrow: 1, justifyContent: "center" }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "16px" }}>
              <div style={{ textAlign: "center", padding: "16px", borderRadius: "12px", backgroundColor: "hsl(var(--bg-app))", border: "1px solid hsl(var(--border-color))" }}>
                <Clock size={20} style={{ color: "hsl(var(--warning))", margin: "0 auto 8px auto" }} />
                <div style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", textTransform: "uppercase" }}>Pending</div>
                <div style={{ fontSize: "20px", fontWeight: "700", color: "#fff", marginTop: "4px" }}>{pendingPRs}</div>
              </div>

              <div style={{ textAlign: "center", padding: "16px", borderRadius: "12px", backgroundColor: "hsl(var(--bg-app))", border: "1px solid hsl(var(--border-color))" }}>
                <CheckCircle2 size={20} style={{ color: "hsl(var(--success))", margin: "0 auto 8px auto" }} />
                <div style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", textTransform: "uppercase" }}>Merged</div>
                <div style={{ fontSize: "20px", fontWeight: "700", color: "#fff", marginTop: "4px" }}>{mergedPRs}</div>
              </div>

              <div style={{ textAlign: "center", padding: "16px", borderRadius: "12px", backgroundColor: "hsl(var(--bg-app))", border: "1px solid hsl(var(--border-color))" }}>
                <XCircle size={20} style={{ color: "hsl(var(--destructive))", margin: "0 auto 8px auto" }} />
                <div style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", textTransform: "uppercase" }}>Rejected</div>
                <div style={{ fontSize: "20px", fontWeight: "700", color: "#fff", marginTop: "4px" }}>{rejectedPRs}</div>
              </div>
            </div>

            {/* Suggestion ledger values breakdown */}
            <div style={{ borderTop: "1px solid hsl(var(--border-color))", paddingTop: "16px", marginTop: "4px" }}>
              <h4 style={{ fontSize: "12px", fontWeight: "600", textTransform: "uppercase", color: "hsl(var(--text-secondary))", marginBottom: "12px" }}>
                Review Suggestion Actions Ledger
              </h4>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px 24px", fontSize: "13px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid hsl(var(--border-color) / 40%)", paddingBottom: "6px" }}>
                  <span style={{ color: "hsl(var(--text-secondary))" }}>Approved & Pending Commits</span>
                  <span style={{ fontWeight: "600", color: "hsl(var(--success))" }}>{approvedSugs}</span>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid hsl(var(--border-color) / 40%)", paddingBottom: "6px" }}>
                  <span style={{ color: "hsl(var(--text-secondary))" }}>Pushed to GitHub</span>
                  <span style={{ fontWeight: "600", color: "hsl(var(--primary))" }}>{pushedSugs}</span>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between", paddingBottom: "6px" }}>
                  <span style={{ color: "hsl(var(--text-secondary))" }}>Rejected by Developer</span>
                  <span style={{ fontWeight: "600", color: "hsl(var(--destructive))" }}>{rejectedSugs}</span>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between", paddingBottom: "6px" }}>
                  <span style={{ color: "hsl(var(--text-secondary))" }}>Unresolved (Pending Review)</span>
                  <span style={{ fontWeight: "600", color: "hsl(var(--warning))" }}>{pendingSugs}</span>
                </div>
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}
