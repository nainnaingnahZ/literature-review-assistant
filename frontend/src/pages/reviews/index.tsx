import { createReviewProject, deleteReviewProject, getReviewProjects, ReviewProject } from '@/api/literature'
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons'
import { Button, Card, Empty, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Statistic, Tag, Typography, message } from 'antd'
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

const { Paragraph, Text, Title } = Typography
const reviewLabels = { narrative: '叙述性综述', scoping: '范围综述', systematic: '系统性综述' }

export default function ReviewProjectsPage() {
  const navigate = useNavigate()
  const [projects, setProjects] = useState<ReviewProject[]>([])
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(false)
  const [form] = Form.useForm()

  const load = useCallback(async () => {
    setLoading(true)
    try { setProjects((await getReviewProjects()).data) } finally { setLoading(false) }
  }, [])
  useEffect(() => { void load() }, [load])

  const create = async (values: any) => {
    const { academic_sources, year_from, year_to, languages, citation_style, inclusion_criteria, exclusion_criteria, ...project } = values
    await createReviewProject({ ...project, config: { academic_sources, year_from, year_to, languages, citation_style, inclusion_criteria, exclusion_criteria } })
    message.success('综述协议已创建')
    setOpen(false); form.resetFields(); await load()
  }

  const remove = async (id: string) => {
    await deleteReviewProject(id); message.success('综述项目已删除'); await load()
  }

  return <div style={{ padding: 32, maxWidth: 1180, margin: '0 auto' }}>
    <Space style={{ width: '100%', justifyContent: 'space-between' }} align="start">
      <div><Title level={2}>综述项目</Title><Paragraph type="secondary">用预先定义的协议管理研究问题、检索边界、文献筛选和证据提取。</Paragraph></div>
      <Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>新建综述协议</Button>
    </Space>

    {!loading && !projects.length ? <Empty description="还没有综述项目" /> : <Space direction="vertical" size={16} style={{ width: '100%' }}>
      {projects.map(project => <Card key={project.id} hoverable>
        <Space style={{ width: '100%', justifyContent: 'space-between' }} align="start">
          <div style={{ flex: 1 }}>
            <Space><Title level={4} style={{ margin: 0 }}>{project.title}</Title><Tag color="blue">{reviewLabels[project.review_type]}</Tag><Tag>{project.status}</Tag></Space>
            <Paragraph style={{ marginTop: 10 }}>{project.research_question}</Paragraph>
            <Space size={28}>
              <Statistic title="候选文献" value={project.screening?.total || 0} valueStyle={{ fontSize: 18 }} />
              <Statistic title="已纳入" value={project.screening?.included || 0} valueStyle={{ fontSize: 18 }} />
              <Statistic title="证据条目" value={project.evidence_count || 0} valueStyle={{ fontSize: 18 }} />
            </Space>
          </div>
          <Space direction="vertical">
            <Button type="primary" onClick={() => navigate(`/reviews/${project.id}`)}>筛选与证据工作台</Button>
            <Button onClick={() => navigate(`/chat?project=${project.id}`)}>开始 DeepResearch 写作</Button>
            <Popconfirm title="删除该综述项目及其筛选记录？" onConfirm={() => remove(project.id)}><Button danger type="text" icon={<DeleteOutlined />}>删除</Button></Popconfirm>
          </Space>
        </Space>
      </Card>)}
    </Space>}

    <Modal title="新建综述协议" open={open} footer={null} width={720} onCancel={() => setOpen(false)}>
      <Form form={form} layout="vertical" onFinish={create} initialValues={{ review_type: 'narrative', academic_sources: ['openalex', 'crossref'], languages: ['zh', 'en'], citation_style: 'gbt7714' }}>
        <Form.Item name="title" label="项目名称" rules={[{ required: true }]}><Input placeholder="例如：生成式 AI 辅助学习研究综述" /></Form.Item>
        <Form.Item name="research_question" label="核心研究问题" rules={[{ required: true }]}><Input.TextArea rows={3} placeholder="明确研究对象、现象、关系或效果，以及预期回答的问题" /></Form.Item>
        <Space wrap align="start">
          <Form.Item name="review_type" label="综述类型"><Select style={{ width: 180 }} options={Object.entries(reviewLabels).map(([value, label]) => ({ value, label }))} /></Form.Item>
          <Form.Item name="academic_sources" label="学术数据源"><Select mode="multiple" style={{ width: 260 }} options={['openalex','crossref','arxiv','pubmed'].map(value => ({ value, label: value }))} /></Form.Item>
          <Form.Item name="citation_style" label="引用格式"><Select style={{ width: 150 }} options={['gbt7714','apa','ieee','vancouver'].map(value => ({ value, label: value.toUpperCase() }))} /></Form.Item>
        </Space>
        <Space align="start"><Form.Item name="year_from" label="起始年份"><InputNumber /></Form.Item><Form.Item name="year_to" label="结束年份"><InputNumber /></Form.Item><Form.Item name="languages" label="语言"><Select mode="tags" style={{ width: 220 }} /></Form.Item></Space>
        <Form.Item name="inclusion_criteria" label="纳入标准"><Select mode="tags" tokenSeparators={[',']} placeholder="输入后回车，可添加多条" /></Form.Item>
        <Form.Item name="exclusion_criteria" label="排除标准"><Select mode="tags" tokenSeparators={[',']} placeholder="输入后回车，可添加多条" /></Form.Item>
        <Text type="secondary">系统将在 DeepResearch 和人工筛选工作台中复用这份协议。</Text>
        <Button type="primary" htmlType="submit" block style={{ marginTop: 18 }}>创建综述项目</Button>
      </Form>
    </Modal>
  </div>
}
