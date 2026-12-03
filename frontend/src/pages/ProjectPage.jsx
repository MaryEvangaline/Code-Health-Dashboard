import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Alert, Button, Spinner, Tab, Tabs } from 'react-bootstrap'
import api, { errorMessage } from '../api'
import { HealthBadge, StatusBadge } from '../components/bits'
import Overview from '../components/Overview'
import FilesTable from '../components/FilesTable'
import Chat from '../components/Chat'
import Members from '../components/Members'

export default function ProjectPage() {
  const { id } = useParams()
  const nav = useNavigate()
  const [project, setProject] = useState(null)
  const [error, setError] = useState('')

  const load = useCallback(() => api.get(`/projects/${id}/`).then((r) => setProject(r.data))
    .catch((e) => setError(e.response?.status === 404 ? 'Project not found.' : errorMessage(e))), [id])

  useEffect(() => { load() }, [load])
  useEffect(() => {
    if (!project || !['cloning', 'analyzing', 'pending'].includes(project.status)) return
    const t = setInterval(load, 2500)
    return () => clearInterval(t)
  }, [project, load])

  if (error) return <Alert variant="danger">{error}</Alert>
  if (!project) return <Spinner />

  const canEdit = project.role !== 'viewer'
  const reanalyze = async () => {
    try { setProject((await api.post(`/projects/${id}/analyze/`)).data) } catch (e) { setError(errorMessage(e)) }
  }
  const remove = async () => {
    if (!window.confirm(`Delete "${project.name}"?`)) return
    await api.delete(`/projects/${id}/`)
    nav('/')
  }
  const busy = ['cloning', 'analyzing', 'pending'].includes(project.status)

  return (
    <>
      <div className="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
        <div>
          <h3 className="mb-0">{project.name} <HealthBadge score={project.health_score} /></h3>
          <div className="small text-muted text-break">{project.repo_url}</div>
        </div>
        <div className="d-flex gap-2 align-items-center">
          <StatusBadge status={project.status} />
          {busy && <Spinner size="sm" />}
          {canEdit && <Button size="sm" variant="outline-primary" onClick={reanalyze} disabled={busy}>Re-analyze</Button>}
          {project.role === 'owner' && <Button size="sm" variant="outline-danger" onClick={remove}>Delete</Button>}
        </div>
      </div>
      {project.status === 'failed' && <Alert variant="danger">{project.error}</Alert>}
      {busy && <Alert variant="info">Cloning and analyzing the repository…</Alert>}
      <Tabs defaultActiveKey="overview" className="mb-3" mountOnEnter>
        <Tab eventKey="overview" title="Overview"><Overview project={project} /></Tab>
        <Tab eventKey="files" title="Files"><FilesTable projectId={id} version={project.analyzed_at} /></Tab>
        <Tab eventKey="chat" title="Ask AI"><Chat projectId={id} ready={project.status === 'ready'} /></Tab>
        {project.role === 'owner' && <Tab eventKey="members" title="Members"><Members projectId={id} /></Tab>}
      </Tabs>
    </>
  )
}
