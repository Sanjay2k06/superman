import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import {
  FiBarChart2,
  FiChevronLeft,
  FiChevronRight,
  FiClipboard,
  FiClock,
  FiCode,
  FiFileText,
  FiHome,
  FiPieChart,
  FiShield,
  FiUser,
  FiUsers,
  FiVideo,
} from 'react-icons/fi'
import { useAuth } from '../context/AuthContext'

export default function Sidebar() {
  const { user } = useAuth()
  const isAdmin = Boolean(user?.is_admin || user?.is_staff)
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('sidebar_collapsed') === 'true')

  const toggleCollapse = () => {
    setCollapsed((prev) => {
      const next = !prev
      localStorage.setItem('sidebar_collapsed', String(next))
      return next
    })
  }

  const groups = [
    {
      title: 'Workspace',
      items: [
        { to: '/dashboard', label: 'Dashboard', icon: FiHome },
        { to: '/resume', label: 'Resume & RAG', icon: FiFileText },
      ],
    },
    {
      title: 'Assessments',
      items: [
        { to: '/interviews', label: 'AI Interviews', icon: FiVideo },
        { to: '/take-test', label: 'Aptitude & Tests', icon: FiClipboard },
        { to: '/coding', label: 'Coding Arena', icon: FiCode },
      ],
    },
    {
      title: 'Insights',
      items: [
        { to: '/results', label: 'Results & Reports', icon: FiBarChart2 },
        { to: '/history', label: 'History', icon: FiClock },
        { to: '/analytics', label: 'Analytics', icon: FiPieChart },
        { to: '/profile', label: 'Profile', icon: FiUser },
      ],
    },
  ]

  if (isAdmin) {
    groups.push({
      title: 'Administration',
      items: [
        { to: '/admin-console', label: 'Admin Console', icon: FiShield },
        { to: '/admin-users', label: 'Users & Students', icon: FiUsers },
      ],
    })
  }

  return (
    <aside
      className={`hidden md:flex flex-col justify-between bg-white border-r border-slate-200/90 min-h-[calc(100vh-64px)] py-5 shrink-0 transition-all duration-200 ${collapsed ? 'w-[76px] px-2.5' : 'w-64 px-3.5'
        }`}
    >
      <div className="space-y-6">
        <div className={`flex items-center ${collapsed ? 'justify-center' : 'justify-between px-2'}`}>
          {!collapsed && (
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Navigation</span>
          )}
          <button
            type="button"
            onClick={toggleCollapse}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 transition"
          >
            {collapsed ? <FiChevronRight className="w-4 h-4" /> : <FiChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        {groups.map((group) => (
          <div key={group.title}>
            {!collapsed && (
              <p className="px-3 mb-2 text-[11px] font-bold uppercase tracking-wider text-slate-400">
                {group.title}
              </p>
            )}
            <div className="space-y-1">
              {group.items.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  title={collapsed ? label : undefined}
                  aria-label={label}
                  className={({ isActive }) =>
                    `flex items-center ${collapsed ? 'justify-center px-2.5' : 'gap-3 px-3.5'} py-2.5 rounded-xl text-sm transition-all ${isActive
                      ? 'bg-primary-600 text-white font-semibold shadow-sm shadow-primary-600/20'
                      : 'text-slate-600 font-medium hover:bg-slate-100 hover:text-slate-900'
                    }`
                  }
                >
                  <Icon className="w-[18px] h-[18px] shrink-0" />
                  {!collapsed && <span className="truncate">{label}</span>}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </div>

      {!collapsed ? (
        <div className="mx-1 p-3.5 rounded-2xl bg-slate-50 border border-slate-200/80">
          <p className="text-sm font-bold text-slate-800 truncate">{user?.first_name || user?.username}</p>
          <p className="text-xs text-slate-500 truncate mt-0.5">{user?.email}</p>
          <span className="inline-block mt-2.5 text-[11px] font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-primary-50 text-primary-700 border border-primary-100">
            {isAdmin ? 'Admin Access' : 'Candidate'}
          </span>
        </div>
      ) : (
        <div
          title={`${user?.first_name || user?.username} (${user?.email})`}
          className="mx-auto w-10 h-10 rounded-xl bg-primary-50 border border-primary-100 text-primary-700 font-bold text-sm flex items-center justify-center"
        >
          {(user?.first_name?.[0] || user?.username?.[0] || 'U').toUpperCase()}
        </div>
      )}
    </aside>
  )
}
