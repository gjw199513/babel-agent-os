const DB_NAME = 'agentos-local-cache'
const DB_VERSION = 1
const STORE_NAME = 'records'
const LOCAL_STORAGE_PREFIX = 'agentos-local-cache:v1:'

export const LocalCacheNamespace = {
  workflowDebug: 'workflow-debug',
  workflowMonitoring: 'workflow-monitoring',
  workflowCanvas: 'workflow-canvas',
  modelComparison: 'model-comparison',
  uiState: 'ui-state',
  workbenchPins: 'workbench-pins',
} as const

export interface LocalCacheSetOptions {
  scope?: string
  ttlMs?: number
  schemaVersion?: number
}

export interface LocalCacheListOptions {
  scopePrefix?: string
  limit?: number
  includeExpired?: boolean
}

export interface LocalCacheKeyParts {
  accountId?: string
  workspaceId?: string
  workflowId?: string
  versionId?: string
  nodeId?: string
  resourceType?: string
  resourceId?: string
}

export interface LocalCacheRecord<T = unknown> {
  key: string
  namespace: string
  scope: string
  value: T
  schemaVersion: number
  createdAt: number
  updatedAt: number
  expiresAt?: number
}

const now = () => Date.now()

const isExpired = (record: LocalCacheRecord) => {
  return Boolean(record.expiresAt && record.expiresAt <= now())
}

const toStorageKey = (namespace: string, key: string) => {
  return `${LOCAL_STORAGE_PREFIX}${namespace}:${key}`
}

const requestToPromise = <T>(request: IDBRequest<T>): Promise<T> => {
  return new Promise((resolve, reject) => {
    request.onerror = () => reject(request.error)
    request.onsuccess = () => resolve(request.result)
  })
}

const transactionToPromise = (transaction: IDBTransaction): Promise<void> => {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve()
    transaction.onerror = () => reject(transaction.error)
    transaction.onabort = () => reject(transaction.error)
  })
}

const isIndexedDBAvailable = () => {
  return typeof window !== 'undefined' && Boolean(window.indexedDB)
}

const getReadableFallbackStorages = () => {
  if (typeof window === 'undefined') return []
  return [window.localStorage, window.sessionStorage].filter(Boolean)
}

const trySetStorageItem = (key: string, value: string) => {
  const storages = getReadableFallbackStorages()
  for (const storage of storages) {
    try {
      storage.setItem(key, value)
      return true
    } catch {
      continue
    }
  }
  return false
}

const removeFallbackStorageItem = (key: string) => {
  getReadableFallbackStorages().forEach((storage) => {
    try {
      storage.removeItem(key)
    } catch {
      // Ignore storage cleanup failures.
    }
  })
}

class BrowserLocalCache {
  private dbPromise: Promise<IDBDatabase> | null = null
  private indexedDBFailed = false

  async get<T>(namespace: string, key: string, defaultValue: T | null = null): Promise<T | null> {
    const record = await this.getRecord<T>(namespace, key)
    return record ? record.value : defaultValue
  }

  async getRecord<T>(namespace: string, key: string): Promise<LocalCacheRecord<T> | null> {
    const record = this.canUseIndexedDB()
      ? await this.getIndexedDBRecord<T>(namespace, key)
      : this.getLocalStorageRecord<T>(namespace, key)

    if (!record) return null
    if (!isExpired(record)) return record

    await this.remove(namespace, key)
    return null
  }

  async set<T>(
    namespace: string,
    key: string,
    value: T,
    options: LocalCacheSetOptions = {},
  ): Promise<LocalCacheRecord<T>> {
    const existing = await this.getRecord<T>(namespace, key)
    const timestamp = now()
    const record: LocalCacheRecord<T> = {
      key,
      namespace,
      scope: options.scope || '',
      value,
      schemaVersion: options.schemaVersion || 1,
      createdAt: existing?.createdAt || timestamp,
      updatedAt: timestamp,
      expiresAt: options.ttlMs ? timestamp + options.ttlMs : undefined,
    }

    if (this.canUseIndexedDB()) {
      try {
        const db = await this.openDB()
        const transaction = db.transaction(STORE_NAME, 'readwrite')
        transaction.objectStore(STORE_NAME).put(record)
        await transactionToPromise(transaction)
        return record
      } catch {
        this.indexedDBFailed = true
      }
    }

    this.setLocalStorageRecord(record)
    return record
  }

  async remove(namespace: string, key: string): Promise<void> {
    if (this.canUseIndexedDB()) {
      try {
        const db = await this.openDB()
        const transaction = db.transaction(STORE_NAME, 'readwrite')
        transaction.objectStore(STORE_NAME).delete([namespace, key])
        await transactionToPromise(transaction)
        return
      } catch {
        this.indexedDBFailed = true
      }
    }

    removeFallbackStorageItem(toStorageKey(namespace, key))
  }

  async list<T>(
    namespace: string,
    options: LocalCacheListOptions = {},
  ): Promise<LocalCacheRecord<T>[]> {
    const records = this.canUseIndexedDB()
      ? await this.listIndexedDBRecords<T>(namespace)
      : this.listLocalStorageRecords<T>(namespace)

    const filtered = records
      .filter((record) => options.includeExpired || !isExpired(record))
      .filter((record) => !options.scopePrefix || record.scope.startsWith(options.scopePrefix))
      .sort((a, b) => b.updatedAt - a.updatedAt)

    return typeof options.limit === 'number' ? filtered.slice(0, options.limit) : filtered
  }

