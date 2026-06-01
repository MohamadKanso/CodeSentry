import { useMemo, useState } from 'react'
import {
  Activity,
  ArrowRight,
  BadgeCheck,
  BrainCircuit,
  CheckCircle2,
  Code2,
  FileSearch,
  GitBranch,
  Lock,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  TerminalSquare,
  Wand2,
  Zap,
} from 'lucide-react'

const asset = (name) => `${import.meta.env.BASE_URL}assets/${name}`

const demoSamples = [
  {
    id: 'security',
    name: 'Security review',
    file: 'auth_service.py',
    score: 71,
    label: 'High risk',
    code: `def reset_password(user, token, new_password):
    if user.reset_token == token:
        user.password = new_password
        db.save(user)
        return {"ok": True}`,
    findings: [
      {
        type: 'SECURITY',
        title: 'Token comparison is not timing-safe',
        detail: 'The reset token is compared directly, which can leak signal in sensitive flows.',
        line: 2,
      },
      {
        type: 'BUG',
        title: 'No expiry check before changing the password',
        detail: 'A stale reset token can still update the account.',
        line: 2,
      },
    ],
    fix: `def reset_password(user, token, new_password):
    if not user.reset_token_expires_at or user.reset_token_expires_at < now():
        return {"ok": False}
    if secrets.compare_digest(user.reset_token, token):
        user.password = hash_password(new_password)
        db.save(user)
        return {"ok": True}`,
  },
  {
    id: 'logic',
    name: 'Logic review',
    file: 'billing.py',
    score: 82,
    label: 'Needs attention',
    code: `def calculate_total(items, discount):
    total = 0
    for item in items:
        total += item.price
    if discount:
        total = total - discount
    return total`,
    findings: [
      {
        type: 'BUG',
        title: 'Discount can make the order total negative',
        detail: 'The function trusts discount input without bounds.',
        line: 5,
      },
      {
        type: 'SUGGESTION',
        title: 'Clarify money handling',
        detail: 'Use explicit rounding or Decimal for billing code.',
        line: 2,
      },
    ],
    fix: `def calculate_total(items, discount):
    total = sum(item.price for item in items)
    safe_discount = min(max(discount or 0, 0), total)
    return total - safe_discount`,
  },
  {
    id: 'performance',
    name: 'Performance review',
    file: 'search.py',
    score: 88,
    label: 'Optimization found',
    code: `def find_duplicates(records):
    duplicates = []
    for left in records:
        for right in records:
            if left.id == right.id and left is not right:
                duplicates.append(left.id)
    return duplicates`,
    findings: [
      {
        type: 'PERFORMANCE',
        title: 'Nested scan grows too slowly for large inputs',
        detail: 'The double loop can be replaced with a set-based pass.',
        line: 3,
      },
    ],
    fix: `def find_duplicates(records):
    seen = set()
    duplicates = set()
    for record in records:
        if record.id in seen:
            duplicates.add(record.id)
        seen.add(record.id)
    return sorted(duplicates)`,
  },
]

const processSteps = [
  ['Parse', 'Python files are read and checked with the AST parser before the LLM is called.'],
  ['Review', 'A local Ollama model receives line-numbered code and a focused review prompt.'],
  ['Cache', 'Stable files reuse cached reviews so repeat scans stay fast.'],
  ['Fix', 'Syntax heuristics run first, then the LLM proposes targeted patches.'],
  ['Validate', 'CodeSentry re-parses the result and keeps the loop honest.'],
  ['Ship', 'CLI, web UI, and GitHub Actions make the review habit repeatable.'],
]

const readmeCards = [
  ['What it is', 'CodeSentry is a local AI assistant that reviews Python code for bugs, security risks, performance issues, and clear improvements.'],
  ['Why local matters', 'Your code is reviewed on your machine with Ollama. That keeps private code, experiments, and client work out of hosted AI tools.'],
  ['How you use it', 'Run one command on a file, folder, staged Git changes, or a pull request workflow. CodeSentry returns a readable review and can help generate fixes.'],
  ['Who it helps', 'AI engineers, Python builders, and solo developers who want a fast second reviewer before they commit or ship.'],
]

