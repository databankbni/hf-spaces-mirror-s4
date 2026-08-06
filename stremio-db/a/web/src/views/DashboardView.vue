<script setup lang="ts">
import { ref, computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { adminApi } from '@/lib/api'
import RefreshButton from '@/components/RefreshButton.vue'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { Checkbox } from '@/components/ui/checkbox'
import { Button } from '@/components/ui/button'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog'
import { Loader2, Trash2, RefreshCw, ChevronDown, ChevronRight, ArrowLeft } from 'lucide-vue-next'

// --- Dashboard stats ---
interface Stats {
  total_images: number
  total_api_keys: number
  mem_cache_entries: number
  id_cache_entries: number
  ratings_cache_entries: number
  image_mem_cache_mb: number
}

const { data: stats, isPending, isFetching, refetch } = useQuery<Stats>({
  queryKey: ['admin', 'stats'],
  queryFn: async () => {
    const res = await adminApi.getStats()
    if (!res.ok) throw new Error('Failed to fetch stats')
    return res.json()
  },
})

const cards = [
  { key: 'total_images', label: 'Total Images' },
  { key: 'total_api_keys', label: 'API Keys' },
  { key: 'mem_cache_entries', label: 'Memory Cache Entries' },
  { key: 'id_cache_entries', label: 'ID Cache Entries' },
  { key: 'ratings_cache_entries', label: 'Ratings Cache Entries' },
  { key: 'image_mem_cache_mb', label: 'Image Cache (MB)' },
] as const

// --- Purge (merged from the former standalone Purge tab) ---
interface CatalogEntry {
  account_label: string
  addon_name: string
  transport_url: string
  catalog_id: string
  catalog_type: string
  catalog_name: string
}
interface PurgeSourcesResponse {
  catalogs: CatalogEntry[]
  library_accounts: string[]
}
interface LibraryAuditItem {
  account_label: string
  id: string
  name: string
  item_type: string
  poster: string
  origin: string
}
interface LibraryAuditResponse {
  items: LibraryAuditItem[]
}
interface LibraryRefreshResult {
  id: string
  name: string
  success: boolean
  error: string | null
}
interface LibraryRefreshResponse {
  results: LibraryRefreshResult[]
  refreshed: number
}
const ORIGIN_LABELS: Record<string, string> = {
  opdb: 'OPDB (current)',
  rpdb_free: 'RPDB free-key (stale)',
  cinemeta: 'Cinemeta (stale)',
  tmdb_raw: 'Raw TMDB (stale)',
  amazon: 'Amazon CDN (stale)',
  none: 'No poster',
  other: 'Other / unrecognized',
}

const { data: purgeData, isPending: purgePending, isFetching: purgeFetching, refetch: refetchPurge } = useQuery<PurgeSourcesResponse>({
  queryKey: ['admin', 'purge-sources'],
  queryFn: async () => {
    const res = await adminApi.getPurgeSources()
    if (!res.ok) throw new Error('Failed to fetch purge sources')
    return res.json()
  },
})

const {
  data: auditData,
  isPending: auditPending,
  isFetching: auditFetching,
  refetch: refetchAudit,
} = useQuery<LibraryAuditResponse>({
  queryKey: ['admin', 'library-audit'],
  queryFn: async () => {
    const res = await adminApi.getLibraryAudit()
    if (!res.ok) throw new Error('Failed to fetch library audit')
    return res.json()
  },
})

function refreshPurgeSection() {
  refetchPurge()
  refetchAudit()
}

const confirmOpen = ref(false)
const confirmLabel = ref('')
const confirmAction = ref<null | (() => Promise<void>)>(null)
const purging = ref(false)
const resultMessage = ref('')

function askConfirm(label: string, action: () => Promise<void>) {
  confirmLabel.value = label
  confirmAction.value = action
  resultMessage.value = ''
  confirmOpen.value = true
}

async function runConfirmed() {
  if (!confirmAction.value) return
  purging.value = true
  try {
    await confirmAction.value()
  } finally {
    purging.value = false
  }
}

function purgeCatalog(entry: CatalogEntry) {
  askConfirm(`${entry.addon_name} — ${entry.catalog_name}`, async () => {
    const res = await adminApi.runPurgeCatalog(entry.transport_url, entry.catalog_id, entry.catalog_type)
    const body = await res.json()
    resultMessage.value = res.ok
      ? `Purged ${body.purged} cache ${body.purged === 1 ? 'entry' : 'entries'}.`
      : `Error: ${body.error || 'purge failed'}`
  })
}

function purgeLibrary(accountLabel: string) {
  askConfirm(`Library — ${accountLabel}`, async () => {
    const res = await adminApi.runPurgeLibrary(accountLabel)
    const body = await res.json()
    resultMessage.value = res.ok
      ? `Purged ${body.purged} cache ${body.purged === 1 ? 'entry' : 'entries'}.`
      : `Error: ${body.error || 'purge failed'}`
  })
}

// --- Account selection: dropdown collapses to fixed label + back arrow ---
const selectedAccount = ref<string | null>(null)

const accountLabels = computed<string[]>(() => {
  const set = new Set<string>()
  if (purgeData.value) {
    for (const c of purgeData.value.catalogs) set.add(c.account_label)
    for (const l of purgeData.value.library_accounts) set.add(l)
  }
  return Array.from(set)
})

function isLibraryAccount(account: string) {
  return purgeData.value?.library_accounts.includes(account) ?? false
}

interface AddonGroup {
  addonName: string
  catalogs: CatalogEntry[]
}

function addonGroupsFor(account: string): AddonGroup[] {
  if (!purgeData.value) return []
  const groups = new Map<string, CatalogEntry[]>()
  for (const c of purgeData.value.catalogs) {
    if (c.account_label !== account) continue
    if (!groups.has(c.addon_name)) groups.set(c.addon_name, [])
    groups.get(c.addon_name)!.push(c)
  }
  return Array.from(groups.entries()).map(([addonName, catalogs]) => ({ addonName, catalogs }))
}

const expandedCatalogGroups = ref<Set<string>>(new Set())
function toggleCatalogGroup(key: string) {
  if (expandedCatalogGroups.value.has(key)) {
    expandedCatalogGroups.value.delete(key)
  } else {
    expandedCatalogGroups.value.add(key)
  }
}

interface OriginGroup {
  key: string
  label: string
  accountLabel: string
  origin: string
  items: LibraryAuditItem[]
}
const staleGroups = computed<OriginGroup[]>(() => {
  if (!auditData.value) return []
  const groups = new Map<string, OriginGroup>()
  for (const item of auditData.value.items) {
    const key = `${item.account_label}__${item.origin}`
    if (!groups.has(key)) {
      groups.set(key, {
        key,
        label: ORIGIN_LABELS[item.origin] ?? item.origin,
        accountLabel: item.account_label,
        origin: item.origin,
        items: [],
      })
    }
    groups.get(key)!.items.push(item)
  }
  return Array.from(groups.values()).sort((a, b) => b.items.length - a.items.length)
})

function staleGroupsFor(account: string) {
  return staleGroups.value.filter((g) => g.accountLabel === account)
}

function hasLibraryCard(account: string) {
  return isLibraryAccount(account) || staleGroupsFor(account).length > 0
}

const expandedGroups = ref<Set<string>>(new Set())
function toggleGroup(key: string) {
  if (expandedGroups.value.has(key)) {
    expandedGroups.value.delete(key)
  } else {
    expandedGroups.value.add(key)
  }
}

const selectedIds = ref<Set<string>>(new Set())
function toggleSelected(id: string) {
  if (selectedIds.value.has(id)) {
    selectedIds.value.delete(id)
  } else {
    selectedIds.value.add(id)
  }
}
function selectAllInGroup(group: OriginGroup) {
  for (const item of group.items) selectedIds.value.add(item.id)
}
function deselectAllInGroup(group: OriginGroup) {
  for (const item of group.items) selectedIds.value.delete(item.id)
}
function isGroupFullySelected(group: OriginGroup) {
  return group.items.every((i) => selectedIds.value.has(i.id))
}
function selectedCountInGroup(group: OriginGroup) {
  return group.items.filter((i) => selectedIds.value.has(i.id)).length
}

const refreshConfirmOpen = ref(false)
const refreshResults = ref<LibraryRefreshResult[]>([])
const refreshSummary = ref('')
const refreshing = ref(false)
const pendingRefreshGroup = ref<OriginGroup | null>(null)

// --- Settings-staleness check: compares each Library item's expected
// cache_key under CURRENT settings against what actually exists in
// image_meta. Missing = rendered under old settings (or never rendered).
// Approximate: predicted ratings suffix assumes all sources available.
const settingsStaleIds = ref<Set<string>>(new Set())
const settingsNotRenderedIds = ref<Set<string>>(new Set())
const checkingStaleness = ref(false)
const stalenessChecked = ref(false)

async function checkSettingsStaleness(account: string) {
  checkingStaleness.value = true
  stalenessChecked.value = false
  try {
    const token = localStorage.getItem('token') ?? ''
    const keysRes = await fetch('/api/keys', { headers: { Authorization: `Bearer ${token}` } })
    const keys = await keysRes.json()
    const keyList = Array.isArray(keys) ? keys : (keys.items ?? [])
    const keyId = keyList[0]?.id
    if (keyId == null) {
      resultMessage.value = 'No API key found to check settings against.'
      return
    }
    const res = await fetch(
      `/api/admin/library/staleness?account_label=${encodeURIComponent(account)}&key_id=${keyId}`,
      { headers: { Authorization: `Bearer ${token}` } },
    )
    const body = await res.json()
    if (!res.ok) {
      resultMessage.value = `Error: ${body.error || 'staleness check failed'}`
      return
    }
    const statusItems = body.items as { id: string; status: string }[]
    settingsStaleIds.value = new Set(statusItems.filter((i) => i.status === 'outdated').map((i) => i.id))
    settingsNotRenderedIds.value = new Set(statusItems.filter((i) => i.status === 'not_rendered').map((i) => i.id))
    stalenessChecked.value = true
  } finally {
    checkingStaleness.value = false
  }
}

function selectAllSettingsStale() {
  if (!selectedAccount.value) return
  for (const group of staleGroupsFor(selectedAccount.value)) {
    for (const item of group.items) {
      if (settingsStaleIds.value.has(item.id)) selectedIds.value.add(item.id)
    }
  }
}

function askRefreshGroup(group: OriginGroup) {
  pendingRefreshGroup.value = group
  refreshResults.value = []
  refreshSummary.value = ''
  refreshConfirmOpen.value = true
}

function askPurgeGroup(group: OriginGroup) {
  const items = group.items
    .filter((i) => selectedIds.value.has(i.id))
    .map((i) => ({ id: i.id, item_type: i.item_type }))
  if (items.length === 0) return
  askConfirm(`${items.length} selected — ${group.label}`, async () => {
    const res = await adminApi.runPurgeLibraryItems(items)
    const body = await res.json()
    resultMessage.value = res.ok
      ? `Purged ${body.purged} cache ${body.purged === 1 ? 'entry' : 'entries'}.`
      : `Error: ${body.error || 'purge failed'}`
    if (res.ok) {
      for (const i of items) selectedIds.value.delete(i.id)
    }
  })
}

async function runRefreshConfirmed() {
  const group = pendingRefreshGroup.value
  if (!group) return
  const ids = group.items.filter((i) => selectedIds.value.has(i.id)).map((i) => i.id)
  if (ids.length === 0) {
    refreshSummary.value = 'No items selected.'
    return
  }
  refreshing.value = true
  try {
    const res = await adminApi.runLibraryRefresh(group.accountLabel, ids)
    const body: LibraryRefreshResponse = await res.json()
    if (res.ok) {
      const failCount = body.results.filter((r) => !r.success).length
      refreshSummary.value = `Refreshed ${body.refreshed} of ${body.results.length}.` +
        (failCount > 0 ? ` ${failCount} not yet ready (AIOMetadata hasn't resolved OPDB poster for these).` : '')
      refreshResults.value = body.results
      for (const r of body.results) {
        if (r.success) selectedIds.value.delete(r.id)
      }
      refetchAudit()
    } else {
      refreshSummary.value = `Error: ${(body as unknown as { error?: string }).error || 'refresh failed'}`
    }
  } finally {
    refreshing.value = false
  }
}
</script>

<template>
  <div class="space-y-8">
    <div>
      <div class="flex justify-end">
        <RefreshButton :fetching="isFetching" @refresh="refetch()" />
      </div>
      <div class="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
        <Card v-for="card in cards" :key="card.key">
          <CardHeader class="pb-2">
            <CardTitle class="text-sm font-medium text-muted-foreground">{{ card.label }}</CardTitle>
          </CardHeader>
          <CardContent>
            <Skeleton v-if="isPending" class="h-8 w-20" />
            <p v-else class="text-2xl font-bold">{{ stats?.[card.key] ?? '—' }}</p>
          </CardContent>
        </Card>
      </div>
    </div>

    <div class="space-y-4 pt-2 border-t">
      <div class="flex items-center justify-between pt-4">
        <h1 class="text-2xl font-bold">Purge</h1>
        <RefreshButton :fetching="purgeFetching || auditFetching" @refresh="refreshPurgeSection()" />
      </div>

      <div v-if="purgePending || auditPending" class="space-y-2">
        <Skeleton class="h-10 w-64" />
      </div>

      <template v-else>
        <Transition
          enter-active-class="transition duration-150 ease-out"
          enter-from-class="opacity-0"
          enter-to-class="opacity-100"
          leave-active-class="transition duration-100 ease-in"
          leave-from-class="opacity-100"
          leave-to-class="opacity-0"
          mode="out-in"
        >
          <div v-if="!selectedAccount" key="picker" class="max-w-xs">
            <Select :model-value="selectedAccount ?? undefined" @update:model-value="(v) => selectedAccount = (v as string) ?? null">
              <SelectTrigger class="w-64">
                <SelectValue placeholder="Choose an account" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem v-for="acct in accountLabels" :key="acct" :value="acct">{{ acct }}</SelectItem>
              </SelectContent>
            </Select>
            <p v-if="accountLabels.length === 0" class="text-sm text-muted-foreground mt-2">
              No accounts found. Configure at least one Stremio account (STREMIO_ACCOUNT_USER_1 / STREMIO_ACCOUNT_AUTHKEY_1).
            </p>
          </div>

          <div v-else key="detail" class="space-y-3">
            <div class="flex items-center gap-2">
              <Button variant="ghost" size="icon-sm" @click="selectedAccount = null">
                <ArrowLeft class="size-4" />
              </Button>
              <span class="font-semibold text-sm">{{ selectedAccount }}</span>
            </div>

            <div class="max-w-md space-y-3">
              <Card v-if="hasLibraryCard(selectedAccount)" class="rounded-md shadow-none">
                <CardHeader class="py-3 cursor-pointer select-none" @click="toggleCatalogGroup(`lib__${selectedAccount}`)">
                  <div class="flex items-center gap-2">
                    <ChevronDown v-if="expandedCatalogGroups.has(`lib__${selectedAccount}`)" class="size-4 shrink-0" />
                    <ChevronRight v-else class="size-4 shrink-0" />
                    <div>
                      <CardTitle class="text-base">Account's Library Tab</CardTitle>
                      <span class="text-xs text-muted-foreground">
                        {{ staleGroupsFor(selectedAccount).reduce((n, g) => n + g.items.length, 0) }} stale
                      </span>
                    </div>
                  </div>
                </CardHeader>
                <CardContent v-if="expandedCatalogGroups.has(`lib__${selectedAccount}`)" class="space-y-3 pt-0">

                  <Button
                    variant="outline"
                    size="sm"
                    class="w-full justify-start truncate"
                    :disabled="checkingStaleness"
                    @click="checkSettingsStaleness(selectedAccount)"
                  >
                    <RefreshCw class="size-3.5 mr-1 shrink-0" />
                    {{ checkingStaleness ? 'Checking…' : 'Check Settings Staleness' }}
                  </Button>
                  <p v-if="stalenessChecked" class="text-xs text-muted-foreground">
                    {{ settingsStaleIds.size }} item(s) outdated under current settings.<br />
                    {{ settingsNotRenderedIds.size }} item(s) not rendered.
                  </p>
                  <Button
                    v-if="stalenessChecked && settingsStaleIds.size > 0"
                    variant="outline"
                    size="sm"
                    class="w-full justify-start truncate"
                    @click="selectAllSettingsStale"
                  >
                    Select Outdated ({{ settingsStaleIds.size }})
                  </Button>

                  <p v-if="staleGroupsFor(selectedAccount).length === 0 && auditData" class="text-xs text-muted-foreground">
                    No stale posters — everything resolves through OPDB.
                  </p>

                  <Card v-for="group in staleGroupsFor(selectedAccount)" :key="group.key" class="bg-muted/30 rounded-md shadow-none card-purple-hover card-glow">
                    <CardHeader class="py-2 cursor-pointer select-none" @click.stop="toggleGroup(group.key)">
                      <div class="flex justify-between items-center gap-2">
                        <div class="flex items-center gap-2 min-w-0">
                          <ChevronDown v-if="expandedGroups.has(group.key)" class="size-4 shrink-0" />
                          <ChevronRight v-else class="size-4 shrink-0" />
                          <CardTitle class="text-sm truncate">{{ group.label }}</CardTitle>
                          <span class="text-xs text-muted-foreground shrink-0">({{ group.items.length }})</span>
                        </div>
                        <div class="flex gap-0.5 shrink-0" @click.stop>
                          <Button
                            variant="outline"
                            size="sm"
                            class="h-6 px-1.5 text-[11px]"
                            @click="isGroupFullySelected(group) ? deselectAllInGroup(group) : selectAllInGroup(group)"
                          >
                            {{ isGroupFullySelected(group) ? 'Deselect all' : 'Select all' }}
                          </Button>
                          <Button
                            v-if="group.origin !== 'opdb'"
                            variant="default"
                            size="sm"
                            class="h-6 px-1.5 text-[11px]"
                            :disabled="selectedCountInGroup(group) === 0"
                            @click="askRefreshGroup(group)"
                          >
                            <RefreshCw class="size-2.5 mr-0.5" />
                            Refresh ({{ selectedCountInGroup(group) }})
                          </Button>
                          <Button
                            variant="gradient"
                            size="sm"
                            class="h-6 px-1.5 text-[11px]"
                            :disabled="selectedCountInGroup(group) === 0"
                            @click="askPurgeGroup(group)"
                          >
                            <Trash2 class="size-2.5 mr-0.5" />
                            Purge ({{ selectedCountInGroup(group) }})
                          </Button>
                        </div>
                      </div>
                    </CardHeader>
                    <CardContent v-if="expandedGroups.has(group.key)" class="space-y-1 pt-0">
                      <div
                        v-for="item in group.items"
                        :key="item.id"
                        class="flex items-center gap-2 text-xs py-1 border-b last:border-0"
                      >
                        <Checkbox
                          :model-value="selectedIds.has(item.id)"
                          @update:model-value="toggleSelected(item.id)"
                        />
                        <span class="flex-1 truncate">{{ item.name }}</span>
                        <span v-if="settingsStaleIds.has(item.id)" class="text-amber-600 shrink-0 text-[10px] font-medium">OUTDATED</span>
                        <span v-else-if="settingsNotRenderedIds.has(item.id)" class="text-muted-foreground shrink-0 text-[10px] font-medium">NOT RENDERED</span>
                        <span v-else-if="stalenessChecked" class="text-green-600 shrink-0 text-[10px] font-bold">ACTUAL</span>
                        <span class="text-muted-foreground shrink-0">{{ item.item_type }}</span>
                      </div>
                    </CardContent>
                  </Card>
                </CardContent>
              </Card>

              <Card v-for="ag in addonGroupsFor(selectedAccount)" :key="`${selectedAccount}__${ag.addonName}`" class="rounded-md shadow-none">
                <CardHeader
                  class="py-3 cursor-pointer select-none"
                  @click="toggleCatalogGroup(`${selectedAccount}__${ag.addonName}`)"
                >
                  <div class="flex items-center gap-2 min-w-0">
                    <ChevronDown v-if="expandedCatalogGroups.has(`${selectedAccount}__${ag.addonName}`)" class="size-4 shrink-0" />
                    <ChevronRight v-else class="size-4 shrink-0" />
                    <div class="min-w-0">
                      <CardTitle class="text-base truncate">{{ ag.addonName }}</CardTitle>
                      <span class="text-xs text-muted-foreground">{{ ag.catalogs.length }} catalogs</span>
                    </div>
                  </div>
                </CardHeader>
                <CardContent
                  v-if="expandedCatalogGroups.has(`${selectedAccount}__${ag.addonName}`)"
                  class="grid grid-cols-2 gap-2 pt-0"
                >
                  <Button
                    v-for="cat in ag.catalogs"
                    :key="`${cat.catalog_type}-${cat.catalog_id}`"
                    variant="outline"
                    size="sm"
                    class="truncate justify-start text-xs"
                    :title="cat.catalog_name"
                    @click="purgeCatalog(cat)"
                  >
                    <Trash2 class="size-3 mr-1 shrink-0" />
                    <span class="truncate">{{ cat.catalog_name }}</span>
                  </Button>
                </CardContent>
              </Card>
            </div>
          </div>
        </Transition>
      </template>

      <Dialog :open="confirmOpen" @update:open="(v: boolean) => { if (!v) confirmOpen = false }">
        <DialogContent class="max-w-sm">
          <DialogHeader>
            <DialogTitle>Purge cache?</DialogTitle>
          </DialogHeader>
          <p class="text-sm">
            This will delete cached images for every title currently in
            <strong>{{ confirmLabel }}</strong>. They will be freshly rendered on next request.
          </p>
          <p v-if="resultMessage" class="text-sm font-medium">{{ resultMessage }}</p>
          <DialogFooter>
            <Button variant="outline" @click="confirmOpen = false" :disabled="purging">Cancel</Button>
            <Button variant="destructive" @click="runConfirmed" :disabled="purging">
              <Loader2 v-if="purging" class="size-4 animate-spin mr-1" />
              Purge
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog :open="refreshConfirmOpen" @update:open="(v: boolean) => { if (!v) refreshConfirmOpen = false }">
        <DialogContent class="max-w-md">
          <DialogHeader>
            <DialogTitle>Refresh Library posters?</DialogTitle>
          </DialogHeader>
          <p class="text-sm">
            Patches poster/background/logo on the selected Library items using AIOMetadata's current data.
            Non-destructive — watch history, timestamps, and the items themselves are untouched.
          </p>
          <p v-if="refreshSummary" class="text-sm font-medium">{{ refreshSummary }}</p>
          <div v-if="refreshResults.length > 0" class="max-h-48 overflow-y-auto space-y-1 text-sm border rounded p-2">
            <div v-for="r in refreshResults" :key="r.id" class="flex justify-between gap-2">
              <span class="truncate">{{ r.name }}</span>
              <span :class="r.success ? 'text-green-600' : 'text-amber-600'" class="shrink-0 text-xs">
                {{ r.success ? 'refreshed' : (r.error || 'failed') }}
              </span>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" @click="refreshConfirmOpen = false" :disabled="refreshing">Close</Button>
            <Button variant="default" @click="runRefreshConfirmed" :disabled="refreshing">
              <Loader2 v-if="refreshing" class="size-4 animate-spin mr-1" />
              Refresh
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  </div>
</template>