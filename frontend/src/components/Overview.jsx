import { Card, Col, ListGroup, Row, ProgressBar } from 'react-bootstrap'
import { scoreVariant } from './bits'

const Stat = ({ label, value }) => (
  <Col xs={6} md={3}>
    <Card className="text-center h-100"><Card.Body>
      <div className="fs-3 fw-semibold">{value}</div><div className="text-muted small">{label}</div>
    </Card.Body></Card>
  </Col>
)

export default function Overview({ project }) {
  const s = project.summary
  if (!s || !s.files) return <p className="text-muted">No analysis results yet.</p>
  const totalLoc = Object.values(s.languages).reduce((a, b) => a + b, 0) || 1
  return (
    <>
      <Row className="g-3 mb-3">
        <Stat label="Health score" value={project.health_score != null ? Math.round(project.health_score) : '–'} />
        <Stat label="Files" value={s.files} />
        <Stat label="Lines of code" value={s.loc.toLocaleString()} />
        <Stat label="Avg. complexity / function" value={s.avg_complexity} />
        <Stat label="Functions" value={s.functions} />
        <Stat label="Comment ratio" value={`${Math.round(s.comment_ratio * 100)}%`} />
        <Stat label="TODO / FIXME" value={s.todos} />
      </Row>
      <Row className="g-3">
        <Col md={6}>
          <Card><Card.Header>Languages (by LOC)</Card.Header><Card.Body>
            {Object.entries(s.languages).map(([lang, loc]) => (
              <div key={lang} className="mb-2">
                <div className="d-flex justify-content-between small"><span>{lang}</span><span>{loc}</span></div>
                <ProgressBar now={(loc / totalLoc) * 100} />
              </div>
            ))}
          </Card.Body></Card>
        </Col>
        <Col md={6}>
          <Card><Card.Header>Files needing attention</Card.Header>
            {s.worst_files.length === 0 ? <Card.Body className="text-muted">No issues found. 🎉</Card.Body> : (
              <ListGroup variant="flush">
                {s.worst_files.map((f) => (
                  <ListGroup.Item key={f.path} className="d-flex justify-content-between">
                    <code className="text-break">{f.path}</code>
                    <span className={`text-${scoreVariant(f.score)} fw-semibold`}>{f.score}</span>
                  </ListGroup.Item>
                ))}
              </ListGroup>
            )}
          </Card>
        </Col>
      </Row>
    </>
  )
}
