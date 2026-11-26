import React from 'react'

export type IconName =
  | 'grid'
  | 'file'
  | 'search'
  | 'briefcase'
  | 'brain'
  | 'chart'
  | 'bookmark'
  | 'settings'
  | 'bell'
  | 'sparkles'
  | 'plus'
  | 'arrow'
  | 'check'
  | 'menu'
  | 'close'
  | 'download'
  | 'upload'
  | 'message'
  | 'target'
  | 'trend'
  | 'filter'
  | 'location'
  | 'clock'
  | 'chevron'
  | 'more'
  | 'wand'
  | 'layers'
  | 'trash'
  | 'refresh'
  | 'shield'
  | 'book'
  | 'copy'
  | 'external'
  | 'logout'

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  const paths: Record<IconName, React.ReactNode> = {
    grid: (
      <>
        <rect x="3" y="3" width="7" height="7" rx="2" />
        <rect x="14" y="3" width="7" height="7" rx="2" />
        <rect x="3" y="14" width="7" height="7" rx="2" />
        <rect x="14" y="14" width="7" height="7" rx="2" />
      </>
    ),
    file: (
      <>
        <path d="M6 2h8l4 4v16H6z" />
        <path d="M14 2v5h5M9 12h6M9 16h6" />
      </>
    ),
    search: (
      <>
        <circle cx="11" cy="11" r="7" />
        <path d="m20 20-4-4" />
      </>
    ),
    briefcase: (
      <>
        <rect x="3" y="7" width="18" height="13" rx="3" />
        <path d="M9 7V4h6v3M3 12h18M10 12v2h4v-2" />
      </>
    ),
    brain: (
      <>
        <path d="M9.5 4.5A3 3 0 0 0 4 6v1a3 3 0 0 0-1 5 3 3 0 0 0 2 5.5A3 3 0 0 0 10 20V4.5ZM14.5 4.5A3 3 0 0 1 20 6v1a3 3 0 0 1 1 5 3 3 0 0 1-2 5.5A3 3 0 0 1 14 20V4.5Z" />
        <path d="M7 9h3M14 9h3M7 15h3M14 15h3" />
      </>
    ),
    chart: <path d="M4 20V10M10 20V4M16 20v-7M22 20H2" />,
    bookmark: <path d="M6 3h12v18l-6-4-6 4z" />,
    settings: (
      <>
        <circle cx="12" cy="12" r="3" />
        <path d="M19 12a7 7 0 0 0-.1-1l2-1.5-2-3.4-2.4 1A7 7 0 0 0 15 6l-.3-2.6h-4L10.4 6a7 7 0 0 0-1.5.9l-2.4-1-2 3.4 2 1.6a7 7 0 0 0 0 2.2l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 1.5.9l.3 2.6h4L15 18a7 7 0 0 0 1.5-.9l2.4 1 2-3.4-2-1.6c.1-.3.1-.7.1-1.1Z" />
      </>
    ),
    bell: <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" />,
    sparkles: (
      <path d="m12 2 1.4 4.6L18 8l-4.6 1.4L12 14l-1.4-4.6L6 8l4.6-1.4zM5 15l.7 2.3L8 18l-2.3.7L5 21l-.7-2.3L2 18l2.3-.7zM19 14l.6 1.5 1.4.5-1.4.5L19 18l-.5-1.5L17 16l1.5-.5z" />
    ),
    plus: <path d="M12 5v14M5 12h14" />,
    arrow: <path d="m9 18 6-6-6-6" />,
    check: <path d="m5 12 4 4L19 6" />,
    menu: <path d="M4 7h16M4 12h16M4 17h16" />,
    close: <path d="m6 6 12 12M18 6 6 18" />,
    download: (
      <>
        <path d="M12 3v12m0 0 5-5m-5 5-5-5" />
        <path d="M5 20h14" />
      </>
    ),
    upload: (
      <>
        <path d="M12 16V4m0 0 5 5m-5-5L7 9" />
        <path d="M5 20h14" />
      </>
    ),
    message: <path d="M4 4h16v13H8l-4 4z" />,
    target: (
      <>
        <circle cx="12" cy="12" r="9" />
        <circle cx="12" cy="12" r="4" />
        <path d="m15 9 6-6" />
      </>
    ),
    trend: <path d="m3 17 6-6 4 4 8-9M16 6h5v5" />,
    filter: <path d="M3 5h18l-7 8v6l-4 2v-8z" />,
    location: (
      <>
        <path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z" />
        <circle cx="12" cy="10" r="2" />
      </>
    ),
    clock: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
    chevron: <path d="m9 7 5 5-5 5" />,
    more: <path d="M5 12h.01M12 12h.01M19 12h.01" />,
    wand: <path d="m15 4 5 5L8 21l-5-5zM6 14l5 5M6 3v4M4 5h4M19 14v4M17 16h4" />,
    layers: (
      <>
        <path d="m12 2 9 5-9 5-9-5z" />
        <path d="m3 12 9 5 9-5M3 17l9 5 9-5" />
      </>
    ),
    trash: (
      <>
        <path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14" />
      </>
    ),
    refresh: (
      <>
        <path d="M21 12a9 9 0 1 1-2.64-6.36" />
        <path d="M21 3v6h-6" />
      </>
    ),
    shield: <path d="M12 3l8 3v6c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V6l8-3z" />,
    book: (
      <>
        <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
        <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
      </>
    ),
    copy: (
      <>
        <rect x="9" y="9" width="11" height="11" rx="2" />
        <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
      </>
    ),
    external: (
      <>
        <path d="M14 3h7v7M10 14 21 3M19 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h6" />
      </>
    ),
    logout: (
      <>
        <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" />
      </>
    ),
  }

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name]}
    </svg>
  )
}

export function ScoreRing({
  value,
  label,
  small = false,
}: {
  value: number
  label: string
  small?: boolean
}) {
  const clamped = Math.max(0, Math.min(100, value))
  return (
    <div
      className={`score-ring ${small ? 'small' : ''}`}
      style={{ '--score': `${clamped * 3.6}deg` } as React.CSSProperties}
    >
      <div>
        <strong>{clamped}</strong>
        <span>{label}</span>
      </div>
    </div>
  )
}

export function StatusPill({ text = 'Live NLP Engine' }: { text?: string }) {
  return (
    <span className="demo-pill">
      <i /> {text}
    </span>
  )
}