function DemoPanel() {
  const [activeId, setActiveId] = useState('security')
  const [ran, setRan] = useState(false)
  const [fixed, setFixed] = useState(false)
  const active = useMemo(() => demoSamples.find((sample) => sample.id === activeId), [activeId])

  const resetDemo = (id) => {
    setActiveId(id)
    setRan(false)
    setFixed(false)
  }

  return (
    <section id="demo" className="section demo-section">
      <div className="section-kicker">Interactive Demo</div>
      <div className="section-heading">
        <h2>Try the CodeSentry review loop</h2>
        <p>
          Pick a file, run the local-style review, inspect the issues, then preview the fix.
          The public demo is static, but it mirrors the real CLI and web workflow.
        </p>
      </div>

      <div className="demo-shell">
        <aside className="demo-sidebar" aria-label="Demo samples">
          {demoSamples.map((sample) => (
            <button
              key={sample.id}
              className={sample.id === activeId ? 'sample active' : 'sample'}
              onClick={() => resetDemo(sample.id)}
            >
              <FileSearch size={18} />
              <span>{sample.name}</span>
              <small>{sample.file}</small>
            </button>
          ))}
        </aside>

        <div className="code-workspace">
          <div className="workspace-topbar">
            <div>
              <span className="dot red" />
              <span className="dot amber" />
              <span className="dot green" />
            </div>
            <strong>{active.file}</strong>
            <span>{fixed ? 'Fixed preview' : 'Original code'}</span>
          </div>
          <pre className="code-block"><code>{fixed ? active.fix : active.code}</code></pre>
        </div>

        <aside className="review-output">
          <div className="score-ring">
            <span>{ran ? active.score : '--'}</span>
            <small>{ran ? active.label : 'Ready'}</small>
          </div>
          <div className="actions">
            <button className="primary-action" onClick={() => setRan(true)}>
              <Play size={17} /> Run Analysis
            </button>
            <button className="secondary-action" disabled={!ran} onClick={() => setFixed(true)}>
              <Wand2 size={17} /> Auto-Fix
            </button>
            <button className="icon-action" onClick={() => { setRan(false); setFixed(false) }} aria-label="Reset demo">
              <RotateCcw size={17} />
            </button>
          </div>

          <div className="finding-list">
            {(ran ? active.findings : []).map((finding) => (
              <div className={`finding ${finding.type.toLowerCase()}`} key={finding.title}>
                <div>
                  <strong>{finding.type}</strong>
                  <span>Line {finding.line}</span>
                </div>
                <h3>{finding.title}</h3>
                <p>{finding.detail}</p>
              </div>
            ))}
            {!ran && (
              <div className="empty-state">
                <ShieldCheck size={30} />
                <p>Run analysis to reveal CodeSentry’s review findings.</p>
              </div>
            )}
            {fixed && (
              <div className="fix-state">
                <CheckCircle2 size={18} />
                Fix preview generated and ready to apply in the real local app.
              </div>
            )}
          </div>
        </aside>
      </div>
    </section>
  )
}

function App() {
  return (
    <div className="site-shell">
      <header className="top-nav">
        <a className="brand" href="#home" aria-label="CodeSentry home">
          <ShieldCheck size={25} />
          <span>CodeSentry</span>
        </a>
        <nav aria-label="Primary navigation">
          <a href="#demo">Demo</a>
          <a href="#why">Why I Created This</a>
          <a href="#process">Process</a>
          <a href="#readme">README</a>
        </nav>
      </header>

      <main>
        <section id="home" className="hero-section">
          <div className="hero-copy">
            <h1>CodeSentry</h1>
            <p>
              An AI code review and auto fix tool. It automatically detects and corrects Python syntax errors,
              logic bugs and security risks using local LLMs via Ollama.
            </p>
            <div className="hero-actions">
              <a className="primary-action" href="#demo">
                Open Demo <ArrowRight size={18} />
              </a>
              <a className="secondary-action" href="#why">
                See Why <Sparkles size={18} />
              </a>
            </div>
            <div className="hero-metrics" aria-label="Product highlights">
              <span><Lock size={16} /> Local-first</span>
              <span><Zap size={16} /> Cached reviews</span>
              <span><GitBranch size={16} /> Git-ready</span>
            </div>
          </div>
          <div className="hero-visual">
            <img src={asset('codesentry-hero.png')} alt="CodeSentry local AI review cockpit with code findings and fix preview" />
          </div>
        </section>

        <DemoPanel />

        <section id="why" className="section split-section">
          <div>
            <div className="section-kicker">Why I Created This</div>
            <h2>AI engineering needs a reviewer that is fast, private, and close to the code.</h2>
            <p>
              Modern builders move quickly, but small Python mistakes can still turn into broken releases,
              weak security, or confusing pull requests. CodeSentry exists to make review feel immediate:
              parse first, ask a local model second, and keep the feedback understandable.
            </p>
            <div className="why-grid">
              <div><Lock /> Private code stays local</div>
              <div><Activity /> Bugs surface before commit</div>
              <div><BrainCircuit /> Local LLM context</div>
              <div><BadgeCheck /> Fixes are reviewable</div>
            </div>
          </div>
          <img src={asset('codesentry-why.png')} alt="Visual explanation of local-first AI code review solving bugs, security, privacy, and speed" />
        </section>

        <section id="process" className="section process-section">
          <div className="section-heading">
            <div className="section-kicker">Process Documentation</div>
            <h2>How CodeSentry was built</h2>
            <p>
              The build is a practical AI engineering pipeline: deterministic parsing, local model review,
              caching, hybrid auto-fix, and CI integration.
            </p>
          </div>
          <img className="process-visual" src={asset('codesentry-process.png')} alt="CodeSentry build process diagram from AST parser through Ollama, cache, auto-fix, CI, and demo UI" />
          <div className="process-grid">
            {processSteps.map(([title, body], index) => (
              <div className="process-card" key={title}>
                <span>{index + 1}</span>
                <h3>{title}</h3>
                <p>{body}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="readme" className="section readme-section">
          <div className="readme-panel">
            <div className="section-kicker">README</div>
            <h2>Simple project guide</h2>
            <p>
              CodeSentry is a Python review companion. You give it code, it checks structure,
              asks a local AI model for review, summarizes the issues, and can generate a fix preview.
            </p>
            <div className="readme-grid">
              {readmeCards.map(([title, body]) => (
                <article key={title}>
                  <h3>{title}</h3>
                  <p>{body}</p>
                </article>
              ))}
            </div>
            <div className="command-strip">
              <TerminalSquare size={18} />
              <code>python -m src.main review ./src --recursive</code>
            </div>
          </div>
          <div className="readme-flow" aria-label="How it works">
            <div><Code2 /> Python code</div>
            <ArrowRight />
            <div><ShieldCheck /> CodeSentry review</div>
            <ArrowRight />
            <div><Wand2 /> Fix preview</div>
          </div>
        </section>
      </main>
    </div>
  )
}

export default App
