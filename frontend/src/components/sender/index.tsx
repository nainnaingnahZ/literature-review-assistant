import IconFile from '@/assets/component/file.svg'
import IconSend from '@/assets/component/send.svg'
import { deviceActions, deviceState, SearchMode, AcademicSource, ReviewType } from '@/store/device'
import { Button, Input, Space, Dropdown, Checkbox, Tag, Select, InputNumber, Divider } from 'antd'
import { FileOutlined, LoadingOutlined, SyncOutlined, CheckCircleOutlined, SearchOutlined, DownOutlined } from '@ant-design/icons'
import classNames from 'classnames'
import { PropsWithChildren, useState, useRef, useEffect } from 'react'
import { useSnapshot } from 'valtio'
import { Attachment } from '@/api/session'
import { getKnowledgeBases, KnowledgeBase } from '@/api/knowledge'
import './index.scss'

export interface AttachmentInfo {
  id: string
  filename: string
  status: 'uploading' | 'pending' | 'processing' | 'completed' | 'failed'
  file?: File
}

export default function ComSender(
  props: PropsWithChildren<{
    className?: string
    loading?: boolean
    attachments?: AttachmentInfo[]
    onSend?: (value: string, attachmentIds?: string[]) => void | Promise<void>
    onStop?: () => void | Promise<void>
    onContract?: () => void
    onUploadAttachment?: (file: File) => Promise<Attachment | null>
    onRemoveAttachment?: (id: string) => void
  }>,
) {
  const {
    className,
    onSend,
    onStop,
    loading,
    attachments = [],
    onUploadAttachment,
    onRemoveAttachment,
    ...rest
  } = props
  const [value, setValue] = useState('')
  const device = useSnapshot(deviceState)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [knowledgeBases, setKnowledgeBases] = useState<KnowledgeBase[]>([])

  useEffect(() => {
    getKnowledgeBases().then(res => setKnowledgeBases(res.data)).catch(() => setKnowledgeBases([]))
  }, [])

  async function send() {
    if (loading) return
    if (!value && attachments.length === 0) return

    // 过滤出已完成的附件
    const completedAttachmentIds = attachments
      .filter(att => att.status === 'completed')
      .map(att => att.id)

    setValue('')
    await onSend?.(value, completedAttachmentIds.length > 0 ? completedAttachmentIds : undefined)
  }

  function handlePressEnter(e: any) {
    if (e.key === 'Enter') {
      if (e.shiftKey) {
        return
      } else {
        e.preventDefault()
        send()
      }
    }
  }

  function handleFileClick() {
    fileInputRef.current?.click()
  }

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const files = e.target.files
    if (!files || files.length === 0) return

    const file = files[0]
    if (onUploadAttachment) {
      await onUploadAttachment(file)
    }

    // 清空 input 以便可以重复选择同一文件
    e.target.value = ''
  }

  function getStatusColor(status: string) {
    switch (status) {
      case 'uploading':
      case 'pending':
      case 'processing':
        return 'processing'
      case 'completed':
        return 'success'
      case 'failed':
        return 'error'
      default:
        return 'default'
    }
  }

  function getStatusText(status: string) {
    switch (status) {
      case 'uploading':
        return '上传中'
      case 'pending':
        return '等待处理'
      case 'processing':
        return '处理中'
      case 'completed':
        return '就绪'
      case 'failed':
        return '失败'
      default:
        return ''
    }
  }

  return (
    <div className={classNames('com-sender', className)} {...rest}>
      {/* 附件列表 */}
      {attachments.length > 0 && (
        <div className="com-sender__attachments">
          {attachments.map((att) => (
            <Tag
              key={att.id}
              color={getStatusColor(att.status)}
              closable
              onClose={() => onRemoveAttachment?.(att.id)}
              className="com-sender__attachment-tag"
            >
              {att.status === 'uploading' ? (
                <LoadingOutlined style={{ marginRight: 4 }} />
              ) : att.status === 'pending' || att.status === 'processing' ? (
                <SyncOutlined spin style={{ marginRight: 4 }} />
              ) : att.status === 'completed' ? (
                <CheckCircleOutlined style={{ marginRight: 4 }} />
              ) : (
                <FileOutlined style={{ marginRight: 4 }} />
              )}
              <span className="attachment-filename">{att.filename}</span>
              <span className="attachment-status">({getStatusText(att.status)})</span>
            </Tag>
          ))}
        </div>
      )}

      <Input.TextArea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="按 Enter 发送，Shift + Enter 换行"
        autoSize={{ minRows: 2 }}
        autoFocus
        onPressEnter={handlePressEnter}
      />

      <div className="com-sender__actions">
        <Space className="com-sender__actions-left" size={12}>
          <input
            ref={fileInputRef}
            type="file"
            style={{ display: 'none' }}
            onChange={handleFileChange}
            accept=".pdf,.docx,.doc,.txt,.md,.html,.xlsx,.xls,.pptx,.ppt,.jpg,.jpeg,.png,.gif,.webp,.bmp,.py,.js,.ts,.json,.yaml,.yml,.xml,.csv"
          />
          <Button variant="text" color="default" onClick={handleFileClick}>
            <img src={IconFile} />
            附件
          </Button>

          <Dropdown
            trigger={['click']}
            dropdownRender={() => (
              <div className="com-sender__search-dropdown">
                <strong>文献综述检索配置</strong>
                <Checkbox
                  checked={(device.searchModes as SearchMode[]).includes('web')}
                  onChange={() => deviceActions.toggleSearchMode('web')}
                >
                  学术网站检索
                </Checkbox>
                <Checkbox
                  checked={(device.searchModes as SearchMode[]).includes('local')}
                  onChange={() => deviceActions.toggleSearchMode('local')}
                >
                  本地 RAG 知识库
                </Checkbox>
                {(device.searchModes as SearchMode[]).includes('local') && (
                  <Select
                    mode="multiple"
                    style={{ width: 320 }}
                    placeholder="选择一个或多个知识库"
                    value={[...device.literatureConfig.knowledgeBaseIds]}
                    options={knowledgeBases.map(kb => ({ label: `${kb.name} (${kb.document_count})`, value: kb.id }))}
                    onChange={knowledgeBaseIds => deviceActions.updateLiteratureConfig({ knowledgeBaseIds })}
                  />
                )}
                <Divider style={{ margin: '8px 0' }} />
                <div>学术数据源</div>
                {(['openalex', 'crossref', 'arxiv', 'pubmed'] as AcademicSource[]).map(source => (
                  <Checkbox
                    key={source}
                    checked={(device.literatureConfig.academicSources as readonly string[]).includes(source)}
                    onChange={() => deviceActions.toggleAcademicSource(source)}
                  >{source === 'openalex' ? 'OpenAlex' : source === 'crossref' ? 'Crossref' : source === 'arxiv' ? 'arXiv' : 'PubMed'}</Checkbox>
                ))}
                <Divider style={{ margin: '8px 0' }} />
                <Space direction="vertical" style={{ width: '100%' }}>
                  <Select
                    style={{ width: '100%' }}
                    value={device.literatureConfig.reviewType}
                    options={[
                      { value: 'narrative', label: '叙述性综述' },
                      { value: 'scoping', label: '范围综述' },
                      { value: 'systematic', label: '系统性综述' },
                    ]}
                    onChange={(reviewType: ReviewType) => deviceActions.updateLiteratureConfig({ reviewType })}
                  />
                  <Space>
                    <InputNumber placeholder="起始年份" min={1900} max={2100} value={device.literatureConfig.yearFrom} onChange={value => deviceActions.updateLiteratureConfig({ yearFrom: value || undefined })} />
                    <InputNumber placeholder="结束年份" min={1900} max={2100} value={device.literatureConfig.yearTo} onChange={value => deviceActions.updateLiteratureConfig({ yearTo: value || undefined })} />
                  </Space>
                  <Select
                    style={{ width: '100%' }}
                    value={device.literatureConfig.citationStyle}
                    options={[
                      { value: 'gbt7714', label: 'GB/T 7714' }, { value: 'apa', label: 'APA' },
                      { value: 'ieee', label: 'IEEE' }, { value: 'vancouver', label: 'Vancouver' },
                    ]}
                    onChange={citationStyle => deviceActions.updateLiteratureConfig({ citationStyle })}
                  />
                </Space>
              </div>
            )}
          >
            <Button
              type={(device.searchModes as SearchMode[]).length > 0 ? 'primary' : 'default'}
              ghost={(device.searchModes as SearchMode[]).length > 0}
              icon={<SearchOutlined />}
            >
              {(device.searchModes as SearchMode[]).length === 0 ? '综述检索' :
               (device.searchModes as SearchMode[]).length === 2 ? '学术库 + 本地库' :
               (device.searchModes as SearchMode[]).includes('web') ? '学术文献' : '本地文献库'}
              <DownOutlined style={{ fontSize: 10, marginLeft: 4 }} />
            </Button>
          </Dropdown>
        </Space>

        <Space className="com-sender__actions-right" size={12}>
          {loading ? (
            <Button
              color="default"
              variant="filled"
              shape="circle"
              onClick={onStop}
              className="com-sender__stop-btn"
              title="停止生成"
            >
              <span style={{
                display: 'inline-block',
                width: 12,
                height: 12,
                backgroundColor: '#ff4d4f',
                borderRadius: 2,
              }} />
            </Button>
          ) : (
            <Button
              color="default"
              variant="text"
              shape="circle"
              onClick={send}
            >
              <img src={IconSend} />
            </Button>
          )}
        </Space>
      </div>
    </div>
  )
}
