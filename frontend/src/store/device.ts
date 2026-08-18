import storage from './storage'
import proxyWithPersist, { PersistStrategy } from './valtio-persist'

// 搜索模式类型
export type SearchMode = 'web' | 'local'
export type AcademicSource = 'openalex' | 'crossref' | 'arxiv' | 'pubmed'
export type ReviewType = 'narrative' | 'scoping' | 'systematic'

const state = proxyWithPersist({
  name: 'device',
  version: 1,
  getStorage: () => storage,
  persistStrategies: {
    searchModes: PersistStrategy.SingleFile,
    literatureConfig: PersistStrategy.SingleFile,
  },
  migrations: {},

  initialState: {
    chatting: false,
    // 搜索模式: 'web' = 深度搜索(网络), 'local' = 本地知识库
    searchModes: [] as SearchMode[],
    literatureConfig: {
      projectId: undefined as string | undefined,
      knowledgeBaseIds: [] as string[],
      academicSources: ['openalex', 'crossref'] as AcademicSource[],
      reviewType: 'narrative' as ReviewType,
      yearFrom: undefined as number | undefined,
      yearTo: undefined as number | undefined,
      languages: ['zh', 'en'] as string[],
      citationStyle: 'gbt7714' as 'gbt7714' | 'apa' | 'ieee' | 'vancouver',
      inclusionCriteria: [] as string[],
      exclusionCriteria: [] as string[],
    },
  },
})

const actions = {
  setChatting(chatting: boolean) {
    state.chatting = chatting
  },
  setSearchModes(modes: SearchMode[]) {
    state.searchModes = modes
  },
  toggleSearchMode(mode: SearchMode) {
    const currentModes = state.searchModes as SearchMode[]
    if (currentModes.includes(mode)) {
      state.searchModes = currentModes.filter(m => m !== mode)
    } else {
      state.searchModes = [...currentModes, mode]
    }
  },
  updateLiteratureConfig(config: Partial<typeof state.literatureConfig>) {
    state.literatureConfig = { ...state.literatureConfig, ...config }
  },
  toggleAcademicSource(source: AcademicSource) {
    const current = state.literatureConfig.academicSources as AcademicSource[]
    state.literatureConfig.academicSources = current.includes(source)
      ? current.filter(item => item !== source)
      : [...current, source]
  },
  // 兼容旧代码
  get useDeepsearch() {
    return (state.searchModes as SearchMode[]).includes('web')
  },
  get useLocalKb() {
    return (state.searchModes as SearchMode[]).includes('local')
  },
}

export const deviceState = state
export const deviceActions = actions
