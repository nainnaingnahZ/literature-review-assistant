import IconHistory from '@/assets/layout/history.svg'
import IconHome from '@/assets/layout/home.svg'
import IconKnowledge from '@/assets/layout/knowledge.svg'
import IconNewChat from '@/assets/layout/newchat.svg'
import { useMemo, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { NavItem } from './nav-item'
import { SessionDrawer } from '@/components/session-drawer'
import './nav.scss'

export function Nav() {
  const { pathname } = useLocation()
  const [sessionDrawerOpen, setSessionDrawerOpen] = useState(false)
  const items = useMemo(() => [
    { key: 'home', label: '首页', icon: IconHome, href: '/' },
    { key: 'newchat', label: '新建文献综述', icon: IconNewChat, href: '/chat' },
    { key: 'reviews', label: '综述项目', icon: IconHistory, href: '/reviews' },
    { key: 'knowledge', label: '本地文献库', icon: IconKnowledge, href: '/knowledge' },
    { key: 'history', label: '写作历史', icon: IconHistory, href: '#', onClick: () => setSessionDrawerOpen(true) },
  ], [])

  return <>
    <div className="product-brand"><div className="product-brand__panel"><span className="product-brand__label">文献综述写作助手</span></div></div>
    <div className="base-layout-nav">
      {items.map(({ key, onClick, ...item }) => <NavItem key={key} {...item} active={pathname === item.href} onClick={onClick} />)}
    </div>
    <SessionDrawer open={sessionDrawerOpen} onClose={() => setSessionDrawerOpen(false)} />
  </>
}
