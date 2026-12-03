import { useCallback, useEffect, useState } from 'react'
import { Alert, Button, Col, Form, ListGroup, Row } from 'react-bootstrap'
import api, { errorMessage } from '../api'

export default function Members({ projectId }) {
  const [members, setMembers] = useState([])
  const [username, setUsername] = useState('')
  const [role, setRole] = useState('viewer')
  const [error, setError] = useState('')

  const load = useCallback(() => api.get(`/projects/${projectId}/members/`).then((r) => setMembers(r.data)), [projectId])
  useEffect(() => { load().catch((e) => setError(errorMessage(e))) }, [load])

  const add = async (e) => {
    e.preventDefault(); setError('')
    try { await api.post(`/projects/${projectId}/members/`, { username, role }); setUsername(''); load() }
    catch (err) { setError(errorMessage(err)) }
  }
  const remove = async (id) => { await api.delete(`/projects/${projectId}/members/${id}/`); load() }

  return (
    <>
      {error && <Alert variant="danger">{error}</Alert>}
      <Form onSubmit={add} className="mb-3">
        <Row className="g-2">
          <Col md={5}><Form.Control placeholder="Username to share with" value={username} onChange={(e) => setUsername(e.target.value)} required /></Col>
          <Col md={3}>
            <Form.Select value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="viewer">Viewer (read + chat)</option><option value="editor">Editor (+ re-analyze)</option>
            </Form.Select>
          </Col>
          <Col md={2}><Button type="submit">Share</Button></Col>
        </Row>
      </Form>
      <ListGroup>
        {members.map((m) => (
          <ListGroup.Item key={m.id} className="d-flex justify-content-between align-items-center">
            <span>{m.user} <small className="text-muted">({m.role})</small></span>
            <Button size="sm" variant="outline-danger" onClick={() => remove(m.id)}>Remove</Button>
          </ListGroup.Item>
        ))}
        {members.length === 0 && <ListGroup.Item className="text-muted">Not shared with anyone.</ListGroup.Item>}
      </ListGroup>
    </>
  )
}
