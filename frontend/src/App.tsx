import { useEffect, useState } from 'react'
import { AtSign, Facebook, History, Instagram, Layers3, Linkedin, PenLine, RefreshCw, Send, X, Youtube } from 'lucide-react'
import { api, type Account, type Platform, type Post } from './services/api'
import CreatePost from './pages/CreatePost'
import ConnectedAccounts from './pages/ConnectedAccounts'
import PostHistory from './pages/PostHistory'
import Auth from './pages/Auth'

export const platformInfo: Record<Platform, { name: string; color: string; Icon: typeof Instagram }> = {
  youtube: { name: 'YouTube', color: '#ff0033', Icon: Youtube },
  linkedin: { name: 'LinkedIn', color: '#0a66c2', Icon: Linkedin },
  instagram: { name: 'Instagram', color: '#d62976', Icon: Instagram },
  facebook: { name: 'Facebook', color: '#1877f2', Icon: Facebook },
  threads: { name: 'Threads', color: '#161616', Icon: AtSign },
}

type Screen = 'create' | 'accounts' | 'history'
type SystemStatus = 'checking' | 'healthy' | 'degraded'
type User = { id: string; name: string; email: string }

export default function App() {
  const [screen, setScreen] = useState<Screen>('create')
  const [accounts, setAccounts] = useState<Account[]>([])
  const [posts, setPosts] = useState<Post[]>([])
  const [toast, setToast] = useState('')
  const [systemStatus, setSystemStatus] = useState<SystemStatus>('checking')
  const [user, setUser] = useState<User | null>(null)
  const [authChecked, setAuthChecked] = useState(false)

  const refresh = async () => {
    setSystemStatus('checking')
    try {
      const health = await api.health()
      if (!health.ok) throw new Error(health.storage === false ? 'Media storage unavailable' : 'Database unavailable')
      const [nextAccounts, nextPosts] = await Promise.all([api.accounts(), api.history()])
      setAccounts(nextAccounts)
      setPosts(nextPosts)
      setSystemStatus('healthy')
    } catch (error) {
      setSystemStatus('degraded')
      throw error
    }
  }
  const notify = (message: string) => {
    setToast(message)
    window.setTimeout(() => setToast(''), 4500)
  }
  useEffect(() => {
    // Health is public; protected account/history requests must wait until the
    // session check completes so an expected 401 is not shown as a backend outage.
    api.health()
      .then(result => {
        if (!result.ok) throw new Error(result.storage === false ? 'Media storage unavailable' : 'Database unavailable')
        setSystemStatus('healthy')
      })
      .catch(error => {
        setSystemStatus('degraded')
        notify(error instanceof Error ? error.message : 'Backend unavailable')
      })

    api.me()
      .then(async next => {
        setUser(next)
        await refresh()
      })
      .catch(() => setUser(null))
      .finally(() => setAuthChecked(true))
  }, [])
  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    if (params.get('oauth') !== 'connected') return
    setScreen('accounts')
    window.history.replaceState({}, '', `${window.location.pathname}#accounts`)
    refresh().then(() => notify(`${params.get('platform') ?? 'Platform'} connected successfully.`)).catch(error => notify(error instanceof Error ? error.message : 'Could not refresh accounts'))
  }, [])
  useEffect(() => {
    const apiOrigin = new URL(import.meta.env.VITE_API_BASE_URL || window.location.origin, window.location.origin).origin
    const onOAuthMessage = (event: MessageEvent) => {
      if (event.origin !== apiOrigin || event.data?.source !== 'posterfy-oauth' || event.data?.status !== 'connected') return
      setScreen('accounts')
      refresh().then(() => notify(`${event.data.platform ?? 'Platform'} connected successfully.`)).catch(error => notify(error instanceof Error ? error.message : 'Could not refresh accounts'))
    }
    window.addEventListener('message', onOAuthMessage)
    return () => window.removeEventListener('message', onOAuthMessage)
  }, [])

  const statusText = systemStatus === 'healthy' ? 'All systems normal' : systemStatus === 'checking' ? 'Checking services…' : 'Backend unavailable'
  const connectedCount = accounts.filter(account => account.connected).length

  if (!authChecked) return <main className="auth-page"><div className="auth-loading">Loading PosterFy…</div></main>
  if (!user) return <Auth mode="login" onAuthenticated={next => { setUser(next); setScreen('create'); refresh().catch(error => notify(error instanceof Error ? error.message : 'Backend unavailable')) }} />
  return <div className="app-shell">
    <header className="app-header">
      <a className="brand" href="#" onClick={event => { event.preventDefault(); setScreen('create') }}><span className="brand-mark"><Send size={18} /></span>PosterFy</a>
      <nav className="main-nav" aria-label="Main navigation">
        <button className={screen === 'create' ? 'nav-item active' : 'nav-item'} onClick={() => setScreen('create')}><PenLine size={17} /><span>Create Post</span></button>
        <button className={screen === 'accounts' ? 'nav-item active' : 'nav-item'} onClick={() => setScreen('accounts')}><Layers3 size={17} /><span>Accounts</span><small>{connectedCount}</small></button>
        <button className={screen === 'history' ? 'nav-item active' : 'nav-item'} onClick={() => setScreen('history')}><History size={17} /><span>History</span></button>
      </nav>
      <div className="header-actions"><span className="header-user">{user.name}</span><span className={`system-status ${systemStatus}`}><i />{statusText}</span><button className="icon-button" aria-label="Refresh" onClick={() => refresh().catch(error => notify(error instanceof Error ? error.message : 'Backend unavailable'))}><RefreshCw size={18} /></button><button className="button secondary logout-button" onClick={() => api.logout().then(() => setUser(null)).catch(error => notify(error instanceof Error ? error.message : 'Logout failed'))}>Logout</button></div>
    </header>
    <main className="page-content">
      {screen === 'create' && <CreatePost accounts={accounts} onPublished={async () => { await refresh(); setScreen('history') }} notify={notify} />}
      {screen === 'accounts' && <ConnectedAccounts accounts={accounts} onChange={refresh} notify={notify} />}
      {screen === 'history' && <PostHistory posts={posts} onRetry={async id => { try { await api.retry(id); await refresh() } catch (error) { notify(error instanceof Error ? error.message : 'Retry failed') } }} />}
    </main>
    {toast && <div className="toast" role="status"><span className="toast-dot" />{toast}<button onClick={() => setToast('')} aria-label="Dismiss"><X size={16} /></button></div>}
  </div>
}

