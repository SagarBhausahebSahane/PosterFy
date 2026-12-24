import type { Platform } from '../services/api'

export default function PlatformLogo({ platform, size = 24 }: { platform: Platform; size?: number }) {
  return <img src={`/platform-icons/${platform}.svg`} width={size} height={size} alt="" aria-hidden="true" />
}

