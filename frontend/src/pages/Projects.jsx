import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Alert, Badge, Button, Card, Col, Form, Row, Spinner } from 'react-bootstrap'
import api, { errorMessage } from '../api'
import { HealthBadge, StatusBadge } from '../components/bits'

export default function Projects() {
  const [projects, setProjects] = useState(null)
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => api.get('/projects/').then((r) => setProjects(r.data)).catch((e) => setError(errorMessage(e))), [])

  useEffect(() => { load() }, [load])
  useEffect(() => {
    if (!projects?.some((p) => ['cloning', 'analyzing', 'pending'].includes(p.status))) return
    const t = setInterval(load, 3000)
    return () => clearInterval(t)
  }, [projects, load])

  const create = async (e) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      await api.post('/projects/', { name, repo_url: url })
      setName(''); setUrl('')
      load()
    } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }

  return (
    <>
      <Card className="mb-4">
        <Card.Body>
          <Card.Title>Add a repository</Card.Title>
          {error && <Alert variant="danger" dismissible onClose={() => setError('')}>{error}</Alert>}
          <Form onSubmit={create}>
            <Row className="g-2">
              <Col md={3}><Form.Control placeholder="Project name" value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} /></Col>
              <Col md={7}><Form.Control placeholder="https://github.com/owner/repo.git" value={url} onChange={(e) => setUrl(e.target.value)} required /></Col>
              <Col md={2}><Button type="submit" className="w-100" disabled={busy}>{busy ? 'Adding…' : 'Clone & analyze'}</Button></Col>
            </Row>
          </Form>
        </Card.Body>
      </Card>

      <h4>Projects</h4>
      {projects === null ? <Spinner /> : projects.length === 0 ? (
        <p className="text-muted">No projects yet. Add a repository above.</p>
      ) : (
        <Row xs={1} md={2} lg={3} className="g-3">
          {projects.map((p) => (
            <Col key={p.id}>
              <Card as={Link} to={`/projects/${p.id}`} className="h-100 text-decoration-none text-reset">
                <Card.Body>
                  <div className="d-flex justify-content-between align-items-start">
                    <Card.Title className="mb-1">{p.name}</Card.Title>
                    <HealthBadge score={p.health_score} />
                  </div>
                  <Card.Subtitle className="small text-muted text-break mb-2">{p.repo_url}</Card.Subtitle>
                  <StatusBadge status={p.status} />{' '}
                  {p.role !== 'owner' && <Badge bg="info">{p.role} · shared by {p.owner}</Badge>}
                  {p.status === 'failed' && <div className="small text-danger mt-2">{p.error}</div>}
                </Card.Body>
              </Card>
            </Col>
          ))}
        </Row>
      )}
    </>
  )
}
