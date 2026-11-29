import { FiShield, FiUsers } from 'react-icons/fi'
import { useAuth } from '../context/AuthContext'
import AdminUsersDirectory from '../components/admin/AdminUsersDirectory'
import { PageHeader, StatusBadge } from '../components/ui/DesignSystem'

export default function AdminUsers() {
  const { user } = useAuth()
  const isAdmin = Boolean(user?.is_admin || user?.is_staff)

  if (!isAdmin) {
    return (
      <div className="surface-card p-10 text-center space-y-2 max-w-xl mx-auto mt-10">
        <FiShield className="w-10 h-10 text-rose-500 mx-auto" />
        <h2 className="text-xl font-bold text-slate-900">Administrator Access Required</h2>
        <p className="text-sm text-slate-500">
          Only platform administrators can view registered students, uploaded documents, and test records.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Administration · Users & Assessment Records"
        title="Users, Students, Documents & Tests"
        description="Inspect all registered accounts, download or preview student uploaded resumes, review JD match checks, and audit completed aptitude tests, coding sessions, and mock interviews."
        actions={
          <StatusBadge variant="info" dot>
            <FiUsers className="w-3.5 h-3.5" /> Live Directory
          </StatusBadge>
        }
      />
      <AdminUsersDirectory />
    </div>
  )
}
