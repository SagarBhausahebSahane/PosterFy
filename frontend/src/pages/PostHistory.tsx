import { ArrowUpRight, Clock3, FileVideo2, ImagePlus, RefreshCw } from 'lucide-react'
import { type Post, type Platform } from '../services/api'
import { platformInfo } from '../App'
import PlatformLogo from '../components/PlatformLogo'

function summary(post: Post) {
  if (post.platforms.some(result => result.status === 'failed')) return 'failed'
  if (post.platforms.some(result => result.status === 'processing')) return 'processing'
  if (post.platforms.length && post.platforms.every(result => result.status === 'published')) return 'published'
  return 'pending'
}
function PostThumbnail({ media }: { media: string[] }) {
  const first = media[0]
  return <span className="history-thumb">{first ? /\.(mp4|mov|webm)$/i.test(first) ? <FileVideo2 size={21} /> : <img src={`/media/${first}`} alt="" /> : <ImagePlus size={21} />}</span>
}
function PlatformIcons({ post }: { post: Post }) {
  return <div className="history-platforms">{post.platforms.map(result => {
    const info = platformInfo[result.platform as Platform]
    return info ? <span className="history-platform-icon" title={info.name} key={result.platform} style={{ '--platform-color': info.color } as React.CSSProperties}><PlatformLogo platform={result.platform as Platform} size={17} /></span> : <span key={result.platform}>{result.platform}</span>
  })}</div>
}
function ResultDetails({ post, onRetry }: { post: Post; onRetry: (id: string) => void }) {
  const failed = post.platforms.filter(result => result.status === 'failed')
  return <div className="history-details">
    {post.platforms.map(result => <div className="history-detail-row" key={result.platform}>
      <span>{platformInfo[result.platform as Platform]?.name || result.platform}</span>
      <span className={`result-status ${result.status}`}>{result.status}</span>
      {result.url && <a href={result.url} target="_blank" rel="noreferrer">Open post <ArrowUpRight size={14} /></a>}
      {result.error && <span className="result-error">{result.error}</span>}
    </div>)}
    {failed.length > 0 && <button className="button secondary" onClick={() => onRetry(post.id)}><RefreshCw size={17} />Retry failed ({failed.length})</button>}
  </div>
}
export default function PostHistory({ posts, onRetry }: { posts: Post[]; onRetry: (id: string) => void }) {
  return <section>
    <div className="section-heading"><h1>Publishing History</h1></div>
    {posts.length === 0 ? <div className="empty-state"><ImagePlus size={28} /><h2>No posts yet</h2><p>Your publishing history will appear here.</p></div> :
      <div className="history-table" role="table" aria-label="Publishing history">
        <div className="history-head" role="row"><span>Post</span><span>Platforms</span><span>Created</span><span>Status</span><span>Action</span></div>
        {posts.map(post => <div className="history-entry" key={post.id}>
          <div className="history-row" role="row">
            <div className="history-post"><PostThumbnail media={post.media} /><span><strong>{post.title || post.caption.slice(0, 90) || 'Untitled post'}</strong><small>{post.caption || 'No caption'}</small></span></div>
            <PlatformIcons post={post} />
            <time className="history-date" dateTime={post.created_at}><Clock3 size={14} />{new Date(post.created_at).toLocaleString()}</time>
            <span className={`result-status ${summary(post)}`}>{summary(post)}</span>
            <details className="history-expand"><summary className="button secondary">View details</summary><ResultDetails post={post} onRetry={onRetry} /></details>
          </div>
        </div>)}
      </div>}
  </section>
}