  async clear(namespace: string, scopePrefix?: string): Promise<void> {
    const records = await this.list(namespace, { scopePrefix, includeExpired: true })
    await Promise.all(records.map((record) => this.remove(record.namespace, record.key)))
  }

  async count(namespace: string, options: LocalCacheListOptions = {}): Promise<number> {
    const records = await this.list(namespace, options)
    return records.length
  }

  async pruneExpired(namespace?: string): Promise<number> {
    const records = namespace
      ? await this.list(namespace, { includeExpired: true })
      : await this.listAllRecords()
    const expired = records.filter(isExpired)
    await Promise.all(expired.map((record) => this.remove(record.namespace, record.key)))
    return expired.length
  }

  createScope(parts: LocalCacheKeyParts): string {
    return [
      parts.accountId && `account:${parts.accountId}`,
      parts.workspaceId && `workspace:${parts.workspaceId}`,
      parts.workflowId && `workflow:${parts.workflowId}`,
      parts.versionId && `version:${parts.versionId}`,
    ]
      .filter(Boolean)
      .join('/')
  }

  createKey(parts: LocalCacheKeyParts): string {
    return [
      parts.accountId,
      parts.workspaceId,
      parts.workflowId,
      parts.versionId,
      parts.nodeId,
      parts.resourceType,
      parts.resourceId,
    ]
      .filter(Boolean)
      .join(':')
  }

  private canUseIndexedDB() {
    return isIndexedDBAvailable() && !this.indexedDBFailed
  }

  private async openDB() {
    if (this.dbPromise) return this.dbPromise

    this.dbPromise = new Promise((resolve, reject) => {
      const request = window.indexedDB.open(DB_NAME, DB_VERSION)

      request.onerror = () => reject(request.error)
      request.onsuccess = () => resolve(request.result)
      request.onupgradeneeded = () => {
        const db = request.result
        const store = db.createObjectStore(STORE_NAME, { keyPath: ['namespace', 'key'] })
        store.createIndex('namespace', 'namespace', { unique: false })
        store.createIndex('scope', 'scope', { unique: false })
        store.createIndex('updatedAt', 'updatedAt', { unique: false })
        store.createIndex('expiresAt', 'expiresAt', { unique: false })
      }
      request.onblocked = () => reject(new Error('IndexedDB upgrade blocked'))
    })

    return this.dbPromise
  }

  private async getIndexedDBRecord<T>(
    namespace: string,
    key: string,
  ): Promise<LocalCacheRecord<T> | null> {
    try {
      const db = await this.openDB()
      const transaction = db.transaction(STORE_NAME, 'readonly')
      const request = transaction.objectStore(STORE_NAME).get([namespace, key])
      return ((await requestToPromise(request)) as LocalCacheRecord<T> | undefined) || null
    } catch {
      this.indexedDBFailed = true
      return this.getLocalStorageRecord<T>(namespace, key)
    }
  }

  private async listIndexedDBRecords<T>(namespace: string): Promise<LocalCacheRecord<T>[]> {
    try {
      const db = await this.openDB()
      const transaction = db.transaction(STORE_NAME, 'readonly')
      const index = transaction.objectStore(STORE_NAME).index('namespace')
      const request = index.getAll(namespace)
      return ((await requestToPromise(request)) as LocalCacheRecord<T>[] | undefined) || []
    } catch {
      this.indexedDBFailed = true
      return this.listLocalStorageRecords<T>(namespace)
    }
  }

  private async listAllRecords(): Promise<LocalCacheRecord[]> {
    if (this.canUseIndexedDB()) {
      try {
        const db = await this.openDB()
        const transaction = db.transaction(STORE_NAME, 'readonly')
        const request = transaction.objectStore(STORE_NAME).getAll()
        return ((await requestToPromise(request)) as LocalCacheRecord[] | undefined) || []
      } catch {
        this.indexedDBFailed = true
      }
    }

    return this.listLocalStorageRecords()
  }

  private getLocalStorageRecord<T>(namespace: string, key: string): LocalCacheRecord<T> | null {
    const storageKey = toStorageKey(namespace, key)
    for (const storage of getReadableFallbackStorages()) {
      const raw = storage.getItem(storageKey)
      if (!raw) continue

      try {
        return JSON.parse(raw) as LocalCacheRecord<T>
      } catch {
        removeFallbackStorageItem(storageKey)
        return null
      }
    }
    return null
  }

  private setLocalStorageRecord<T>(record: LocalCacheRecord<T>) {
    trySetStorageItem(toStorageKey(record.namespace, record.key), JSON.stringify(record))
  }

  private listLocalStorageRecords<T>(namespace?: string): LocalCacheRecord<T>[] {
    const records: LocalCacheRecord<T>[] = []
    getReadableFallbackStorages().forEach((storage) => {
      for (let index = 0; index < storage.length; index += 1) {
        const storageKey = storage.key(index)
        if (!storageKey?.startsWith(LOCAL_STORAGE_PREFIX)) continue
        if (namespace && !storageKey.startsWith(toStorageKey(namespace, ''))) continue

        const raw = storage.getItem(storageKey)
        if (!raw) continue

        try {
          records.push(JSON.parse(raw) as LocalCacheRecord<T>)
        } catch {
          removeFallbackStorageItem(storageKey)
        }
      }
    })
    return records
  }
}

export const localCache = new BrowserLocalCache()
