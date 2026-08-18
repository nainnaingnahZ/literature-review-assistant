import IconBg from '@/assets/index/bg.png'
import IconSearch from '@/assets/index/search.svg'
import { Button } from 'antd'
import { useNavigate } from 'react-router-dom'
import styles from './index.module.scss'

export default function Index() {
  const navigate = useNavigate()
  const cards = [
    { title: '开始文献综述', desc: '同时检索学术网站与本地 RAG 文献库，生成可核验引用的主题式综述', href: '/chat' },
    { title: '管理综述项目', desc: '保存研究问题、文献筛选决定和证据矩阵', href: '/reviews' },
    { title: '建设本地文献库', desc: '上传 PDF、Word 等资料，作为综述写作的私有证据来源', href: '/knowledge' },
  ]
  return <div className={styles['index-page']}>
    <div className={styles.header}>
      <img className={styles.bg} src={IconBg} />
      <div className={styles.title}>高质量文献综述，从可核验的证据开始</div>
      <div className={styles.desc}>聚合 OpenAlex、Crossref、arXiv、PubMed 与本地知识库，完成检索、综合、审核和规范引用。</div>
      <Button type="primary" size="large" onClick={() => navigate('/chat')}>新建文献综述</Button>
    </div>
    <div className={styles['card-list']}>
      {cards.map(card => <div key={card.href} className={styles['card-item']} style={{ backgroundColor: '#eff6ff', color: '#1144ba', cursor: 'pointer' }} onClick={() => navigate(card.href)}>
        <div className={styles['card-item__icon']} style={{ borderColor: '#1144ba' }}><img src={IconSearch} /></div>
        <div className={styles['card-item__title']}>{card.title}</div><div className={styles['card-item__desc']}>{card.desc}</div>
      </div>)}
    </div>
  </div>
}
