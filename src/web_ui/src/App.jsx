import { useState } from 'react'
import { Shield, Settings, MessageSquare, Loader2, Wand2, CheckCircle, AlertTriangle } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import rehypeHighlight from 'rehype-highlight'
import FileExplorer from './components/FileExplorer'
import 'highlight.js/styles/github-dark.css'

const ReviewContent = () => (
  <div className="glass-panel" style={{ height: '100%', padding: '2rem', display: 'flex', alignItems: 'center', justifyContent: 'center', flexDirection: 'column' }}>
    <Shield size={64} color="var(--accent-secondary)" style={{ marginBottom: '1.5rem', opacity: 0.5 }} />
    <h2>Select a file to review</h2>
    <p style={{ color: 'var(--text-secondary)', marginTop: '0.5rem', maxWidth: '400px', textAlign: 'center' }}>
      CodeSentry is ready. Select a file from the explorer to verify syntax, security, and performance.
    </p>
  </div>
)

function App() {
  const [selectedFile, setSelectedFile] = useState(null)
  const [reviewResult, setReviewResult] = useState(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [fixing, setFixing] = useState(false)
  const [fixResult, setFixResult] = useState(null)

  const handleFileSelect = (file) => {
    setSelectedFile(file)
    setReviewResult(null)
    setFixResult(null)
  }

  const runReview = async () => {
    if (!selectedFile) return
    setAnalyzing(true)
    setReviewResult(null)
    setFixResult(null)
    try {
      const response = await fetch('http://localhost:8000/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: selectedFile.path })
      })
      const data = await response.json()
      if (data.detail) throw new Error(data.detail)
      setReviewResult(data)
    } catch (e) {
      console.error("Analysis failed", e)
      setReviewResult({ error: e.message })
    } finally {
      setAnalyzing(false)
    }
  }

  const runAutoFix = async () => {
    if (!selectedFile || !reviewResult) return
    setFixing(true)
    try {
      const response = await fetch('http://localhost:8000/fix', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          path: selectedFile.path,
          review: reviewResult.review
        })
      })
      const data = await response.json()
      if (data.detail) throw new Error(data.detail)
      setFixResult(data)
    } catch (e) {
      setFixResult({ error: e.message })
    } finally {
      setFixing(false)
    }
  }

  const applyFix = async () => {
    if (!selectedFile || !fixResult) return

    try {
      const response = await fetch('http://localhost:8000/apply', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          path: selectedFile.path,
          content: fixResult.fixed_code
        })
      })
      const data = await response.json()
      if (data.detail) throw new Error(data.detail)

      // Success!
      setFixResult(null)
      // Re-run analysis immediately as requested
      runReview()

    } catch (e) {
      console.error("Apply failed", e)
      alert("Failed to apply fix: " + e.message)
    }
  }

  return (
    <div style={{ height: '100vh', display: 'flex', flexDirection: 'column' }}>
      {/* Header */}
      <header className="glass-panel" style={{
        height: 'var(--header-height)',
        margin: '1rem',
        marginBottom: '0.5rem',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0 1.5rem',
        zIndex: 10
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <Shield size={24} color="var(--accent-primary)" fill="var(--accent-primary)" fillOpacity={0.2} />
          <h1 style={{ fontSize: '1.25rem', fontWeight: 600 }}>CodeSentry</h1>
        </div>
        <div style={{ display: 'flex', gap: '1rem' }}>
          <button className="btn-ghost" title="Settings"><Settings size={20} /></button>
        </div>
      </header>

      {/* Main Content */}
      <main style={{
        flex: 1,
        display: 'flex',
        gap: '1rem',
        padding: '0 1rem 1rem 1rem',
        overflow: 'hidden'
      }}>
        <aside style={{ width: 'var(--sidebar-width)', flexShrink: 0 }}>
          <FileExplorer onSelectFile={handleFileSelect} />
        </aside>

        <section style={{ flex: 1, overflowY: 'auto' }}>
          {selectedFile ? (
            <div className="glass-panel" style={{ minHeight: '100%', padding: '2rem' }}>
              <div style={{ borderBottom: '1px solid var(--glass-border)', paddingBottom: '1.5rem', marginBottom: '2rem', display: 'flex', justifyContent: 'space-between', alignItems: 'start' }}>
                <div>
                  <h2 style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontSize: '1.75rem' }}>
                    <Shield size={28} color="var(--accent-success)" />
                    {selectedFile.name}
                  </h2>
                  <div style={{ color: 'var(--text-secondary)', marginTop: '0.5rem', fontFamily: 'monospace' }}>
                    {selectedFile.path}
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '1rem' }}>
                  {!analyzing && !reviewResult && (
                    <button className="btn-primary" onClick={runReview}>Run Analysis</button>
                  )}
                  {reviewResult && !analyzing && (
                    <button className="btn-ghost" onClick={runReview} style={{ border: '1px solid var(--glass-border)' }}>
                      Re-run
                    </button>
                  )}
                </div>
              </div>

              {analyzing && (
                <div style={{ textAlign: 'center', padding: '4rem' }}>
                  <Loader2 style={{ animation: 'spin 1s linear infinite', marginBottom: '1rem' }} size={48} color="var(--accent-primary)" />
                  <h3>Analyzing Codebase...</h3>
                  <p style={{ color: 'var(--text-secondary)' }}>Checking for bugs, security risks, and optimization opportunities.</p>
                  <style>{`@keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }`}</style>
                </div>
              )}

              {reviewResult && (
                <div style={{ animation: 'fadeIn 0.5s ease' }}>
                  {reviewResult.error ? (
                    <div style={{ padding: '1rem', background: 'rgba(248, 81, 73, 0.1)', border: '1px solid var(--accent-danger)', borderRadius: '8px', color: 'var(--accent-danger)' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem', fontWeight: 'bold' }}>
                        <AlertTriangle size={20} /> Analysis Failed
                      </div>
                      {reviewResult.error}
                    </div>
                  ) : (
                    <>
                      <div style={{ display: 'flex', gap: '1rem', marginBottom: '2rem' }}>
                        <div style={{ padding: '1rem', background: 'rgba(30,30,40,0.5)', borderRadius: '8px', flex: 1, border: '1px solid var(--glass-border)' }}>
                          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Source</div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            {reviewResult.source === 'cache' ? <CheckCircle size={16} color="var(--accent-primary)" /> : <Shield size={16} color="var(--accent-success)" />}
                            {reviewResult.source === 'cache' ? 'Cached Result' : 'Live Analysis'}
                          </div>
                        </div>
                        <div style={{ padding: '1rem', background: 'rgba(30,30,40,0.5)', borderRadius: '8px', flex: 1, border: '1px solid var(--glass-border)' }}>
                          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Issues Detected</div>
                          <div style={{ fontSize: '1.2rem', fontWeight: 'bold', color: reviewResult.code_info?.issues > 0 ? 'var(--accent-danger)' : 'var(--text-primary)' }}>
                            {reviewResult.code_info?.issues}
                          </div>
                        </div>
                        <div style={{ flex: 2, display: 'flex', alignItems: 'center', justifyContent: 'flex-end' }}>
                          <button
                            className="btn-primary"
                            onClick={runAutoFix}
                            disabled={fixing}
                            style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: fixing ? 'var(--bg-tertiary)' : 'var(--accent-secondary)' }}
                          >
                            {fixing ? <Loader2 className="spin" size={18} /> : <Wand2 size={18} />}
                            {fixing ? 'Generating Fixes...' : 'Auto-Fix All Issues'}
                          </button>
                        </div>
                      </div>

                      {fixResult && (
                        <div style={{ marginBottom: '2rem', padding: '1.5rem', background: 'rgba(46, 160, 67, 0.1)', border: '1px solid var(--accent-success)', borderRadius: '12px' }}>
                          {fixResult.error ? (
                            <div style={{ color: 'var(--accent-danger)' }}>Fix Generation Failed: {fixResult.error}</div>
                          ) : (
                            <div>
                              <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--accent-success)', marginBottom: '1rem' }}>
                                <CheckCircle size={20} /> Fix Generated Successfully
                              </h3>
                              <div style={{ maxHeight: '300px', overflowY: 'auto', background: 'var(--bg-primary)', padding: '1rem', borderRadius: '8px' }}>
                                <pre style={{ margin: 0, fontSize: '0.9rem' }}>{fixResult.fixed_code}</pre>
                              </div>
                              <div style={{ marginTop: '1rem', display: 'flex', gap: '1rem' }}>
                                <button className="btn-primary" style={{ background: 'var(--accent-success)' }} onClick={applyFix}>Apply Changes</button>
                                <button className="btn-ghost" onClick={() => setFixResult(null)}>Discard</button>
                              </div>
                            </div>
                          )}
                        </div>
                      )}

                      <div className="markdown-content" style={{ paddingBottom: '2rem' }}>
                        <ReactMarkdown rehypePlugins={[rehypeHighlight]}>
                          {reviewResult.review}
                        </ReactMarkdown>
                      </div>
                    </>
                  )}
                </div>
              )}
            </div>
          ) : (
            <ReviewContent />
          )}
        </section>
      </main>
    </div>
  )
}

export default App
