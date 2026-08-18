import { addCandidate, addEvidence, decideCandidate, exportProjectDocx, getCandidates, getEvidenceMatrix, getReviewProject, ReviewProject, searchLiterature } from '@/api/literature'
import { DownloadOutlined, PlusOutlined, SearchOutlined } from '@ant-design/icons'
import { Button, Card, Descriptions, Form, Input, InputNumber, Modal, Select, Space, Statistic, Table, Tabs, Tag, Typography, message } from 'antd'
import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'

const { Paragraph, Text, Title } = Typography
const decisionColor: Record<string, string> = { included: 'green', excluded: 'red', maybe: 'orange', pending: 'default' }

export default function ReviewProjectDetailPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const [project, setProject] = useState<ReviewProject>()
  const [query, setQuery] = useState('')
  const [sources, setSources] = useState(['openalex', 'crossref'])
  const [yearFrom, setYearFrom] = useState<number>()
  const [yearTo, setYearTo] = useState<number>()
  const [results, setResults] = useState<any[]>([])
  const [candidates, setCandidates] = useState<any[]>([])
  const [matrix, setMatrix] = useState<any[]>([])
  const [searching, setSearching] = useState(false)
  const [evidenceCandidate, setEvidenceCandidate] = useState<any>()
  const [form] = Form.useForm()

  const load = useCallback(async () => {
    const [projectResult, candidatesResult, matrixResult] = await Promise.all([
      getReviewProject(id), getCandidates(id), getEvidenceMatrix(id),
    ])
    setProject(projectResult.data); setCandidates(candidatesResult.data); setMatrix((matrixResult.data as any).rows || [])
    const config = projectResult.data.config || {}
    setQuery(projectResult.data.research_question)
    setSources((config.academic_sources as string[]) || ['openalex', 'crossref'])
    setYearFrom(config.year_from as number | undefined); setYearTo(config.year_to as number | undefined)
  }, [id])
  useEffect(() => { void load() }, [load])

  const search = async () => {
    if (!query.trim()) return
    setSearching(true)
    try {
      const { data } = await searchLiterature({ query, sources, year_from: yearFrom, year_to: yearTo, languages: project?.config.languages || ['zh', 'en'], citation_style: project?.config.citation_style || 'gbt7714' })
      setResults(data.results)
    } finally { setSearching(false) }
  }

  const add = async (result: any) => { await addCandidate(id, result.scholarly); message.success('已加入候选文献'); await load() }
  const decide = async (candidate: any, decision: string) => {
    const reason = decision === 'excluded' ? window.prompt('请输入与排除标准对应的理由') || undefined : undefined
    await decideCandidate(candidate.id, decision, reason); await load()
  }
  const saveEvidence = async (values: any) => {
    await addEvidence(evidenceCandidate.id, values); message.success('证据已保存'); setEvidenceCandidate(undefined); form.resetFields(); await load()
  }
  const downloadDocx = async () => {
    const { data } = await exportProjectDocx(id)
    const url = URL.createObjectURL(data); const link = document.createElement('a'); link.href = url; link.download = `${project?.title || 'literature-review'}.docx`; link.click(); URL.revokeObjectURL(url)
  }

  const searchColumns = [
    { title: '文献', render: (_: any, row: any) => <div><b>{row.scholarly?.title}</b><div><Text type="secondary">{(row.scholarly?.authors || []).join(', ')} · {row.scholarly?.year || '年份未知'} · {row.scholarly?.venue || row.scholarly?.source}</Text></div></div> },
    { title: '治理标记', width: 180, render: (_: any, row: any) => <Space wrap>{row.scholarly?.peer_reviewed && <Tag color="blue">同行评审</Tag>}{row.scholarly?.is_open_access && <Tag color="green">开放获取</Tag>}{row.scholarly?.is_retracted && <Tag color="red">已撤稿</Tag>}</Space> },
    { title: '操作', width: 110, render: (_: any, row: any) => <Button icon={<PlusOutlined />} disabled={row.scholarly?.is_retracted} onClick={() => add(row)}>候选</Button> },
  ]
  const candidateColumns = [
    { title: '文献', render: (_: any, row: any) => <div><b>{row.work.title}</b><div><Text type="secondary">{(row.work.authors || []).join(', ')} · {row.work.year || '年份未知'}</Text></div></div> },
    { title: '决定', width: 100, render: (_: any, row: any) => <Tag color={decisionColor[row.decision]}>{row.decision}</Tag> },
    { title: '证据', width: 80, dataIndex: 'evidence_count' },
    { title: '操作', width: 330, render: (_: any, row: any) => <Space wrap><Button size="small" onClick={() => decide(row, 'included')}>纳入</Button><Button size="small" danger onClick={() => decide(row, 'excluded')}>排除</Button><Button size="small" onClick={() => decide(row, 'maybe')}>待定</Button><Button size="small" onClick={() => setEvidenceCandidate(row)}>提取证据</Button></Space> },
  ]
  const matrixColumns = [
    { title: '文献', dataIndex: ['work', 'title'], width: 260 },
    { title: '决定', dataIndex: 'decision', width: 90, render: (value: string) => <Tag color={decisionColor[value]}>{value}</Tag> },
    { title: '证据条目', render: (_: any, row: any) => row.evidence?.length ? <Space direction="vertical">{row.evidence.map((item: any) => <Card key={item.id} size="small"><Tag>{item.theme}</Tag><Tag>{item.type}</Tag>{item.content}{item.page && <Text type="secondary"> · 第 {item.page} 页</Text>}</Card>)}</Space> : <Text type="secondary">尚未提取</Text> },
  ]

  const protocol = project?.config || {}
  return <div style={{ padding: 32, maxWidth: 1280, margin: '0 auto' }}>
    <Space style={{ width: '100%', justifyContent: 'space-between' }} align="start">
      <div><Title level={2}>{project?.title || '文献筛选与证据工作台'}</Title><Paragraph>{project?.research_question}</Paragraph></div>
      <Space><Button onClick={() => navigate(`/chat?project=${id}`)}>开始 DeepResearch 写作</Button><Button icon={<DownloadOutlined />} onClick={downloadDocx}>导出 Word</Button></Space>
    </Space>
    <Space size={28} style={{ marginBottom: 20 }}><Statistic title="候选文献" value={project?.screening?.total || 0} /><Statistic title="已纳入" value={project?.screening?.included || 0} /><Statistic title="已排除" value={project?.screening?.excluded || 0} /><Statistic title="证据条目" value={project?.evidence_count || 0} /></Space>
    <Tabs items={[
      { key: 'protocol', label: '综述协议', children: <Card><Descriptions column={2} bordered size="small" items={[
        { key: 'type', label: '综述类型', children: project?.review_type }, { key: 'sources', label: '数据源', children: (protocol.academic_sources as string[] || []).join(', ') },
        { key: 'years', label: '年份范围', children: `${protocol.year_from || '不限'}—${protocol.year_to || '不限'}` }, { key: 'languages', label: '语言', children: (protocol.languages as string[] || []).join(', ') },
        { key: 'include', label: '纳入标准', children: (protocol.inclusion_criteria as string[] || []).join('；') || '未设置' }, { key: 'exclude', label: '排除标准', children: (protocol.exclusion_criteria as string[] || []).join('；') || '未设置' },
      ]} /></Card> },
      { key: 'search', label: `学术检索 (${results.length})`, children: <><Card><Space wrap><Input style={{ width: 420 }} value={query} onChange={event => setQuery(event.target.value)} onPressEnter={search} placeholder="中英文检索词或研究问题" /><Select mode="multiple" style={{ width: 300 }} value={sources} onChange={setSources} options={['openalex','crossref','arxiv','pubmed'].map(value => ({ value, label: value }))} /><InputNumber placeholder="起始年份" value={yearFrom} onChange={value => setYearFrom(value || undefined)} /><InputNumber placeholder="结束年份" value={yearTo} onChange={value => setYearTo(value || undefined)} /><Button type="primary" icon={<SearchOutlined />} loading={searching} onClick={search}>检索</Button></Space></Card><Table rowKey={(row: any) => row.scholarly?.canonical_key || row.scholarly?.source_id || row.url} columns={searchColumns} dataSource={results} pagination={{ pageSize: 10 }} /></> },
      { key: 'screen', label: `筛选 (${candidates.length})`, children: <Table rowKey="id" columns={candidateColumns} dataSource={candidates} /> },
      { key: 'matrix', label: `证据矩阵 (${matrix.length})`, children: <Table rowKey="candidate_id" columns={matrixColumns} dataSource={matrix} pagination={false} /> },
    ]} />
    <Modal title={`提取证据：${evidenceCandidate?.work?.title || ''}`} open={!!evidenceCandidate} footer={null} onCancel={() => setEvidenceCandidate(undefined)}>
      <Form form={form} layout="vertical" onFinish={saveEvidence} initialValues={{ evidence_type: 'finding', confidence: 70 }}>
        <Form.Item name="theme" label="主题" rules={[{ required: true }]}><Input /></Form.Item><Form.Item name="evidence_type" label="证据类型"><Select options={['finding','method','sample','limitation','conflict'].map(value => ({ value }))} /></Form.Item><Form.Item name="content" label="证据摘要" rules={[{ required: true }]}><Input.TextArea rows={3} /></Form.Item><Form.Item name="quote" label="原文摘录"><Input.TextArea rows={2} /></Form.Item><Space><Form.Item name="page" label="页码"><Input /></Form.Item><Form.Item name="section" label="章节"><Input /></Form.Item><Form.Item name="confidence" label="置信度"><InputNumber min={0} max={100} /></Form.Item></Space><Button type="primary" htmlType="submit" block>保存证据</Button>
      </Form>
    </Modal>
  </div>
}
