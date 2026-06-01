"use client";

import { useState, useEffect, useCallback } from "react";
import { 
  GitPullRequest, 
  Play, 
  Check, 
  X, 
  FileCode, 
  Code, 
  Sparkles, 
  Clock, 
  User, 
  GitBranch, 
  AlertTriangle,
  RefreshCw,
  CornerDownRight,
  ShieldCheck,
  Send
} from "lucide-react";

interface Suggestion {
  id: string;
  file_path: string;
  line_number: number;
  severity: string;
  violation_rule: string;
  description: string;
  target_code: string;
  suggested_code: string;
  status: string;
  feedback: string | null;
  created_at: string;
}

interface UnitTest {
  id: string;
  file_path: string;
  test_code: string;
  status: string;
  created_at: string;
}

interface PRDetail {
  id: string;
  repo_name: string;
  pr_number: number;
  branch_name: string;
  commit_sha: string;
  title: string;
  author: string;
  status: string;
  created_at: string;
  updated_at: string;
  suggestions: Suggestion[];
  generated_tests: UnitTest[];
}

export default function PRQueuePage() {
  const [prs, setPrs] = useState<PRDetail[]>([]);
  const [selectedPrId, setSelectedPrId] = useState<string | null>(null);
  const [selectedPrDetail, setSelectedPrDetail] = useState<PRDetail | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  
  // Sandbox Trigger Form State
  const [triggerRepo, setTriggerRepo] = useState("JinoPrinx/demo-app");
  const [triggerPrNumber, setTriggerPrNumber] = useState(1);
  const [isTriggering, setIsTriggering] = useState(false);
  
  // Applying changes state
  const [isApplying, setIsApplying] = useState(false);
  const [feedbackInput, setFeedbackInput] = useState<Record<string, string>>({});
  
  const [activeTab, setActiveTab] = useState<"violations" | "tests">("violations");

  // Fetch all PRs from the backend
  const fetchPRs = useCallback(async () => {
    setLoadingList(true);
    try {
      const res = await fetch("/api/prs?limit=50");
      if (res.ok) {
        const data = await res.json();
        setPrs(data.pull_requests || []);
      }
    } catch (err) {
      console.error("Error fetching PRs:", err);
    } finally {
      setLoadingList(false);
    }
  }, []);

  // Fetch details of a single PR
  const fetchPRDetail = useCallback(async (id: string) => {
    setLoadingDetail(true);
    try {
      const res = await fetch(`/api/prs/${id}`);
      if (res.ok) {
        const data = await res.json();
        setSelectedPrDetail(data);
        // Clear any previous feedback input states
        const initialFeedback: Record<string, string> = {};
        data.suggestions.forEach((sug: Suggestion) => {
          initialFeedback[sug.id] = sug.feedback || "";
        });
        setFeedbackInput(initialFeedback);
      }
    } catch (err) {
      console.error("Error fetching PR detail:", err);
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    fetchPRs();
  }, [fetchPRs]);

  useEffect(() => {
    if (selectedPrId) {
      fetchPRDetail(selectedPrId);
    } else {
      setSelectedPrDetail(null);
    }
  }, [selectedPrId, fetchPRDetail]);

  // Trigger Sandbox PR Audit
  const handleTriggerAudit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsTriggering(true);
    try {
      const res = await fetch("/api/sandbox/trigger", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          repo_name: triggerRepo,
          pr_number: Number(triggerPrNumber)
        })
      });
      if (res.ok) {
        // Wait 2.5 seconds for the background task to spin up and then refresh lists
        setTimeout(() => {
          fetchPRs();
          setIsTriggering(false);
        }, 2500);
      } else {
        setIsTriggering(false);
      }
    } catch (err) {
      console.error("Error triggering sandbox review:", err);
      setIsTriggering(false);
    }
  };

  // Act on a code review suggestion (Accept/Reject)
  const handleSuggestionAction = async (suggestionId: string, status: "approved" | "rejected") => {
    const feedback = feedbackInput[suggestionId] || "";
    try {
      const res = await fetch(`/api/suggestions/${suggestionId}/action`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status, feedback })
      });
      if (res.ok && selectedPrId) {
        // Refresh details
        fetchPRDetail(selectedPrId);
      }
    } catch (err) {
      console.error("Error updating suggestion status:", err);
    }
  };

  // Act on unit test suite approval
  const handleApproveTest = async (testId: string) => {
    try {
      const res = await fetch(`/api/tests/${testId}/approve`, {
        method: "POST"
      });
      if (res.ok && selectedPrId) {
        fetchPRDetail(selectedPrId);
      }
    } catch (err) {
      console.error("Error approving test suite:", err);
    }
  };

  // Apply approved suggestions and push commits
  const handleApplyFixes = async () => {
    if (!selectedPrId) return;
    setIsApplying(true);
    try {
      const res = await fetch(`/api/prs/${selectedPrId}/apply`, {
        method: "POST"
      });
      const data = await res.json();
      if (res.ok) {
        alert(`Successfully applied code fixes and tests! Commits pushed: ${data.commits_created}`);
        fetchPRs();
        fetchPRDetail(selectedPrId);
      } else {
        alert(`Failed to apply fixes: ${data.detail || data.reason || 'Unknown error'}`);
      }
    } catch (err) {
      console.error("Error applying approved fixes:", err);
      alert("Error applying fixes. Please ensure backend services are running.");
    } finally {
      setIsApplying(false);
    }
  };

  // Helper to count pending suggestions and approved fixes
  const getPRStats = (pr: PRDetail | null) => {
    if (!pr) return { approvedSugs: 0, totalSugs: 0, approvedTests: 0, totalTests: 0 };
    const approvedSugs = pr.suggestions.filter(s => s.status === "approved").length;
    const totalSugs = pr.suggestions.length;
    const approvedTests = pr.generated_tests.filter(t => t.status === "approved").length;
    const totalTests = pr.generated_tests.length;
    return { approvedSugs, totalSugs, approvedTests, totalTests };
  };

  const { approvedSugs, totalSugs, approvedTests, totalTests } = getPRStats(selectedPrDetail);
  const hasApprovals = approvedSugs > 0 || approvedTests > 0;

  return (
    <div>
      <div className="header-container">
        <div>
          <h1 className="header-title">Pull Request Audits</h1>
          <p className="header-subtitle">Review vector-derived style guide validations and approve automated code repairs</p>
        </div>
        <button 
          onClick={() => { fetchPRs(); if (selectedPrId) fetchPRDetail(selectedPrId); }}
          className="btn btn-secondary"
          style={{ display: "flex", gap: "8px", alignItems: "center" }}
        >
          <RefreshCw size={16} /> Refresh Queue
        </button>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "380px 1fr", gap: "28px", alignItems: "start" }}>
        
        {/* LEFT COLUMN: Sandbox & PR List */}
        <div style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
          
          {/* Sandbox Trigger Card */}
          <div className="card" style={{ marginBottom: "0px" }}>
            <div className="card-title" style={{ color: "hsl(var(--primary-bright))" }}>
              <Sparkles size={18} />
              <span>Recruiter Sandbox Demo</span>
            </div>
            <p style={{ fontSize: "13px", color: "hsl(var(--text-secondary))", marginBottom: "16px" }}>
              Simulate pulling down an active GitHub Pull Request, analyzing the code via multi-agent state graph, and searching semantic coding guidelines.
            </p>
            <form onSubmit={handleTriggerAudit} style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
              <div>
                <label style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", fontWeight: "600", textTransform: "uppercase", display: "block", marginBottom: "4px" }}>
                  Mock Repository
                </label>
                <input 
                  type="text" 
                  value={triggerRepo}
                  onChange={(e) => setTriggerRepo(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "8px 12px",
                    borderRadius: "8px",
                    backgroundColor: "hsl(var(--bg-app))",
                    border: "1px solid hsl(var(--border-color))",
                    color: "#fff",
                    fontSize: "13px",
                    outline: "none"
                  }}
                  required
                />
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 120px", gap: "12px" }}>
                <div>
                  <label style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", fontWeight: "600", textTransform: "uppercase", display: "block", marginBottom: "4px" }}>
                    PR Number
                  </label>
                  <input 
                    type="number" 
                    value={triggerPrNumber}
                    onChange={(e) => setTriggerPrNumber(Number(e.target.value))}
                    min="1"
                    style={{
                      width: "100%",
                      padding: "8px 12px",
                      borderRadius: "8px",
                      backgroundColor: "hsl(var(--bg-app))",
                      border: "1px solid hsl(var(--border-color))",
                      color: "#fff",
                      fontSize: "13px",
                      outline: "none"
                    }}
                    required
                  />
                </div>
                <div style={{ display: "flex", alignItems: "flex-end" }}>
                  <button 
                    type="submit" 
                    className="btn btn-primary"
                    disabled={isTriggering}
                    style={{ width: "100%", height: "37px", display: "flex", gap: "6px", fontSize: "12px" }}
                  >
                    <Play size={12} /> {isTriggering ? "Running..." : "Audit PR"}
                  </button>
                </div>
              </div>
            </form>
          </div>

          {/* Pull Request Queue */}
          <div className="card" style={{ flexGrow: 1 }}>
            <div className="card-title">
              <GitPullRequest size={18} />
              <span>Review Queue</span>
              {prs.length > 0 && (
                <span style={{ fontSize: "11px", padding: "2px 8px", backgroundColor: "hsl(var(--primary) / 20%)", borderRadius: "99px", marginLeft: "auto", color: "hsl(var(--primary))" }}>
                  {prs.length} Total
                </span>
              )}
            </div>

            {loadingList ? (
              <div style={{ padding: "40px 0", textAlign: "center", color: "hsl(var(--text-secondary))", fontSize: "14px" }}>
                <RefreshCw size={24} className="animate-spin" style={{ animation: "spin 2s linear infinite", margin: "0 auto 12px auto" }} />
                <span>Loading active pull requests...</span>
              </div>
            ) : prs.length === 0 ? (
              <div style={{ padding: "40px 16px", textAlign: "center", color: "hsl(var(--text-muted))", fontSize: "13px", border: "1px dashed hsl(var(--border-color))", borderRadius: "8px" }}>
                No reviews recorded yet. Use the simulator sandbox above to trigger a mock PR analysis.
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "10px", maxHeight: "500px", overflowY: "auto", paddingRight: "4px" }}>
                {prs.map((pr) => {
                  const isSelected = pr.id === selectedPrId;
                  return (
                    <div 
                      key={pr.id}
                      onClick={() => setSelectedPrId(pr.id)}
                      style={{
                        padding: "16px",
                        borderRadius: "12px",
                        backgroundColor: isSelected ? "hsl(var(--bg-hover))" : "hsl(var(--bg-card) / 40%)",
                        border: `1px solid ${isSelected ? "hsl(var(--primary) / 50%)" : "hsl(var(--border-color))"}`,
                        cursor: "pointer",
                        transition: "all 0.2s ease",
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "8px" }}>
                        <span className={`status-pill status-${pr.status}`}>
                          {pr.status}
                        </span>
                        <span style={{ fontSize: "11px", color: "hsl(var(--text-muted))", display: "flex", alignItems: "center", gap: "4px" }}>
                          <Clock size={11} />
                          {new Date(pr.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                        </span>
                      </div>
                      <h4 style={{ fontSize: "14px", fontWeight: "600", color: "#fff", marginBottom: "8px", lineBreak: "anywhere" }}>
                        #{pr.pr_number}: {pr.title}
                      </h4>
                      <div style={{ display: "flex", flexDirection: "column", gap: "4px", fontSize: "12px", color: "hsl(var(--text-secondary))" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                          <User size={12} style={{ color: "hsl(var(--primary))" }} />
                          <span>{pr.author}</span>
                        </div>
                        <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                          <GitBranch size={12} style={{ color: "hsl(var(--primary-bright))" }} />
                          <span style={{ fontFamily: "monospace", color: "hsl(var(--text-muted))" }}>{pr.branch_name}</span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* RIGHT COLUMN: Selected PR Details */}
        <div style={{ flexGrow: 1 }}>
          {!selectedPrId ? (
            <div className="card" style={{ padding: "100px 40px", textAlign: "center", color: "hsl(var(--text-muted))", border: "1px dashed hsl(var(--border-color))", display: "flex", flexDirection: "column", gap: "16px", alignItems: "center" }}>
              <GitPullRequest size={48} style={{ color: "hsl(var(--primary) / 40%)" }} />
              <div>
                <h3 style={{ color: "#fff", fontWeight: "600", fontSize: "18px", marginBottom: "8px" }}>No Pull Request Selected</h3>
                <p style={{ fontSize: "14px", maxWidth: "420px" }}>
                  Select an audit record from the left sidebar or trigger a new audit using the recruiter sandbox form.
                </p>
              </div>
            </div>
          ) : loadingDetail || !selectedPrDetail ? (
            <div className="card" style={{ padding: "100px 40px", textAlign: "center", color: "hsl(var(--text-secondary))" }}>
              <RefreshCw size={32} className="animate-spin" style={{ animation: "spin 2s linear infinite", margin: "0 auto 16px auto" }} />
              <span>Fetching audit records & analysis graph state...</span>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
              
              {/* Detailed Header Card */}
              <div className="card" style={{ marginBottom: "0" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "16px" }}>
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: "12px", marginBottom: "6px" }}>
                      <h2 style={{ fontSize: "20px", fontWeight: "700", color: "#fff" }}>
                        #{selectedPrDetail.pr_number}: {selectedPrDetail.title}
                      </h2>
                      <span className={`status-pill status-${selectedPrDetail.status}`}>
                        {selectedPrDetail.status}
                      </span>
                    </div>
                    <p style={{ fontSize: "13px", color: "hsl(var(--text-secondary))", display: "flex", alignItems: "center", gap: "16px" }}>
                      <span>Repo: <strong>{selectedPrDetail.repo_name}</strong></span>
                      <span>Branch: <strong style={{ fontFamily: "monospace" }}>{selectedPrDetail.branch_name}</strong></span>
                      <span>Author: <strong>{selectedPrDetail.author}</strong></span>
                    </p>
                  </div>
                  <button 
                    onClick={handleApplyFixes}
                    disabled={isApplying || !hasApprovals || selectedPrDetail.status === "merged"}
                    className="btn btn-primary"
                    style={{
                      display: "flex", 
                      gap: "8px", 
                      alignItems: "center",
                      opacity: (!hasApprovals || selectedPrDetail.status === "merged") ? 0.5 : 1,
                      cursor: (!hasApprovals || selectedPrDetail.status === "merged") ? "not-allowed" : "pointer"
                    }}
                  >
                    <ShieldCheck size={16} /> 
                    {isApplying ? "Committing..." : selectedPrDetail.status === "merged" ? "Changes Merged" : `Apply & Push Fixes (${approvedSugs + approvedTests} Approved)`}
                  </button>
                </div>
                
                {/* Visual indicator of review progress */}
                <div style={{ borderTop: "1px solid hsl(var(--border-color))", marginTop: "20px", paddingTop: "16px", display: "flex", gap: "24px", fontSize: "13px" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                    <span style={{ fontWeight: "600", color: "hsl(var(--warning))" }}>{selectedPrDetail.suggestions.length}</span>
                    <span style={{ color: "hsl(var(--text-secondary))" }}>Violations Found</span>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                    <span style={{ fontWeight: "600", color: "hsl(var(--success))" }}>{approvedSugs}</span>
                    <span style={{ color: "hsl(var(--text-secondary))" }}>Suggestions Approved</span>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                    <span style={{ fontWeight: "600", color: "hsl(var(--destructive))" }}>
                      {selectedPrDetail.suggestions.filter(s => s.status === "rejected").length}
                    </span>
                    <span style={{ color: "hsl(var(--text-secondary))" }}>Rejected</span>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                    <span style={{ fontWeight: "600", color: "hsl(var(--info))" }}>{selectedPrDetail.generated_tests.length}</span>
                    <span style={{ color: "hsl(var(--text-secondary))" }}>Tests Generated</span>
                  </div>
                </div>
              </div>

              {/* Tabs for switching views */}
              <div style={{ display: "flex", borderBottom: "1px solid hsl(var(--border-color))", gap: "8px" }}>
                <button 
                  onClick={() => setActiveTab("violations")}
                  style={{
                    padding: "12px 20px",
                    background: "none",
                    border: "none",
                    borderBottom: activeTab === "violations" ? "2px solid hsl(var(--primary))" : "2px solid transparent",
                    color: activeTab === "violations" ? "#fff" : "hsl(var(--text-secondary))",
                    fontWeight: "600",
                    fontSize: "14px",
                    cursor: "pointer",
                    display: "flex",
                    alignItems: "center",
                    gap: "8px",
                    transition: "all 0.2s ease"
                  }}
                >
                  <AlertTriangle size={16} style={{ color: "hsl(var(--warning))" }} />
                  Style Violations & Fixes ({selectedPrDetail.suggestions.length})
                </button>
                <button 
                  onClick={() => setActiveTab("tests")}
                  style={{
                    padding: "12px 20px",
                    background: "none",
                    border: "none",
                    borderBottom: activeTab === "tests" ? "2px solid hsl(var(--primary))" : "2px solid transparent",
                    color: activeTab === "tests" ? "#fff" : "hsl(var(--text-secondary))",
                    fontWeight: "600",
                    fontSize: "14px",
                    cursor: "pointer",
                    display: "flex",
                    alignItems: "center",
                    gap: "8px",
                    transition: "all 0.2s ease"
                  }}
                >
                  <FileCode size={16} style={{ color: "hsl(var(--info))" }} />
                  Automated Tests ({selectedPrDetail.generated_tests.length})
                </button>
              </div>

              {/* TAB CONTENT: VIOLATIONS */}
              {activeTab === "violations" && (
                <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                  {selectedPrDetail.suggestions.length === 0 ? (
                    <div className="card" style={{ padding: "60px 20px", textAlign: "center", color: "hsl(var(--text-secondary))", border: "1px dashed hsl(var(--border-color))" }}>
                      <Check size={36} style={{ color: "hsl(var(--success))", margin: "0 auto 12px auto" }} />
                      <h4 style={{ color: "#fff", fontWeight: "600", marginBottom: "4px" }}>Perfect Code Alignment!</h4>
                      <p style={{ fontSize: "13px" }}>No style guide or security violations were detected in this PR.</p>
                    </div>
                  ) : (
                    selectedPrDetail.suggestions.map((sug) => (
                      <div key={sug.id} className="card" style={{ marginBottom: "0px", display: "flex", flexDirection: "column", gap: "16px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "10px" }}>
                          <div>
                            <span 
                              style={{ 
                                padding: "3px 8px", 
                                borderRadius: "4px", 
                                fontSize: "11px", 
                                fontFamily: "monospace", 
                                backgroundColor: "hsl(var(--bg-hover))", 
                                border: "1px solid hsl(var(--border-color))",
                                color: "hsl(var(--primary-bright))",
                                fontWeight: "600"
                              }}
                            >
                              {sug.file_path}:{sug.line_number}
                            </span>
                            <span 
                              style={{ 
                                marginLeft: "12px", 
                                fontSize: "13px", 
                                fontWeight: "600", 
                                color: "hsl(var(--info))" 
                              }}
                            >
                              Rule: {sug.violation_rule}
                            </span>
                          </div>
                          
                          <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                            <span 
                              style={{ 
                                padding: "2px 8px", 
                                borderRadius: "99px", 
                                fontSize: "11px", 
                                textTransform: "uppercase", 
                                fontWeight: "700",
                                backgroundColor: sug.severity === "high" ? "hsl(var(--destructive) / 20%)" : sug.severity === "medium" ? "hsl(var(--warning) / 20%)" : "hsl(var(--info) / 20%)",
                                color: sug.severity === "high" ? "hsl(var(--destructive))" : sug.severity === "medium" ? "hsl(var(--warning))" : "hsl(var(--info))"
                              }}
                            >
                              {sug.severity} Severity
                            </span>
                            
                            <span 
                              className={`status-pill status-${sug.status}`}
                              style={{ border: "1px solid" }}
                            >
                              {sug.status}
                            </span>
                          </div>
                        </div>

                        {/* Violation Description */}
                        <div style={{ padding: "12px 16px", borderRadius: "8px", backgroundColor: "hsl(var(--bg-app))", borderLeft: "4px solid hsl(var(--primary))" }}>
                          <p style={{ fontSize: "13px", color: "hsl(var(--text-main))", lineHeight: "1.5" }}>
                            {sug.description}
                          </p>
                        </div>

                        {/* Code Diff Block */}
                        <div>
                          <div className="diff-column-title">Proposed Refactoring</div>
                          <div className="diff-container">
                            <div>
                              <div style={{ fontSize: "11px", color: "hsl(var(--text-muted))", marginBottom: "4px" }}>Original Block</div>
                              <pre className="code-block diff-line-removed" style={{ whiteSpace: "pre-wrap" }}>
                                {sug.target_code}
                              </pre>
                            </div>
                            <div>
                              <div style={{ fontSize: "11px", color: "hsl(var(--text-muted))", marginBottom: "4px" }}>Suggested Fix</div>
                              <pre className="code-block diff-line-added" style={{ whiteSpace: "pre-wrap" }}>
                                {sug.suggested_code}
                              </pre>
                            </div>
                          </div>
                        </div>

                        {/* Human In The Loop Controls */}
                        {selectedPrDetail.status !== "merged" && (
                          <div style={{ borderTop: "1px solid hsl(var(--border-color))", paddingTop: "16px", display: "flex", flexDirection: "column", gap: "12px" }}>
                            <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
                              <input 
                                type="text"
                                placeholder="Provide optional context or reviewer feedback..."
                                value={feedbackInput[sug.id] || ""}
                                onChange={(e) => setFeedbackInput(prev => ({ ...prev, [sug.id]: e.target.value }))}
                                style={{
                                  flexGrow: 1,
                                  padding: "8px 12px",
                                  borderRadius: "8px",
                                  backgroundColor: "hsl(var(--bg-app))",
                                  border: "1px solid hsl(var(--border-color))",
                                  color: "#fff",
                                  fontSize: "13px",
                                  outline: "none"
                                }}
                              />
                              <button 
                                onClick={() => handleSuggestionAction(sug.id, "approved")}
                                className="btn btn-success"
                                style={{ padding: "8px 16px", display: "flex", gap: "6px", fontSize: "13px" }}
                              >
                                <Check size={14} /> Approve
                              </button>
                              <button 
                                onClick={() => handleSuggestionAction(sug.id, "rejected")}
                                className="btn btn-danger"
                                style={{ padding: "8px 16px", display: "flex", gap: "6px", fontSize: "13px" }}
                              >
                                <X size={14} /> Reject
                              </button>
                            </div>
                            
                            {sug.feedback && (
                              <div style={{ display: "flex", gap: "6px", fontSize: "12px", color: "hsl(var(--text-secondary))", paddingLeft: "4px" }}>
                                <CornerDownRight size={12} style={{ color: "hsl(var(--text-muted))" }} />
                                <span>Saved feedback: <em>"{sug.feedback}"</em></span>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* TAB CONTENT: TESTS */}
              {activeTab === "tests" && (
                <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                  {selectedPrDetail.generated_tests.length === 0 ? (
                    <div className="card" style={{ padding: "60px 20px", textAlign: "center", color: "hsl(var(--text-secondary))", border: "1px dashed hsl(var(--border-color))" }}>
                      <Code size={36} style={{ color: "hsl(var(--text-muted))", margin: "0 auto 12px auto" }} />
                      <h4 style={{ color: "#fff", fontWeight: "600", marginBottom: "4px" }}>No Tests Generated</h4>
                      <p style={{ fontSize: "13px" }}>This review doesn't have any automated tests written yet.</p>
                    </div>
                  ) : (
                    selectedPrDetail.generated_tests.map((test) => (
                      <div key={test.id} className="card" style={{ marginBottom: "0px", display: "flex", flexDirection: "column", gap: "16px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                          <div>
                            <span 
                              style={{ 
                                padding: "3px 8px", 
                                borderRadius: "4px", 
                                fontSize: "11px", 
                                fontFamily: "monospace", 
                                backgroundColor: "hsl(var(--bg-hover))", 
                                border: "1px solid hsl(var(--border-color))",
                                color: "hsl(var(--success))",
                                fontWeight: "600"
                              }}
                            >
                              [NEW] {test.file_path}
                            </span>
                          </div>
                          
                          <div style={{ display: "flex", gap: "12px", alignItems: "center" }}>
                            <span className={`status-pill status-${test.status}`}>
                              {test.status}
                            </span>
                            
                            {selectedPrDetail.status !== "merged" && test.status !== "approved" && (
                              <button 
                                onClick={() => handleApproveTest(test.id)}
                                className="btn btn-success"
                                style={{ padding: "6px 12px", fontSize: "12px", display: "flex", gap: "6px" }}
                              >
                                <Check size={12} /> Approve Suite
                              </button>
                            )}
                          </div>
                        </div>

                        <div>
                          <div className="diff-column-title">Pytest Code Suite</div>
                          <pre className="code-block" style={{ maxHeight: "360px", overflowY: "auto", borderLeft: "4px solid hsl(var(--success))" }}>
                            <code>{test.test_code}</code>
                          </pre>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

            </div>
          )}
        </div>

      </div>
    </div>
  );
}
