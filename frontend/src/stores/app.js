import { defineStore } from 'pinia'

export const useAppStore = defineStore('app', {
  state: () => {
    const now = new Date()
    const pad = (n) => String(n).padStart(2, '0')
    const timeStr = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`
    return {
      api: null,
      ready: false,
      filePath: '',
      outputHint: 'outputs',
      normalizedPath: '',
      lastOutput: '',
      allSheets: true,
      interval: '50',
      selectedSheet: '',
      analyzableSheets: [],
      converted: [],
      skipped: [],
      preview: { columns: [], rows: [] },
      quality: {
        total: 0,
        complete: 0,
        missing: 0,
        required: [],
        advice: '先导入 Excel 并整理标准表。',
      },
      summary: null,
      logs: [`[${timeStr}] 等待选择 Excel 文件。`],
      status: '准备就绪',
      processing: false,
      step: 'select',
      toast: null,
    }
  },
  getters: {
    canNormalize: (state) => Boolean(state.filePath) && !state.processing,
    canAnalyze: (state) =>
      Boolean(state.normalizedPath && state.selectedSheet) && !state.processing,
    completionRate: (state) => {
      if (!state.quality.total) return 0
      return Math.round((state.quality.complete / state.quality.total) * 100)
    },
  },
  actions: {
    bindApi(api) {
      this.api = api
      this.ready = true
    },
    setFilePath(path) {
      this.filePath = path || ''
      this.summary = null
      this.converted = []
      this.skipped = []
      this.preview = { columns: [], rows: [] }
      this.quality = {
        total: 0,
        complete: 0,
        missing: 0,
        required: [],
        advice: '选择文件后点击整理标准表。',
      }
      this.step = this.filePath ? 'normalize' : 'select'
    },
    pushLog(message) {
      if (!message) return
      const now = new Date()
      const pad = (n) => String(n).padStart(2, '0')
      const timeStr = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`
      this.logs.push(`[${timeStr}] ${message}`)
      if (this.logs.length > 160) {
        this.logs.splice(0, this.logs.length - 160)
      }
    },
    notify(message, type = 'info') {
      const id = Date.now()
      this.toast = { message, type, id }
      window.setTimeout(() => {
        if (this.toast?.id === id) {
          this.toast = null
        }
      }, 3200)
    },
    async loadSettings() {
      if (!this.api) return
      const settings = await this.api.get_settings()
      this.interval = String(settings.interval || this.interval || '50')
      this.allSheets = settings.all_sheets ?? settings.allSheets ?? this.allSheets
      if (settings.output_dir) {
        this.outputHint = settings.output_dir
      }
      const lastOutput = await this.api.get_last_output?.()
      if (lastOutput) {
        this.lastOutput = lastOutput
      }
    },
    async persistSettings() {
      await this.api?.save_settings?.({
        interval: this.interval,
        all_sheets: this.allSheets,
      })
    },
    async updateOutputHint() {
      if (!this.api || !this.filePath) return
      this.outputHint = await this.api.get_output_hint(this.filePath)
    },
    async chooseOutputFolder() {
      if (!this.api?.browse_output_folder) {
        this.openFolder()
        return
      }
      const folder = await this.api.browse_output_folder()
      if (folder) {
        this.outputHint = folder
        if (this.filePath) {
          await this.updateOutputHint()
        }
        this.notify('已更新输出目录', 'success')
      }
    },
    async chooseFile() {
      if (!this.api) return
      const path = await this.api.browse_file()
      if (path) {
        this.setFilePath(path)
        await this.updateOutputHint()
        this.notify('已选择 Excel 文件', 'success')
      }
    },
    async normalize() {
      if (!this.canNormalize || !this.api) return
      this.processing = true
      this.status = '正在整理标准表...'
      this.step = 'normalize'
      this.logs = []
      this.pushLog(`开始整理: ${this.filePath}`)
      await this.persistSettings()
      await this.api.normalize(this.filePath, this.allSheets, Number(this.interval) || 50)
    },
    async analyze() {
      if (!this.canAnalyze || !this.api) return
      this.processing = true
      this.status = '正在生成分析表...'
      this.step = 'analyze'
      await this.persistSettings()
      await this.api.analyze(this.selectedSheet, Number(this.interval) || 50)
    },
    async refreshSheets() {
      if (!this.api) return
      const sheets = await this.api.get_analyzable_sheets()
      this.analyzableSheets = sheets || []
      if (!this.selectedSheet || !this.analyzableSheets.includes(this.selectedSheet)) {
        this.selectedSheet = this.analyzableSheets[0] || ''
      }
    },
    async refreshQuality() {
      if (!this.api || !this.selectedSheet) return
      this.quality = await this.api.get_quality(this.selectedSheet)
    },
    async refreshPreview() {
      if (!this.api || !this.selectedSheet) return
      this.preview = await this.api.get_preview(this.selectedSheet, 80)
    },
    async refreshSummary() {
      if (!this.api?.get_sheet_summary || !this.selectedSheet) return
      const summary = await this.api.get_sheet_summary(this.selectedSheet)
      if (summary && Object.keys(summary).length) {
        this.summary = {
          ...summary,
          updated_at: new Date().toISOString(),
        }
      }
    },
    async refreshAfterSheetChange() {
      await Promise.all([this.refreshQuality(), this.refreshPreview(), this.refreshSummary()])
    },
    async handleBackendEvent(type, payload = {}) {
      if (type === 'log') {
        this.pushLog(payload.message)
        return
      }

      if (type === 'progress') {
        this.status = payload.status || this.status
        return
      }

      if (type === 'normalized') {
        this.processing = false
        this.status = payload.message || '整理完成'
        this.step = 'review'
        this.normalizedPath = payload.path || ''
        this.lastOutput = payload.path || this.lastOutput
        this.converted = payload.converted || []
        this.skipped = payload.skipped || []
        this.analyzableSheets = payload.sheets || []
        this.selectedSheet = this.analyzableSheets[0] || ''
        const ok = this.converted.length || payload.reused_existing
        this.notify(ok ? '标准表已就绪' : '没有识别到可整理工作表', ok ? 'success' : 'error')
        await this.refreshAfterSheetChange()
        return
      }

      if (type === 'analyzed') {
        this.processing = false
        this.status = payload.message || '分析完成'
        this.step = 'done'
        this.summary = payload.summary || null
        this.lastOutput = payload.output_path || this.lastOutput
        this.notify('分析表生成完成', 'success')
        return
      }

      if (type === 'error') {
        this.processing = false
        this.status = '处理失败'
        this.pushLog(payload.message)
        this.notify(payload.message || '处理失败', 'error')
      }
    },
    openResult() {
      const target = this.normalizedPath || this.lastOutput
      if (target) this.api?.open_file(target)
    },
    openFolder() {
      const target = this.normalizedPath || this.lastOutput || this.outputHint
      if (target) this.api?.open_folder(target)
    },
  },
})
