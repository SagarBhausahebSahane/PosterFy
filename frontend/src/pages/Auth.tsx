import { FormEvent, useState } from 'react'
import { LoaderCircle, LogIn, UserPlus } from 'lucide-react'
import { api } from '../services/api'

type User = { id: string; name: string; email: string }
export default function Auth({ mode, onAuthenticated }: { mode: 'login' | 'register'; onAuthenticated: (user: User) => void }) {
  const [register, setRegister] = useState(mode === 'register')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setError('')
    if (password.length < 8) return setError('Password must be at least 8 characters.')
    if (register && password !== confirm) return setError('Passwords do not match.')
    setBusy(true)
    try { const user = register ? await api.register({ name, email, password, confirm_password: confirm }) : await api.login({ email, password }); onAuthenticated(user) }
    catch (err) { setError(err instanceof Error ? err.message : 'Authentication failed') }
    finally { setBusy(false) }
  }
  return <main className="auth-page"><section className="auth-card"><div className="auth-brand"><span className="brand-mark"><LogIn size={18} /></span><strong>PosterFy</strong></div><h1>{register ? 'Create your account' : 'Welcome back'}</h1><p>{register ? 'Register to publish your own content.' : 'Log in to continue publishing.'}</p><form onSubmit={submit}>{register && <label className="field-wrap"><span>Name</span><input value={name} onChange={e => setName(e.target.value)} autoComplete="name" required /></label>}<label className="field-wrap"><span>Email</span><input type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" required /></label><label className="field-wrap"><span>Password</span><input type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete={register ? 'new-password' : 'current-password'} minLength={8} required /></label>{register && <label className="field-wrap"><span>Confirm password</span><input type="password" value={confirm} onChange={e => setConfirm(e.target.value)} autoComplete="new-password" minLength={8} required /></label>}{error && <p className="auth-error" role="alert">{error}</p>}<button className="button primary auth-submit" disabled={busy}>{busy ? <LoaderCircle size={17} className="spin" /> : register ? <UserPlus size={17} /> : <LogIn size={17} />}{register ? 'Register' : 'Login'}</button></form><button className="auth-switch" onClick={() => { setRegister(value => !value); setError('') }}>{register ? 'Already have an account? Login' : 'New to PosterFy? Register'}</button></section></main>
}
