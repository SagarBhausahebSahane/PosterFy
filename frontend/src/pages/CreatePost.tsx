import { useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, Check, FileVideo2, ImagePlus, Info, LoaderCircle, Send, Trash2, UploadCloud } from 'lucide-react'
import { api, type Account, type Platform } from '../services/api'
import { platformInfo } from '../App'
import PlatformLogo from '../components/PlatformLogo'

const types: Record<Platform, string[]> = {
  youtube: ['Video', 'Shorts'],
  linkedin: ['Text', 'Image', 'Video'],
  instagram: ['Image', 'Carousel', 'Reel'],
  facebook: ['Text', 'Image', 'Video', 'Reel'],
  threads: ['Text', 'Image', 'Video', 'Carousel'],
}
type Media = { id: string; name: string; type: string; url: string; size: number }

export default function CreatePost({ accounts, onPublished, notify }: { accounts: Account[]; onPublished: () => void; notify: (message: string) => void }) {
  const [selected, setSelected] = useState<Platform[]>([])
  const [selectedAccounts, setSelectedAccounts] = useState<Partial<Record<Platform, string[]>>>({})
  const [postTypes, setPostTypes] = useState<Partial<Record<Platform, string>>>({})
  const [title, setTitle] = useState('')
  const [caption, setCaption] = useState('')
  const [media, setMedia] = useState<Media[]>([])
  const [previewIndex, setPreviewIndex] = useState(0)
  const [busy, setBusy] = useState(false)
  const [uploading, setUploading] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const toggle = (platform: Platform) => {
    const available = accounts.find(item => item.platform === platform)?.accounts || []
    setSelected(value => value.includes(platform) ? value.filter(item => item !== platform) : [...value, platform])
    setSelectedAccounts(value => value[platform] ? (() => { const next = { ...value }; delete next[platform]; return next })() : ({ ...value, [platform]: available.map(item => item.account_id) }))
  }
  const toggleAccount = (platform: Platform, accountId: string) => setSelectedAccounts(value => {
    const current = value[platform] || []
    return { ...value, [platform]: current.includes(accountId) ? current.filter(item => item !== accountId) : [...current, accountId] }
  })
  const addFiles = async (files: FileList | null) => {
    if (!files) return
    setUploading(true)
    try {
      for (const file of Array.from(files)) {
        try { const uploaded = await api.upload(file); setMedia(value => [...value, uploaded]) } catch (error) { notify(error instanceof Error ? error.message : 'Upload failed') }
      }
    } finally { setUploading(false) }
  }
  const needsVideo = selected.some(platform => ['Video', 'Shorts', 'Reel'].includes(postTypes[platform] || ''))
  const needsImage = selected.some(platform => ['Image', 'Carousel'].includes(postTypes[platform] || ''))
  const submit = async () => {
    if (!selected.length) return notify('Choose at least one platform.')
    if (selected.some(platform => !postTypes[platform])) return notify('Choose a post type for each selected platform.')
    if (!caption.trim() && !title.trim()) return notify('Add a title or caption first.')
    if (selected.includes('youtube') && !title.trim()) return notify('YouTube requires a video title.')
    if (selected.includes('youtube') && !media.some(item => item.type.startsWith('video/'))) return notify('YouTube requires a video; an image-only post is not supported.')
    if (needsVideo && !media.some(item => item.type.startsWith('video/'))) return notify('The selected format needs a video file.')
    if (needsImage && !media.some(item => item.type.startsWith('image/'))) return notify('The selected format needs an image file.')
    if (selected.some(platform => !accounts.find(account => account.platform === platform)?.connected)) return notify('Connect each selected platform before publishing.')
    if (selected.some(platform => !(selectedAccounts[platform] || []).length)) return notify('Select at least one connected account for each platform.')
    if (selected.some(platform => postTypes[platform] === 'Carousel') && media.length < 2) return notify('Carousel posts need at least two media files.')
    setBusy(true)
    try { await api.publish({ title, caption, platforms: selected, post_type: postTypes, media: media.map(item => item.id), account_ids: selectedAccounts }); await onPublished() } catch (error) { notify(error instanceof Error ? error.message : 'Publishing failed') } finally { setBusy(false) }
  }
  const activeMedia = media[Math.min(previewIndex, media.length - 1)]
  const removeMedia = async (item: Media) => {
    try {
      await api.deleteMedia(item.id)
      setMedia(value => value.filter(mediaItem => mediaItem.id !== item.id))
      setPreviewIndex(value => Math.max(0, Math.min(value, media.length - 2)))
    } catch (error) { notify(error instanceof Error ? error.message : 'Could not remove media') }
  }

  return <section>
    <div className="section-heading"><h1>Create Post</h1></div>
    <div className="create-layout">
      <div className="compose-stack">
        <section className="panel">
          <h2 className="field-title">Publish to</h2>
          <div className="platform-grid">{(Object.keys(platformInfo) as Platform[]).map(platform => {
            const info = platformInfo[platform]
            const checked = selected.includes(platform)
            const connected = accounts.find(account => account.platform === platform)?.connected
            return <button type="button" key={platform} aria-pressed={checked} className={`platform-choice ${checked ? 'chosen' : ''}`} onClick={() => toggle(platform)}>
              <span className="platform-logo" style={{ '--platform-color': info.color } as React.CSSProperties}><PlatformLogo platform={platform} size={20} /></span>
              <span className="platform-choice-copy"><strong>{info.name}</strong><small>{connected ? 'Connected' : 'Not connected'}</small></span>
              {checked && <Check className="platform-check" size={15} />}
            </button>
          })}</div>
          {selected.length > 0 && <div className="type-section"><h2 className="field-title">Post type and accounts</h2>{selected.map(platform => { const destination = accounts.find(item => item.platform === platform); return <div className="type-row" key={platform}><span>{platformInfo[platform].name}</span><div className="type-options">{types[platform].map(type => <button type="button" key={type} aria-pressed={postTypes[platform] === type} className={postTypes[platform] === type ? 'selected' : ''} onClick={() => setPostTypes(value => ({ ...value, [platform]: type }))}>{type}</button>)}</div>{(destination?.accounts || []).length > 1 && <div className="account-picker" aria-label={`${platformInfo[platform].name} destination accounts`}>{(destination?.accounts || []).map(item => <label key={item.account_id}><input type="checkbox" checked={(selectedAccounts[platform] || []).includes(item.account_id)} onChange={() => toggleAccount(platform, item.account_id)} />{item.name}</label>)}</div>}</div>})}</div>}
        </section>
        <section className="panel content-panel">
          {selected.includes('youtube') && <label className="field-wrap"><span>Video title <b>Required for YouTube</b></span><input value={title} onChange={event => setTitle(event.target.value)} maxLength={100} placeholder="Add a video title" /></label>}
          <label className="field-wrap"><span>{selected.includes('youtube') ? 'Description' : 'Caption / text'}</span><textarea value={caption} onChange={event => setCaption(event.target.value)} rows={5} placeholder="Write your caption exactly as it should be published." /></label>
        </section>
        <section className="panel media-panel">
          <h2 className="field-title">Media</h2>
          <button type="button" className="dropzone" disabled={uploading} aria-busy={uploading} onClick={() => input.current?.click()} onDragOver={event => event.preventDefault()} onDrop={event => { event.preventDefault(); void addFiles(event.dataTransfer.files) }}>
            <input ref={input} type="file" hidden accept="image/jpeg,image/png,image/webp,image/gif,video/mp4,video/quicktime,video/webm" multiple onChange={event => { void addFiles(event.target.files); event.target.value = '' }} />
            <UploadCloud size={24} /><span><strong>{uploading ? 'Uploading media…' : 'Upload image or video'}</strong><small>JPG, PNG, WEBP, GIF, MP4, MOV, WEBM · Up to 1 GB</small></span>
          </button>
          {media.length > 0 && <div className="media-list">{media.map((item, index) => <div className="media-item" key={item.id}>
            <button type="button" className="media-thumb" aria-label={`Preview ${item.name}`} onClick={() => setPreviewIndex(index)}>{item.type.startsWith('image/') ? <img src={item.url} alt="" /> : <FileVideo2 size={20} />}</button>
            <span className="media-details"><strong>{item.name}</strong><small>{(item.size / 1024 / 1024).toFixed(1)} MB · {item.type}</small></span>
            <button type="button" className="icon-button" aria-label={`Remove ${item.name}`} onClick={() => void removeMedia(item)}><Trash2 size={17} /></button>
          </div>)}</div>}
          {(needsImage && media.every(item => !item.type.startsWith('image/')) || needsVideo && media.every(item => !item.type.startsWith('video/'))) && <p className="inline-warning"><Info size={15} /> Selected post type needs compatible media.</p>}
        </section>
      </div>
      <aside className="preview-panel" aria-label="Common content preview">
        <h2 className="field-title">Preview</h2>
        <div className="preview-card">
          {activeMedia?.type.startsWith('image/') ? <img className="preview-media" src={activeMedia.url} alt="Post preview" /> : activeMedia?.type.startsWith('video/') ? <video className="preview-media" src={activeMedia.url} controls /> : <div className="preview-empty"><ImagePlus size={28} /><span>Uploaded media will appear here</span></div>}
          {media.length > 1 && <div className="preview-navigation"><button type="button" aria-label="Previous media" onClick={() => setPreviewIndex(index => (index - 1 + media.length) % media.length)}><ArrowLeft size={18} /></button><span>{Math.min(previewIndex, media.length - 1) + 1} / {media.length}</span><button type="button" aria-label="Next media" onClick={() => setPreviewIndex(index => (index + 1) % media.length)}><ArrowRight size={18} /></button></div>}
          <div className="preview-copy">{title && <strong>{title}</strong>}{caption ? <p>{caption}</p> : !title && <p className="preview-placeholder">Your title and caption will appear here.</p>}</div>
        </div>
      </aside>
      <div className="publish-row"><button type="button" className="button primary publish-button" disabled={busy || !selected.length} onClick={() => void submit()}>{busy ? <LoaderCircle size={18} className="spin" /> : <Send size={18} />}Publish Now</button></div>
    </div>
  </section>
}

