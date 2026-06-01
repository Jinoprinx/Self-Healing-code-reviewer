"use client";

import { useState, useEffect } from "react";
import { 
  ShieldAlert, 
  Plus, 
  Search, 
  Code, 
  BookOpen, 
  Check, 
  AlertCircle, 
  FolderOpen
} from "lucide-react";

interface Rule {
  rule_id: string;
  title: string;
  category: string;
  description: string;
  example_code: string;
}

export default function RulesPage() {
  const [rules, setRules] = useState<Rule[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  
  // Form State for creating a new rule
  const [ruleId, setRuleId] = useState("");
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("style");
  const [description, setDescription] = useState("");
  const [exampleCode, setExampleCode] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const fetchRules = async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/rules");
      if (res.ok) {
        const data = await res.json();
        setRules(data);
      }
    } catch (err) {
      console.error("Error fetching rules:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRules();
  }, []);

  const handleCreateRule = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setStatusMessage(null);
    try {
      const res = await fetch("/api/rules", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          rule_id: ruleId,
          title,
          category,
          description,
          example_code: exampleCode
        })
      });
      const data = await res.json();
      if (res.ok) {
        setStatusMessage({ type: "success", text: data.message || "Rule successfully indexed in Chroma Vector DB!" });
        // Clear form
        setRuleId("");
        setTitle("");
        setDescription("");
        setExampleCode("");
        // Re-fetch
        fetchRules();
      } else {
        setStatusMessage({ type: "error", text: data.detail || "Failed to index rule." });
      }
    } catch (err) {
      console.error("Error creating rule:", err);
      setStatusMessage({ type: "error", text: "Network error occurred." });
    } finally {
      setIsSubmitting(false);
    }
  };

  const filteredRules = rules.filter(r => 
    r.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    r.description.toLowerCase().includes(searchQuery.toLowerCase()) ||
    r.category.toLowerCase().includes(searchQuery.toLowerCase()) ||
    r.rule_id.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div>
      <div className="header-container">
        <div>
          <h1 className="header-title">Rules Vector Ledger</h1>
          <p className="header-subtitle">Inspect and manage semantic guidelines referenced by the Style Auditor node in Chroma DB</p>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 420px", gap: "28px", alignItems: "start" }}>
        
        {/* LEFT PANEL: Rules List */}
        <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
          
          {/* Search bar */}
          <div className="card" style={{ padding: "16px 20px", marginBottom: "0px", display: "flex", alignItems: "center", gap: "12px" }}>
            <Search size={18} style={{ color: "hsl(var(--text-muted))" }} />
            <input 
              type="text" 
              placeholder="Search style guidelines by slug, title, or category..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{
                flexGrow: 1,
                background: "none",
                border: "none",
                outline: "none",
                color: "#fff",
                fontSize: "14px"
              }}
            />
          </div>

          {loading ? (
            <div className="card" style={{ padding: "80px", textAlign: "center", color: "hsl(var(--text-secondary))" }}>
              <span>Loading Chroma vector rules...</span>
            </div>
          ) : filteredRules.length === 0 ? (
            <div className="card" style={{ padding: "80px", textAlign: "center", color: "hsl(var(--text-muted))" }}>
              <FolderOpen size={48} style={{ color: "hsl(var(--text-muted))", margin: "0 auto 16px auto" }} />
              <span>No style guidelines found matching your criteria.</span>
            </div>
          ) : (
            filteredRules.map((rule) => (
              <div key={rule.rule_id} className="card" style={{ marginBottom: "0px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                    <span 
                      style={{ 
                        fontFamily: "monospace", 
                        fontSize: "12px", 
                        padding: "3px 8px", 
                        backgroundColor: "hsl(var(--bg-app))", 
                        border: "1px solid hsl(var(--border-color))",
                        borderRadius: "6px",
                        color: "hsl(var(--primary-bright))",
                        fontWeight: "600"
                      }}
                    >
                      {rule.rule_id}
                    </span>
                    <h3 style={{ fontSize: "16px", fontWeight: "600", color: "#fff" }}>{rule.title}</h3>
                  </div>
                  <span className={`status-pill status-${rule.category === 'security' ? 'rejected' : rule.category === 'style' ? 'style' : 'pending'}`}>
                    {rule.category}
                  </span>
                </div>
                
                <p style={{ fontSize: "13px", color: "hsl(var(--text-secondary))", lineHeight: "1.5", marginBottom: "16px" }}>
                  {rule.description}
                </p>

                {rule.example_code && (
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "11px", color: "hsl(var(--text-secondary))", fontWeight: "600", textTransform: "uppercase", marginBottom: "6px" }}>
                      <Code size={12} /> Reference Pattern
                    </div>
                    <pre className="code-block" style={{ maxHeight: "200px", overflowY: "auto", fontSize: "12px" }}>
                      <code>{rule.example_code}</code>
                    </pre>
                  </div>
                )}
              </div>
            ))
          )}

        </div>

        {/* RIGHT PANEL: Add New Rule Form */}
        <div className="card">
          <div className="card-title" style={{ color: "hsl(var(--primary))" }}>
            <Plus size={18} />
            <span>Index New Guideline</span>
          </div>
          <p style={{ fontSize: "13px", color: "hsl(var(--text-secondary))", marginBottom: "20px" }}>
            Extend the database of programming requirements. The new rule will be embedded and semantically searched by the auditor during code reviews.
          </p>

          {statusMessage && (
            <div 
              style={{ 
                padding: "12px", 
                borderRadius: "8px", 
                fontSize: "13px", 
                marginBottom: "20px",
                display: "flex",
                gap: "8px",
                alignItems: "flex-start",
                backgroundColor: statusMessage.type === "success" ? "hsl(var(--success) / 10%)" : "hsl(var(--destructive) / 10%)",
                border: `1px solid ${statusMessage.type === "success" ? "hsl(var(--success) / 30%)" : "hsl(var(--destructive) / 30%)"}`,
                color: statusMessage.type === "success" ? "hsl(var(--success))" : "hsl(var(--destructive))"
              }}
            >
              {statusMessage.type === "success" ? <Check size={16} style={{ flexShrink: 0, marginTop: "2px" }} /> : <AlertCircle size={16} style={{ flexShrink: 0, marginTop: "2px" }} />}
              <span>{statusMessage.text}</span>
            </div>
          )}

          <form onSubmit={handleCreateRule} style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            <div>
              <label style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", fontWeight: "600", textTransform: "uppercase", display: "block", marginBottom: "4px" }}>
                Rule Slug (ID)
              </label>
              <input 
                type="text" 
                placeholder="e.g., pep8_max_line_length"
                value={ruleId}
                onChange={(e) => setRuleId(e.target.value)}
                style={{
                  width: "100%",
                  padding: "10px 12px",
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

            <div>
              <label style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", fontWeight: "600", textTransform: "uppercase", display: "block", marginBottom: "4px" }}>
                Title
              </label>
              <input 
                type="text" 
                placeholder="e.g., Enforce 79 Character Line Limits"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                style={{
                  width: "100%",
                  padding: "10px 12px",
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

            <div>
              <label style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", fontWeight: "600", textTransform: "uppercase", display: "block", marginBottom: "4px" }}>
                Category
              </label>
              <select 
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                style={{
                  width: "100%",
                  padding: "10px 12px",
                  borderRadius: "8px",
                  backgroundColor: "hsl(var(--bg-app))",
                  border: "1px solid hsl(var(--border-color))",
                  color: "#fff",
                  fontSize: "13px",
                  outline: "none"
                }}
              >
                <option value="style">Style Guideline</option>
                <option value="security">Security Vulnerability</option>
                <option value="performance">Performance & Scalability</option>
                <option value="async">Concurrency / Async IO</option>
              </select>
            </div>

            <div>
              <label style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", fontWeight: "600", textTransform: "uppercase", display: "block", marginBottom: "4px" }}>
                Rule Description
              </label>
              <textarea 
                placeholder="Explain the technical requirement, why it is enforced, and what the auditor should look for..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={4}
                style={{
                  width: "100%",
                  padding: "10px 12px",
                  borderRadius: "8px",
                  backgroundColor: "hsl(var(--bg-app))",
                  border: "1px solid hsl(var(--border-color))",
                  color: "#fff",
                  fontSize: "13px",
                  outline: "none",
                  resize: "vertical"
                }}
                required
              />
            </div>

            <div>
              <label style={{ fontSize: "11px", color: "hsl(var(--text-secondary))", fontWeight: "600", textTransform: "uppercase", display: "block", marginBottom: "4px" }}>
                Code Example (Optional)
              </label>
              <textarea 
                placeholder="Show a bad code block vs. good code block to seed as a vector template..."
                value={exampleCode}
                onChange={(e) => setExampleCode(e.target.value)}
                rows={5}
                style={{
                  width: "100%",
                  padding: "10px 12px",
                  borderRadius: "8px",
                  backgroundColor: "hsl(var(--bg-app))",
                  border: "1px solid hsl(var(--border-color))",
                  color: "#fff",
                  fontSize: "13px",
                  fontFamily: "monospace",
                  outline: "none",
                  resize: "vertical"
                }}
              />
            </div>

            <button 
              type="submit" 
              className="btn btn-primary"
              disabled={isSubmitting}
              style={{ width: "100%", padding: "12px", display: "flex", gap: "8px", justifyContent: "center" }}
            >
              <BookOpen size={16} /> {isSubmitting ? "Indexing Rule..." : "Embed Guideline"}
            </button>
          </form>
        </div>

      </div>
    </div>
  );
}
