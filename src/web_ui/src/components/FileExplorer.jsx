import { useState, useEffect } from 'react'
import { Folder, FileCode, ChevronRight, ChevronDown, File, ArrowLeft } from 'lucide-react'

const FileExplorer = ({ onSelectFile }) => {
    const [currentPath, setCurrentPath] = useState('./')
    const [items, setItems] = useState([])
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState(null)

    const fetchFiles = async (path) => {
        setLoading(true)
        setError(null)
        try {
            // Use configured backend URL or default
            const response = await fetch(`http://localhost:8000/files?path=${encodeURIComponent(path)}`)
            if (!response.ok) throw new Error('Failed to load files')
            const data = await response.json()

            setItems(data.items)
            // Update current path from response to ensure valid path
            if (data.current_path) {
                // Normalize path for display if needed
            }
        } catch (err) {
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => {
        fetchFiles(currentPath)
    }, [currentPath])

    const handleNavigate = (path) => {
        setCurrentPath(path)
    }

    const handleUp = () => {
        // Basic parent navigation
        // API should ideally handle ".." or return parent path
        // For now, let's just append ".." which `pathlib` handles
        handleNavigate(currentPath + '/..')
    }

    return (
        <div className="glass-panel" style={{ height: '100%', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
            <div style={{ padding: '1rem', borderBottom: '1px solid var(--glass-border)' }}>
                <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                    <Folder size={18} color="var(--accent-primary)" /> Project Files
                </h3>
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                    <button onClick={handleUp} className="btn-ghost" style={{ padding: '0.25rem' }} title="Go Up">
                        <ArrowLeft size={16} />
                    </button>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', alignSelf: 'center' }}>
                        {currentPath === './' ? 'Root' : currentPath.split('/').pop()}
                    </div>
                </div>
            </div>

            <div style={{ flex: 1, overflowY: 'auto', padding: '0.5rem' }}>
                {loading && <div style={{ padding: '1rem', color: 'var(--text-secondary)' }}>Loading...</div>}
                {error && <div style={{ padding: '1rem', color: 'var(--accent-danger)' }}>{error}</div>}

                {!loading && items.map((item) => (
                    <div
                        key={item.path}
                        onClick={() => item.is_dir ? handleNavigate(item.path) : onSelectFile(item)}
                        style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '0.5rem',
                            padding: '0.5rem',
                            borderRadius: '6px',
                            cursor: 'pointer',
                            color: item.is_dir ? 'var(--text-primary)' : 'var(--text-secondary)',
                            backgroundColor: 'transparent',
                            transition: 'background 0.2s'
                        }}
                        onMouseEnter={(e) => e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'}
                        onMouseLeave={(e) => e.currentTarget.style.backgroundColor = 'transparent'}
                    >
                        {item.is_dir ?
                            <Folder size={16} fill="var(--bg-secondary)" color="var(--accent-primary)" /> :
                            <FileCode size={16} />
                        }
                        <span style={{ fontSize: '0.9rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {item.name}
                        </span>
                    </div>
                ))}
                {items.length === 0 && !loading && !error && (
                    <div style={{ padding: '1rem', color: 'var(--text-secondary)', fontSize: '0.9rem' }}>Empty directory</div>
                )}
            </div>
        </div>
    )
}

export default FileExplorer
