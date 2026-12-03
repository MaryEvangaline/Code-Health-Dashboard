import { Navigate, Route, Routes, Link } from 'react-router-dom'
import { Button, Container, Nav, Navbar, Spinner } from 'react-bootstrap'
import { useAuth } from './auth'
import AuthPage from './pages/AuthPage'
import Projects from './pages/Projects'
import ProjectPage from './pages/ProjectPage'

function Protected({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <Container className="py-5 text-center"><Spinner /></Container>
  return user ? children : <Navigate to="/login" replace />
}

export default function App() {
  const { user, logout } = useAuth()
  return (
    <>
      <Navbar bg="dark" data-bs-theme="dark" className="mb-4">
        <Container>
          <Navbar.Brand as={Link} to="/">Code Health</Navbar.Brand>
          <Nav className="ms-auto align-items-center">
            {user && (
              <>
                <Navbar.Text className="me-3">{user.username}</Navbar.Text>
                <Button size="sm" variant="outline-light" onClick={logout}>Log out</Button>
              </>
            )}
          </Nav>
        </Container>
      </Navbar>
      <Container className="pb-5">
        <Routes>
          <Route path="/login" element={<AuthPage mode="login" />} />
          <Route path="/register" element={<AuthPage mode="register" />} />
          <Route path="/" element={<Protected><Projects /></Protected>} />
          <Route path="/projects/:id" element={<Protected><ProjectPage /></Protected>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Container>
    </>
  )
}
