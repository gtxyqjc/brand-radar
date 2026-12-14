// A printed guilloché ornament for the magazine cover, independent of product imagery.
export function EditionMark({ index }: { index: number }) {
  return <svg className="edition-mark" viewBox="-160 -160 320 320" fill="none" aria-hidden="true">
    <g stroke="currentColor" strokeWidth=".85" transform={`rotate(${index * 15})`}>
      {Array.from({ length: 84 }, (_, i) => <ellipse key={i} cx="55" rx="98" ry="48" transform={`rotate(${360 / 84 * i})`} />)}
      <circle r="45" />
      <circle r="39" strokeDasharray="1 3" />
      <path d="M-19 0h38M0-19v38" />
    </g>
  </svg>
}
