import { ArrowUpRight, LoaderCircle, RefreshCw, Unplug } from 'lucide-react'
import { useState } from 'react'
import { api, type Account, type Platform } from '../services/api'
import { platformInfo } from '../App'
import PlatformLogo from '../components/PlatformLogo'

export default function ConnectedAccounts({ accounts, onChange, notify }: { accounts: Account[]; onChange: () => Promise<void>; notify: (message: string) => void }) {
  const [working, setWorking] = useState<Platform | null>(null)
  const act = async (platform: Platform, connect: boolean, accountId?: string) => {
    setWorking(platform)
    try {
      if (connect) {
        const authWindow = window.open('about:blank', '_blank')
        const { authorization_url } = await api.connect(platform)
        if (authWindow) authWindow.location.href = authorization_url
        else window.location.assign(authorization_url)
        return
      }
      await api.disconnect(platform, accountId)
      await onChange()
    } catch (error) {
      notify(error instanceof Error ? error.message : 'Unable to update account')
    } finally {
      setWorking(null)
    }
  }
  return <section>
    <div className="section-heading"><h1>Connected Accounts</h1></div>
    <div className="account-list">{(Object.keys(platformInfo) as Platform[]).map(platform => {
      const info = platformInfo[platform]
      const account = accounts.find(item => item.platform === platform)
      const connected = !!account?.connected
      const busy = working === platform
      return <article className="account-row" key={platform}>
        <span className="account-logo" style={{ '--platform-color': info.color } as React.CSSProperties}><PlatformLogo platform={platform} size={24} /></span>
        <div className="account-main"><h2>{info.name}</h2>{connected && <div className="account-names">{(account?.accounts || []).map(item => <span key={item.account_id}>{item.name}</span>)}</div>}</div>
        <span className={connected ? 'status connected' : 'status'}><i />{connected ? 'Connected' : 'Not connected'}</span>
        <div className="account-actions">{connected ? <>
          <button className="button secondary" aria-label={`Connect another ${info.name} account`} disabled={busy} onClick={() => void act(platform, true)}>{busy ? <LoaderCircle size={17} className="spin" /> : <RefreshCw size={17} />}Add account</button>
          {(account?.accounts || []).map(item => <button className="button secondary" key={item.account_id} aria-label={`Disconnect ${item.name}`} disabled={busy} onClick={() => void act(platform, false, item.account_id)}><Unplug size={17} />Disconnect {item.name}</button>)}
        </> : <button className="button primary" aria-label={`Connect ${info.name}`} disabled={busy} onClick={() => void act(platform, true)}>{busy ? <LoaderCircle size={17} className="spin" /> : <ArrowUpRight size={17} />}Connect</button>}</div>
      </article>
    })}</div>
  </section>
}

