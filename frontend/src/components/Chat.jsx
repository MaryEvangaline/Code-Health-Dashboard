import { useEffect, useRef, useState } from 'react'
import { Accordion, Alert, Badge, Button, Card, Form, InputGroup, Spinner } from 'react-bootstrap'
import api, { errorMessage } from '../api'

function Sources({ sources }) {
  if (!sources?.length) return null
  return (
    <Accordion className="mt-2" flush alwaysOpen={false}>
      {sources.map((s) => (
        <Accordion.Item key={s.n} eventKey={String(s.n)}>
          <Accordion.Header>
            <Badge bg="secondary" className="me-2">[{s.n}]</Badge>
            <code>{s.path}:{s.start_line}-{s.end_line}</code>
          </Accordion.Header>
          <Accordion.Body className="p-0">
            <pre className="m-0 p-2 bg-light small" style={{ maxHeight: 260, overflow: 'auto' }}>{s.snippet}</pre>
          </Accordion.Body>
        </Accordion.Item>
      ))}
    </Accordion>
  )
}

export default function Chat({ projectId, ready }) {
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const end = useRef(null)

  useEffect(() => {
    api.get(`/projects/${projectId}/chat/`).then((r) => setMessages(r.data)).catch((e) => setError(errorMessage(e)))
  }, [projectId])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])

  const ask = async (e) => {
    e.preventDefault()
    const q = question.trim()
    if (!q) return
    setBusy(true); setError('')
    try {
      const { data } = await api.post(`/projects/${projectId}/chat/`, { question: q })
      setMessages((m) => [...m, data]); setQuestion('')
    } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }

  return (
    <>
      {!ready && <Alert variant="warning">Chat is available once analysis has finished.</Alert>}
      {messages.length === 0 && ready && <p className="text-muted">Ask something like “Where is authentication handled?”</p>}
      {messages.map((m) => (
        <div key={m.id} className="mb-3">
          <div className="text-end"><span className="d-inline-block bg-primary text-white rounded px-3 py-2">{m.question}</span></div>
          <Card className="mt-2"><Card.Body>
            <div style={{ whiteSpace: 'pre-wrap' }}>{m.answer}</div>
            <Sources sources={m.sources} />
          </Card.Body></Card>
        </div>
      ))}
      {busy && <Spinner size="sm" />}
      {error && <Alert variant="danger" className="mt-2">{error}</Alert>}
      <Form onSubmit={ask} className="mt-3">
        <InputGroup>
          <Form.Control placeholder="Ask about this codebase…" value={question} maxLength={2000}
            onChange={(e) => setQuestion(e.target.value)} disabled={!ready || busy} />
          <Button type="submit" disabled={!ready || busy || !question.trim()}>Ask</Button>
        </InputGroup>
      </Form>
      <div ref={end} />
    </>
  )
}
