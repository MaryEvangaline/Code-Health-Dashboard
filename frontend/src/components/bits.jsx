import { Badge, ProgressBar } from 'react-bootstrap'

export const scoreVariant = (s) => (s >= 80 ? 'success' : s >= 60 ? 'warning' : 'danger')

export function HealthBadge({ score }) {
  if (score == null) return null
  return <Badge bg={scoreVariant(score)} className="fs-6">{Math.round(score)}</Badge>
}

const STATUS = { pending: 'secondary', cloning: 'primary', analyzing: 'primary', ready: 'success', failed: 'danger' }
export function StatusBadge({ status }) {
  return <Badge bg={STATUS[status] || 'secondary'}>{status}</Badge>
}

export function ScoreBar({ score }) {
  return <ProgressBar now={score} variant={scoreVariant(score)} label={score.toFixed(0)} style={{ minWidth: 90 }} />
}
