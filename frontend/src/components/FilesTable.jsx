import { useEffect, useMemo, useState } from 'react'
import { Alert, Form, Spinner, Table } from 'react-bootstrap'
import api, { errorMessage } from '../api'
import { ScoreBar } from './bits'

export default function FilesTable({ projectId, version }) {
  const [files, setFiles] = useState(null)
  const [error, setError] = useState('')
  const [q, setQ] = useState('')
  const [sort, setSort] = useState({ key: 'score', dir: 1 })

  useEffect(() => {
    api.get(`/projects/${projectId}/files/`).then((r) => setFiles(r.data)).catch((e) => setError(errorMessage(e)))
  }, [projectId, version])

  const rows = useMemo(() => {
    if (!files) return []
    const f = files.filter((x) => x.path.toLowerCase().includes(q.toLowerCase()))
    return f.sort((a, b) => (a[sort.key] > b[sort.key] ? 1 : a[sort.key] < b[sort.key] ? -1 : 0) * sort.dir)
  }, [files, q, sort])

  const th = (key, label) => (
    <th role="button" onClick={() => setSort((s) => ({ key, dir: s.key === key ? -s.dir : 1 }))}>
      {label}{sort.key === key ? (sort.dir === 1 ? ' ▲' : ' ▼') : ''}
    </th>
  )

  if (error) return <Alert variant="danger">{error}</Alert>
  if (!files) return <Spinner />
  return (
    <>
      <Form.Control className="mb-3" placeholder="Filter by path…" value={q} onChange={(e) => setQ(e.target.value)} />
      <Table responsive hover size="sm" className="align-middle">
        <thead><tr>{th('path', 'File')}{th('language', 'Lang')}{th('loc', 'LOC')}{th('complexity', 'Complexity')}{th('score', 'Score')}<th>Issues</th></tr></thead>
        <tbody>
          {rows.map((f) => (
            <tr key={f.id}>
              <td><code className="text-break">{f.path}</code></td><td>{f.language}</td><td>{f.loc}</td><td>{f.complexity}</td>
              <td><ScoreBar score={f.score} /></td>
              <td className="small">{f.issues.join('; ')}</td>
            </tr>
          ))}
          {rows.length === 0 && <tr><td colSpan={6} className="text-muted">No files.</td></tr>}
        </tbody>
      </Table>
    </>
  )
}
